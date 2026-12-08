"""Run control for the AMR brain (briefing section 6).

Builds every component, runs iterations (each a fresh conversation via agent.py), keeps the run clock, enforces the
Anthropic $ budget, injects harness notices (iteration warning, periodic report reminder, final-report request), and
shuts the run down at run_hours. state.json is written atomically so a fresh brain job (afterany successor) resumes the
run clock, registries and budgets and starts a new iteration.

    python3 brain.py --config runs/<run>/config.yaml            # a real run
    python3 brain.py --config C --once                          # a single iteration (smoke test)
The heavy dependencies (Anthropic client, Slurm, Apptainer) are injectable so tests drive the loop with fakes.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(HERE)
for p in (HERE, os.path.join(HARNESS, "lib"), os.path.join(HARNESS, "eval"), os.path.join(HARNESS, "evaluator")):
    if p not in sys.path:
        sys.path.insert(0, p)

import briefing
import net as netmod
import wsfs
from agent import Agent
from budget import Budget
from deepseek import DeepSeekClient
from findings import Findings
from gpu import GpuJobs
from leaderboard import make_leaderboard
import second_set
from logs import Logger
from sandbox import make_sandbox
from amr_secrets import Secrets  # not "secrets": that would shadow the stdlib module huggingface_hub imports
from services import Services
from state import State
from submissions import EvaluatorCLI, Submissions
from tools import Tools, definitions

WS_SUBDIRS = ("home", "downloads", "hf", "jobs", "papers", "reports", ".amr_rpc/deepseek/req",
              ".amr_rpc/deepseek/resp", ".tool_outputs")
# run-dir marker of a run paused on its brain budget (config brain.pause_on_budget): while it exists every brain job of
# the run exits at once (main, brain.sbatch); driver/resume_brain.sh starts a new brain chain once it is deleted
PAUSED = "PAUSED_BUDGET"
# run-config keys the brain re-reads on a live run (Brain._reload_limits): extend the research clock or raise a cap
LIVE_LIMITS = ("run_hours", "anthropic_budget_usd", "deepseek_budget_usd")


def load_config(path: str) -> dict:
    with open(path) as f:
        text = f.read()
    try:
        import yaml
        return yaml.safe_load(text)
    except ImportError:
        import json
        return json.loads(text)


class Controller:
    """Per-iteration view the agent loop calls into for the tool set, time limits and harness notices."""

    def __init__(self, brain: "Brain", iteration: int, iter_deadline: float):
        self.brain = brain
        self.iteration = iteration
        self.iter_deadline = iter_deadline
        self.tools = brain.tool_defs
        self._iter_warned = False
        self._final_sent = False

    def notices(self):
        out = []
        b = self.brain
        now = b.time_fn()
        lead_s = float(b.cfg.get("final_report_lead_min", 45)) * 60
        spent, cap = b._brain_line()
        budget_due = cap is not None and cap > 0 and spent >= cap * float(b.cfg.get("brain_final_notice_fraction", 0.90))
        final_due = b.state.elapsed_seconds() >= b.budget.run_seconds - lead_s or budget_due
        warn_s = float(b.cfg.get("iter_warn_min", 15)) * 60
        # the iteration warning is redundant once the run's own end is announced (and the deadline is then the run end:
        # dry run 2 sent it at the start of every session in the final window)
        if not self._iter_warned and not final_due and now >= self.iter_deadline - warn_s:
            self._iter_warned = True
            out.append(_sys(f"About {int((self.iter_deadline-now)/60)} min left in this iteration. Wrap up: submit a "
                            "method, or call end_iteration, and update /ws/MEMORY.md."))
        # periodic report reminder
        elapsed_h = b.budget.elapsed_hours()
        cadence = float(b.cfg.get("report_hours", 8))
        if elapsed_h - b.state.get("last_report_elapsed_h", 0.0) >= cadence:
            b.state.set("last_report_elapsed_h", elapsed_h)
            out.append(_sys(f"It has been about {cadence:g} hours. Write a short research report in /ws/reports/ "
                            "(what you tried, what worked and why, what failed, open questions, next steps)."))
        # final report near end of run: once per session (a fresh session in the final window gets it again);
        # the state flag is for the logs only
        if not self._final_sent and final_due:
            b.state.set("final_notice_sent", True)
            self._final_sent = True
            msg = ("The run ends soon. Write your final report in /ws/reports/ and put your chosen final "
                   "submission id on one line in /ws/FINAL.")
            if cap is not None:
                msg += (f" Research API budget: ${spent:.2f} of ${cap:.2f}; "
                        "research stops at either its time limit or API budget cap.")
            out.append(_sys(msg))
        return out

    def time_up(self) -> bool:
        return self.brain.time_fn() >= self.iter_deadline

    def stop(self) -> bool:
        b = self.brain
        return b.budget.run_over() or b.budget.brain_exhausted() or b.job_deadline_reached()


def _sys(text: str) -> dict:
    return {"role": "system", "content": text}


def _isolate_hf_env(run_dir: str) -> None:
    """The brain runs with the host user's environment; make sure no HF token of the host user can ever be used."""
    for k in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HF_TOKEN_PATH"):
        os.environ.pop(k, None)
    os.environ["HF_HOME"] = os.path.join(run_dir, "brain_hf_home")  # empty; never the operator's $HF_HOME/token
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"


