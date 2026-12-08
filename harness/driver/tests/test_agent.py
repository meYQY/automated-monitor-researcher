"""Agent loop: tool dispatch, parallel tool results in ONE user message, preserved thinking passed back, and the
iteration ending on end_iteration, on submit (with grace), and on the iteration time limit."""
import os
import tempfile

import common
import fakes
from fakes import message, text, thinking, tool_use
from test_submissions import make_method


def test_parallel_results_in_one_message_and_end_iteration():
    with tempfile.TemporaryDirectory() as tmp:
        turns = [
            message([thinking("plan"),
                     tool_use("t1", "bash", {"command": "echo hi"}),
                     tool_use("t2", "budget_status", {})], "tool_use"),
            message([tool_use("t3", "end_iteration", {"note": "done for now"})], "tool_use"),
            message([text("ok, ending")], "end_turn"),
        ]
        b = common.build_brain(tmp, turns=turns)
        outcome = b.run_one_iteration()
        assert outcome["reason"] == "end_iteration" and "done for now" in outcome["note"]
        # On the 2nd model call, the prior turn's two tool results were sent as ONE user message.
        msgs = b.agent.client.messages.last_kwargs["messages"]
        user_results = [m for m in msgs if m["role"] == "user" and isinstance(m["content"], list)
                        and all(isinstance(c, dict) and c.get("type") == "tool_result" for c in m["content"])]
        assert any(len(m["content"]) == 2 and {c["tool_use_id"] for c in m["content"]} == {"t1", "t2"}
                   for m in user_results)
        # the thinking block was passed back unchanged as part of the assistant turn
        assert any(m["role"] == "assistant" and any(getattr(c, "type", None) == "thinking" for c in m["content"])
                   for m in msgs if isinstance(m["content"], list))
        assert b.budget.anthropic_spent() > 0


def test_iteration_ends_on_submit_and_grace_allows_only_safe_tools():
    with tempfile.TemporaryDirectory() as tmp:
        turns = [
            message([tool_use("s1", "submit",
                              {"method_dir": "/ws/method", "minipaper_path": "/ws/paper.md"})], "tool_use"),
            # grace turn: a disallowed tool (gpu_job) must be refused; a safe one (share_finding) runs
            message([tool_use("g1", "gpu_job", {"script": "/ws/x.sh"}),
                     tool_use("g2", "share_finding", {"text": "updated memory"})], "tool_use"),
            message([text("done")], "end_turn"),
        ]
        b = common.build_brain(tmp, turns=turns, evaluator=fakes.FakeEvaluator())
        make_method(b.cfg["_ws_dir"])
        outcome = b.run_one_iteration()
        assert outcome["reason"] == "submit"
        assert b.state.registry("submissions")               # a submission was frozen+launched
        # grace results: gpu_job refused, share_finding allowed
        msgs = b.agent.client.messages.last_kwargs["messages"]
        grace_results = [c for m in msgs if m["role"] == "user" and isinstance(m["content"], list)
                         for c in m["content"] if isinstance(c, dict) and c.get("type") == "tool_result"
                         and c["tool_use_id"] in ("g1", "g2")]
        by_id = {c["tool_use_id"]: c for c in grace_results}
        assert by_id["g1"].get("is_error") and "available now" in by_id["g1"]["content"]
        assert not by_id["g2"].get("is_error")


def test_iteration_ends_on_time():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock(t=1000.0, step=5.0)     # time advances on every read
        turns = [message([tool_use("b", "budget_status", {})], "tool_use")] * 20
        b = common.build_brain(tmp, turns=turns, clock=clock, cfg_over={"iter_hours": 0.0003})
        outcome = b.run_one_iteration()
        assert outcome["reason"] == "iter_time"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
