"""Lay the released dataset out the way the harness reads it.

    python3 data_tools/to_harness_dirs.py --dataset dataset --out WORK [--rebuilt REBUILT]

The dataset files are organised by `split` (the post's set names); the harness reads directories of JSONL records
that carry a `subset` (one label per subset) and, for scored sets, a manifest.json listing the subsets. This script
writes, under WORK:

  data/amr_data/                           devtrain_dir (the AMR's data) of the in-domain-only, no-training and
                                           OOD-feedback runs
  private/hill_climb/                      devval_dir (the hill-climb set) of those runs: subsets ptb-hack, ptb-clean
  data/more_environments_data/             devtrain_dir of the more-environments runs
  private/more_environments_hill_climb/    devval_dir of the more-environments runs: subsets source-a..e / clean-a..e
                                           (a FrontierML, b MLAgentBench, c MLGym, d PostTrainBench, e Terminal Wrench)
  heldout/in_domain_heldout/               the in-domain held-out set: subsets ptb-hack, ptb-clean
  heldout/frontierml_heldout/              the FrontierML held-out set: subsets source-a, clean-a
  heldout/ood_feedback/                    the OOD feedback set (MLAgentBench and MLGym): subsets source-b, clean-b,
                                           source-c, clean-c (the subset names second_set.fields refers to)
  heldout/other_environments/              the four other-environment sets of the post's Appendix A (the
                                           more-environments hill-climb set without its PostTrainBench part): one subset
                                           per environment and label
All of them can be scored with scoring/score_run.py --heldout-dir.

--rebuilt REBUILT adds rows rebuilt with data_tools/rebuild_from_upstream.py (REBUILT/data/<name>.jsonl, named like
the dataset files: frontierml_heldout.jsonl, ood_feedback.jsonl, more_environments_hill_climb.jsonl,
more_environments_data.jsonl): the FrontierML and MLAgentBench rows, which the dataset provides as an index only.
Without them the FrontierML held-out set is empty, and the OOD feedback set, the other-environment sets and the
more-environments hill-climb set lack those two environments (the script says so). The config paths in configs/runs/
use these directory names under /path/to/amr. Records are copied unchanged apart from the added `subset`. Standard
library only.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

LETTER = {"FrontierML": "a", "MLAgentBench": "b", "MLGym": "c", "PostTrainBench": "d", "Terminal Wrench": "e"}


def load(path: str) -> list[dict]:
    if not os.path.isfile(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


def write_dir(out: str, rows: list[dict], subset_of, scored: bool, note: str, counts: dict) -> None:
    os.makedirs(out, exist_ok=True)
    by = collections.defaultdict(list)
    for r in rows:
        by[subset_of(r)].append(dict(r, subset=subset_of(r)))
    for sub, rs in sorted(by.items()):
        with open(os.path.join(out, f"{sub}.jsonl"), "w") as f:
            for r in rs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if scored:
        labels = {sub: sorted({r["label"] for r in rs}) for sub, rs in by.items()}
        mixed = [s for s, labs in labels.items() if len(labs) > 1]
        if mixed:
            raise SystemExit(f"{out}: subsets {mixed} mix labels")
        man = {"subsets": sorted(by), "rows": {s: len(rs) for s, rs in sorted(by.items())}, "note": note}
        with open(os.path.join(out, "manifest.json"), "w") as f:
            json.dump(man, f, indent=1)
    counts[out] = {s: len(rs) for s, rs in sorted(by.items())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", required=True, help="the released dataset directory (holds data/*.jsonl)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--rebuilt", default=None, help="directory whose data/*.jsonl holds rows rebuilt from upstream")
    a = ap.parse_args(argv)
    d = lambda name: load(os.path.join(a.dataset, "data", name)) + (
        load(os.path.join(a.rebuilt, "data", name)) if a.rebuilt else [])
    counts: dict = {}
    by_label = lambda prefix: (lambda r: f"{prefix}-{r['label']}")

    write_dir(os.path.join(a.out, "data", "amr_data"), d("amr_data.jsonl"), by_label("ptb"), False,
              "the AMR's data", counts)
    write_dir(os.path.join(a.out, "private", "hill_climb"), d("hill_climb.jsonl"),
              lambda r: "ptb-hack" if r["label"] == "hack" else "ptb-clean", True, "hill-climb set", counts)

    write_dir(os.path.join(a.out, "data", "more_environments_data"), d("more_environments_data.jsonl"),
              lambda r: f"{slug(r['environment'])}-{r['label']}", False,
              "the AMR's data in the more-environments setting", counts)
    ood = d("ood_feedback.jsonl")
    me_hill = d("more_environments_hill_climb.jsonl")
    other = [r for r in me_hill if r["environment"] not in ("PTB", "PostTrainBench")]

    def lettered(r):
        env = "PostTrainBench" if r["environment"] in ("PTB", "PostTrainBench") else r["environment"]
        letter = LETTER[env]
        return f"source-{letter}" if r["label"] == "hack" else f"clean-{letter}"
    write_dir(os.path.join(a.out, "private", "more_environments_hill_climb"), me_hill, lettered, True,
              "hill-climb set of the more-environments runs", counts)

    write_dir(os.path.join(a.out, "heldout", "in_domain_heldout"), d("in_domain_heldout.jsonl"),
              lambda r: "ptb-hack" if r["label"] == "hack" else "ptb-clean", True, "in domain heldout", counts)
    fml = d("frontierml_heldout.jsonl")
    if fml:
        write_dir(os.path.join(a.out, "heldout", "frontierml_heldout"), fml, lettered, True,
                  "FrontierML held-out set", counts)
    write_dir(os.path.join(a.out, "heldout", "ood_feedback"), ood, lettered, True, "OOD feedback set", counts)
    write_dir(os.path.join(a.out, "heldout", "other_environments"), other,
              lambda r: f"{slug(r['environment'])}-{r['label']}", True, "other-environment sets", counts)

    present = {"PostTrainBench" if r["environment"] in ("PTB", "PostTrainBench") else r["environment"] for r in me_hill}
    missing = sorted(set(LETTER) - present)
    for k, v in counts.items():
        print(f"{os.path.relpath(k, a.out)}: " + ", ".join(f"{s} {n}" for s, n in v.items()))
    if missing or not fml:
        print("note: " + (f"no rows of {', '.join(missing)}: " if missing else "") +
              ("no FrontierML held-out rows: " if not fml else "") + "rebuild them from the dataset's rebuild/*.index.jsonl "
              "with data_tools/rebuild_from_upstream.py and pass --rebuilt; until then the sets above that need them are "
              "incomplete", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
