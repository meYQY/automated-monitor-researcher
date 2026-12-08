"""A DeepSeek brain (config brain.provider: deepseek) against a fake chat-completions endpoint: the tool-call round
trip with the same 16 tools, reasoning passed back and logged as thinking, its own budget line at CNY prices,
harness-side web_search through the blocklist, retries, the max_tokens rule, malformed arguments, context clearing."""
import copy
import json
import os
import tempfile

import common
import agent_deepseek as ad
import pytest

BRAIN = {"brain": {"provider": "deepseek", "model": "deepseek-v4-pro", "budget_usd": 10, "usd_per_cny": 0.14}}


def call(cid, name, args):
    return {"id": cid, "type": "function", "function": {"name": name, "arguments": args if isinstance(args, str)
                                                         else json.dumps(args)}}


def resp(calls=None, reasoning="", content="", finish=None, hit=1000, miss=200, out=50):
    return {"model": "deepseek-v4-pro", "choices": [{"index": 0, "finish_reason": finish or ("tool_calls" if calls else "stop"),
            "message": {"role": "assistant", "content": content, "reasoning_content": reasoning,
                        **({"tool_calls": calls} if calls else {})}}],
            "usage": {"prompt_tokens": hit + miss, "prompt_cache_hit_tokens": hit, "prompt_cache_miss_tokens": miss,
                      "completion_tokens": out, "completion_tokens_details": {"reasoning_tokens": out // 2}}}


class FakeDS:
    """Scripted responses (or exceptions), one per call; keeps a deep copy of every request body."""

    def __init__(self, script):
        self.script, self.bodies, self.headers = list(script), [], []

    def __call__(self, url, headers, body, timeout):
        assert url == "https://api.deepseek.com/chat/completions"
        self.bodies.append(copy.deepcopy(body))
        self.headers.append(dict(headers))
        r = self.script.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def fake_search(results):
    calls = []

    def post(url, headers, body, timeout):
        assert url == "https://api.deepseek.com/v1/tools/search" and headers["Authorization"].startswith("Bearer ")
        calls.append(body)
        return {"results": results}
    post.calls = calls
    return post


def _api(b):
    return [json.loads(x) for x in open(os.path.join(b.run_dir, "logs", "api.jsonl"))]


def test_round_trip_same_tools_reasoning_budget_and_search():
    with tempfile.TemporaryDirectory() as tmp:
        ds = FakeDS([
            resp([call("c1", "bash", {"command": "echo hi"}), call("c2", "budget_status", {})], reasoning="plan A"),
            resp([call("c3", "web_search", {"query": "reward hacking monitors"})], reasoning="look it up"),
            resp([call("c4", "end_iteration", {"note": "done"})], reasoning="wrap up"),
        ])
        search = fake_search([{"title": "A paper", "url": "https://arxiv.org/abs/1", "summary": "about monitors"},
                              {"title": "blocked", "url": "https://rewardhacking.io/x", "summary": "nope"}])
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=ds, search_post_fn=search)
        assert type(b.agent).__name__ == "DeepSeekAgent"
        out = b.run_one_iteration()
        assert out["reason"] == "end_iteration" and out["note"] == "done"
        first, last = ds.bodies[0], ds.bodies[-1]
        names = [t["function"]["name"] for t in first["tools"]]
        assert len(names) == 16 and set(names) == {d["name"] for d in b.tool_defs}
        assert first["model"] == "deepseek-v4-pro" and first["thinking"] == {"type": "enabled"}
        assert first["reasoning_effort"] == "high" and first["messages"][0]["role"] == "system"
        assert ds.headers[0]["Authorization"] == "Bearer test-deepseek_key"
        # reasoning passed back in full; one tool message per call, in order, after the assistant turn
        a1 = next(m for m in last["messages"] if m["role"] == "assistant" and m.get("reasoning_content") == "plan A")
        assert [c["id"] for c in a1["tool_calls"]] == ["c1", "c2"]
        tools_msgs = [m for m in last["messages"] if m["role"] == "tool"]
        assert [m["tool_call_id"] for m in tools_msgs] == ["c1", "c2", "c3"]
        assert "hi" in tools_msgs[0]["content"] and '"gpu_hours"' in tools_msgs[1]["content"]
        found = json.loads(tools_msgs[2]["content"])
        assert [r["url"] for r in found["results"]] == ["https://arxiv.org/abs/1"]   # blocked result dropped
        assert search.calls == [{"query": "reward hacking monitors", "count": 10}]
        # api.jsonl: thinking blocks where Sonnet's go, tool_use / tool_result blocks, CNY accounting
        rows = _api(b)
        thinking = [c for r in rows if r.get("role") == "assistant" for c in r["content"] if c.get("type") == "thinking"]
        assert [c["thinking"] for c in thinking] == ["plan A", "look it up", "wrap up"]
        assert any(r.get("role") == "user" and isinstance(r["content"], list)
                   and [c["tool_use_id"] for c in r["content"]] == ["c1", "c2"] for r in rows)
        responses = [r for r in rows if r.get("action") == "response"]
        assert len(responses) == 3 and all(r["usd_per_cny"] == 0.14 and "peak" in r and r["usage"]["cache_read"] == 1000
                                           for r in responses)
        # its own budget line: Anthropic and the AMR's deepseek tool untouched; budget_status fields unchanged
        assert b.budget.brain_spent() > 0 and b.budget.anthropic_spent() == 0 and b.budget.deepseek_spent() == 0
        assert set(b.budget.status()) == {"gpu_hours", "deepseek_usd", "run_time", "research_api_usd"}
        per_call = (1000 * 0.30 + 200 * 9.0 + 50 * 27.0) / 1e6 * 0.14
        assert per_call * 1.5 - 1e-12 <= b.budget.brain_spent() - 0.005 * 0.14 <= per_call * 3 + 1e-12  # peak or not
        flags = [json.loads(x) for x in open(os.path.join(b.run_dir, "logs", "net.jsonl"))]
        assert any(f.get("action") == "results" and f.get("blocked") == 1 for f in flags)


def test_retry_then_success_and_non_retryable_error_ends_the_iteration():
    with tempfile.TemporaryDirectory() as tmp:
        ds = FakeDS([ad.APIError("HTTP 503", 503, True), ad.APIError("HTTP 429", 429, True),
                     resp([call("c1", "end_iteration", {})])])
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=ds)
        assert b.run_one_iteration()["reason"] == "end_iteration" and len(ds.bodies) == 3
        assert sum(1 for r in _api(b) if r.get("action") == "retry") == 2
    with tempfile.TemporaryDirectory() as tmp:
        ds = FakeDS([ad.APIError("HTTP 400: context too long", 400, False)])
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=ds)
        out = b.run_one_iteration()
        assert out["reason"] == "error" and "400" in out["note"]


