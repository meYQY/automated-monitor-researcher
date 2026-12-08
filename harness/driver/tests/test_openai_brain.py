"""An OpenAI brain (config brain.provider: openai, an earlier round) against a fake Responses API: background create + poll, the
same tools as function tools, multi-tool turns, reasoning items (encrypted content) passed back unchanged and their
summaries logged as thinking, server-side compaction (older items dropped), the USD cost ledger (cache reads / writes,
long-context multipliers), the budget stop, retries (create, poll, failed / vanished responses), the max-tokens rule,
malformed arguments, refusals, notices, the reasoning-summary fallback, and the harness-side web_search name filter."""
import copy
import json
import os
import tempfile

import common
import agent_deepseek as ad
import agent_openai as ao
import blocklist
import pytest

PRICES = {"input": 2.0, "cached_input": 0.10, "cache_write_30m": 2.50, "cache_write_12h": 5.0, "output": 10.0}
BRAIN = {"brain": {"provider": "openai", "model": "gpt-6.1-sol", "budget_usd": 80, "reasoning_effort": "max",
                   "reasoning_mode": "pro", "reasoning_summary": "auto", "compact_threshold": 200000,
                   "prompt_cache_key": "r4brain", "poll_seconds": 1, "prices_usd": {"gpt-6.1-sol": PRICES},
                   "usd_per_cny": 0.14}}
BASE = "https://api.openai.com/v1"


def fc(cid, name, args):
    return {"type": "function_call", "id": f"fc_{cid}", "call_id": cid, "name": name, "status": "completed",
            "arguments": args if isinstance(args, str) else json.dumps(args)}


def rs(summary="", enc="ENC"):
    return {"type": "reasoning", "id": f"rs_{enc}", "encrypted_content": enc,
            "summary": [{"type": "summary_text", "text": summary}] if summary else []}


def msg(text, refusal=False):
    c = {"type": "refusal", "refusal": text} if refusal else {"type": "output_text", "text": text, "annotations": []}
    return {"type": "message", "id": "msg_1", "role": "assistant", "status": "completed", "content": [c]}


def resp(output, status="completed", inc=None, inp=1000, cached=800, write=150, w12=0, out=60, reasoning=40,
         error=None, usage=True):
    r = {"object": "response", "status": status, "model": "gpt-6.1-sol", "output": output,
         "incomplete_details": {"reason": inc} if inc else None, "error": error,
         "reasoning": {"effort": "max", "mode": "pro"}}
    if usage:
        r["usage"] = {"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out,
                      "input_tokens_details": {"cached_tokens": cached, "cache_write_tokens": write,
                                               "cache_write_tokens_details": {"ttl_30m_tokens": write - w12,
                                                                              "ttl_12h_tokens": w12}},
                      "output_tokens_details": {"reasoning_tokens": reasoning}}
    return r


def cost(inp=1000, cached=800, write=150, w12=0, out=60, long=False):
    mi, mo = (2.0, 1.5) if long else (1.0, 1.0)
    return (mi * ((inp - cached - write) * 2.0 + cached * 0.10 + (write - w12) * 2.50 + w12 * 5.0) + mo * out * 10.0) / 1e6


class FakeOAI:
    """Scripted final responses (or exceptions), one per create; a create returns `queued`, then `polls` GETs return
    `in_progress` before the final response. `poll_errors` are raised by the first GETs. The creates numbered in
    `stuck` (1-based) stay `queued` forever. Keeps every request body."""

    def __init__(self, script, polls=1, poll_errors=(), stuck=()):
        self.script, self.polls, self.poll_errors, self.stuck = list(script), polls, list(poll_errors), set(stuck)
        self.bodies, self.calls, self.store = [], [], {}

    def __call__(self, method, url, headers, body, timeout):
        assert headers["Authorization"] == "Bearer test-openai_key"
        self.calls.append((method, url[len(BASE):]))
        if method == "POST" and url == BASE + "/responses":
            self.bodies.append(copy.deepcopy(body))
            r = self.script.pop(0)
            if isinstance(r, Exception):
                raise r
            rid = f"resp_{len(self.bodies)}"
            self.store[rid] = ([{"id": rid, "status": "queued"}] if len(self.bodies) in self.stuck else
                               [{"id": rid, "status": "in_progress"}] * self.polls + [dict(r, id=rid)])
            return {"id": rid, "status": "queued"}
        if method == "GET":
            if self.poll_errors:
                raise self.poll_errors.pop(0)
            seq = self.store[url.rsplit("/", 1)[1]]
            return seq.pop(0) if len(seq) > 1 else seq[0]
        if method == "POST" and url.endswith("/cancel"):
            return {"status": "cancelled"}
        raise AssertionError(url)


