"""Regression tests for the review fixes: host-side /ws access never follows AMR-planted symlinks, GPU accounting and
time limits, the leaderboard bind, the DeepSeek client's concurrency, and agent-loop API handling (refusal, max_tokens,
fallback boundary, usage iterations, notices after pause_turn, transcript logging)."""
import json
import os
import tempfile
import threading
import time
from types import SimpleNamespace as NS

import common
import fakes
from fakes import message, text, thinking, tool_use
from services import DeepSeekQueueWorker


def _secret_file(tmp):
    p = os.path.join(tmp, "private.txt")
    with open(p, "w") as f:
        f.write("PRIVATE-CONTENT-OUTSIDE-WS\n")
    return p


# --- host-side /ws access ----------------------------------------------------
def test_memory_symlink_and_fifo_not_read_into_prompt():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        ws = b.cfg["_ws_dir"]
        os.symlink(_secret_file(tmp), os.path.join(ws, "MEMORY.md"))
        assert "PRIVATE-CONTENT" not in b.first_user(1)
        os.unlink(os.path.join(ws, "MEMORY.md"))
        os.mkfifo(os.path.join(ws, "MEMORY.md"))   # must not block the brain
        assert "PRIVATE-CONTENT" not in b.first_user(1)


def test_job_logs_does_not_follow_symlink():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        ws = b.cfg["_ws_dir"]
        with open(os.path.join(ws, "t.sh"), "w") as f:
            f.write("echo hi\n")
        jid = b.gpu.gpu_job("/ws/t.sh", 1, 1)["job_id"]
        log = os.path.join(ws, "jobs", jid, "log.txt")
        os.symlink(_secret_file(tmp), log)
        r = b.gpu.job_logs(jid)
        assert "PRIVATE-CONTENT" not in json.dumps(r) and "error" in r
        os.unlink(log)
        with open(log, "w") as f:
            f.write("line1\nline2\nline3\n")
        assert b.gpu.job_logs(jid, tail=2)["log"] == "line2\nline3\n"


def test_share_finding_skips_symlinked_attachment():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        ws = b.cfg["_ws_dir"]
        os.symlink(_secret_file(tmp), os.path.join(ws, "notes.txt"))
        with open(os.path.join(ws, "ok.txt"), "w") as f:
            f.write("fine")
        r = b.findings.share_finding("x", ["/ws/notes.txt", "/ws/ok.txt", "/ws/../private.txt"])
        assert r["attached"] == ["ok.txt"] and len(r["skipped"]) == 2
        for d, _, files in os.walk(b.findings.dir):
            for fn in files:
                assert "PRIVATE-CONTENT" not in open(os.path.join(d, fn)).read()


def test_fetch_does_not_write_through_symlinked_downloads_dir():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        ws = b.cfg["_ws_dir"]
        outside = os.path.join(tmp, "outside")
        os.makedirs(outside)
        os.rmdir(os.path.join(ws, "downloads"))
        os.symlink(outside, os.path.join(ws, "downloads"))
        b.net.opener = fakes.FakeOpener()
        r = b.net.fetch("https://example.org/a.html")
        assert "error" in r and os.listdir(outside) == []


def test_rpc_queue_ignores_symlinks():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        ws = b.cfg["_ws_dir"]
        req = os.path.join(ws, ".amr_rpc", "deepseek", "req")
        resp = os.path.join(ws, ".amr_rpc", "deepseek", "resp")
        with open(os.path.join(tmp, "body.json"), "w") as f:  # a JSON file outside /ws
            json.dump({"messages": [{"role": "user", "content": "OUTSIDE"}]}, f)
        os.symlink(os.path.join(tmp, "body.json"), os.path.join(req, "a.json"))
        w = DeepSeekQueueWorker(ws, b.deepseek, b.logger, max_workers=2, poll=0.02)
        w._answer("a.json")
        out = json.load(open(os.path.join(resp, "a.json")))
        assert "error" in out and "OUTSIDE" not in json.dumps(out)       # answered, but the target was never read
        assert os.path.exists(os.path.join(tmp, "body.json"))            # and never unlinked through the link
        # a symlinked resp dir: nothing is written outside /ws
        outside = os.path.join(tmp, "outside")
        os.makedirs(outside)
        os.unlink(os.path.join(resp, "a.json"))
        os.rmdir(resp)
        os.symlink(outside, resp)
        with open(os.path.join(req, "b.json"), "w") as f:
            json.dump({"messages": [{"role": "user", "content": "hi"}]}, f)
        w._answer("b.json")
        assert os.listdir(outside) == []