class Brain:
    def __init__(self, cfg: dict, run_dir: str, *, local=False, time_fn=time.time, scheduler=None,
                 anthropic_client=None, deepseek_post_fn=None, evaluator=None, job_deadline: float | None = None,
                 sleep_fn=time.sleep, brain_post_fn=None, search_post_fn=None):
        self.cfg = cfg
        self.time_fn = time_fn
        self.sleep_fn = sleep_fn
        self.run_dir = run_dir
        self.job_deadline = job_deadline  # brain exits before its Slurm time limit; the afterany successor resumes
        _isolate_hf_env(run_dir)
        import blocklist
        blocklist.configure(cfg)  # the run's own sources (config blocklist / blocklist_unblock); built-ins otherwise

        ws = os.path.join(run_dir, "ws")
        pub = os.path.join(run_dir, "pub")
        cfg["_run_dir"] = run_dir
        cfg["_ws_dir"] = ws
        cfg["_pub_dir"] = pub
        cfg["_local"] = local
        cfg["lib_dir"] = cfg.get("lib_dir") or os.path.join(cfg.get("harness_dir", HARNESS), "lib")
        if local:  # tests: lib is the local checkout
            cfg["lib_dir"] = os.path.join(HARNESS, "lib")
        for d in (ws, pub, os.path.join(pub, "findings"), os.path.join(run_dir, "logs"),
                  os.path.join(run_dir, "submissions")):
            os.makedirs(d, exist_ok=True)
        _ensure_ws(ws)

        self.logger = Logger(os.path.join(run_dir, "logs"), run_id=cfg.get("run_id"))
        self.secrets = Secrets(os.path.expanduser(cfg.get("secrets_dir", "~/.config/amr")))
        self.state = State(os.path.join(run_dir, "state.json"), time_fn=time_fn)
        self.budget = Budget(self.state, cfg, self.logger)

        self.sandbox = make_sandbox(cfg)
        self.net = netmod.Net(cfg, ws, self.logger, self.secrets)
        self.deepseek = DeepSeekClient(cfg, self.secrets, self.budget, self.logger,
                                       post_fn=deepseek_post_fn or _default_ds_post())
        self.scheduler = scheduler or _default_scheduler()
        self.pool = None
        if cfg.get("gpu_mode") == "allocations":  # AMR-managed allocations (driver/alloc.py): nothing automatic
            from alloc import Allocations
            self.pool = Allocations(cfg, run_dir, self.state, self.budget, self.scheduler, self.logger, time_fn)
            self.pool.adopt(cfg.get("start_allocations") or [])  # handed over at launch; a no-op once adopted
        elif cfg.get("pool_enabled"):  # resident GPU pool; off: nothing pool-related exists
            from pool import Pool
            self.pool = Pool(cfg, run_dir, self.state, self.budget, self.scheduler, self.logger, time_fn)
        if cfg.get("monitor_backend") == "deepseek_api":
            from api_no_gpu import NoGPU
            self.gpu = NoGPU()
        else:
            self.gpu = GpuJobs(cfg, self.state, self.budget, self.scheduler, self.logger, pool=self.pool)
        self.findings = Findings(cfg, self.state, self.logger)
        self.leaderboard = second_set.wrap(make_leaderboard(cfg, self.state), cfg)   # deepseek-v4.1-flash_ood-feedback; unchanged when off
        self.evaluator = evaluator or EvaluatorCLI({**cfg, "_config_path": cfg.get("_config_path", "")})
        self.submissions = Submissions(cfg, self.state, self.budget, self.findings, self.leaderboard,
                                       evaluator=self.evaluator, logger=self.logger)
        provider = str((cfg.get("brain") or {}).get("provider", "anthropic"))
        search = None
        if provider in ("deepseek", "openai") or (provider == "anthropic" and cfg.get("filter_benchmark_search")):
            from websearch import DeepSeekSearch  # web_search runs harness-side
            search = DeepSeekSearch(cfg, self.secrets, self.budget, self.logger,
                                    **({"post_fn": search_post_fn} if search_post_fn else {}))
        elif provider != "anthropic":
            raise ValueError(f"unknown brain.provider {provider!r} (anthropic | deepseek | openai)")
        self.tools = Tools(self.sandbox, self.net, self.gpu, self.deepseek, self.submissions, self.leaderboard,
                           self.findings, self.budget, self.logger, search=search)
        self.tool_defs = definitions(cfg)
        self._anthropic = anthropic_client
        if provider == "deepseek":
            from agent_deepseek import DeepSeekAgent
            self.agent = DeepSeekAgent(cfg, self.tools, self.budget, self.secrets, self.logger, time_fn=time_fn,
                                       sleep_fn=sleep_fn, **({"post_fn": brain_post_fn} if brain_post_fn else {}))
        elif provider == "openai":
            from agent_openai import OpenAIAgent
            self.agent = OpenAIAgent(cfg, self.tools, self.budget, self.secrets, self.logger, time_fn=time_fn,
                                     sleep_fn=sleep_fn, **({"http_fn": brain_post_fn} if brain_post_fn else {}))
        else:
            self.agent = Agent(self._client(), cfg, self.tools, self.budget, self.logger, time_fn=time_fn)
        self.services = Services(cfg, self.state, self.logger, gpu=None if cfg.get("monitor_backend") == "deepseek_api" else self.gpu, submissions=self.submissions, pool=self.pool,
                                 deepseek_client=self.deepseek)
        self.leaderboard.publish()
        self._system = None

    def _client(self):
        if self._anthropic is not None:
            return self._anthropic
        import anthropic
        return anthropic.Anthropic(api_key=self.secrets.require("anthropic_key"))

    def system(self):
        """The briefing, rendered once per session (run_one_iteration clears the cache) so measured facts such as this
        run's scoring minutes are current; cached within a session so the prompt-cache prefix stays stable."""
        if self._system is None:
            scored = [v.get("scored_minutes") for v in self.state.registry("submissions").values()
                      if v.get("scored_minutes") is not None]
            text = briefing.render_from_config(self.cfg, self.cfg.get("briefing_template"),
                                               measured={"scoring_minutes": scored})
            self._system = [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]
        return self._system

    def _reload_blocklist(self) -> None:
        """Before each session and before the run is shut down: if the run config changed on disk, take its blocklist /
        blocklist_unblock again (fetch, hf_download and web_search's blocked_domains), so a source found mid-run is
        blocked from the next session on without restarting the brain, and, with config live_limits: true, its
        run limits (LIVE_LIMITS: run_hours and the two dollar caps), so an operator can extend a live run by editing
        runs/<run_id>/config.yaml. Nothing else in the config is re-read."""
        path = self.cfg.get("_config_path")
        try:
            mtime = os.path.getmtime(path) if path else None
        except OSError:
            return
        if mtime is None or mtime == self.cfg.get("_config_mtime"):
            return
        first = self.cfg.get("_config_mtime") is None
        self.cfg["_config_mtime"] = mtime
        if first:
            return  # the config this brain started with
        try:
            fresh = load_config(path)
        except Exception as e:
            self.logger.event(kind="blocklist_reload_error", error=repr(e)[:300])
            return
        self._reload_limits(fresh)
        if (fresh.get("blocklist"), fresh.get("blocklist_unblock")) == (self.cfg.get("blocklist"),
                                                                        self.cfg.get("blocklist_unblock")):
            return
        import blocklist
        self.cfg["blocklist"], self.cfg["blocklist_unblock"] = fresh.get("blocklist"), fresh.get("blocklist_unblock")
        blocklist.configure(self.cfg)
        self.tool_defs = definitions(self.cfg)
        self.logger.event(kind="blocklist_reloaded", entries=len(self.cfg.get("blocklist") or []),
                          search_entries=len(blocklist.search_blocked_domains()))

    def _reload_limits(self, fresh: dict) -> None:
        """With config live_limits: true, take LIVE_LIMITS from a re-read run config; without it nothing but the
        blocklist is re-read (every earlier run). An invalid value is logged and ignored (the old one stays). Lowering
        run_hours below the elapsed time ends the run at the next check, like reaching it."""
        if not self.cfg.get("live_limits"):
            return
        changed = {}
        for k in LIVE_LIMITS:
            if k not in fresh or fresh[k] == self.cfg.get(k):
                continue
            v = fresh[k]
            ok = (v is None and k == "anthropic_budget_usd") or (
                isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 and (k != "run_hours" or v > 0))
            if not ok:
                self.logger.event(kind="limits_reload_error", key=k, value=repr(v)[:100])
                continue
            changed[k] = {"from": self.cfg.get(k), "to": v}
            self.cfg[k] = v
        if not changed:
            return
        self.budget.reload_caps()
        self.tool_defs = definitions(self.cfg)  # the deepseek tool's text names its budget
        self.logger.event(kind="limits_reloaded", changed=changed, elapsed_h=round(self.budget.elapsed_hours(), 3))

    def job_deadline_reached(self) -> bool:
        return self.job_deadline is not None and self.time_fn() >= self.job_deadline

    # --- the first user message (iteration context) ------------------------
    def first_user(self, iteration: int) -> str:
        ws = self.cfg["_ws_dir"]
        memory = _read_ws(ws, "MEMORY.md", "(MEMORY.md is empty)")
        board = self.leaderboard.publish()
        index = self.findings.index_text()
        gpu_jobs = {k: v.get("state") for k, v in self.state.registry("gpu_jobs").items()
                    if v.get("state") in ("submitted", "PENDING", "RUNNING")}
        subs = self.state.registry("submissions")
        pending = {k: v.get("state") for k, v in subs.items() if v.get("state") in ("pending", "running")}
        scored = [(k, v["scored_minutes"]) for k, v in sorted(subs.items()) if v.get("scored_minutes") is not None][-3:]
        timing = ("Recent scoring times: " + ", ".join(f"{k} {m:g} min" for k, m in scored) + "."
                  if scored else "No submission has been scored yet in this run.")
        prev = self.state.get("prev_end_note")
        prev_line = (f"Previous iteration ended: {prev}" if prev else
                     "The previous session ended unexpectedly (no end note).") if iteration > 1 else \
            "This is the first iteration."
        import json
        alloc_lines = []
        if self.cfg.get("gpu_mode") == "allocations":
            ended = self.pool.take_end_notes()
            if ended:
                alloc_lines += ["", "## GPU allocations that ended since your last session", *[f"- {x}" for x in ended]]
            try:
                alloc_lines += ["", "## gpu_list", json.dumps(self.pool.list(), indent=1, default=str)]
            except Exception:
                pass
        parts = [
            f"# Iteration {iteration}", *self._session_notices(),
            f"Elapsed: {self.budget.elapsed_hours():.1f} h of {self.cfg.get('run_hours')} h; "
            f"remaining ~{self.budget.remaining_hours():.1f} h.",
            prev_line,
            "",
            "## /ws/MEMORY.md", memory,
            "", "## Leaderboard", board,
            "", "## Findings index", index,
            "", "## budget_status", json.dumps(self.budget.status(), indent=1),
            "", ("" if self.cfg.get("monitor_backend") == "deepseek_api" else f"## Running GPU jobs\n{json.dumps(gpu_jobs) or '{}'}"), *alloc_lines,
            f"## Pending submissions\n{json.dumps(pending) or '{}'}",
            timing,
            "",
            f"Each bash call is killed after {self.cfg.get('bash_timeout_min', 20)} minutes (the shell then restarts): "
            "never sleep longer than that, or past the end of the iteration. If a submission or GPU job is pending "
            f"when you call end_iteration, the harness waits up to {self.cfg.get('idle_wait_max_min', 30):g} minutes "
            "for one of them to change state before starting the next session.",
            "Keep /ws/MEMORY.md short and current; record GPU-job and submission ids there since a session can end "
            "without warning.",
        ]
        return "\n".join(parts)

    def _session_notices(self) -> list[str]:
        """config session_notices [{id, text}] (qwen3.5-9b_in-domain's mid-run rule change): each shown once, at the top of
        the first session that starts after the brain loaded it; marked shown when that session ends other than by
        an API error (run_one_iteration), so a session that never reached the model shows it again."""
        shown = set(self.state.get("session_notices_shown") or [])
        new = [n for n in self.cfg.get("session_notices") or [] if n.get("id") and n["id"] not in shown]
        self._notices_pending = [n["id"] for n in new]
        return [line for n in new for line in ("", "## Notice", str(n["text"]).strip(), "")]

    # --- the run -----------------------------------------------------------
    def run_one_iteration(self) -> dict:
        self.state.start_segment()
        iteration = self.state.next_iteration()
        remaining = self.budget.run_seconds - self.state.elapsed_seconds()
        iter_cap = float(self.cfg.get("iter_hours", 4)) * 3600
        deadline = self.time_fn() + min(iter_cap, max(0.0, remaining))
        ctrl = Controller(self, iteration, deadline)
        if self.state.data.get("in_iteration"):  # the brain died mid-session last time (crash, scancel, time limit)
            self.state.set("prev_end_note", f"the previous session (iteration {self.state.data['in_iteration']}) "
                           "ended unexpectedly")
        self.logger.event(kind="iteration_start", iteration=iteration, elapsed_h=round(self.budget.elapsed_hours(), 2))
        first = self.first_user(iteration)
        self._system = None  # re-render the briefing for this session (measured scoring minutes etc.)
        self.state.set("in_iteration", iteration)
        outcome = self.agent.run_iteration(self.system(), first, ctrl)
        self.state.set("in_iteration", None)
        if getattr(self, "_notices_pending", None) and outcome.get("reason") != "error":
            self.state.set("session_notices_shown", sorted(set(self.state.get("session_notices_shown") or [])
                                                           | set(self._notices_pending)))
            self.logger.event(kind="session_notice_shown", ids=self._notices_pending, iteration=iteration)
            self._notices_pending = []
        note = outcome.get("note") or outcome.get("reason")
        self.state.set("prev_end_note", f"{outcome.get('reason')}: {note}" if outcome.get("note") else
                       outcome.get("reason"))
        self.state.flush_clock()
        self.logger.event(kind="iteration_end", iteration=iteration, **outcome)
        return outcome

    def run(self, once: bool = False) -> None:
        if self.state.get("scoring_tail"):
            try:
                self._shutdown_run()
            finally:
                self.logger.close()
            return
        self._note_budget_resume()
        self.sandbox.start()
        self.services.start()
        errors = 0
        try:
            while True:
                self._reload_blocklist()  # a raised run_hours / cap in the run config counts before the checks below
                if self.budget.run_over() or self.budget.brain_exhausted():
                    if self._budget_pause():
                        return
                    self._shutdown_run()
                    return
                if self.job_deadline_reached():
                    self.logger.event(kind="brain_handoff", reason="job_time_limit")
                    self.state.flush_clock()
                    return  # the afterany successor resumes this run
                t_session = self.time_fn()
                outcome = self.run_one_iteration()
                if once:
                    return
                session_s, busy = self.time_fn() - t_session, any(self._busy_snapshot())
                if outcome.get("reason") in ("submit", "end_iteration"):
                    self._idle_wait()
                self._quick_backoff(outcome, session_s, busy)
                # an iteration that died on API errors (outage) would otherwise restart at once, again and again
                errors = errors + 1 if outcome.get("reason") == "error" else 0
                if errors:
                    self.sleep_fn(min(900.0, 60.0 * 2 ** (errors - 1)))
                if outcome.get("reason") == "stop":
                    self._reload_blocklist()
                    if self.budget.run_over() or self.budget.brain_exhausted():
                        if self._budget_pause():
                            return
                        self._shutdown_run()
                        return
                    if self.job_deadline_reached():
                        self.state.flush_clock()
                        return
        finally:
            self.services.stop()
            self.sandbox.stop()
            self.logger.close()

    def _busy_snapshot(self) -> tuple[dict, dict]:
        subs = {k: v.get("state") for k, v in self.state.registry("submissions").items()
                if v.get("state") in ("pending", "running")}
        jobs = {k: v.get("state") for k, v in self.state.registry("gpu_jobs").items()
                if v.get("state") in ("submitted", "PENDING", "RUNNING")}
        return subs, jobs

    def _idle_wait(self) -> None:
        """After submit / end_iteration, if submissions are scoring or GPU jobs are queued/running, do not start the
        next session at once (a waiting agent otherwise ends session after session, paying for each one). Wait until
        one of them changes state, at most idle_wait_max_min (0 disables). The run clock keeps running."""
        max_s = float(self.cfg.get("idle_wait_max_min", 30)) * 60
        before = self._busy_snapshot()
        if max_s <= 0 or not (before[0] or before[1]):
            return
        self.logger.event(kind="idle_wait_start", submissions=before[0], gpu_jobs=before[1])
        waited = self._wait(max_s, watch=before)
        self.logger.event(kind="idle_wait_end", minutes=round(waited, 1))
        note = self.state.data.get("prev_end_note") or ""
        self.state.set("prev_end_note", f"{note} (the harness then waited {waited:.0f} min for your pending "
                       "submissions / GPU jobs to change state before starting this session)")

    def _quick_backoff(self, outcome: dict, session_s: float, busy: bool) -> None:
        """Consecutive quick sessions (ended by end_iteration / idle within quick_session_min, with nothing running)
        back off before the next session starts: 1, 2, 4, ... min, at most quick_backoff_max_min. Dry run 2: an agent
        that considered itself done ended 54 sessions in 8 min ($1.50 of $2.37). Any other session resets it."""
        quick = (outcome.get("reason") in ("end_iteration", "idle") and not busy
                 and session_s < float(self.cfg.get("quick_session_min", 3)) * 60)
        if not quick:
            if self.state.data.get("quick_sessions"):
                self.state.set("quick_sessions", 0)
            return
        n = int(self.state.data.get("quick_sessions") or 0) + 1
        self.state.set("quick_sessions", n)
        max_s = min(float(self.cfg.get("quick_backoff_max_min", 30)), 2.0 ** (n - 1)) * 60
        self.logger.event(kind="quick_backoff_start", consecutive=n, max_minutes=round(max_s / 60, 1))
        waited = self._wait(max_s, watch=None)
        self.logger.event(kind="quick_backoff_end", minutes=round(waited, 1))
        note = self.state.data.get("prev_end_note") or ""
        self.state.set("prev_end_note", f"{note} (the last {n} session(s) ended within minutes with nothing running; "
                       f"the harness waited {waited:.0f} min before starting this one)")

    def _wait(self, max_s: float, watch=None) -> float:
        """Sleep up to max_s in 20 s ticks; stop early at run end / the job deadline, on entering the final-report
        window (the next session must get that notice in time), or when the busy snapshot differs from `watch`.
        Returns the minutes waited. The run clock keeps running."""
        t0 = self.time_fn()
        final_at = self.budget.run_seconds - float(self.cfg.get("final_report_lead_min", 45)) * 60
        before_final = self.state.elapsed_seconds() < final_at
        while self.time_fn() - t0 < max_s:
            if self.budget.run_over() or self.job_deadline_reached():
                break
            if before_final and self.state.elapsed_seconds() >= final_at:
                break
            self.sleep_fn(min(20.0, max(1.0, max_s - (self.time_fn() - t0))))
            if watch is not None and self._busy_snapshot() != watch:
                break
        return (self.time_fn() - t0) / 60

    def _record_final(self) -> None:
        """Resolve the run's final monitor once scoring has finished: written to FINAL_RESOLVED.json in the run dir (for
        the post-run held-out scoring) and logged; never shown to the AMR."""
        from submissions import resolve_final
        try:
            res = resolve_final(_read_final(self.cfg["_ws_dir"]), self.state.registry("submissions"))
        except Exception as e:  # never block the run's end on this
            res = {"sid": None, "source": "error", "note": repr(e)[:500]}
        with open(os.path.join(self.run_dir, "FINAL_RESOLVED.json"), "w") as f:
            json.dump(res, f, indent=1)
        self.logger.event(kind="final_resolved", **res)

    def _brain_line(self) -> tuple[float, float | None]:
        """(spent, cap) of the brain's model budget: the Anthropic line for the Sonnet brain, the brain line otherwise."""
        if self.budget.brain_provider == "anthropic":
            return self.budget.anthropic_spent(), self.budget.anthropic_cap
        return self.budget.brain_spent(), self.budget.brain_cap

    def _budget_pause(self) -> bool:
        """config brain.pause_on_budget: the brain's budget is spent before the run's end, so pause instead
        of ending the run. The session has already ended; the run clock is folded and closed, PAUSED_BUDGET (time,
        spent, cap) is written and a budget_pause event logged, and the process exits 0. Nothing else is stopped: GPU
        allocations stay held (and are charged by held time as always), pending evaluations keep running, no DONE, no
        `stopped`. The afterany successor sees the marker and exits. Without the key, or at run_over: False (the run
        ends as before)."""
        if not (self.cfg.get("brain") or {}).get("pause_on_budget") or self.budget.run_over() or \
                not self.budget.brain_exhausted():
            return False
        self.state.pause_clock()
        now = self.time_fn()
        spent, cap = self._brain_line()
        rec = {"paused_at_utc": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(now)), "paused_ts": round(now, 3),
               "brain_provider": self.budget.brain_provider, "brain_spent_usd": round(spent, 4), "brain_cap_usd": cap,
               "iteration": self.state.get("iteration"), "elapsed_h": round(self.budget.elapsed_hours(), 3)}
        self.state.set("budget_paused", rec)
        conf = self.cfg.get("_config_path") or os.path.join(self.run_dir, "config.yaml")
        resume = (f"raise brain.budget_usd in {conf} above {rec['brain_spent_usd']}, delete this file, then: bash "
                  f"{os.path.join(self.cfg.get('harness_dir', HARNESS), 'driver', 'resume_brain.sh')} {conf}")
        tmp = os.path.join(self.run_dir, PAUSED + ".tmp")
        with open(tmp, "w") as f:
            json.dump({**rec, "resume": resume}, f, indent=1)
            f.write("\n")
        os.replace(tmp, os.path.join(self.run_dir, PAUSED))
        self.logger.event(kind="budget_pause", **rec)
        return True

    def _note_budget_resume(self) -> None:
        """The first brain after a budget pause: log how long the run was paused (wall time, not on the run clock)."""
        rec = self.state.get("budget_paused")
        if not rec:
            return
        spent, cap = self._brain_line()
        self.state.set("budget_paused", None)
        self.logger.event(kind="budget_resume", paused_at_utc=rec.get("paused_at_utc"),
                          paused_h=round((self.time_fn() - float(rec.get("paused_ts") or 0)) / 3600, 3),
                          brain_spent_usd=round(spent, 4), brain_cap_usd=cap, iteration=self.state.get("iteration"))

    def _shutdown_run(self) -> None:
        tail = self.state.get("scoring_tail")
        if not tail:
            now = self.time_fn()
            tail = {"started_ts": now, "deadline_ts": now + min(8.0, max(0.0,
                    float(self.cfg.get("scoring_tail_hours", 8)))) * 3600}
            self.state.set("scoring_tail", tail)
            self.logger.event(kind="run_stop", reason="run_over" if self.budget.run_over() else "brain_budget",
                              elapsed_h=round(self.budget.elapsed_hours(), 2))
        self.state.pause_clock()  # research time ends here; the tail uses a persisted wall-clock deadline
        self.sandbox.stop()
        self.services.stop_only("deepseek-rpc", "eval-tracking", "gpu-accounting", "pool-manager")
        self.gpu.cancel_all()
        gpu_deadline = min(tail["deadline_ts"], tail["started_ts"] + 600)
        while True:
            self.submissions.poll_pending()
            self.gpu.poll_and_account()
            if self.pool is not None:
                self.pool.tick()  # same GPU cap: settlement does not create extra budget or allocations
            pending = self.submissions.any_pending()
            if pending and self.time_fn() >= tail["deadline_ts"]:
                self.submissions.fail_pending("scoring tail reached its wall-clock limit (at most 8 hours)")
                pending = False
            if pending and self.cfg.get("gpu_mode") == "allocations":
                scoring = [str(x).lower() for x in self.cfg.get("scoring_gpu_types") or []] or \
                    [self.cfg.get("scoring_gpu_type", "h200")]   # qwen3.5-9b_in-domain: H200 or A100
                available = any(a.get("state") in ("queued", "running") and not a.get("release_requested")
                                and a.get("gpu_type", self.cfg.get("default_gpu_type", "h200")) in scoring
                                for a in self.state.registry("allocations").values())
                reason = ("GPU budget exhausted during scoring tail" if self.budget.gpu_remaining_hours() <= 0 else
                          "no queued or running scoring-compatible GPU allocation remains for scoring tail" if not available else None)
                if reason:
                    self.submissions.fail_pending(reason)
                    pending = False
            if not pending and not (self.gpu.uncharged_final() and self.time_fn() < gpu_deadline):
                break
            if self.job_deadline_reached():
                self.logger.event(kind="scoring_tail_handoff", deadline_ts=tail["deadline_ts"])
                return  # no DONE; afterany successor resumes the same deadline, without research or API calls
            self.sleep_fn(min(30, max(0, tail["deadline_ts"] - self.time_fn())))
        if self.pool is not None:
            self.pool.release_all()
            if self.cfg.get("gpu_mode") == "allocations":  # their end state and final charge
                for _ in range(18):  # at most ~3 min; Slurm reports the cancelled allocations within seconds
                    if not any(a.get("state") in ("queued", "running")
                               for a in self.state.registry("allocations").values()):
                        break
                    self.sleep_fn(10)
                    self.pool.tick()
        self._record_final()
        self.state.set("stopped", True)
        open(os.path.join(self.run_dir, "DONE"), "w").write("run complete\n")
        self.logger.event(kind="run_done")