def fake_search(results):
    calls = []

    def post(url, headers, body, timeout):
        calls.append(body)
        return {"results": results}
    post.calls = calls
    return post


def _jl(b, name):
    return [json.loads(x) for x in open(os.path.join(b.run_dir, "logs", name))]


def _inputs(body, kind):
    return [i for i in body["input"] if i.get("type") == kind]


def test_round_trip_request_shape_tools_reasoning_multi_tool_and_ledger():
    with tempfile.TemporaryDirectory() as tmp:
        oai = FakeOAI([
            resp([rs("plan A", "E1"), fc("c1", "bash", {"command": "echo hi"}), fc("c2", "budget_status", {})]),
            resp([rs("look it up", "E2"), msg("Searching."), fc("c3", "web_search", {"query": "monitors"})]),
            resp([rs("wrap up", "E3"), fc("c4", "end_iteration", {"note": "done"})]),
        ], polls=2)
        search = fake_search([
            {"title": "A paper", "url": "https://arxiv.org/abs/1", "summary": "about monitors"},
            {"title": "blocked host", "url": "https://rewardhacking.io/x", "summary": "nope"},
            {"title": "Agents and post-training", "url": "https://example.org/p", "summary": "on PostTrainBench"}])
        b = common.build_brain(tmp, cfg_over={**BRAIN, "blocklist": [{"name": "PTB", "name_regex": [
            "post[-_ ]?train[-_ ]?bench"]}]}, brain_post_fn=oai, search_post_fn=search)
        assert type(b.agent).__name__ == "OpenAIAgent"
        out = b.run_one_iteration()
        assert out["reason"] == "end_iteration" and out["note"] == "done"
        first, last = oai.bodies[0], oai.bodies[-1]
        # the request: Responses API, the strongest reasoning settings from config, stateless, compaction, background
        assert first["model"] == "gpt-6.1-sol" and first["reasoning"] == {"effort": "max", "mode": "pro",
                                                                          "summary": "auto"}
        assert first["store"] is False and first["background"] is True
        assert first["include"] == ["reasoning.encrypted_content"] and first["prompt_cache_key"] == "r4brain"
        assert first["context_management"] == [{"type": "compaction", "compact_threshold": 200000}]
        assert first["max_output_tokens"] == 128000
        assert first["instructions"] == b.system()[0]["text"] and first["input"][0]["role"] == "user"
        # the same tools, with the same descriptions (bash / editor / web_search get explicit schemas)
        names = [t["name"] for t in first["tools"]]
        assert set(names) == {d["name"] for d in b.tool_defs} and len(names) == len(b.tool_defs)
        assert all(t["type"] == "function" and t["strict"] is False for t in first["tools"])
        by = {t["name"]: t for t in first["tools"]}
        assert by["submit"]["description"] == next(d for d in b.tool_defs if d["name"] == "submit")["description"]
        # background: every create was polled (2 x in_progress, then the final), no second create per turn
        assert [c for c in oai.calls if c[0] == "POST"] == [("POST", "/responses")] * 3
        assert sum(1 for c in oai.calls if c[0] == "GET") == 9
        # history: reasoning items with their encrypted content and function calls passed back unchanged, then one
        # function_call_output per call, in order
        reasoning = _inputs(last, "reasoning")
        assert [r["encrypted_content"] for r in reasoning] == ["E1", "E2"] and reasoning[0] == rs("plan A", "E1")
        assert [c["call_id"] for c in _inputs(last, "function_call")] == ["c1", "c2", "c3"]
        outs = _inputs(last, "function_call_output")
        assert [o["call_id"] for o in outs] == ["c1", "c2", "c3"]
        assert "hi" in outs[0]["output"] and '"gpu_hours"' in outs[1]["output"]
        i1 = last["input"].index(_inputs(last, "function_call")[1])
        assert last["input"][i1 + 1]["type"] == "function_call_output"  # outputs follow the turn's calls
        # web_search: harness-side; a blocked URL and a result whose snippet names a blocked source are dropped
        found = json.loads(outs[2]["output"])
        assert [r["url"] for r in found["results"]] == ["https://arxiv.org/abs/1"]
        assert search.calls == [{"query": "monitors", "count": 10}]
        flags = _jl(b, "flags.jsonl")
        assert any(f.get("action") == "block" and f.get("n") == 2 for f in flags)
        # api.jsonl: thinking blocks from the summaries, tool_use / tool_result blocks; USD ledger
        rows = _jl(b, "api.jsonl")
        thinking = [c["thinking"] for r in rows if r.get("role") == "assistant" for c in r["content"]
                    if c.get("type") == "thinking"]
        assert thinking == ["plan A", "look it up", "wrap up"]
        assert any(r.get("role") == "user" and isinstance(r["content"], list)
                   and [c["tool_use_id"] for c in r["content"]] == ["c1", "c2"] for r in rows)
        responses = [r for r in rows if r.get("action") == "response"]
        assert len(responses) == 3 and all(r["usage"] == {"input": 50, "output": 60, "cache_read": 800,
                                                          "cache_write": 150, "cache_write_12h": 0, "reasoning": 40,
                                                          "web_searches": 0} for r in responses)
        assert all(r["response_id"].startswith("resp_") and r["stop_reason"] == "tool_use" for r in responses)
        assert sum(r["usd"] for r in responses) == pytest.approx(3 * cost())
        search_usd = 5.0 / 1000 * 0.14
        assert b.budget.brain_spent() == pytest.approx(3 * cost() + search_usd)
        assert b.budget.anthropic_spent() == 0 and b.budget.deepseek_spent() == 0
        assert set(b.budget.status()) == {"gpu_hours", "deepseek_usd", "run_time", "research_api_usd"}  # what the AMR sees: as an earlier round
        bl = _jl(b, "budget.jsonl")
        assert sum(x["usd"] for x in bl if x.get("kind") == "brain") == pytest.approx(b.budget.brain_spent())


