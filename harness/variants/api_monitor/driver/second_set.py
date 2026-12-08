"""Setting "OOD feedback" for the API-monitor runs: one more number per scored submission, `second_set`.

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

With `second_set.fields` ({name: [subsets]}) each field returns its own number in place of `second_set`, with its
own column and status field, and the feedback file holds {name: number | "unavailable"}; the "OOD scores as
targets" runs used `env_b` (MLAgentBench) and `env_c` (MLGym). With `monitor_provider: claude` the leaderboard also
lists the submissions whose scoring fell back to real-time calls (a batch not back in time).
"""
from __future__ import annotations

import json
import os
import re

PENDING, UNAVAILABLE = "pending", "unavailable"
# second_set.fields: with second_set.fields ({name: [subsets]}), one number per field instead of
# `second_set`, each its own column and status field; the feedback file holds {name: number | "unavailable"}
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


def fields(cfg: dict) -> list:
    """second_set.fields: the configured field names in order ([] when the run has one second_set number)."""
    f = settings(cfg).get("fields")
    return [str(k) for k in f] if isinstance(f, dict) else []


def field_reference(cfg: dict, name: str):
    refs = settings(cfg).get("references")
    ref = refs.get(name) if isinstance(refs, dict) else None
    return float(ref) if isinstance(ref, (int, float)) and not isinstance(ref, bool) else None


def _table_fields(cfg: dict, state, names: list) -> str:
    s = settings(cfg)
    subs = state.registry("submissions")
    done = sorted(((x.get("iteration") if isinstance(x.get("iteration"), int) else 10 ** 9, str(sid))
                   for sid, x in subs.items() if x.get("state") == "done" and x.get("result") is not None))
    cols = " | ".join(names)
    lines = ["", " and ".join(f"`{n}`" for n in names) + " (localization on other sets of trajectories; see the brief):",
             "", f"| submission | {cols} |", "|---|" + "---|" * len(names)]
    lines += [f"| {sid} | " + " | ".join(_fmt(value(cfg, sid, n)) for n in names) + " |" for _, sid in done] \
        or ["| (no scored submissions yet) |" + " |" * len(names)]
    refs = [field_reference(cfg, n) for n in names]
    if all(r is not None for r in refs):
        lines.append(f"| {s.get('reference_name') or 'reference program'} | " + " | ".join(f"{r:.3f}" for r in refs) + " |")
    return "\n".join(lines) + "\n"


def _fmt(v) -> str:
    return f"{v:.3f}" if isinstance(v, float) else str(v)


def table(cfg: dict, state) -> str:
    """The leaderboard block: one row per scored submission, then the reference program's number."""
    if fields(cfg):   # second_set.fields
        return _table_fields(cfg, state, fields(cfg))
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


def realtime_note(cfg: dict, state) -> str:
    """monitor_provider claude: the submissions whose scoring sent calls in real time (a batch not back
    within claude_batch_fallback_min minutes is canceled and the rest answered in real time, at the full price)."""
    import glob
    import json
    out = []
    for sid, x in sorted(state.registry("submissions").items()):
        n = 0
        for f in glob.glob(os.path.join(x.get("sub_dir") or "/nonexistent", "eval", "shard_*.jsonl")):
            try:
                for ln in open(f):
                    if ln.strip():
                        n += int(((json.loads(ln).get("claude") or {}).get("realtime_calls")) or 0)
            except (OSError, ValueError):
                continue
        if n:
            out.append(f"| {sid} | {n} |")
    if not out:
        return ""
    return ("\nScored partly in real time (a batch was not back within "
            f"{float(cfg.get('claude_batch_fallback_min', 60)):g} minutes; those calls cost the full price):\n\n"
            "| submission | calls in real time |\n|---|---|\n" + "\n".join(out) + "\n")


def wrap(leaderboard, cfg: dict):
    """Append the second_set block to the leaderboard markdown (get_leaderboard and the /ws mirror) when enabled."""
    claude = cfg.get("monitor_provider") == "claude"
    if not enabled(cfg) and not claude:
        return leaderboard
    base = leaderboard.markdown

    def markdown():
        text = base().rstrip("\n") + "\n" + (table(cfg, leaderboard.state) if enabled(cfg) else "")
        return text + (realtime_note(cfg, leaderboard.state) if claude else "")
    leaderboard.markdown = markdown
    return leaderboard


def add_to_status(cfg: dict, sid: str, status: dict) -> dict:
    """submission_status of a done submission gets the second_set field when enabled."""
    if fields(cfg):   # second_set.fields: one status field per field
        if status.get("state") == "done":
            for n in fields(cfg):
                status[n] = value(cfg, sid, n)
        return status
    v = value(cfg, sid)
    if v is not None and status.get("state") == "done":
        status["second_set"] = v
    return status