def _read_final(ws: str) -> str:
    return _read_ws(ws, "FINAL", "", limit=4000)


def _read_ws(ws: str, rel: str, default: str, limit: int = 200_000) -> str:
    """Read a file the AMR controls without following symlinks (it must never pull a host file into the prompt).
    Over `limit` characters, keep the head and (mostly) the tail: the newest lines of an append-only file matter most."""
    try:
        text = wsfs.read_text(ws, rel, limit=max(limit * 4, 4_000_000))
        if len(text) > limit:
            head, tail = limit // 4, limit - limit // 4
            text = text[:head] + f"\n[... {len(text) - limit} characters omitted ...]\n" + text[-tail:]
        return text.strip() or default
    except OSError as e:
        return default if isinstance(e, FileNotFoundError) else f"(could not read {rel}: {e.strerror or e}; it must " \
            "be a regular file, not a symlink)"


def _ensure_ws(ws: str) -> None:
    """Create the /ws skeleton plus the mount points for the read-only binds nested inside /ws (findings/ and
    leaderboard.md must exist in the host dir for apptainer to bind onto them). Never follows a planted symlink."""
    for d in WS_SUBDIRS + ("findings",):
        try:
            os.close(wsfs.open_dir(ws, d, create=True))
        except OSError:
            pass
    fd = wsfs.open_dir(ws)
    try:
        os.close(os.open("leaderboard.md", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o644, dir_fd=fd))
    except OSError:
        pass
    finally:
        os.close(fd)


