"""state.json save/restore: budgets, registries, iteration number and the run clock survive a fresh brain job."""
import os
import tempfile

import common
from budget import Budget
from state import State


def test_budgets_and_registries_restore():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "state.json")
        clock = common.Clock(t=0.0)
        s1 = State(path, time_fn=clock.now)
        cfg = {"deepseek_budget_usd": 50, "gpu_hours": 300, "anthropic_budget_usd": 120, "run_hours": 48}
        b1 = Budget(s1, cfg)
        b1.charge_deepseek(1.25, "t")
        b1.charge_gpu(10.0, "j")
        b1.charge_anthropic(3.0, "a")
        s1.update_registry("gpu_jobs", "g1", {"gpus": 2, "hours": 3, "state": "RUNNING", "charged": False})
        s1.next_iteration()
        s1.next_iteration()
        # fresh process: reload from disk
        s2 = State(path, time_fn=clock.now)
        b2 = Budget(s2, cfg)
        assert abs(b2.deepseek_spent() - 1.25) < 1e-9
        assert abs(b2.gpu_charged_hours() - 10.0) < 1e-9
        assert abs(b2.anthropic_spent() - 3.0) < 1e-9
        assert s2.data["iteration"] == 2
        assert s2.registry("gpu_jobs")["g1"]["gpus"] == 2


def test_run_clock_accumulates_across_segments():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "state.json")
        clock = common.Clock(t=100.0)
        s1 = State(path, time_fn=clock.now)
        s1.start_segment()
        clock.advance(60)
        s1.flush_clock()
        assert abs(s1.elapsed_seconds() - 60) < 1e-6
        clock.advance(30)                 # time passes without a segment running
        # a fresh job resumes: the clock keeps the 60 s, then counts its own segment
        s2 = State(path, time_fn=clock.now)
        assert abs(s2.elapsed_seconds() - 60) < 1e-6
        s2.start_segment()
        clock.advance(15)
        assert abs(s2.elapsed_seconds() - 75) < 1e-6


def test_gpu_reserved_hours_counts_inflight():
    with tempfile.TemporaryDirectory() as tmp:
        clock = common.Clock()
        s = State(os.path.join(tmp, "state.json"), time_fn=clock.now)
        b = Budget(s, {"gpu_hours": 100})
        s.update_registry("gpu_jobs", "g1", {"gpus": 2, "hours": 3, "state": "RUNNING", "charged": False})
        s.update_registry("gpu_jobs", "g2", {"gpus": 1, "hours": 4, "state": "done", "charged": True})
        assert abs(b.gpu_reserved_hours() - 6.0) < 1e-9       # only the in-flight, uncharged job
        assert abs(b.gpu_available_hours() - 94.0) < 1e-9


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