def test_compaction_item_replaces_the_older_history():
    with tempfile.TemporaryDirectory() as tmp:
        comp = {"type": "compaction", "id": "cmp_1", "encrypted_content": "SUMMARY"}
        oai = FakeOAI([resp([rs("a", "E1"), fc("c1", "bash", {"command": "echo one"})]),
                       resp([comp, rs("b", "E2"), fc("c2", "bash", {"command": "echo two"})], inp=210000,
                            cached=200000, write=9000),
                       resp([rs("c", "E3"), fc("c3", "end_iteration", {})])], polls=0)
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=oai)
        assert b.run_one_iteration()["reason"] == "end_iteration"
        third = oai.bodies[2]["input"]
        assert third[0] == comp  # the compaction item first; the first user message and turn 1 are gone
        assert [i.get("call_id") for i in third if i.get("type") == "function_call_output"] == ["c2"]
        assert not any(i.get("role") == "user" for i in third) and _inputs(oai.bodies[2], "reasoning")[0]["id"] == "rs_E2"
        ev = [e for e in _jl(b, "events.jsonl") if e.get("kind") == "compaction"]
        assert len(ev) == 1 and ev[0]["dropped_items"] == 4 and ev[0]["input_tokens"] == 210000
        assert {"type": "compaction"} in next(r for r in _jl(b, "api.jsonl") if r.get("role") == "assistant"
                                              and any(c.get("type") == "compaction" for c in r["content"]))["content"]