def test_bash_restart_input():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        b.tools.dispatch("bash", {"command": "cd /; export FOO=1"})
        d = b.tools.dispatch("bash", {"restart": True})
        assert not d["is_error"] and d["content"].startswith("the shell was restarted")
        assert "FOO=" not in b.tools.dispatch("bash", {"command": "env | grep ^FOO= || true"})["content"]


def test_hf_download_rejects_bad_ids_before_touching_disk():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        assert "error" in b.net.hf_download("../../x", "model")
        assert "error" in b.net.hf_download("org/name", "../../x")
        assert not os.path.exists(os.path.join(tmp, "x"))


def test_driver_does_not_shadow_stdlib_secrets():
    import secrets
    assert hasattr(secrets, "token_hex")      # huggingface_hub does `from secrets import token_hex`


# --- GPU jobs ------------------------------------------------------------------
def test_cancelled_job_is_still_charged():
    with tempfile.TemporaryDirectory() as tmp:
        sched = fakes.FakeSlurm()
        b = common.build_brain(tmp, scheduler=sched)
        with open(os.path.join(b.cfg["_ws_dir"], "t.sh"), "w") as f:
            f.write("echo hi\n")
        jid = b.gpu.gpu_job("/ws/t.sh", 2, 3)["job_id"]
        sched.poll_result = {"state": "RUNNING", "elapsed_h": 1.0}
        b.gpu.poll_and_account()                    # elapsed_h recorded while running
        b.gpu.job_cancel(jid)
        sched.poll_result = {"state": "CANCELLED", "elapsed_h": 1.25}
        b.gpu.poll_and_account()
        assert abs(b.budget.gpu_charged_hours() - 2.5) < 1e-9


def test_sbatch_time_never_zero_and_private_paths():
    with tempfile.TemporaryDirectory() as tmp:
        sched = fakes.FakeSlurm()
        b = common.build_brain(tmp, scheduler=sched, cfg_over={"gpu_account": "acct_gpu"})
        ws = b.cfg["_ws_dir"]
        with open(os.path.join(ws, "t.sh"), "w") as f:
            f.write("echo hi\n")
        b.gpu.gpu_job("/ws/t.sh", 1, 0.001)
        path = sched.submitted[0][1]
        sb = open(path).read()
        assert "--time=1\n" in sb and "--account=acct_gpu" in sb
        assert not os.path.realpath(path).startswith(os.path.realpath(ws))       # sbatch file outside /ws
        assert f"--output={ws}" not in sb and f">{ws}" not in sb                   # no host-side write into /ws
        assert "/opt/amr/eval:ro" in sb and "PYTHONPATH=/opt/amr/lib:/opt/amr/eval" in sb


# --- leaderboard bind -------------------------------------------------------------
def test_leaderboard_publish_keeps_inode():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        ino = os.stat(b.leaderboard.mirror).st_ino
        b.leaderboard.publish()
        assert os.stat(b.leaderboard.mirror).st_ino == ino
        ws = b.cfg["_ws_dir"]
        assert os.path.isdir(os.path.join(ws, "findings")) and os.path.isfile(os.path.join(ws, "leaderboard.md"))


# --- DeepSeek client ------------------------------------------------------------
def test_deepseek_calls_run_concurrently_and_never_stream():
    with tempfile.TemporaryDirectory() as tmp:
        live, peak, seen = [0], [0], []
        lock = threading.Lock()

        def slow_post(url, headers, body, timeout):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
                seen.append(body)
            time.sleep(0.2)
            with lock:
                live[0] -= 1
            return fakes.fake_ds_post(url, headers, body, timeout)

        b = common.build_brain(tmp)
        b.deepseek.post_fn = slow_post
        ts = [threading.Thread(target=b.deepseek.chat, args=({"messages": [], "stream": True},)) for _ in range(4)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        assert peak[0] > 1 and all(s["stream"] is False for s in seen)


# --- brain run control ------------------------------------------------------------
def test_run_starts_the_sandbox():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp, turns=[message([tool_use("e", "end_iteration", {})], "tool_use")])
        started = []
        b.sandbox.start = lambda: started.append(1) or b.sandbox
        b.run(once=True)
        assert started == [1]


# --- agent loop ---------------------------------------------------------------------
def _msgs(b):
    return b.agent.client.messages.last_kwargs["messages"]