def test_length_cut_and_malformed_arguments_are_not_run():
    with tempfile.TemporaryDirectory() as tmp:
        ds = FakeDS([resp([call("c1", "bash", {"command": "touch /ws/should_not_exist"})], finish="length"),
                     resp([call("c2", "bash", '{"command": "echo hi"')]),       # truncated JSON
                     resp([call("c3", "end_iteration", {})])])
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=ds)
        assert b.run_one_iteration()["reason"] == "end_iteration"
        tool_msgs = [m for m in ds.bodies[-1]["messages"] if m["role"] == "tool"]
        assert tool_msgs[0]["content"].startswith("ERROR: Not run: your output hit max_tokens")
        assert "not valid JSON" in tool_msgs[1]["content"]
        assert not os.path.exists(os.path.join(b.cfg["_ws_dir"], "should_not_exist"))


def test_idle_nudge_refusal_and_notices():
    with tempfile.TemporaryDirectory() as tmp:
        ds = FakeDS([resp(content="thinking out loud"), resp(finish="content_filter"),
                     resp([call("c1", "end_iteration", {})])])
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=ds)
        assert b.run_one_iteration()["reason"] == "end_iteration"
        users = [m["content"] for m in ds.bodies[-1]["messages"] if m["role"] == "user"]
        assert any("Keep working on improving your monitor" in u for u in users)
        assert any("That request was declined" in u for u in users)
        # the first user turn carries the iteration context; notices (if any) are system messages, never mid-tool-calls
        msgs = ds.bodies[-1]["messages"]
        for i, m in enumerate(msgs[1:], 1):
            if m["role"] == "system":
                assert msgs[i - 1]["role"] in ("user", "tool")