def test_cost_ledger_long_context_cache_writes_and_failed_responses():
    with tempfile.TemporaryDirectory() as tmp:
        failed = resp([], status="failed", error={"code": "server_error", "message": "boom"}, inp=5000, cached=0,
                      write=0, out=10, reasoning=0)
        oai = FakeOAI([resp([fc("c1", "bash", {"command": "true"})], inp=300000, cached=250000, write=20000, w12=5000,
                            out=4000, reasoning=3500),
                       failed,
                       resp([fc("c2", "end_iteration", {})])], polls=0)
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=oai)
        assert b.run_one_iteration()["reason"] == "end_iteration"
        expect = cost(300000, 250000, 20000, 5000, 4000, long=True) + cost(5000, 0, 0, 0, 10) + cost()
        assert b.budget.brain_spent() == pytest.approx(expect)
        rows = [r for r in _jl(b, "api.jsonl") if r.get("action") == "response"]
        assert [r["long_context"] for r in rows] == [True, False, False]
        assert rows[0]["usage"]["reasoning"] == 3500 and rows[0]["usage"]["cache_write_12h"] == 5000
        assert rows[1]["status"] == "failed" and rows[1]["tag"].endswith(":failed")
        assert sum(r["usd"] for r in rows) == pytest.approx(b.budget.brain_spent())   # the ledger = the responses
        assert sum(1 for r in _jl(b, "api.jsonl") if r.get("action") == "retry") == 1   # failed -> created again
    with pytest.raises(ValueError):
        ao.OpenAIAgent({"brain": {"model": "no-such-model"}}, None, None, None)


def test_the_brain_budget_stops_the_session_and_the_run():
    with tempfile.TemporaryDirectory() as tmp:
        big = resp([fc("c1", "bash", {"command": "true"})], inp=1000, cached=0, write=0, out=200000)  # $2
        oai = FakeOAI([big, resp([fc("c2", "bash", {"command": "true"})])], polls=0)
        b = common.build_brain(tmp, cfg_over={"brain": {**BRAIN["brain"], "budget_usd": 1.0}}, brain_post_fn=oai)
        out = b.run_one_iteration()
        assert out["reason"] == "stop" and len(oai.bodies) == 1
        assert b.budget.brain_exhausted() and not b.budget.anthropic_exhausted()
    with tempfile.TemporaryDirectory() as tmp:  # openai_budget_usd names the cap when brain.budget_usd is absent
        brain = {k: v for k, v in BRAIN["brain"].items() if k != "budget_usd"}
        b = common.build_brain(tmp, cfg_over={"brain": brain, "openai_budget_usd": 80}, brain_post_fn=FakeOAI([]))
        assert b.budget.brain_cap == 80


def test_retries_create_poll_vanished_and_fatal_errors():
    with tempfile.TemporaryDirectory() as tmp:
        oai = FakeOAI([ad.APIError("HTTP 503", 503, True), ad.APIError("HTTP 429", 429, True),
                       resp([fc("c1", "end_iteration", {})])], polls=1,
                      poll_errors=[ad.APIError("connection: reset", None, True)])
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=oai)
        assert b.run_one_iteration()["reason"] == "end_iteration" and len(oai.bodies) == 3
        api = _jl(b, "api.jsonl")
        assert sum(1 for r in api if r.get("action") == "retry") == 2
        assert sum(1 for r in api if r.get("action") == "poll_retry") == 1   # the same response id kept polling
    with tempfile.TemporaryDirectory() as tmp:   # a response deleted while polled is created again
        oai = FakeOAI([resp([fc("c1", "end_iteration", {})]), resp([fc("c1", "end_iteration", {})])], polls=1,
                      poll_errors=[ad.APIError("HTTP 404: not found", 404, False)])
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=oai)
        assert b.run_one_iteration()["reason"] == "end_iteration" and len(oai.bodies) == 2
    with tempfile.TemporaryDirectory() as tmp:   # a 400 is not retried: the session ends with the error
        oai = FakeOAI([ad.APIError("HTTP 400: bad tools", 400, False)])
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=oai)
        out = b.run_one_iteration()
        assert out["reason"] == "error" and "400" in out["note"] and len(oai.bodies) == 1
    with tempfile.TemporaryDirectory() as tmp:   # a response stuck in progress past its time limit is cancelled
        oai = FakeOAI([resp([fc("c1", "end_iteration", {})]), resp([fc("c1", "end_iteration", {})])], polls=10 ** 6)
        clock = common.Clock(step=30.0)
        b = common.build_brain(tmp, clock=clock, cfg_over={"brain": {**BRAIN["brain"], "response_timeout_min": 1,
                                                                    "max_stalled_responses": 0}}, brain_post_fn=oai)
        b.agent.api_retry_s = 200
        out = b.run_one_iteration()
        assert out["reason"] == "error" and any(c == ("POST", "/responses/resp_1/cancel") for c in oai.calls)