def test_refusal_is_not_echoed_and_its_tools_never_run():
    with tempfile.TemporaryDirectory() as tmp:
        refused = message([tool_use("r1", "share_finding", {"text": "x"})], "refusal")
        turns = [refused, message([tool_use("e", "end_iteration", {})], "tool_use"), message([text("ok")])]
        b = common.build_brain(tmp, turns=turns)
        b.run_one_iteration()
        assert b.state.data["finding_counter"] == 0               # the refused turn's tool call never ran
        msgs = _msgs(b)
        assert not any(m["role"] == "assistant" and any(getattr(c, "id", None) == "r1" for c in m["content"])
                       for m in msgs)
        for i, m in enumerate(msgs):  # a system message is last or followed by an assistant turn
            if m["role"] == "system":
                assert i == len(msgs) - 1 or msgs[i + 1]["role"] == "assistant"


def test_max_tokens_tool_call_is_not_run():
    with tempfile.TemporaryDirectory() as tmp:
        turns = [message([tool_use("t", "share_finding", {"text": "cut"})], "max_tokens"),
                 message([tool_use("e", "end_iteration", {})], "tool_use"), message([text("ok")])]
        b = common.build_brain(tmp, turns=turns)
        b.run_one_iteration()
        assert b.state.data["finding_counter"] == 0
        res = [c for m in _msgs(b) if m["role"] == "user" and isinstance(m["content"], list)
               for c in m["content"] if c.get("tool_use_id") == "t"]
        assert res and res[0]["is_error"] and "max_tokens" in res[0]["content"]


def test_blocks_before_fallback_boundary_are_dropped():
    with tempfile.TemporaryDirectory() as tmp:
        fb = NS(type="fallback", **{"from": NS(model="claude-sonnet-5-5")}, to=NS(model="claude-sonnet-5"))
        turn = message([thinking("declined"), tool_use("old", "share_finding", {"text": "x"}), fb,
                        tool_use("new", "end_iteration", {})], "tool_use")
        b = common.build_brain(tmp, turns=[turn, message([text("ok")])])
        out = b.run_one_iteration()
        assert out["reason"] == "end_iteration" and b.state.data["finding_counter"] == 0
        asst = [m for m in _msgs(b) if m["role"] == "assistant"][0]["content"]
        assert [getattr(c, "type") for c in asst] == ["fallback", "tool_use"]


def test_usage_iterations_are_summed():
    with tempfile.TemporaryDirectory() as tmp:
        m = message([tool_use("e", "end_iteration", {})], "tool_use")
        m.usage = NS(input_tokens=10, output_tokens=10, cache_read_input_tokens=0, cache_creation_input_tokens=0,
                     iterations=[NS(type="compaction", input_tokens=1_000_000, output_tokens=0),
                                 NS(type="message", input_tokens=10, output_tokens=10)],
                     server_tool_use=NS(web_search_requests=100))
        b = common.build_brain(tmp, turns=[m, message([text("ok")])])
        b.run_one_iteration()
        assert b.budget.anthropic_spent() >= 2.0 + 1.0           # 1M input tokens at $2 + 100 searches at $10/1k


def test_notice_after_pause_turn_is_not_lost():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0)
        turns = [message([NS(type="server_tool_use", id="s", name="web_search", input={"query": "q"})], "pause_turn"),
                 message([tool_use("b", "budget_status", {})], "tool_use"),
                 message([tool_use("e", "end_iteration", {})], "tool_use"), message([text("ok")])]
        b = common.build_brain(tmp, turns=turns, clock=clock)
        b.state.set("last_report_elapsed_h", -100.0)       # the report reminder fires on the first check
        orig = b.agent._complete
        calls = []

        def complete(system, messages, tools, tag=""):
            calls.append(len(calls))
            if len(calls) == 1:     # first call already carried the reminder; re-arm it so it fires after pause_turn
                b.state.set("last_report_elapsed_h", -100.0)
            return orig(system, messages, tools, tag)
        b.agent._complete = complete
        b.run_one_iteration()
        sys_msgs = [m for m in _msgs(b) if m["role"] == "system"]
        assert len(sys_msgs) == 2 and all("research report" in m["content"] for m in sys_msgs)


def test_transcript_is_logged():
    with tempfile.TemporaryDirectory() as tmp:
        turns = [message([thinking("t"), tool_use("e", "end_iteration", {"note": "n"})], "tool_use"),
                 message([text("ok")])]
        b = common.build_brain(tmp, turns=turns)
        b.run_one_iteration()
        recs = [json.loads(line) for line in open(os.path.join(b.run_dir, "logs", "api.jsonl"))]
        roles = [r["role"] for r in recs if r.get("action") == "message"]
        assert roles[:3] == ["user", "assistant", "user"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
