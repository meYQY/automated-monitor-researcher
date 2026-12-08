"""DeepSeek file-queue RPC round trip: amr_tools.deepseek_* (sandbox side) <-> the brain's worker <-> a fake endpoint,
plus the $ budget guard."""
import os
import tempfile

import common
import fakes
from services import DeepSeekQueueWorker
from amr_tools import rpc


def _point_rpc_at(ws: str):
    rpc.RPC_ROOT = os.path.join(ws, ".amr_rpc")
    rpc.REQ = os.path.join(rpc.RPC_ROOT, "deepseek", "req")
    rpc.RESP = os.path.join(rpc.RPC_ROOT, "deepseek", "resp")
    os.makedirs(rpc.REQ, exist_ok=True)
    os.makedirs(rpc.RESP, exist_ok=True)


def test_chat_and_batch_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp)
        ws = b.cfg["_ws_dir"]
        _point_rpc_at(ws)
        worker = DeepSeekQueueWorker(ws, b.deepseek, b.logger, max_workers=8, poll=0.05)
        worker.start()
        try:
            one = rpc.deepseek_chat([{"role": "user", "content": "hello"}], max_tokens=16, timeout=10)
            assert one == "echo:hello"
            many = rpc.deepseek_batch([[{"role": "user", "content": f"q{i}"}] for i in range(3)],
                                      max_workers=3, timeout=10)
            assert many == ["echo:q0", "echo:q1", "echo:q2"]
            assert b.budget.deepseek_spent() > 0           # the forced model was billed
        finally:
            worker.stop()


def test_budget_exhaustion_returns_none():
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp, cfg_over={"deepseek_budget_usd": 0.0})
        ws = b.cfg["_ws_dir"]
        _point_rpc_at(ws)
        worker = DeepSeekQueueWorker(ws, b.deepseek, b.logger, max_workers=2, poll=0.05)
        worker.start()
        try:
            assert rpc.deepseek_chat([{"role": "user", "content": "x"}], timeout=10) is None
        finally:
            worker.stop()


def test_model_is_forced():
    with tempfile.TemporaryDirectory() as tmp:
        seen = {}

        def post(url, headers, body, timeout):
            seen["model"] = body["model"]
            return fakes.fake_ds_post(url, headers, body, timeout)

        b = common.build_brain(tmp)
        b.deepseek.post_fn = post
        out = b.deepseek.tool([{"role": "user", "content": "hi"}], max_tokens=8)
        assert out["content"] == "echo:hi"
        assert seen["model"] == "deepseek-flash"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)


def test_tool_line_is_charged_at_the_price_at_call_time():
    import datetime as dt
    import json
    tz = dt.timezone(dt.timedelta(hours=8))
    usage = {"prompt_tokens": 1_000_000, "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 1_000_000,
             "completion_tokens": 1_000_000}
    with tempfile.TemporaryDirectory() as tmp:
        b = common.build_brain(tmp, cfg_over={"deepseek_prices_cny": {"hit": 0.04, "miss": 2.0, "out": 8.0},
                                              "usd_per_cny": 0.14})
        ds = b.deepseek
        ds.time_fn = lambda: dt.datetime(2026, 10, 28, 10, 0, tzinfo=tz).timestamp()     # Wednesday 10:00 Beijing: peak
        usd, d = ds._cost_detail(usage)
        assert d == {"cny": 10.0, "usd_per_cny": 0.14, "peak": True} and abs(usd - 1.4) < 1e-9
        ds.time_fn = lambda: dt.datetime(2026, 10, 28, 22, 0, tzinfo=tz).timestamp()     # 22:00: off-peak, half
        usd, d = ds._cost_detail(usage)
        assert d["peak"] is False and d["cny"] == 5.0 and abs(usd - 0.7) < 1e-9
        ds.post_fn = lambda url, headers, body, timeout: {"choices": [{"message": {"content": "ok"}}], "usage": usage}
        ds.tool([{"role": "user", "content": "x"}], max_tokens=16)
        rec = [json.loads(x) for x in open(os.path.join(b.run_dir, "logs", "budget.jsonl"))][-1]
        assert rec["kind"] == "deepseek" and rec["cny"] == 5.0 and rec["usd_per_cny"] == 0.14 and rec["peak"] is False
    with tempfile.TemporaryDirectory() as tmp:  # without the CNY list: the old fixed USD prices
        b = common.build_brain(tmp)
        usd, d = b.deepseek._cost_detail(usage)
        assert d == {"fixed_usd": True} and usd > 0