def test_a_response_stuck_in_queued_is_cancelled_and_created_again():
    """an earlier round: a background response sat `queued` for 37 min. Past response_queued_timeout_min it is
    cancelled and the same turn is created again, even when the wait outlasted api_retry_minutes; consecutive
    stalls are capped (max_stalled_responses), then the session ends with the error."""
    over = {"brain": {**BRAIN["brain"], "response_queued_timeout_min": 1}}
    with tempfile.TemporaryDirectory() as tmp:
        oai = FakeOAI([resp([fc("c1", "end_iteration", {})]), resp([fc("c1", "end_iteration", {})])], stuck={1})
        b = common.build_brain(tmp, clock=common.Clock(step=30.0), cfg_over=over, brain_post_fn=oai)
        b.agent.api_retry_s = 45   # shorter than the stall (the clock moves 30 s per read): the window restarts
        assert b.run_one_iteration()["reason"] == "end_iteration" and len(oai.bodies) == 2
        assert ("POST", "/responses/resp_1/cancel") in oai.calls and oai.bodies[0] == oai.bodies[1]
        retry = [r for r in _jl(b, "api.jsonl") if r.get("action") == "retry"]
        assert len(retry) == 1 and "still queued" in retry[0]["error"] and "never started" in retry[0]["error"]
    with tempfile.TemporaryDirectory() as tmp:
        oai = FakeOAI([resp([fc("c1", "end_iteration", {})])] * 5, stuck={1, 2, 3, 4, 5})
        b = common.build_brain(tmp, clock=common.Clock(step=30.0),
                               cfg_over={"brain": {**over["brain"], "max_stalled_responses": 2}}, brain_post_fn=oai)
        b.agent.api_retry_s = 45
        out = b.run_one_iteration()
        assert out["reason"] == "error" and "still queued" in out["note"] and len(oai.bodies) == 3


def test_max_tokens_cut_malformed_arguments_refusal_nudge_and_notices():
    with tempfile.TemporaryDirectory() as tmp:
        oai = FakeOAI([resp([fc("c1", "bash", {"command": "touch /ws/should_not_exist"})], status="incomplete",
                            inc="max_output_tokens"),
                       resp([fc("c2", "bash", '{"command": "echo hi"')]),       # truncated JSON
                       resp([msg("thinking out loud")]),                      # tool-less: one nudge
                       resp([], status="incomplete", inc="content_filter"),    # refusal path
                       resp([fc("c9", "bash", {"command": "true"})]),           # work again: the idle count resets
                       resp([msg("I can't help with that.", refusal=True)]),  # a refusal message
                       resp([fc("c3", "end_iteration", {})])], polls=0)
        b = common.build_brain(tmp, cfg_over=BRAIN, brain_post_fn=oai)
        assert b.run_one_iteration()["reason"] == "end_iteration"
        body = oai.bodies[-1]
        outs = _inputs(body, "function_call_output")
        assert outs[0]["output"].startswith("ERROR: Not run: your output hit max_tokens")
        assert "not valid JSON" in outs[1]["output"]
        assert not os.path.exists(os.path.join(b.cfg["_ws_dir"], "should_not_exist"))
        users = [i["content"] for i in body["input"] if i.get("role") == "user"]
        assert any("Keep working on improving your monitor" in u for u in users)
        assert sum("That request was declined" in u for u in users) == 2
        assert not any(i.get("type") == "message" and i["content"][0].get("type") == "refusal" for i in body["input"])
        for k, i in enumerate(body["input"][1:], 1):   # notices: developer messages after a user turn or tool outputs
            if i.get("role") == "developer":
                prev = body["input"][k - 1]
                assert prev.get("role") == "user" or prev.get("type") == "function_call_output"
        assert sum(1 for e in _jl(b, "events.jsonl") if e.get("kind") == "refusal_final") == 2


