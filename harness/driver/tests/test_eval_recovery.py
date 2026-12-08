"""Scoring survives harness-side failures: failed shards are relaunched (bounded), aggregate errors are retried."""
import tempfile

import common
import fakes


class FlakyEvaluator(fakes.FakeEvaluator):
    def __init__(self, fail_status=1, fail_aggregate=1):
        super().__init__()
        self.fail_status, self.fail_aggregate = fail_status, fail_aggregate

    def status(self, sub_dir):
        if self.fail_status > 0:
            self.fail_status -= 1
            return {"state": "failed", "shards_done": 0, "shards": 2, "detail": "shard 0: NODE_FAIL"}
        return super().status(sub_dir)

    def aggregate(self, sub_dir):
        if self.fail_aggregate > 0:
            self.fail_aggregate -= 1
            raise ValueError("Extra data: line 1 column 4")
        return super().aggregate(sub_dir)


def _submit(b):
    import os
    ws = b.cfg["_ws_dir"]
    os.makedirs(os.path.join(ws, "m", "train"), exist_ok=True)
    os.makedirs(os.path.join(ws, "m", "monitor"), exist_ok=True)
    open(os.path.join(ws, "m", "monitor", "monitor.yaml"), "w").write("entry: python3 run.py\n")
    open(os.path.join(ws, "papers.md"), "w").write("\n".join(
        f"## {h}\ntext" for h in ("Abstract", "Motivation", "Related work", "Method", "Data", "Setup", "Compliance")))
    r = b.submissions.submit("/ws/m", "/ws/papers.md")
    assert "submission_id" in r, r
    return r["submission_id"]


def test_failed_shard_relaunched_then_scored_after_aggregate_retry():
    with tempfile.TemporaryDirectory() as tmp:
        ev = FlakyEvaluator(fail_status=1, fail_aggregate=1)
        b = common.build_brain(tmp, evaluator=ev)
        sid = _submit(b)
        r1 = b.submissions.submission_status(sid)          # status says failed -> relaunch
        assert r1["state"] == "pending" and len(ev.launched) == 2
        r2 = b.submissions.submission_status(sid)          # done, but aggregate raises -> retried later
        assert r2["state"] == "running"
        r3 = b.submissions.submission_status(sid)
        assert r3["state"] == "done" and r3["result"]["headline"]["localization"] == 0.35
