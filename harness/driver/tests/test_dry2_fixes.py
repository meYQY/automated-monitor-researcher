"""Regressions from the pre-dry-run-2 review (LOG.md): notices never dropped, the final-report notice re-sent per
session, the idle wait never sleeps through the final-report window, run end charges cancelled GPU jobs and stops the
DeepSeek RPC, the run clock keeps idle time, the RPC worker never re-bills a request it cannot retire, the shim
streams when asked."""
import json
import os
import stat
import tempfile
import threading
import time

import common
import fakes
from fakes import message, text, tool_use
from services import DeepSeekQueueWorker

DRY2 = dict(run_hours=1.5, iter_hours=0.33, report_hours=0.5, iter_warn_min=5, final_report_lead_min=10,
            grace_turns=8, grace_minutes=10, idle_wait_max_min=30)
FINAL = "The run ends soon"


def _spy(b):
    seen = []
    orig = b.agent._complete

    def complete(system, messages, tools, tag=""):
        seen.append([m["content"] for m in messages if m["role"] == "system"])
        return orig(system, messages, tools, tag)
    b.agent._complete = complete
    return seen


def test_final_notice_reaches_next_session_when_iteration_ends_first():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0)
        turns = [message([tool_use("b0", "bash", {"command": "x"})], "tool_use")]
        b = common.build_brain(tmp, turns=turns, clock=clock, cfg_over=DRY2)
        b.state.data["run_clock"]["active_seconds"] = 4800 - 1188 - 30  # iteration deadline just before final window
        b.state.set("last_report_elapsed_h", 100.0)
        seen = _spy(b)
        od = b.tools.dispatch

        def dispatch(name, inp, grace=False):  # one long bash call crosses the deadline AND the final-notice point
            if name == "bash":
                clock.advance(1250)
                return {"content": "ok", "is_error": False, "meta": {}}
            return od(name, inp, grace=grace)
        b.tools.dispatch = dispatch
        assert b.run_one_iteration()["reason"] == "iter_time"
        assert not any(FINAL in m for call in seen for m in call)  # not delivered here ...
        seen.clear()
        b.agent.client.beta.messages.turns = [message([tool_use("e", "end_iteration", {})], "tool_use"),
                                              message([text("ok")])]
        b.run_one_iteration()
        assert any(FINAL in m for m in seen[0])  # ... but at the start of the next session


def test_report_reminder_formats_fractional_hours():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0)
        b = common.build_brain(tmp, turns=[message([text("hi")])], clock=clock, cfg_over=DRY2)
        b.state.data["run_clock"]["active_seconds"] = 0.6 * 3600
        seen = _spy(b)
        b.run_one_iteration()
        assert any("about 0.5 hours" in m for m in seen[0])


def test_idle_wait_stops_at_final_window():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0)
        b = common.build_brain(tmp, clock=clock, cfg_over=DRY2)
        b.state.data["run_clock"]["active_seconds"] = 72 * 60
        b.state.start_segment()
        b.state.update_registry("submissions", "s001_001", {"state": "pending"})
        b.sleep_fn = lambda s: clock.advance(s)
        b._idle_wait()
        assert 80 * 60 <= b.state.elapsed_seconds() <= 80 * 60 + 20  # final window opens at 90 - 10 min


def test_run_end_charges_cancelled_gpu_jobs_and_stops_rpc():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0)
        sched = fakes.FakeSlurm()
        b = common.build_brain(tmp, clock=clock, scheduler=sched, cfg_over=DRY2)
        b.sleep_fn = lambda s: clock.advance(s)
        b.state.update_registry("gpu_jobs", "g001_001", {"slurm_id": "job9", "gpus": 2, "hours": 0.5,
                                                         "state": "RUNNING", "charged": False, "elapsed_h": 0.3})
        b.state.data["run_clock"]["active_seconds"] = 5400
        stopped = []
        b.services.start = lambda: b.services
        b.services.stop_only = lambda *names, **kw: stopped.extend(names)
        orig_cancel = sched.cancel

        def cancel(jid):
            orig_cancel(jid)
            sched.poll_result = {"state": "CANCELLED", "elapsed_h": 0.4}
        sched.cancel = cancel
        b.run()
        j = b.state.registry("gpu_jobs")["g001_001"]
        assert j["charged"] and abs(b.budget.gpu_charged_hours() - 0.8) < 1e-9, (j, b.budget.status())
        assert "deepseek-rpc" in stopped
        assert os.path.exists(os.path.join(b.run_dir, "DONE"))
        final = json.load(open(os.path.join(b.run_dir, "FINAL_RESOLVED.json")))  # no FINAL, no submission
        assert final["sid"] is None and final["source"] == "none"


def test_clock_counts_time_between_iterations():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0)
        turns = []
        for i in range(3):
            turns += [message([tool_use(f"e{i}", "end_iteration", {})], "tool_use"), message([text("ok")])]
        b = common.build_brain(tmp, turns=turns, clock=clock, cfg_over=dict(DRY2, run_hours=48))
        w0 = clock.t
        for _ in range(3):
            b.run_one_iteration()
            for _ in range(4):  # an idle wait: the clock-flush service folds every 30 s, then a 29 s tail
                clock.advance(30)
                b.state.flush_clock()
            clock.advance(29)
        b.state.start_segment()
        b.state.flush_clock()
        assert abs((clock.t - w0) - b.state.elapsed_seconds()) < 1e-6