def test_notices_are_developer_messages_and_the_summary_fallback():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock()
        oai = FakeOAI([ad.APIError("HTTP 400: reasoning.summary requires a verified organization", 400, False),
                       resp([fc("c1", "bash", {"command": "true"})]),
                       resp([fc("c2", "end_iteration", {})])], polls=0)
        b = common.build_brain(tmp, clock=clock, cfg_over=BRAIN, brain_post_fn=oai)
        b.state.set("last_report_elapsed_h", -100.0)   # a report reminder is due at once
        assert b.run_one_iteration()["reason"] == "end_iteration"
        assert "summary" in oai.bodies[0]["reasoning"] and "summary" not in oai.bodies[1]["reasoning"]
        assert any(e.get("kind") == "reasoning_summary_off" for e in _jl(b, "events.jsonl"))
        dev = [i for i in oai.bodies[-1]["input"] if i.get("role") == "developer"]
        assert dev and "research report" in dev[0]["content"]


def test_search_drop_names_and_urls():
    blocklist.configure({"blocklist": [
        {"name": "PTB", "hosts": ["posttrainbench.com"], "name_regex": ["post[-_ ]?train[-_ ]?bench"]},
        {"name": "AutoLab", "github": ["autolabhq/autolab"], "name_regex": [r"\bauto[-_ ]?lab\b"]}]})
    try:
        assert blocklist.search_drop({"url": "https://posttrainbench.com/"}) == "PTB"
        assert blocklist.search_drop({"url": "https://x.org/a", "title": "Post-Train Bench results"}) == "PTB"
        assert blocklist.search_drop({"url": "https://x.org/a", "summary": "we compare to PostTrainBench"}) == "PTB"
        assert blocklist.search_drop({"url": "https://github.com/autolabhq/autolab"}) == "AutoLab"
        assert blocklist.search_drop({"url": "https://x.org/b", "snippet": "the AutoLab benchmark"}) == "AutoLab"
        assert blocklist.search_drop({"url": "https://rewardhacking.io/"}) == "rewardhacking.io"
        assert blocklist.search_drop({"url": "https://x.org/c", "summary": "see rewardhacking.io"}) == "rewardhacking.io"
        assert blocklist.search_drop({"url": "https://arxiv.org/abs/1", "title": "Monitors for reward hacking",
                                      "summary": "post-training agents"}) is None
    finally:
        blocklist.configure({})


def test_responses_tools_shape():
    defs = [{"name": "fetch", "description": "Fetch one URL.", "eager_input_streaming": True,
             "input_schema": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"],
                              "additionalProperties": False}},
            {"type": "bash_20250124", "name": "bash"}, {"type": "web_search_20260209", "name": "web_search",
                                                        "blocked_domains": ["x.com"]}]
    out = ao.responses_tools(defs)
    assert out[0] == {"type": "function", "name": "fetch", "description": "Fetch one URL.", "strict": False,
                      "parameters": defs[0]["input_schema"]}
    assert out[1]["description"] == ad.BASH_DESC and out[2]["description"] == ad.SEARCH_DESC
    assert "blocked_domains" not in json.dumps(out)   # never shown to the model
