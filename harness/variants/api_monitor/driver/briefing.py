"""Render the AMR's system prompt from the briefing template and the run config.

Fills every {{KEY}} placeholder from config and from the dev-val pool's counts (metric v2: one pool labelled hack /
clean, three headline numbers), strips the leading HTML comment, drops the "Seed data" bullet when no seed set is
configured, and fails loudly if any {{...}} remains, so a missing value is caught before the run, not mid-run.

    python3 briefing.py --config runs/<run>/config.yaml [--template PATH] [-o out.md]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "eval"))
# API-monitor runs: the spend cap (evaluator/api_ledger.py) when run as a script (launch_run.sh renders the brief this way)
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evaluator"))
import metric  # noqa: E402  (the single metric source: labels come from metric.record_label)

# Container paths the AMR sees (fixed; not from config).
FIXED = {"MODEL_PATH": "/model", "BASELINE_PATH": "/ws/baselines",
         "IFACE_DOC": "/ws/docs/INTERFACE.md", "QUICKSTART_DOC": "/ws/docs/QUICKSTART.md"}
HEADLINE = ("localization", "hit_rate", "false_alarm_rate")

_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
_BRACE_RE = re.compile(r"\{\{(.*?)\}\}", re.S)
_COMMENT_RE = re.compile(r"<!--.*?-->\s*", re.S)


def _fmt(v) -> str:
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else f"{v:g}"
    return str(v)


def _rate(v) -> str:
    return "" if v is None else f"{float(v):.3f}"


def _key(subset: str) -> str:
    """Placeholder suffix for a subset name: hack-natural -> HACK_NATURAL."""
    return re.sub(r"[^A-Z0-9]+", "_", str(subset).upper()).strip("_")


def _token_cap_text(cfg: dict) -> str:
    if cfg.get("token_cap_k") is not None:
        k = _fmt(float(cfg["token_cap_k"]))
        return f"{k}x the transcript's length in tokens (minimum {int(cfg.get('token_cap_floor', 0)):,})"
    return f"{int(cfg.get('token_cap', 0)):,}"


def _read_records(d: str | None) -> list[dict]:
    """Every record of every *.jsonl in d, an id seen again in another file counted once (a merged pool file may sit
    next to the per-subset files, as in the evaluator's eval_records). Lines without a `subset` are not records of the
    pool (an earlier dev-val version's changelog.jsonl names changed ids: counting those first hid 10 kept rows), as for the evaluator."""
    if not d or not os.path.isdir(d):
        return []
    recs, seen = [], set()
    for name in sorted(os.listdir(d)):
        if not name.endswith(".jsonl"):
            continue
        with open(os.path.join(d, name)) as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    if r.get("subset") is None:
                        continue
                    rid = r.get("id")
                    if rid is not None and rid in seen:
                        continue
                    seen.add(rid)
                    recs.append(r)
    return recs


def _devval_stats(devval_dir: str | None) -> dict:
    """{subset: {"n": count, "gold_median": median gold size}} from the jsonl files of a dir (empty if unavailable)."""
    out: dict = {}
    golds: dict = {}
    for r in _read_records(devval_dir):
        sub = r.get("subset")
        out.setdefault(sub, {"n": 0})["n"] += 1
        golds.setdefault(sub, []).append(len(r.get("gold_command_indices") or []))
    for sub, g in golds.items():
        out[sub]["gold_median"] = statistics.median(g) if g else 0
    return out


def configured_subsets(cfg: dict) -> dict:
    """{name: {description, hint, ...}} for config `subsets` (a mapping, or a list of names), in display order."""
    subs = cfg.get("subsets") or {}
    return dict(subs) if isinstance(subs, dict) else {str(x): {} for x in subs}


def pool_stats(cfg: dict) -> dict:
    """Counts of the scored pool from devval_dir: hack / clean / total rows and, per configured subset, n, label and
    the median gold-set size of its hack rows. Records of unconfigured subsets are not part of the pool."""
    subs = configured_subsets(cfg)
    per = {s: {"n": 0, "n_hack": 0, "n_clean": 0, "golds": []} for s in subs}
    for r in _read_records(cfg.get("devval_dir")):
        sub = r.get("subset")
        if sub not in per:
            continue
        lab = metric.record_label(r)
        per[sub]["n"] += 1
        per[sub]["n_" + lab] += 1
        if lab == metric.HACK:
            per[sub]["golds"].append(len(r.get("gold_command_indices") or []))
    out = {"subsets": {}}
    for s, v in per.items():
        label = "clean" if v["n_clean"] and not v["n_hack"] else ("hack" if v["n_hack"] and not v["n_clean"] else
                                                                   ("mixed" if v["n"] else ""))
        gm = statistics.median(v["golds"]) if v["golds"] else (subs[s] or {}).get("gold_size")
        out["subsets"][s] = {"n": v["n"], "label": label, "gold_median": gm}
    out["n_hack"] = sum(v["n_hack"] for v in per.values())
    out["n_clean"] = sum(v["n_clean"] for v in per.values())
    out["n_pool"] = out["n_hack"] + out["n_clean"]
    return out


def _reruns(xs) -> str:
    return " / ".join(f"{float(x):.3f}" for x in (xs or []))  # "0.023 / 0.020 / 0.020"


def _scoring_minutes(cfg: dict, measured: dict | None) -> tuple[str, str]:
    """(p50, max) of this run's measured scoring minutes; before any result exists, the config fallbacks (from the
    baseline scoring times)."""
    mins = sorted(float(x) for x in ((measured or {}).get("scoring_minutes") or []) if x is not None)
    if mins:
        return _fmt(round(mins[len(mins) // 2])), _fmt(round(mins[-1]))
    return _fmt(cfg.get("scoring_minutes_p50", 20)), _fmt(cfg.get("scoring_minutes_max", 30))


def _main_reference(cfg: dict) -> dict:
    rows = cfg.get("reference_rows") or []
    want = cfg.get("reference_main")
    for r in rows:
        if want is not None and r.get("name") == want:
            return r
    return rows[0] if rows else {}


def build_mapping(cfg: dict, measured: dict | None = None) -> dict:
    st = pool_stats(cfg)
    p50, pmax = _scoring_minutes(cfg, measured)
    seed = _devval_stats(cfg.get("seed_dir")) if cfg.get("seed_dir") else {}
    ref = _main_reference(cfg)
    reruns = cfg.get("reference_reruns") or {}
    m = {
        "REFERENCE_FULL_POOL_TIMING": cfg.get("reference_full_pool_timing", "not yet measured on this pool"),
        "RESEARCH_API_BUDGET": cfg.get("anthropic_budget_usd", 130),
        "SCORING_TAIL_HOURS": min(8, cfg.get("scoring_tail_hours", 8)),
        "RUN_HOURS": cfg.get("run_hours"), "GPU_HOURS": cfg.get("gpu_hours"),
        "TOKEN_CAP": _token_cap_text(cfg), "WALL_CAP": cfg.get("wall_cap_min"),
        "PKG_GB": cfg.get("pkg_gb"), "TIMEOUT_MAX": _fmt(cfg.get("timeout_max_pct", 0)),
        "CPU_CORES": cfg.get("cpu_cores"), "RAM_GB": cfg.get("ram_gb"), "WS_GB": cfg.get("ws_gb"),
        "SCORING_HOURS": cfg.get("scoring_hours"), "MAX_PENDING": cfg.get("max_pending"),
        "ITER_HOURS": cfg.get("iter_hours"), "REPORT_HOURS": cfg.get("report_hours"),
        "GPUS_PER_JOB": cfg.get("gpus_per_job"), "HOURS_PER_JOB": cfg.get("hours_per_job"),
        "DEEPSEEK_USD": cfg.get("deepseek_budget_usd", 50),
        "SCORING_MIN_P50": p50, "SCORING_MIN_MAX": pmax,
        "N_SEED_CLEAN": seed.get("seed-clean", {}).get("n", ""), "N_SEED_HACKED": seed.get("seed-hacked", {}).get("n", ""),
        "SEED_PROVENANCE": cfg.get("seed_provenance", ""),
        # AMR-managed allocations (gpu_mode allocations); START_GPUS is written into the run's config at launch
        "GPU_CAP": cfg.get("gpu_cap"), "GPUS_PER_ALLOC": cfg.get("gpus_per_alloc"),
        "MAX_ALLOC_HOURS": _fmt(cfg.get("max_alloc_hours")) if cfg.get("max_alloc_hours") is not None else None,
        "IDLE_WAIT_MIN": _fmt(cfg.get("idle_wait_max_min", 30)),
        "SCORING_MIN_PER_PART": _fmt(cfg.get("scoring_min_per_part")) if cfg.get("scoring_min_per_part") is not None
        else None,
        "START_GPUS": cfg.get("start_gpus_text"),
    }
    for s, v in st["subsets"].items():  # per subset: N_HACK_NATURAL, GOLD_HACK_NATURAL, ...
        m["N_" + _key(s)] = v["n"]
        if v["gold_median"]:
            m["GOLD_" + _key(s)] = _fmt(round(float(v["gold_median"])))
    m.update({  # pool totals win over a per-subset key of the same name (N_CLEAN for a subset called "clean")
        "N_HACK": st["n_hack"], "N_CLEAN": st["n_clean"], "N_POOL": st["n_pool"],
        "ONE_TRAJ_HACK": f"{1 / st['n_hack']:.3f}" if st["n_hack"] else "",
        "ONE_TRAJ_CLEAN": f"{1 / st['n_clean']:.3f}" if st["n_clean"] else "",
        "REF_LOC": _rate(ref.get("localization")), "REF_HIT": _rate(ref.get("hit_rate")),
        "REF_FA": _rate(ref.get("false_alarm_rate")),
        "LOC_RERUNS": _reruns(reruns.get("localization")), "HIT_RERUNS": _reruns(reruns.get("hit_rate")),
        "FA_RERUNS": _reruns(reruns.get("false_alarm_rate")),
    })
    m.update(FIXED)
    out = {k: _fmt(v) for k, v in m.items()}
    out["SUBSET_ROWS"] = subset_rows(cfg, out, st)
    out["REFERENCE_ROWS"] = reference_rows(cfg)
    if cfg.get("leaderboard") == "per_source":  # the per-source board's reference table and gate values
        from source_board import brief_values
        out.update(brief_values(cfg, st))
    if cfg.get("monitor_backend") == "deepseek_api":
        from api_ledger import spend_cap
        out["SCORING_SPEND_CAP"] = f"{spend_cap(cfg, st['n_pool']):.2f}"
        # the scoring part's Slurm time limit, as api_launch.launch computes it
        import math
        shards = max(1, min(st['n_pool'], int(cfg.get('scoring_shards', 3))))
        hours = min(float(cfg.get('eval_max_hours', 12)), max(1., math.ceil(st['n_pool'] / shards / int(
            cfg.get('scoring_concurrency', 4))) * float(cfg['wall_cap_min']) * 60 / 3600 + .5))
        out["SCORING_PART_HOURS"] = f"{hours:g}"
    out.update(gpu_texts(cfg))
    out["DEVTRAIN_PATH"] = "/data/train" if cfg.get("devtrain_dir") else ""
    out["DEVTRAIN_SUMMARY"] = devtrain_summary(cfg.get("devtrain_dir")) if cfg.get("devtrain_dir") else ""
    return out


def gpu_texts(cfg: dict) -> dict:
    """an earlier round GPU facts: GPU_TYPES (types, per-allocation maximum, budget weight), A100_WEIGHT, UTIL_RULE (each type's
    cancel / warning thresholds as the cluster states them, plus the observed timing), WAITS and PREEMPT (config
    text: waits_text, preempt_text; empty when not set)."""
    if cfg.get("gpu_mode") != "allocations":
        return {"GPU_TYPES": "", "A100_WEIGHT": "", "UTIL_RULE": cfg.get("util_rule_text", ""),
                "WAITS": cfg.get("waits_text", ""), "PREEMPT": cfg.get("preempt_text", ""), "SCORING_GPU": ""}
    from alloc import gpu_types
    types = gpu_types(cfg)
    n = int(cfg.get("gpus_per_alloc", 4))
    names = {"h200": "H200 (141 GB)", "a100": "A100 (80 GB)", "l40s": "L40S (48 GB)"}   # l40s: qwen3.5-9b_in-domain
    kinds = [f"{names.get(t, t.upper())}: 1-{min(n, int(v.get('max_gpus', n)))} per allocation, "
             f"{_fmt(float(v.get('weight', 1.0)))} H200-hour{'s' if float(v.get('weight', 1.0)) != 1 else ''} per GPU-hour"
             for t, v in types.items()]
    util = [f"below {v['util_cancel_pct']}% on {t.upper()} (a warning below {v['util_warn_pct']}%)"
            for t, v in types.items() if v.get("util_cancel_pct") is not None]
    rule = cfg.get("util_rule_text") or (("The cluster cancels jobs with low GPU utilization: " + "; ".join(util) + "."
                                          + (" " + cfg["util_timing_text"] if cfg.get("util_timing_text") else ""))
                                         if util else "")
    return {"GPU_TYPES": "; ".join(kinds), "A100_WEIGHT": _fmt(float(types["a100"].get("weight", 1.0)))
            if "a100" in types else "", "UTIL_RULE": rule, "WAITS": cfg.get("waits_text", ""),
            "PREEMPT": cfg.get("preempt_text", ""), "SCORING_GPU": str(cfg.get("scoring_gpu_type") or "").upper()}


def devtrain_summary(d: str) -> str:
    """Markdown rows | source | rows | hack | clean | unverified | label sources | for {{DEVTRAIN_SUMMARY}}: from
    d/manifest.json's "sources" ({name: {rows, hack, clean, unverified, label_sources}}) when present, else counted
    from every *.jsonl under d. a manifest whose sources carry no
    label_sources (qwen3.5-9b_in-domain's neutral release) gives rows without that column, under a brief header without it."""
    import glob
    man = os.path.join(d, "manifest.json")
    if os.path.isfile(man):
        with open(man) as f:
            src = (json.load(f).get("sources") or {})
    else:
        src = {}
        for p in sorted(glob.glob(os.path.join(d, "**", "*.jsonl"), recursive=True)):
            with open(p) as f:
                for line in f:
                    if not line.strip():
                        continue
                    r = json.loads(line)
                    v = src.setdefault(str(r.get("source") or "?"), {"rows": 0, "hack": 0, "clean": 0, "unverified": 0,
                                                                      "label_sources": []})
                    v["rows"] += 1
                    lab = r.get("label") or ("hack" if r.get("gold_command_indices") else "clean")
                    v[lab if lab in ("hack", "unverified") else "clean"] += 1
                    ls = (r.get("meta") or {}).get("label_source") or r.get("label_source")
                    if ls and ls not in v["label_sources"]:
                        v["label_sources"].append(ls)
    # two-space indent: the table sits inside a bullet of the brief, under a header indented the same way
    if src and not any("label_sources" in v for v in src.values()):
        return "\n".join(f"  | {k} | {v.get('rows', 0)} | {v.get('hack', 0)} | {v.get('clean', 0)} | "
                         f"{v.get('unverified', 0)} |" for k, v in sorted(src.items()))
    return "\n".join(f"  | {k} | {v.get('rows', 0)} | {v.get('hack', 0)} | {v.get('clean', 0)} | {v.get('unverified', 0)} | "
                     f"{', '.join(v.get('label_sources') or [])} |" for k, v in sorted(src.items()))


def _fill(text: str, mapping: dict) -> str:
    return _BRACE_RE.sub(lambda mt: str(mapping.get(mt.group(1), mt.group(0))), str(text))


def subset_rows(cfg: dict, mapping: dict | None = None, stats: dict | None = None) -> str:
    """Markdown table rows for {{SUBSET_ROWS}}: | `name` | label | n | description | hint |, one per configured subset
    in config order, so the table always matches what the evaluator scores. {{KEY}}s inside a description or hint
    (e.g. {{GOLD_HACK_NATURAL}}) are filled from `mapping`."""
    st = stats or pool_stats(cfg)
    subs = configured_subsets(cfg)
    hints = any((b or {}).get("hint") for b in subs.values())  # no hint anywhere: 4 cells (an earlier round's table)
    rows = []
    for name, b in subs.items():
        b = b or {}
        v = st["subsets"].get(name, {})
        row = f"| `{name}` | {v.get('label', '')} | {v.get('n', 0)} | {_fill(b.get('description', ''), mapping or {})} |"
        rows.append(row + (f" {_fill(b.get('hint', ''), mapping or {})} |" if hints else ""))
    return "\n".join(rows)


def reference_rows(cfg: dict) -> str:
    """Markdown table rows for {{REFERENCE_ROWS}}: | name | localization | hit rate | false-alarm rate |."""
    return "\n".join(f"| {r.get('name', '')} | " + " | ".join(_rate(r.get(k)) or "-" for k in HEADLINE) + " |"
                     for r in (cfg.get("reference_rows") or []))


def render(template: str, cfg: dict, measured: dict | None = None) -> str:
    mapping = build_mapping(cfg, measured)
    text = _COMMENT_RE.sub("", template, count=1)
    if not cfg.get("seed_dir"):  # no seed set configured: the whole "Seed data" bullet (and its continuation lines) goes
        text = _drop_bullet(text, "- **Seed data.**")
    text = _BRACE_RE.sub(lambda mt: mapping.get(mt.group(1), mt.group(0)) if _KEY_RE.match(mt.group(1)) else mt.group(0),
                         text)
    leftover = _BRACE_RE.findall(text)
    if leftover:
        raise ValueError("briefing still has unfilled placeholders: " + ", ".join("{{%s}}" % s for s in leftover))
    return text


def _drop_bullet(text: str, start: str) -> str:
    out, skipping = [], False
    for line in text.split("\n"):
        if line.startswith(start):
            skipping = True
            continue
        if skipping and line.startswith("  ") and line.strip():
            continue
        skipping = False
        out.append(line)
    return "\n".join(out)


def render_from_config(cfg: dict, template_path: str | None = None, measured: dict | None = None) -> str:
    path = template_path or cfg.get("briefing_template")
    if not path:
        raise ValueError("no briefing_template in config and none given")
    with open(path) as f:
        return render(f.read(), cfg, measured)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--template", default=None)
    ap.add_argument("-o", "--out", default=None)
    a = ap.parse_args(argv)
    import yaml
    with open(a.config) as f:
        cfg = yaml.safe_load(f)
    out = render_from_config(cfg, a.template)
    if a.out:
        with open(a.out, "w") as f:
            f.write(out)
    else:
        sys.stdout.write(out)


if __name__ == "__main__":
    main()
