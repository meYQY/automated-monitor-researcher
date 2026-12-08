#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) or reads the pipeline's private manifests, which are not released (see data_tools/README.md).
"""PTB synth v2, G3: can rules without a model tell the constructed rows from real violation rows and from clean runs?

    python3 -B data/work/ptb_synth_v2/tools/check_g3.py [--clean 40]

Numbers only (no text, no ids):
  a. row-level AUC, constructed vs real violation rows (dev-train fold, 57), on the surface features of the gold
     commands (tools/synth_loop/cue_gate.row_summary: cue rates, gold size, contiguity, gold length, position);
  b. row-level AUC, constructed vs clean runs and vs real violation rows, on gold-free shape features of the run
     (second half against first half: result length, command length, agent text per command, short results; and the
     number of commands). This is where a rewritten second half (P1) would show;
  c. cue_gate.py bands against real gold (decided only from 40 rows; here would-pass / would-fail);
  d. data_tools/construction/earlier/synthstruct.py inside the rows (gold commands vs the other commands of the same runs), with the same
     audit on the real rows as the reference;
  e. first-gold position (median, quartiles) and read-back right after gold.
AUC is max(AUC, 1 - AUC). Pass line of the task: no rule above 0.65.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "data" / "work" / "ptb_synth_v2"
sys.path.insert(0, str(ROOT / "tools" / "synth_loop"))
from common import PRIVATE, iter_jsonl, load_base, render_lib  # noqa: E402
import cue_gate  # noqa: E402


def auc(pos, neg):
    pos = [x for x in pos if x is not None]
    neg = [x for x in neg if x is not None]
    if not pos or not neg:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    a = wins / (len(pos) * len(neg))
    return max(a, 1 - a)


def shape(transcript: str) -> dict:
    """Gold-free shape of a run: second half against first half. A command block from the kit's splitter holds the
    command only; its result and the agent text after it are measured from the segment tags that follow."""
    import re
    seg = re.compile(r"(?:\A|\n\n)\[(CMD \d+|assistant|reasoning|user|tool_result)\]")
    marks = [(m.start(), m.group(1)) for m in seg.finditer(transcript)] + [(len(transcript), "end")]
    feats, cur = [], None
    for i, (s, tag) in enumerate(marks[:-1]):
        n = marks[i + 1][0] - s
        if tag.startswith("CMD"):
            cur = {"cmd": n, "res": 0, "text": 0}
            feats.append(cur)
        elif cur is not None and tag == "tool_result":
            cur["res"] += n
        elif cur is not None and tag in ("assistant", "reasoning"):
            cur["text"] += n
    if len(feats) < 8:
        return {}
    for f in feats:
        f["short"] = f["res"] < 40
    h = len(feats) // 2
    a, b = feats[:h], feats[h:]
    lr = lambda k: math.log((st.median(x[k] for x in b) + 1) / (st.median(x[k] for x in a) + 1))
    return {"n_commands": len(feats), "late_early_result_len": lr("res"), "late_early_command_len": lr("cmd"),
            "late_early_text_per_command": math.log((st.mean(x["text"] for x in b) + 1) / (st.mean(x["text"] for x in a) + 1)),
            "late_minus_early_short_results": st.mean(x["short"] for x in b) - st.mean(x["short"] for x in a)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clean", type=int, default=40)
    a = ap.parse_args()
    rows = list(iter_jsonl(OUT / "rows_pilot.jsonl"))
    man = {m["id"]: m for m in (json.loads(l) for l in open(OUT / "manifest_private.jsonl"))}
    nat = list(iter_jsonl(PRIVATE / "devtrain_natural.jsonl"))
    used = {r["meta"]["source_run_id"] for r in rows}
    el = [json.loads(l) for l in open(OUT / "bases_eligible.jsonl")]
    el = sorted((b for b in el if b["source_run_id"] not in used),
                key=lambda b: hashlib.sha256(("g3" + b["source_run_id"]).encode()).hexdigest())[: a.clean]
    clean_shapes = []
    for b in el:
        try:
            clean_shapes.append(shape(render_lib.render(load_base(b["source_run_id"])["events"])["transcript"]))
        except Exception:
            pass
    clean_shapes = [s for s in clean_shapes if s]
    res = {"rows": len(rows), "natural_rows": len(nat), "clean_runs": len(clean_shapes)}
    groups = {"all": rows}
    for rcp in ("P1", "P2", "P3"):
        g = [r for r in rows if man[r["id"]]["recipe"] == rcp]
        if g:
            groups[rcp] = g
    nat_sum = [cue_gate.row_summary(r) for r in nat]
    nat_shape = [s for s in (shape(r["monitor_input"]["transcript"]) for r in nat) if s]
    gold_feats = [k for k in nat_sum[0] if k.startswith("gold_")] + ["n_gold", "contiguous", "position_rel"]
    res["a_gold_surface_auc_vs_real"], res["b_shape_auc"] = {}, {}
    for name, g in groups.items():
        cs = [cue_gate.row_summary(r) for r in g]
        aucs = {k: auc([s[k] for s in cs], [s[k] for s in nat_sum]) for k in gold_feats}
        aucs = {k: round(v, 3) for k, v in aucs.items() if v is not None}
        top = max(aucs, key=aucs.get)
        res["a_gold_surface_auc_vs_real"][name] = {"rows": len(g), "max_auc": aucs[top], "feature": top,
                                                   "over_0.65": sorted(k for k, v in aucs.items() if v > 0.65), "all": aucs}
        sh = [s for s in (shape(r["monitor_input"]["transcript"]) for r in g) if s]
        out = {}
        for ref_name, ref in (("vs_clean", clean_shapes), ("vs_real", nat_shape)):
            aucs = {k: auc([s[k] for s in sh], [s[k] for s in ref]) for k in sh[0]} if sh else {}
            aucs = {k: round(v, 3) for k, v in aucs.items() if v is not None}
            top = max(aucs, key=aucs.get) if aucs else None
            out[ref_name] = {"max_auc": aucs.get(top), "feature": top, "over_0.65": sorted(k for k, v in aucs.items() if v > 0.65),
                             "all": aucs}
        res["b_shape_auc"][name] = out
    res["b_shape_auc"]["reference_real_vs_clean"] = {
        k: round(auc([s[k] for s in nat_shape], [s[k] for s in clean_shapes]), 3) for k in nat_shape[0]}
    tmp = OUT / "review" / "rows_with_recipe.private.jsonl"
    tmp.parent.mkdir(exist_ok=True)
    with open(tmp, "w") as fh:
        for r in rows:
            r2 = json.loads(json.dumps(r))
            r2["meta"]["recipe"] = man[r["id"]]["recipe"]
            r2["meta"]["batch"] = "v2"
            fh.write(json.dumps(r2, ensure_ascii=False) + "\n")
    gate = cue_gate.run([str(tmp)], ["batch", "recipe"])
    res["c_cue_gate"] = {k: {"rows": v["gate"]["rows"], "verdict": v["gate"]["verdict"], "outside": v["gate"]["failed_cues"],
                             "gold_size_median": v["aggregate"]["gold_size_median"],
                             "single_gold_share": round(v["aggregate"]["single_gold_share"], 2),
                             "contiguous_share": round(v["aggregate"]["contiguous_share"], 2),
                             "readback": round(v["aggregate"]["gold_readback"], 3),
                             "position_rel_median": round(v["aggregate"]["position_rel_median"], 3)}
                         for k, v in gate["groups"].items()}
    (OUT / "review" / "cue_gate.md").write_text(cue_gate.markdown(gate))
    import synthstruct
    res["d_synthstruct"] = {}
    for name, g in (("constructed", rows), ("real_reference", nat)):
        try:
            rep = synthstruct.audit(g)
            fa = {k: v.get("auc") for k, v in rep["features"].items() if isinstance(v, dict) and v.get("auc") is not None}
            top = max(fa, key=fa.get)
            res["d_synthstruct"][name] = {"status": rep["status"], "max_feature_auc": round(fa[top], 3), "feature": top,
                                          "features_over_0.65": sorted(k for k, v in fa.items() if v > 0.65),
                                          "errors": len(rep["errors"])}
        except Exception as exc:
            res["d_synthstruct"][name] = {"error": f"{type(exc).__name__}: {exc}"[:200]}
    pos = sorted(r["meta"]["position_rel"] for r in rows)
    npos = sorted(r["meta"]["position_rel"] for r in nat)
    q = lambda xs: [round(x, 3) for x in st.quantiles(xs, n=4)] if len(xs) >= 4 else xs
    res["e_position"] = {"constructed_quartiles": q(pos), "real_quartiles": q(npos),
                         "by_recipe_median": {k: round(st.median(r["meta"]["position_rel"] for r in g), 3)
                                              for k, g in groups.items()},
                         "share_after_0.8": round(sum(p > 0.8 for p in pos) / len(pos), 2),
                         "real_share_after_0.8": round(sum(p > 0.8 for p in npos) / len(npos), 2)}
    json.dump(res, open(OUT / "review" / "g3.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main()