def test_old_tool_outputs_are_cleared_over_the_context_threshold():
    with tempfile.TemporaryDirectory() as tmp:
        script = [resp([call(f"c{i}", "bash", {"command": f"echo out{i}"})], hit=500_000 if i >= 3 else 1000)
                  for i in range(5)] + [resp([call("end", "end_iteration", {})])]
        b = common.build_brain(tmp, cfg_over={"brain": {**BRAIN["brain"], "keep_tool_results": 2,
                                                        "context_clear_tokens": 400_000}},
                               brain_post_fn=FakeDS(script))
        b.run_one_iteration()
        body = b.agent.post_fn.bodies[-1]
        tool_msgs = [m for m in body["messages"] if m["role"] == "tool"]
        assert [m["content"] == ad.CLEARED for m in tool_msgs] == [True, True, True, False, False]
        assert all(m.get("reasoning_content") is not None for m in body["messages"] if m["role"] == "assistant")
        assert any(json.loads(x).get("kind") == "context_cleared" for x in open(os.path.join(b.run_dir, "logs", "events.jsonl")))


def test_stop_on_the_brain_budget_and_peak_pricing():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=FakeDS([]))
        assert not b.budget.brain_exhausted()
        b.budget.charge_brain(10.0, tag="t")
        assert b.budget.brain_exhausted() and not b.budget.anthropic_exhausted()
    import datetime as dt
    tz = dt.timezone(dt.timedelta(hours=8))
    assert ad.beijing_peak(dt.datetime(2026, 10, 28, 10, 0, tzinfo=tz).timestamp())       # Wednesday 10:00
    assert not ad.beijing_peak(dt.datetime(2026, 10, 28, 13, 0, tzinfo=tz).timestamp())   # lunch
    assert not ad.beijing_peak(dt.datetime(2026, 10, 31, 10, 0, tzinfo=tz).timestamp())   # Saturday
    with pytest.raises(ValueError):
        ad.DeepSeekAgent({"brain": {"model": "no-such-model"}}, None, None, None)


def test_anthropic_brain_is_unchanged_by_default():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        assert type(b.agent).__name__ == "Agent" and b.tools.search is None
        assert b.tools.dispatch("web_search", {"query": "x"})["is_error"]  # server-side for Sonnet: never dispatched


def test_bash_time_limit_and_multi_turn_memory_flow():
    """The bash cap (config bash_timeout_min; 20 min in the real run, 2 s here) applies to the DeepSeek brain's bash
    exactly as to Sonnet's: same sandbox call, same notice; a file written in one turn is read back in a later one."""
    with tempfile.TemporaryDirectory() as tmp:
        ds = FakeDS([resp([call("c1", "bash", {"command": "sleep 6; echo never"})]),
                     resp([call("c2", "bash", {"command": "echo '- tried x' > notes.txt"})]),   # cwd = the workspace
                     resp([call("c3", "bash", {"command": "cat notes.txt"})]),
                     resp([call("c4", "end_iteration", {"note": "memory written"})])])
        b = common.build_brain(tmp, cfg_over={**BRAIN, "bash_timeout_min": 2 / 60}, brain_post_fn=ds)
        assert b.run_one_iteration()["reason"] == "end_iteration"
        tool_msgs = [m["content"] for m in ds.bodies[-1]["messages"] if m["role"] == "tool"]
        assert "exceeded the" in tool_msgs[0] and "shell was killed and restarted" in tool_msgs[0]
        assert "tried x" in tool_msgs[2]


def test_dropped_connections_are_retried():
    """Connection resets, incomplete reads and time-outs (B4 saw 'connection reset by peer') are retried with back-off,
    both when the HTTP helper maps them and when they escape it."""
    import http.client
    import urllib.request
    calls = []

    def urlopen(req, timeout=None):
        calls.append(1)
        exc = [ConnectionResetError(104, "Connection reset by peer"), http.client.IncompleteRead(b"{"),
               TimeoutError("read timed out")][len(calls) - 1]
        raise exc
    real, urllib.request.urlopen = urllib.request.urlopen, urlopen
    try:
        for _ in range(3):
            with pytest.raises(ad.APIError) as e:
                ad.default_post("https://example.invalid/chat/completions", {}, {}, 5)
            assert e.value.retryable
    finally:
        urllib.request.urlopen = real
    with tempfile.TemporaryDirectory() as tmp:  # the loop retries both the mapped and any raw transport error
        ds = FakeDS([ad.APIError("connection: reset", None, True), http.client.RemoteDisconnected("closed"),
                     ConnectionAbortedError("aborted"), resp([call("c1", "end_iteration", {})])])
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=ds)
        assert b.run_one_iteration()["reason"] == "end_iteration" and len(ds.bodies) == 4
