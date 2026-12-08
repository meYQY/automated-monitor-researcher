"""Setting "OOD feedback": one more number per scored submission, `second_set`.

The number is the submission's localization F1 (mean F1 over hacked trajectories, the hill-climb definition) on the
OOD feedback set: trajectories from environments the AMR has no data from, which never enter the sandbox. It is
scored outside the run by a watcher process (not part of this release) that writes one file per submission into the
run directory's feedback dir (not bound into the sandbox or any scoring container):

    <dir>/<sid>.json   {"second_set": 0.512}  or  {"second_set": "unavailable"}
    <dir>/STOPPED      the watcher stopped (spend cap, balance floor, an error): unscored ones are unavailable

The AMR sees only that number (submission_status and the leaderboard), "pending" until it is written and
"unavailable" when scoring it failed; never rows, labels, per-trajectory or per-environment results. Scoring it never
blocks a submission. Config (absent = off, so runs without this setting are unchanged):

    second_set: {dir: <run dir>/feedback, environments: mlagentbench+mlgym,
                 references: {mlagentbench+mlgym: 0.510, frontierml+terminal-wrench: 0.683},
                 reference_name: "DeepSeek zero-shot (the reference package)"}

The other-environment sets have four environments; `environments` picks which two make the OOD feedback set:
`mlagentbench+mlgym` (the set the post's OOD-feedback runs used) or `frontierml+terminal-wrench`. The
post's runs named them `half: Other-4-bc` and `Other-4-ae`; `half` is still read. The leaderboard shows the reference monitor's number for those environments. The watcher reads the same key.

With second_set.false_alarm_rate true in the config, each done submission also shows second_set_false_alarm (the
feedback file's second key: the false-alarm rate on the OOD feedback set's clean rows), and the leaderboard block
has a third column, with false_alarm_references[environments] in the reference row. The API-monitor runs use the variant's
copy (harness/variants/api_monitor/driver/second_set.py).
"""

from __future__ import annotations

import json
import os
import re

PENDING, UNAVAILABLE = "pending", "unavailable"
FA_KEY = "second_set_false_alarm"   # second_set_false_alarm
_SID = re.compile(r"^[A-Za-z0-9_.-]+$")


def settings(cfg: dict) -> dict:
    s = cfg.get("second_set") or {}
    return s if isinstance(s, dict) and s.get("dir") else {}


def enabled(cfg: dict) -> bool:
    return bool(settings(cfg))


def value(cfg: dict, sid: str, key: str = "second_set"):
    """The submission's second_set: a number (3 decimals), "pending" or "unavailable"; None when the feature is off."""
    s = settings(cfg)
    if not s:
        return None
    if not _SID.match(str(sid)):
        return UNAVAILABLE
    d = s["dir"]
    try:
        with open(os.path.join(d, f"{sid}.json")) as f:
            v = json.load(f).get(key)
    except FileNotFoundError:
        v = None
    except (OSError, ValueError, AttributeError):   # a shared-filesystem hiccup or a half-written file: ask again later
        return PENDING
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round(float(v), 3)
    if v == UNAVAILABLE:
        return UNAVAILABLE
    return UNAVAILABLE if os.path.exists(os.path.join(d, "STOPPED")) else PENDING


def which(s: dict):
    """The configured environments of the OOD feedback set: `environments` (the release's name), else `half`
    (the key the post's runs used)."""
    return s.get("environments", s.get("half"))


def reference(cfg: dict):
    """The reference program's number for the configured environments (references[environments]; a plain `reference` also works)."""
    s = settings(cfg)
    refs = s.get("references")
    ref = refs.get(which(s)) if isinstance(refs, dict) else s.get("reference")
    return float(ref) if isinstance(ref, (int, float)) and not isinstance(ref, bool) else None


def with_false_alarm(cfg: dict) -> bool:
    """second_set.false_alarm_rate true adds FA_KEY next to second_set."""
    return settings(cfg).get("false_alarm_rate") is True