class _CountingClient:
    def __init__(self):
        self.calls = 0

    def chat(self, body, tag=""):
        self.calls += 1
        return {"choices": [{"message": {"role": "assistant", "content": "x"}}]}


def test_rpc_worker_never_rebills_a_request_it_cannot_retire():
    with tempfile.TemporaryDirectory() as tmp:
        ws = os.path.join(tmp, "ws")
        os.makedirs(ws)
        client = _CountingClient()
        w = DeepSeekQueueWorker(ws, client, poll=0.05)
        with open(os.path.join(ws, w.REQ, "u1.json"), "w") as f:
            json.dump({"messages": [{"role": "user", "content": "hi"}]}, f)
        resp_dir = os.path.join(ws, w.RESP)
        os.chmod(resp_dir, stat.S_IRUSR | stat.S_IXUSR)  # responses cannot be written
        try:
            w.start()
            time.sleep(0.6)
            w.stop()
        finally:
            os.chmod(resp_dir, stat.S_IRWXU)
        assert client.calls == 1, client.calls


def test_shim_streams_when_asked():
    try:
        import openai
    except ImportError:
        print("skip (no openai)")
        return
    from http.server import ThreadingHTTPServer
    from amr_tools import deepseek_shim, rpc
    resp = {"id": "c1", "object": "chat.completion", "created": 1, "model": "deepseek-flash",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "HELLO"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
    orig = rpc.submit, rpc.await_response
    rpc.submit, rpc.await_response = (lambda body: "u"), (lambda uid, *a, **k: resp)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), deepseek_shim.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        c = openai.OpenAI(base_url=f"http://127.0.0.1:{srv.server_address[1]}/v1", api_key="x", max_retries=0)
        chunks = list(c.chat.completions.create(model="m", messages=[{"role": "user", "content": "hi"}], stream=True))
        assert "".join(ch.choices[0].delta.content or "" for ch in chunks if ch.choices) == "HELLO"
        plain = c.chat.completions.create(model="m", messages=[{"role": "user", "content": "hi"}])
        assert plain.choices[0].message.content == "HELLO"
    finally:
        srv.shutdown()
        rpc.submit, rpc.await_response = orig



def test_no_iteration_warning_in_final_window():
    """A session that starts inside the final-report window gets the final notice, not the iteration warning too
    (dry run 2: the warning fired at the start of every one of ~50 such sessions)."""
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0)
        b = common.build_brain(tmp, turns=[message([text("hi")])], clock=clock, cfg_over=DRY2)
        b.state.data["run_clock"]["active_seconds"] = 1.5 * 3600 - 3 * 60  # 3 min left
        b.state.set("last_report_elapsed_h", 100.0)
        seen = _spy(b)
        b.run_one_iteration()
        assert any(FINAL in m for m in seen[0]) and not any("min left in this iteration" in m for m in seen[0]), seen


def test_end_iteration_ends_at_once_and_one_nudge_only():
    """Digest of dry run 2: every quick session paid a summary turn after end_iteration and up to 3 'Keep working'
    nudges (23 in all, every one answered with a refusal). Now: end_iteration ends the session with no further turn;
    a tool-less turn gets ONE nudge, a second ends the session as idle."""
    with tempfile.TemporaryDirectory() as tmp:
        turns = [message([tool_use("e", "end_iteration", {"note": "done"})], "tool_use"), message([text("summary")])]
        b = common.build_brain(tmp, turns=turns, clock=common.Clock(t=1000.0), cfg_over=DRY2)
        out = b.run_one_iteration()
        assert out["reason"] == "end_iteration" and out["turns"] == 1, out
        assert b.agent.client.beta.messages.calls == 1  # the summary turn was never requested
    with tempfile.TemporaryDirectory() as tmp:
        turns = [message([text("thinking aloud")]), message([text("still no tool")]), message([text("x")])]
        b = common.build_brain(tmp, turns=turns, clock=common.Clock(t=1000.0), cfg_over=DRY2)
        out = b.run_one_iteration()
        assert out["reason"] == "idle" and out["turns"] == 2, out
        assert b.agent.client.beta.messages.calls == 2


def test_thinking_display_requested():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp, turns=[message([text("hi")])], clock=common.Clock(t=1000.0), cfg_over=DRY2)
        b.run_one_iteration()
        kw = b.agent.client.beta.messages.last_kwargs
        assert kw["thinking"] == {"type": "adaptive", "display": "summarized"}, kw["thinking"]


def test_memory_read_keeps_tail_when_too_long():
    import brain as brainmod
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp, clock=common.Clock(t=1000.0), cfg_over=DRY2)
        ws = b.cfg["_ws_dir"]
        lines = [f"line {i:05d}" for i in range(3000)]
        with open(os.path.join(ws, "MEMORY.md"), "w") as f:
            f.write("\n".join(lines))
        text = brainmod._read_ws(ws, "MEMORY.md", "(empty)", limit=5000)
        assert "line 00000" in text and "line 02999" in text and "characters omitted" in text
        assert len(text) < 5200


def test_scoring_minutes_recorded_and_shown():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0)
        b = common.build_brain(tmp, clock=clock, cfg_over=DRY2)
        first = b.first_user(1)
        assert "No submission has been scored yet" in first and "killed after 20 minutes" in first
        b.state.update_registry("submissions", "s001_001", {"state": "done", "result": {"headline": {"localization": 0.1}},
                                                             "scored_minutes": 12.5})
        assert "Recent scoring times: s001_001 12.5 min." in b.first_user(2)
        st = b.submissions.submission_status("s001_001")
        assert st["scored_minutes"] == 12.5


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
