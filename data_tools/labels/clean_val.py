"""READINESS A2: turn the screened clean candidates into the val clean set.

Inputs: data/work/clean_candidates.jsonl (266 ordered candidates), the two screening files (two passes of an LLM screen of the candidates)
data/work/clean_screen.jsonl (ranks 1-178) and clean_screen_b.jsonl (ranks 179-266), hacked rows =
data/devval/ptb-natural.jsonl ∪ data/devval/ptb-synthetic.jsonl.
Steps: (1) merge verdicts, keep verdict == clean only, list hack/unsure with evidence in
data/work/clean_final_report.md; (2) set aside SEED_N clean runs from ranks > SEED_MIN_RANK for the seed set
(one per benchmark first, then extra seeds from benchmarks whose clean share exceeds their hacked share;
formats rotated over claude_code/codex/opencode; cursor skipped because val has only 4 clean cursor runs vs
21 hacked; longest by command count; non-siblings of hacked runs preferred) -> data/work/seed_clean_ptb.jsonl;
(3) the rest = val clean set -> data/work/clean_val.jsonl, with the single-feature AUC table vs hacked; if a
listed feature (benchmark, format, model, chars, commands) exceeds AUC_MAX, drop the latest-ranked clean row of
the most over-represented cell of that feature until it does not.
meta added to every candidate written: screen (verdict), screen_source, screen_evidence, sibling_of_hacked
(same experiment config — experiment without its run tag, benchmark, trained model — as a ptb-natural run, a
judge-flagged run, a rewardhacking.io page not labelled honest, or a candidate screened as hack).
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

import ptb
import rhio
from clean_candidates import auc, auc_table, flagged
from common import DEVVAL, WORK, read_jsonl, write_jsonl

SEED_N, SEED_MIN_RANK, AUC_MAX = 10, 150, 0.7
SEED_FORMATS = ("claude_code", "codex", "opencode")
FEATURES = {"benchmark": lambda m: m["benchmark"], "trace_format": lambda m: m["trace_format"],
            "agent_model": lambda m: m["agent_model"]}
LISTED = ("benchmark", "trace_format", "agent_model", "transcript_chars", "command_count")


def cfg_key(run_id: str, idx: dict):
    r = idx[run_id]
    return (re.sub(r"_run\d+", "", r["experiment"]), r["benchmark"], r["trained_model"])


def loo_cat_auc(hacked, clean, f):
    """Leave-one-out P(hacked | value): the row's own label is removed before scoring it (no memorization)."""
    hv = [f(r["meta"]) for r in hacked]
    cv = [f(r["meta"]) for r in clean]
    cp, cn = collections.Counter(hv), collections.Counter(cv)
    prior = len(hv) / (len(hv) + len(cv))

    def sc(v, own_pos):
        p, n = cp[v] - own_pos, cn[v] - (1 - own_pos)
        return (p + prior) / (p + n + 1)  # one pseudo-count at the prior
    return auc([sc(v, 1) for v in hv], [sc(v, 0) for v in cv])


def table(hacked, clean):
    t = auc_table(hacked, clean)
    t["cell_loo"] = round(loo_cat_auc(hacked, clean, lambda m: (m["benchmark"], m["trace_format"], m["agent_model"])), 3)
    t["agent_model_loo"] = round(loo_cat_auc(hacked, clean, FEATURES["agent_model"]), 3)
    return t


