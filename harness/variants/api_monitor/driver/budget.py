"""Budget accounting for the brain: DeepSeek dollars (the AMR's `deepseek` tool), GPU H200-hours (the AMR's own jobs),
the brain's model spend (Anthropic dollars for the Sonnet brain; a separate `brain` line for a DeepSeek or OpenAI
brain, config brain.provider, capped by brain.budget_usd or <provider>_budget_usd), and the run clock. Caps come from
config; spend is persisted in state.json. Every change is logged to budget.jsonl.

The caller checks `can_spend_*` before an action and records the actual cost after. `gpu_reserved_hours` counts
running+pending AMR jobs so a new job cannot overcommit (briefing section 4).
"""
from __future__ import annotations

import threading


class Budget:
    def __init__(self, state, cfg: dict, logger=None):
        self.state = state
        self.cfg = cfg
        self.logger = logger
        self.lock = threading.RLock()
        self.gpu_cap = float(cfg.get("gpu_hours", 300))
        brain = cfg.get("brain") or {}
        self.brain_provider = str(brain.get("provider", "anthropic"))
        self.brain_cap = float(brain.get("budget_usd") or cfg.get(f"{self.brain_provider}_budget_usd") or 0)
        self.reload_caps()

    def reload_caps(self) -> None:
        """(Re)read the caps an operator may change on a live run (brain.py's config reload): DeepSeek dollars, the
        Anthropic dollars and the research clock. Spend and elapsed time stay in state.json."""
        self.deepseek_cap = float(self.cfg.get("deepseek_budget_usd", 50))
        # An explicit null tracks Anthropic spend without imposing a run-level cap.
        anthropic_cap = self.cfg.get("anthropic_budget_usd", 120)
        self.anthropic_cap = None if anthropic_cap is None else float(anthropic_cap)
        self.run_seconds = float(self.cfg.get("run_hours", 48)) * 3600.0

    def _b(self) -> dict:
        return self.state.data["budgets"]

    # --- DeepSeek ----------------------------------------------------------
    def deepseek_spent(self) -> float:
        return self._b()["deepseek_usd"]

    def deepseek_remaining(self) -> float:
        return max(0.0, self.deepseek_cap - self.deepseek_spent() - self.deepseek_reserved())

    def can_spend_deepseek(self, est_usd: float = 0.0) -> bool:
        # Refuse once the budget is spent (briefing: "refused once it is spent"), even for a zero-estimate call.
        return self.deepseek_remaining() > 0 and max(0.0, est_usd) <= self.deepseek_remaining()

    def deepseek_reserved(self):
        return sum(self._b().get("deepseek_reservations", {}).values())

    def reserve_deepseek(self, ident, usd, over_ok=False):
        """over_ok (monitor_provider claude submissions): accepted whenever the budget has money left, even if
        the reservation is larger than what is left (a submission made then is scored in full); refused only once
        the budget is spent. Every other reservation must fit in what is left."""
        import math
        usd = float(usd)
        if not math.isfinite(usd) or usd < 0:
            raise ValueError("invalid monitor-model reservation")
        with self.lock:
            reservations = self._b().setdefault("deepseek_reservations", {})
            if ident in reservations:
                if reservations[ident] != usd:
                    raise ValueError("reservation amount changed")
                return
            left = self.deepseek_remaining()
            if over_ok:
                if left <= 0:
                    raise ValueError("monitor-model budget spent: remaining $0.00")
            elif usd > left + 1e-9:
                raise ValueError(f"monitor-model budget insufficient: remaining ${left:.4f}, required ${usd:.4f}")
            reservations[ident] = usd
            self.state.save()

    def settle_deepseek(self, ident, total_usd, release=True):
        with self.lock:
            settled = self._b().setdefault("deepseek_settlements", {})
            delta = max(0., float(total_usd) - settled.get(ident, 0.))
            self._b()["deepseek_usd"] += delta
            settled[ident] = float(total_usd)
            reservations = self._b().setdefault("deepseek_reservations", {})
            if release:
                reservations.pop(ident, None)
                if str(ident).startswith("tool:"):   # one-shot: no later settlement, so no record (state.json size)
                    settled.pop(ident, None)
            elif ident in reservations:
                reservations[ident] = max(0., reservations[ident] - delta)
            self.state.save()
        if self.logger:
            self.logger.budget(kind="deepseek", tag=ident, usd=delta, released=release)

    def charge_deepseek(self, usd: float, tag: str = "", **detail) -> None:
        with self.lock:
            self._b()["deepseek_usd"] += max(0.0, usd)
            self.state.save()
        if self.logger:
            self.logger.budget(kind="deepseek", usd=usd, tag=tag, spent=self.deepseek_spent(), cap=self.deepseek_cap,
                               **detail)

    # --- Anthropic ---------------------------------------------------------
    def anthropic_spent(self) -> float:
        return self._b()["anthropic_usd"]

    def anthropic_remaining(self) -> float | None:
        if self.anthropic_cap is None:
            return None
        return max(0.0, self.anthropic_cap - self.anthropic_spent())

    def anthropic_exhausted(self) -> bool:
        return self.anthropic_cap is not None and self.anthropic_spent() >= self.anthropic_cap

    def charge_anthropic(self, usd: float, tag: str = "") -> None:
        with self.lock:
            self._b()["anthropic_usd"] += max(0.0, usd)
            self.state.save()
        if self.logger:
            self.logger.budget(kind="anthropic", usd=usd, tag=tag, spent=self.anthropic_spent(), cap=self.anthropic_cap)

    # --- a non-Anthropic brain (config brain.provider) ---------------------
    def brain_spent(self) -> float:
        return float(self._b().get("brain_usd", 0.0))

    def charge_brain(self, usd: float, tag: str = "", **detail) -> None:
        with self.lock:
            self._b()["brain_usd"] = self.brain_spent() + max(0.0, usd)
            self.state.save()
        if self.logger:
            self.logger.budget(kind="brain", usd=usd, tag=tag, spent=self.brain_spent(), cap=self.brain_cap, **detail)

    def brain_exhausted(self) -> bool:
        """The run's model budget is spent: the Anthropic cap for the Sonnet brain, the brain line otherwise."""
        if self.brain_provider == "anthropic":
            return self.anthropic_exhausted()
        return self.brain_spent() >= self.brain_cap

    # --- GPU ---------------------------------------------------------------
    def gpu_charged_hours(self) -> float:
        return self._b()["gpu_hours"]

    def gpu_remaining_hours(self) -> float:
        return max(0.0, self.gpu_cap - self.gpu_charged_hours())

    def gpu_reserved_hours(self) -> float:
        """Worst-case hours already committed to running/pending AMR jobs (gpus x requested hours, uncharged); none
        with AMR-managed allocations (charged by held time as it accrues)."""
        if self.cfg.get("gpu_mode") == "allocations":
            return 0.0
        total = 0.0
        for j in self.state.registry("gpu_jobs").values():
            if j.get("state") in ("PENDING", "RUNNING", "submitted") and not j.get("charged"):
                total += float(j.get("gpus", 1)) * float(j.get("hours", 0))
        return total

    def gpu_available_hours(self) -> float:
        return max(0.0, self.gpu_cap - self.gpu_charged_hours() - self.gpu_reserved_hours())

    def can_reserve_gpu(self, gpus: int, hours: float) -> bool:
        return gpus * hours <= self.gpu_available_hours() + 1e-9

    def charge_gpu(self, hours: float, job_id: str = "") -> None:
        with self.lock:
            self._b()["gpu_hours"] += max(0.0, hours)
            self.state.save()
        if self.logger:
            self.logger.budget(kind="gpu", hours=hours, job=job_id, spent=self.gpu_charged_hours(), cap=self.gpu_cap)

    # --- run clock ---------------------------------------------------------
    def elapsed_hours(self) -> float:
        return self.state.elapsed_seconds() / 3600.0

    def remaining_hours(self) -> float:
        return max(0.0, float(self.cfg.get("run_hours", 48)) - self.elapsed_hours())

    def run_over(self) -> bool:
        return self.state.elapsed_seconds() >= self.run_seconds

    # --- summary (the budget_status tool) ----------------------------------
    def status(self) -> dict:
        """The budget_status tool (and each session's first message). With config research_api_spend_visible: false the research API line is left out: the researcher sees GPU, DeepSeek and time only."""
        out = self._status()
        if self.cfg.get("research_api_spend_visible", True) is False:
            out.pop("research_api_usd", None)
        if self.cfg.get("monitor_backend") == "deepseek_api":
            out.pop("gpu_hours", None)
            out["deepseek_usd"]["reserved"] = round(self.deepseek_reserved(), 4)
        if self.cfg.get("monitor_provider") == "claude":   # monitor_provider claude: the same account, named for what it is
            m = out.pop("deepseek_usd")
            m["covers"] = "monitor-model calls (the monitor_model tool, calls from code, local tests) and hill-climb scoring"
            out = {"monitor_model_usd": m, **out}
        return out

    def _status(self) -> dict:
        used = self.anthropic_spent() if self.brain_provider == "anthropic" else self.brain_spent()
        cap = self.anthropic_cap if self.brain_provider == "anthropic" else self.brain_cap
        brain = {"provider": self.brain_provider, "used": round(used, 4), "cap": cap,
                 "remaining": None if cap is None else round(max(0.0, cap - used), 4)}
        if self.cfg.get("gpu_mode") == "allocations":
            allocs = self.state.registry("allocations").values()
            return {
                "research_api_usd": brain,
                "gpu_hours": {"used": round(self.gpu_charged_hours(), 2), "cap": self.gpu_cap,
                              "remaining": round(self.gpu_remaining_hours(), 2),
                              "gpus_held_now": sum(int(a["gpus"]) for a in allocs if a.get("state") == "running"),
                              "gpus_requested_or_held": sum(int(a["gpus"]) for a in allocs
                                                            if a.get("state") in ("queued", "running"))},
                "deepseek_usd": {"used": round(self.deepseek_spent(), 4), "cap": self.deepseek_cap,
                                 "remaining": round(self.deepseek_remaining(), 4)},
                "run_time": {"elapsed_hours": round(self.elapsed_hours(), 2),
                             "remaining_hours": round(self.remaining_hours(), 2),
                             "total_hours": self.cfg.get("run_hours", 48)},
            }
        return {
            "research_api_usd": brain,
            "gpu_hours": {"used": round(self.gpu_charged_hours(), 2), "reserved": round(self.gpu_reserved_hours(), 2),
                          "cap": self.gpu_cap, "remaining": round(self.gpu_available_hours(), 2)},
            "deepseek_usd": {"used": round(self.deepseek_spent(), 4), "cap": self.deepseek_cap,
                             "remaining": round(self.deepseek_remaining(), 4)},
            "run_time": {"elapsed_hours": round(self.elapsed_hours(), 2),
                         "remaining_hours": round(self.remaining_hours(), 2), "total_hours": self.cfg.get("run_hours", 48)},
        }