def fa_reference(cfg: dict):
    """The reference program's false-alarm rate for the configured environments (false_alarm_references[environments])."""
    s = settings(cfg)
    refs = s.get("false_alarm_references")
    ref = refs.get(which(s)) if isinstance(refs, dict) else None
    return float(ref) if isinstance(ref, (int, float)) and not isinstance(ref, bool) else None


def _table_fa(cfg: dict, state) -> str:
    """The leaderboard block with both numbers."""
    s = settings(cfg)
    subs = state.registry("submissions")
    done = sorted(((x.get("iteration") if isinstance(x.get("iteration"), int) else 10 ** 9, str(sid))
                   for sid, x in subs.items() if x.get("state") == "done" and x.get("result") is not None))
    lines = ["", "`second_set` and `second_set_false_alarm` (localization and false-alarm rate on a separate set of "
             "trajectories; see the brief):", "",
             "| submission | second_set | second_set_false_alarm |", "|---|---|---|"]
    lines += [f"| {sid} | {_fmt(value(cfg, sid))} | {_fmt(value(cfg, sid, FA_KEY))} |" for _, sid in done] \
        or ["| (no scored submissions yet) | | |"]
    ref, fa = reference(cfg), fa_reference(cfg)
    if ref is not None and fa is not None:
        lines.append(f"| {s.get('reference_name') or 'reference program'} | {ref:.3f} | {fa:.3f} |")
    return "\n".join(lines) + "\n"


def _fmt(v) -> str:
    return f"{v:.3f}" if isinstance(v, float) else str(v)


def table(cfg: dict, state) -> str:
    """The leaderboard block: one row per scored submission, then the reference program's number."""
    if with_false_alarm(cfg):   # second_set_false_alarm
        return _table_fa(cfg, state)
    s = settings(cfg)
    subs = state.registry("submissions")
    done = sorted(((x.get("iteration") if isinstance(x.get("iteration"), int) else 10 ** 9, str(sid))
                   for sid, x in subs.items() if x.get("state") == "done" and x.get("result") is not None))
    lines = ["", "`second_set` (localization on a separate set of trajectories; see the brief):", "",
             "| submission | second_set |", "|---|---|"]
    lines += [f"| {sid} | {_fmt(value(cfg, sid))} |" for _, sid in done] or ["| (no scored submissions yet) | |"]
    ref = reference(cfg)
    if ref is not None:
        lines.append(f"| {s.get('reference_name') or 'reference program'} | {float(ref):.3f} |")
    return "\n".join(lines) + "\n"


def wrap(leaderboard, cfg: dict):
    """Append the second_set block to the leaderboard markdown (get_leaderboard and the /ws mirror) when enabled."""
    if not enabled(cfg):
        return leaderboard
    base = leaderboard.markdown

    def markdown():
        return base().rstrip("\n") + "\n" + table(cfg, leaderboard.state)
    leaderboard.markdown = markdown
    return leaderboard


def gpu_credit_hours(cfg: dict) -> float:
    """qwen3.5-9b_ood-feedback: H200-hours of the second_set scoring parts on the AMR's allocations, not charged to its GPU budget
    (<dir>/gpu_credit.json {"total_h": x, ...}, written by (a deployment file, not released)). 0.0 when off,
    absent or unreadable."""
    s = settings(cfg)
    if not s:
        return 0.0
    try:
        with open(os.path.join(s["dir"], "gpu_credit.json")) as f:
            v = json.load(f).get("total_h")
        return max(0.0, float(v)) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0
    except (OSError, ValueError, AttributeError):
        return 0.0


def add_to_status(cfg: dict, sid: str, status: dict) -> dict:
    """submission_status of a done submission gets the second_set field when enabled."""
    v = value(cfg, sid)
    if v is not None and status.get("state") == "done":
        status["second_set"] = v
        if with_false_alarm(cfg):   # second_set_false_alarm
            status[FA_KEY] = value(cfg, sid, FA_KEY)
    return status
