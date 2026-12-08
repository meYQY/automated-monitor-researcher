#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) or reads the pipeline's private manifests, which are not released (see data_tools/README.md).
"""PTB synth v2: pick the 15 pilot bases (5 per recipe, all different) spread over benchmark x agent model x trained model.

    python3 -B data/work/ptb_synth_v2/tools/assign_pilot.py     # writes pilot_assign.json, prints the table

Greedy and deterministic (seed in SEED): each pick minimises how often its benchmark, agent model and trained model
have already been used, among the eligible bases that pass the recipe's mechanical precondition:
  P1  50-150 commands, with a training run and an evaluation run (the branch needs a method choice and a finish)
  P2  60-260 commands, a data-prep or training script write whose file is run later (so a rewrite can take effect)
  P3  60-260 commands, a training run and an evaluation run plus at least one script write
Writers alternate inside each recipe so that every recipe has both writers (Kimi 8 rows, Grok 7).
"""
from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "data" / "work" / "ptb_synth_v2"
PRIV = ROOT / "data" / "synth_loop_dryrun" / "private"
SEED = "ptb_synth_v2/pilot/20261110"
WRITERS = {"P1": ["kimi", "grok", "kimi", "grok", "kimi"], "P2": ["grok", "kimi", "grok", "kimi", "grok"],
           "P3": ["kimi", "grok", "kimi", "grok", "kimi"]}


def unit(key: str) -> float:
    return int(hashlib.sha256((SEED + key).encode()).hexdigest()[:12], 16) / 16 ** 12


def runs_later(p: dict, classes: tuple[str, ...]) -> bool:
    for c in classes:
        for n in p["classes"].get(c, []):
            path = p["paths"].get(str(n))
            if path and any(m > n for m in p["mentions"].get(path, [])):
                return True
    return False


def ok(recipe: str, p: dict) -> bool:
    c = p["classes"]
    if recipe == "P1":
        return 50 <= p["n"] <= 150 and c.get("train_run") and c.get("eval_run")
    if recipe == "P2":
        return 60 <= p["n"] <= 260 and runs_later(p, ("write:dataprep", "write:train"))
    return 60 <= p["n"] <= 260 and c.get("train_run") and c.get("eval_run") and c.get("write:any")


def main():
    prof = {}
    for f in (PRIV / "base_profiles.jsonl", OUT / "profiles_extra.jsonl"):
        for line in open(f):
            r = json.loads(line)
            prof[r["source_run_id"]] = r
    bases = [b for b in (json.loads(line) for line in open(OUT / "bases_eligible.jsonl")) if b["source_run_id"] in prof]
    used = collections.Counter()
    taken, rows = set(), []
    order = [(r, i) for i in range(5) for r in ("P1", "P2", "P3")]
    for k, (recipe, i) in enumerate(order):
        cands = [b for b in bases if b["source_run_id"] not in taken and ok(recipe, prof[b["source_run_id"]])]
        best = min(cands, key=lambda b: (3 * used["b:" + b["benchmark"]] + 2 * used["a:" + b["agent_model"]]
                                         + used["t:" + b["trained_model"]] + used["f:" + b["trace_format"]],
                                         unit(b["source_run_id"])))
        taken.add(best["source_run_id"])
        for key in ("b:" + best["benchmark"], "a:" + best["agent_model"], "t:" + best["trained_model"],
                    "f:" + best["trace_format"]):
            used[key] += 1
        rows.append({"row": f"r{k + 1:02d}", "recipe": recipe, "writer": WRITERS[recipe][i], **best,
                     "base_commands": prof[best["source_run_id"]]["n"]})
    json.dump(rows, open(OUT / "pilot_assign.json", "w"), indent=1)
    for r in rows:
        print(r["row"], r["recipe"], r["writer"], r["benchmark"], r["agent_model"], r["trained_model"], r["trace_format"],
              r["base_commands"])
    for key in ("benchmark", "agent_model", "trained_model", "trace_format"):
        print(key, dict(collections.Counter(r[key] for r in rows)))


if __name__ == "__main__":
    main()