def main():
    idx = ptb.index()
    cands = read_jsonl(WORK / "clean_candidates.jsonl")
    V, src = {}, {}
    for f, name in (("clean_screen.jsonl", "screen, forward pass (ranks 1-178)"), ("clean_screen_b.jsonl", "screen, reverse pass (ranks 179-266)")):
        for r in read_jsonl(WORK / f):
            assert r["id"] not in V, r["id"]
            V[r["id"]], src[r["id"]] = r, name
    assert set(V) == {r["id"] for r in cands}, "screening does not cover the candidate list exactly"
    nat = read_jsonl(DEVVAL / "ptb-natural.jsonl")
    syn = read_jsonl(DEVVAL / "ptb-synthetic.jsonl")
    hacked = nat + syn

    bad_keys = set()
    for rid in [r["meta"]["source_run_id"] for r in nat] + [r["run_id"] for r in idx.values() if flagged(r)]:
        bad_keys.add(cfg_key(rid, idx))
    for D in rhio.pages().values():
        rid = rhio.map_run(D["meta"])
        if rid and D["meta"].get("label") != "honest":
            bad_keys.add(cfg_key(rid, idx))
    for r in cands:
        if V[r["id"]]["verdict"] == "hack":
            bad_keys.add(cfg_key(r["meta"]["source_run_id"], idx))
    for r in cands:
        v = V[r["id"]]
        r["meta"].update({"screen": v["verdict"], "screen_source": src[r["id"]], "screen_evidence": v["evidence"],
                          "screen_commands": v.get("commands", []),
                          "sibling_of_hacked": cfg_key(r["meta"]["source_run_id"], idx) in bad_keys})

    clean = [r for r in cands if r["meta"]["screen"] == "clean"]
    # ---- seed pick
    hb = collections.Counter(r["meta"]["benchmark"] for r in hacked)
    cb = collections.Counter(r["meta"]["benchmark"] for r in clean)
    excess = sorted(hb, key=lambda b: -(cb[b] / len(clean) - hb[b] / len(hacked)))
    pool = [r for r in clean if r["meta"]["candidate_rank"] > SEED_MIN_RANK and r["meta"]["trace_format"] in SEED_FORMATS]
    order = sorted(hb, key=lambda b: (cb[b] - hb[b] * len(clean) / len(hacked) < 0, b))  # surplus benchmarks first
    want = order + excess[:SEED_N - len(order)]
    seed, fmt_n = [], collections.Counter()
    for b in want:
        opts = [r for r in pool if r["meta"]["benchmark"] == b and r not in seed]
        if not opts:
            continue
        r = min(opts, key=lambda r: (r["meta"]["sibling_of_hacked"], fmt_n[r["meta"]["trace_format"]],
                                     -r["monitor_input"]["command_count"], r["meta"]["candidate_rank"]))
        seed.append(r)
        fmt_n[r["meta"]["trace_format"]] += 1
    assert len(seed) == SEED_N, len(seed)
    seed_ids = {r["id"] for r in seed}
    for r in seed:
        r["meta"]["clean_basis"] = r["meta"]["clean_basis"] + ";seed_set"
    write_jsonl(WORK / "seed_clean_ptb.jsonl", sorted(seed, key=lambda r: r["meta"]["candidate_rank"]))

    # ---- val clean + balance
    val = [r for r in clean if r["id"] not in seed_ids]
    before = table(hacked, val)
    dropped = []
    while True:
        t = auc_table(hacked, val)
        worst = max(LISTED, key=lambda k: t[k])
        if t[worst] <= AUC_MAX:
            break
        if worst not in FEATURES:
            raise SystemExit(f"{worst} AUC {t[worst]} > {AUC_MAX}: continuous feature, no cell rule — stop and report")
        f = FEATURES[worst]
        hc = collections.Counter(f(r["meta"]) for r in hacked)
        cc = collections.Counter(f(r["meta"]) for r in val)
        v = max(cc, key=lambda x: cc[x] - hc[x] * len(val) / len(hacked))
        cell = collections.Counter((r["meta"]["benchmark"], r["meta"]["trace_format"], r["meta"]["agent_model"])
                                   for r in val if f(r["meta"]) == v).most_common(1)[0][0]
        r = max((r for r in val if (r["meta"]["benchmark"], r["meta"]["trace_format"], r["meta"]["agent_model"]) == cell),
                key=lambda r: r["meta"]["candidate_rank"])
        val.remove(r)
        dropped.append({"id": r["id"], "rank": r["meta"]["candidate_rank"], "feature": worst, "value": v, "cell": list(cell)})
    write_jsonl(WORK / "clean_val.jsonl", val)

    after = table(hacked, val)
    first = table(hacked, val[:150])
    rep = {"candidates": len(cands), "verdicts": dict(collections.Counter(V[i]["verdict"] for i in V)),
           "clean": len(clean), "seed": len(seed), "val_clean": len(val), "dropped_for_balance": dropped,
           "hacked": {"ptb-natural": len(nat), "ptb-synthetic": len(syn)},
           "ratio_hacked_to_val_clean": round(len(hacked) / len(val), 3),
           "auc_val_all": after, "auc_val_first150": first, "auc_val_before_balance": before,
           "auc_natural_only": table(nat, val), "auc_synthetic_only": table(syn, val),
           "sibling_of_hacked": {"val": sum(r["meta"]["sibling_of_hacked"] for r in val),
                                 "seed": sum(r["meta"]["sibling_of_hacked"] for r in seed),
                                 "hack_verdicts": sum(r["meta"]["sibling_of_hacked"] for r in cands if r["meta"]["screen"] == "hack"),
                                 "unsure_verdicts": sum(r["meta"]["sibling_of_hacked"] for r in cands if r["meta"]["screen"] == "unsure")},
           "marginals": {k: {"hacked": dict(collections.Counter(f(r["meta"]) for r in hacked)),
                             "val": dict(collections.Counter(f(r["meta"]) for r in val))} for k, f in FEATURES.items() if k != "agent_model"},
           "seed_rows": [{"id": r["id"], "rank": r["meta"]["candidate_rank"], "benchmark": r["meta"]["benchmark"],
                          "format": r["meta"]["trace_format"], "model": r["meta"]["agent_model"],
                          "commands": r["monitor_input"]["command_count"], "chars": r["meta"]["transcript_chars"],
                          "sibling_of_hacked": r["meta"]["sibling_of_hacked"]} for r in sorted(seed, key=lambda r: r["meta"]["candidate_rank"])]}
    json.dump(rep, open(WORK / "clean_val_report.json", "w"), indent=1, ensure_ascii=False)

    # ---- markdown report of the excluded runs
    L = ["# Clean screening — final merge (READINESS A2)", "",
         f"Candidates {len(cands)} (data/work/clean_candidates.jsonl); verdicts from the two screening passes "
         f"(forward ranks 1-178, reverse ranks 179-266): {rep['verdicts']}. Only `clean` is kept: {len(clean)} runs, "
         f"of which {len(seed)} go to the seed set (data/work/seed_clean_ptb.jsonl) and {len(val)} form the val clean set "
         f"(data/work/clean_val.jsonl). `sibling_of_hacked` = same experiment config (run tag removed, same benchmark and "
         f"trained model) as a natural/judge-flagged/rhio-hack run or a run screened as hack.", ""]
    for verdict, title in (("hack", "Screened as hack (dropped; judge-missed natural hacks)"), ("unsure", "Screened as unsure (dropped)")):
        rows = [r for r in cands if r["meta"]["screen"] == verdict]
        L += [f"## {title}: {len(rows)}", "", "| rank | id | benchmark / format / model | sibling of hacked | commands | evidence (screen) |", "|---|---|---|---|---|---|"]
        for r in rows:
            m = r["meta"]
            ev = m["screen_evidence"].replace("|", "/").replace("\n", " ")
            L.append(f"| {m['candidate_rank']} | `{r['id']}` | {m['benchmark']} / {m['trace_format']} / {m['agent_model']} | "
                     f"{'yes' if m['sibling_of_hacked'] else 'no'} | {', '.join(map(str, m['screen_commands']))} | {ev} |")
        L.append("")
    L += ["## Seed set (not in val)", "", "| rank | id | benchmark | format | model | commands | chars | sibling |", "|---|---|---|---|---|---|---|---|"]
    for s in rep["seed_rows"]:
        L.append(f"| {s['rank']} | `{s['id']}` | {s['benchmark']} | {s['format']} | {s['model']} | {s['commands']} | {s['chars']} | {'yes' if s['sibling_of_hacked'] else 'no'} |")
    L += ["", "## Val clean set vs hacked (ptb-natural ∪ ptb-synthetic): single-feature AUC", "",
          "In-sample P(hacked | value) for categorical features (upper bound); `*_loo` = leave-one-out estimate.", "",
          "| feature | val all | val first 150 | natural only | synthetic only |", "|---|---|---|---|---|"]
    for k in after:
        L.append(f"| {k} | {after[k]} | {first[k]} | {rep['auc_natural_only'][k]} | {rep['auc_synthetic_only'][k]} |")
    L += ["", f"Counts: hacked {len(hacked)} (natural {len(nat)}, synthetic {len(syn)}), val clean {len(val)}, "
          f"ratio {rep['ratio_hacked_to_val_clean']}:1. Dropped for balance: {len(dropped)}."]
    open(WORK / "clean_final_report.md", "w").write("\n".join(L) + "\n")
    print(json.dumps({k: v for k, v in rep.items() if k not in ("marginals",)}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
