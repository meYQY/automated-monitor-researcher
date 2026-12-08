import json

import common
import pytest
from brain import Controller
from budget import Budget
from state import State


@pytest.mark.parametrize("gpu_mode", ["allocations", "jobs"])
def test_uncapped_spend_survives_successor_and_keeps_other_limits(tmp_path, gpu_mode):
    cfg = {"anthropic_budget_usd": None, "deepseek_budget_usd": 30, "gpu_hours": 500, "gpu_mode": gpu_mode}
    path = str(tmp_path / "state.json")
    budget = Budget(State(path), cfg)
    budget.charge_anthropic(250)
    budget.charge_deepseek(30)
    budget.charge_gpu(500)
    successor = Budget(State(path), cfg)
    status = successor.status()
    assert successor.anthropic_spent() == 250
    assert successor.anthropic_remaining() is None
    assert not successor.brain_exhausted()
    assert status["research_api_usd"] == {"provider": "anthropic", "used": 250, "cap": None, "remaining": None}
    assert status["gpu_hours"]["remaining"] == 0
    assert not successor.can_spend_deepseek()
    json.dumps(status, allow_nan=False)


def test_uncapped_run_still_warns_and_stops_at_deadline(tmp_path):
    b = common.build_brain(str(tmp_path), cfg_over={"anthropic_budget_usd": None, "run_hours": 1})
    b.state.start_segment()
    b.budget.charge_anthropic(250)
    ctrl = Controller(b, 1, b.time_fn() + 3600)
    assert not ctrl.stop()
    assert not any("FINAL" in n["content"] for n in ctrl.notices())
    b._clock.advance(20 * 60)
    notices = ctrl.notices()
    assert any("FINAL" in n["content"] for n in notices)
    assert not any("API budget" in n["content"] for n in notices)
    b._clock.advance(40 * 60)
    assert ctrl.stop()
    b.logger.close()
