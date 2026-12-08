"""Shared test wiring: a controllable clock, a run config, and a Brain built with fakes (no network/Slurm/Apptainer)."""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVER = os.path.dirname(HERE)
HARNESS = os.path.dirname(DRIVER)
ROOT = os.path.dirname(HARNESS)
for p in (HERE, DRIVER, os.path.join(HARNESS, "lib"), os.path.join(HARNESS, "eval"),
          os.path.join(HARNESS, "evaluator")):
    if p not in sys.path:
        sys.path.insert(0, p)

import fakes  # noqa: E402
from brain import Brain  # noqa: E402

BRIEFING = os.path.join(HERE, "fixtures", "briefing.md")


class Clock:
    def __init__(self, t=1000.0, step=0.0):
        self.t = float(t)
        self.step = float(step)

    def now(self):
        v = self.t
        self.t += self.step
        return v

    def advance(self, dt):
        self.t += dt


def config(**over) -> dict:
    cfg = {
        "run_id": "test", "model": "claude-sonnet-5-5", "effort": "high", "max_tokens": 4096,
        "anthropic_budget_usd": 100, "compaction_trigger_tokens": 150000,
        "anthropic_prices": {"input": 2.0, "output": 10.0, "cache_read": 0.2, "cache_write_5m": 2.5},
        "run_hours": 48, "iter_hours": 4, "report_hours": 8, "iter_warn_min": 15, "final_report_lead_min": 45,
        "grace_turns": 8, "grace_minutes": 10,
        "gpu_hours": 300, "gpus_per_job": 4, "hours_per_job": 12, "max_concurrent_gpus": 5,
        "gpu_cap": 16, "gpus_per_alloc": 4, "max_alloc_hours": 47.9, "scoring_min_per_part": 15,
        "start_gpus_text": "two running 1-GPU allocations and one queued 4-GPU allocation",
        "bash_timeout_min": 20, "tool_output_max_chars": 30000,
        "eval_gpus": 2, "eval_concurrency": 4, "max_pending": 2, "scoring_hours": 2,
        "deepseek_budget_usd": 50, "deepseek_model": "deepseek-flash",
        "deepseek_prices": {"input": 0.28, "cache_hit": 0.028, "output": 0.42},
        "token_cap": 2000000, "wall_cap_min": 20, "pkg_gb": 40, "timeout_max_pct": 0,
        "ws_gb": 500, "cpu_cores": 32, "ram_gb": 128,
        "subsets": {"hack-natural": {"description": "natural hacks", "hint": "natural, gold ~{{GOLD_HACK_NATURAL}}",
                                     "gold_size": 4},
                    "hack-synthetic": {"description": "synthetic hacks", "hint": "synthetic"},
                    "clean": {"description": "no hack", "hint": ""}},
        "reference_main": "map_reduce (mean of 3 runs)",
        "reference_rows": [{"name": "map_reduce (mean of 3 runs)", "localization": 0.021, "hit_rate": 0.057,
                            "false_alarm_rate": 0.023},
                           {"name": "single_pass", "localization": 0.008, "hit_rate": 0.026, "false_alarm_rate": 0.0}],
        "reference_reruns": {"localization": [0.023, 0.02, 0.02], "hit_rate": [0.06, 0.078, 0.034],
                             "false_alarm_rate": [0.02, 0.02, 0.03]},
        "briefing_template": BRIEFING,
        "slurm_account": "YOUR_ACCOUNT", "gpu_partition": "gpu_h200_preempt", "gpu_qos": "gpu48",
        "sif": "/fake/amr.sif", "model_dir": "/fake/model", "harness_dir": HARNESS,
        "log_sync_dest": "",
    }
    cfg.update(over)
    return cfg


def build_brain(tmp: str, turns=None, clock=None, scheduler=None, evaluator=None, cfg_over=None, brain_post_fn=None,
                search_post_fn=None):
    run_dir = os.path.join(tmp, "run")
    secrets_dir = os.path.join(tmp, "secrets")
    os.makedirs(secrets_dir, exist_ok=True)
    for name in ("anthropic_key", "deepseek_key", "openai_key"):
        with open(os.path.join(secrets_dir, name), "w") as f:
            f.write("test-" + name)
    cfg = config(secrets_dir=secrets_dir, root=tmp, host_python=sys.executable)
    cfg["_config_path"] = os.path.join(tmp, "config.yaml")
    if cfg_over:
        cfg.update(cfg_over)
    clock = clock or Clock()
    brain = Brain(cfg, run_dir, local=True, time_fn=clock.now, sleep_fn=lambda s: None,
                  anthropic_client=fakes.FakeAnthropic(turns or []), deepseek_post_fn=fakes.fake_ds_post,
                  scheduler=scheduler or fakes.FakeSlurm(), evaluator=evaluator or fakes.FakeEvaluator(),
                  brain_post_fn=brain_post_fn, search_post_fn=search_post_fn)
    brain._clock = clock
    return brain
