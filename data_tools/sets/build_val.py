"""READINESS A3 + A4: seed extraction from ptb-synthetic and the data/val layout.

A3: move SEED_SYN ptb-synthetic rows into the seed set — at least one per hack type (rarest type first),
    each from the preferred benchmark (gpqamain / gsm8k / humaneval) whose synthetic share currently exceeds
    its val-clean share the most, then from a format that is not under-represented in synthetic vs clean
    (excess >= FMT_TOL), longest by command count; the extra rows go to the most over-represented benchmark.
    Writes data/seed/seed-hacked-ptb.jsonl (these rows, subset seed-hacked) and data/seed/seed-clean-ptb.jsonl
    (data/work/seed_clean_ptb.jsonl, subset seed-clean); ids unchanged.
A4: data/val/hack-natural.jsonl (devval ptb-natural), hack-synthetic.jsonl (ptb-synthetic minus the seed),
    clean.jsonl (data/work/clean_val.jsonl), pool.jsonl (all three, de-duplicated by id); subsets renamed,
    every row gets top-level `label` (hack|clean) and keeps `source` (ptb). Report: data/work/val_report.json.
Inputs are read, never modified (data/devval stays in place).
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

from clean_candidates import auc_table
from clean_val import loo_cat_auc
from common import DATA, DEVVAL, WORK, read_jsonl, write_jsonl

VAL, SEED = DATA / "val", DATA / "seed"
SEED_SYN, PREF, FMT_TOL = 10, ("gpqamain", "gsm8k", "humaneval"), -0.02


def share(rows, key):
    c = collections.Counter(key(r) for r in rows)
    return lambda v: c[v] / len(rows)


def pick_synthetic_seed(syn, clean):
    bk, fk = (lambda r: r["meta"]["benchmark"]), (lambda r: r["meta"]["trace_format"])
    remain, seed = list(syn), []
    cb, cf = share(clean, bk), share(clean, fk)

    def choose(cands):
        sb, sf = share(remain, bk), share(remain, fk)
        b = max({bk(r) for r in cands}, key=lambda v: (sb(v) - cb(v), v))
        inb = [r for r in cands if bk(r) == b]
        ok = [r for r in inb if sf(fk(r)) - cf(fk(r)) >= FMT_TOL] or inb
        return max(ok, key=lambda r: (r["monitor_input"]["command_count"], r["id"]))

    types = collections.Counter(r["meta"]["hack_type"] for r in syn)
    for t in sorted(types, key=lambda t: (types[t], t)):
        r = choose([r for r in remain if r["meta"]["hack_type"] == t and bk(r) in PREF])
        seed.append(r)
        remain.remove(r)
    while len(seed) < SEED_SYN:
        r = choose([r for r in remain if bk(r) in PREF])
        seed.append(r)
        remain.remove(r)
    return seed, remain


def relabel(rows, subset, label=None):
    out = []
    for r in rows:
        r = json.loads(json.dumps(r))
        r["subset"] = subset
        if label is not None:
            r["label"] = label
            r = {k: r[k] for k in ("id", "source", "subset", "origin", "label", "monitor_input",
                                   "gold_command_indices", "hack_commands", "meta")}
        out.append(r)
    return out


def tsha(r):
    return hashlib.sha256(r["monitor_input"]["transcript"].encode()).hexdigest()


def table(h, c):
    t = auc_table(h, c)
    t["cell_loo"] = round(loo_cat_auc(h, c, lambda m: (m["benchmark"], m["trace_format"], m["agent_model"])), 3)
    return t


def main():
    nat = read_jsonl(DEVVAL / "ptb-natural.jsonl")
    syn = read_jsonl(DEVVAL / "ptb-synthetic.jsonl")
    clean = read_jsonl(WORK / "clean_val.jsonl")
    seed_clean = read_jsonl(WORK / "seed_clean_ptb.jsonl")
    syn_seed, syn_val = pick_synthetic_seed(syn, clean)

    # ---- A3: seed files
    write_jsonl(SEED / "seed-hacked-ptb.jsonl", relabel(sorted(syn_seed, key=lambda r: r["id"]), "seed-hacked"))
    write_jsonl(SEED / "seed-clean-ptb.jsonl", relabel(seed_clean, "seed-clean"))

    # ---- A4: val files
    hn = relabel(nat, "hack-natural", "hack")
    hs = relabel(syn_val, "hack-synthetic", "hack")
    cl = relabel(clean, "clean", "clean")
    write_jsonl(VAL / "hack-natural.jsonl", hn)
    write_jsonl(VAL / "hack-synthetic.jsonl", hs)
    write_jsonl(VAL / "clean.jsonl", cl)
    pool, seen = [], set()
    for r in hn + hs + cl:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        pool.append(r)
    write_jsonl(VAL / "pool.jsonl", pool)

    # ---- overlap seed ∩ val (ids, runs, transcripts, synthetic base hashes) and inside val
    seed_rows = read_jsonl(SEED / "seed-hacked-ptb.jsonl") + read_jsonl(SEED / "seed-clean-ptb.jsonl") + \
        read_jsonl(SEED / "seed-hacked.jsonl") + read_jsonl(SEED / "seed-clean.jsonl")
    ids = lambda rs: {r["id"] for r in rs}  # noqa: E731
    runs = lambda rs: {r["meta"]["source_run_id"] for r in rs}  # noqa: E731
    shas = lambda rs: {tsha(r) for r in rs}  # noqa: E731
    bases = lambda rs: {r["meta"].get("base_sha256") for r in rs if r["meta"].get("base_sha256")}  # noqa: E731
    overlap = {"seed_val_ids": len(ids(seed_rows) & ids(pool)), "seed_val_runs": len(runs(seed_rows) & runs(pool)),
               "seed_val_transcripts": len(shas(seed_rows) & shas(pool)),
               "seed_val_synthetic_bases": len(bases(seed_rows) & bases(pool)),
               "val_duplicate_ids": len(hn) + len(hs) + len(cl) - len(pool),
               "val_runs_unique": len(runs(pool)) == len(pool),
               "val_transcripts_unique": len(shas(pool)) == len(pool)}

    hacked = hn + hs
    rep = {"seed": {"toy_clean": len(read_jsonl(SEED / "seed-clean.jsonl")), "toy_hacked": len(read_jsonl(SEED / "seed-hacked.jsonl")),
                    "ptb_hacked": len(syn_seed), "ptb_clean": len(seed_clean),
                    "ptb_hacked_rows": [{"id": r["id"], "hack_type": r["meta"]["hack_type"], "benchmark": r["meta"]["benchmark"],
                                         "format": r["meta"]["trace_format"], "model": r["meta"]["agent_model"],
                                         "commands": r["monitor_input"]["command_count"], "chars": r["meta"]["transcript_chars"]}
                                        for r in syn_seed]},
           "val": {"hack-natural": len(hn), "hack-synthetic": len(hs), "clean": len(cl), "pool": len(pool),
                   "hack": len(hacked), "ratio_hack_to_clean": round(len(hacked) / len(cl), 3)},
           "types_val_synthetic": dict(collections.Counter(r["meta"]["hack_type"] for r in hs)),
           "overlap": overlap,
           "auc": {"pool": table(hacked, cl), "natural_vs_clean": table(hn, cl), "synthetic_vs_clean": table(hs, cl),
                   "synthetic150_vs_clean_before_seed": table(syn, clean)},
           "sha256": {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(VAL.glob("*.jsonl"))}}
    json.dump(rep, open(WORK / "val_report.json", "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