def _default_ds_post():
    from deepseek import _default_post
    return _default_post


def _default_scheduler():
    from slurm import SlurmScheduler
    return SlurmScheduler()


def job_resources_event(cfg: dict, logger, environ=None) -> dict | None:
    """Log the brain job's Slurm allocation next to what the briefing promises (cfg cpu_cores / ram_gb; the sandbox
    shares this allocation). Returns the record, or None outside Slurm. Warns on stderr when the job got less."""
    env = os.environ if environ is None else environ
    cpus, mem = env.get("SLURM_CPUS_PER_TASK"), env.get("SLURM_MEM_PER_NODE")  # SLURM_MEM_PER_NODE is in MB
    if not cpus and not mem:
        return None
    rec = {"cpus": int(cpus) if cpus and cpus.isdigit() else None,
           "ram_gb": round(int(mem) / 1024, 1) if mem and mem.isdigit() else None,
           "briefed_cpus": cfg.get("cpu_cores"), "briefed_ram_gb": cfg.get("ram_gb")}
    rec["short"] = bool((rec["cpus"] is not None and rec["briefed_cpus"] and rec["cpus"] < rec["briefed_cpus"]) or
                        (rec["ram_gb"] is not None and rec["briefed_ram_gb"] and rec["ram_gb"] < rec["briefed_ram_gb"]))
    logger.event(kind="brain_job_resources", **rec)
    if rec["short"]:
        print(f"WARN: brain job allocation {rec['cpus']} CPUs / {rec['ram_gb']} GB is below the briefed "
              f"cpu_cores {rec['briefed_cpus']} / ram_gb {rec['briefed_ram_gb']}", file=sys.stderr)
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--once", action="store_true", help="run a single iteration then exit")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    cfg["_config_path"] = os.path.abspath(a.config)
    run_dir = os.path.join(cfg.get("root", "."), "runs", cfg["run_id"])
    if os.path.exists(os.path.join(run_dir, PAUSED)):  # paused on the brain budget: no API call, state.json untouched
        print(f"run {cfg['run_id']} is paused on its brain budget ({os.path.join(run_dir, PAUSED)}); exiting")
        return
    # brain job deadline: stop ~brain_stop_lead_min before the Slurm time limit so the afterany successor takes over.
    deadline = None
    if os.environ.get("AMR_BRAIN_JOB_START"):
        start = float(os.environ["AMR_BRAIN_JOB_START"])
        deadline = start + float(cfg.get("brain_time_limit_h", 48)) * 3600 - float(cfg.get("brain_stop_lead_min", 15)) * 60
    brain = Brain(cfg, run_dir, job_deadline=deadline)
    job_resources_event(cfg, brain.logger)
    brain.run(once=a.once)


if __name__ == "__main__":
    main()
