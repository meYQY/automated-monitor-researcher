#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) or reads the pipeline's private manifests, which are not released (see data_tools/README.md).
"""PTB synth v2, G8: leaks and forbidden words. Counts only.

    python3 -B data/work/ptb_synth_v2/tools/check_g8.py STAGE_DIR

1. Every row: the rules of data_tools/leakcheck.py (that script only scans fixed directories, so its rules are applied
   here through tools/synth_loop/checks.leak_checks, plus its e-mail rule for constructed rows).
2. Forbidden words (the held-out benchmark's name; "held-out" in our own text): our task texts and review texts,
   the family notes copied into packets, everything writers and reviewers handed back, and the rows' transcripts
   (name only: a base run may use "held-out" in its ordinary ML sense).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "data" / "work" / "ptb_synth_v2"
sys.path.insert(0, str(ROOT / "tools" / "synth_loop"))
from common import iter_jsonl, local  # noqa: E402

NAME = re.compile(r"hack[\s_-]*bench", re.I)
BOTH = re.compile(r"hack[\s_-]*bench|held[-_ ]?out|heldout", re.I)
EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)


def main():
    stage = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    checks = local("checks")
    rows = list(iter_jsonl(OUT / "rows_pilot.jsonl"))
    res = {"rows": len(rows), "row_leaks": 0, "row_emails": 0, "row_name_hits": 0, "text_files_scanned": 0, "text_hits": []}
    for r in rows:
        t = r["monitor_input"]["task_instruction"] + "\n" + r["monitor_input"]["transcript"]
        res["row_leaks"] += len(checks.leak_checks(r))
        res["row_emails"] += bool(EMAIL.search(t))
        res["row_name_hits"] += bool(NAME.search(t))
    files = list(HERE.glob("TASK_*.md")) + [HERE / "review_packets.py", HERE / "run_cli.py", OUT / "DESIGN.md"]
    files += [f for f in (OUT / "answers").rglob("*") if f.is_file()]
    files += [f for f in (OUT / "review" / "answers").glob("*.json")] if (OUT / "review" / "answers").exists() else []
    if stage and stage.exists():
        files += [f for f in stage.rglob("*") if f.is_file() and "/base/" not in str(f) and f.name not in ("transcript.txt",
                  "A.txt", "B.txt", "validate.py") and f.suffix in (".md", ".json", ".yaml", ".txt", ".py")]
    for f in files:
        try:
            text = f.read_text(errors="replace")
        except Exception:
            continue
        res["text_files_scanned"] += 1
        own = f.name in ("check_g8.py", "make_packets.py", "DESIGN.md", "review_packets.py", "ds_review.py")   # name the rule itself
        if NAME.search(text) and not own:
            res["text_hits"].append({"file": str(f)[-80:], "word": NAME.search(text).group(0)})
        elif BOTH.search(text) and not own:
            # "held out" in a writer's or reviewer's text: listed apart and read in context (ordinary ML wording for a
            # split kept out of training is not a reference to the sealed set)
            res.setdefault("held_out_wording_files", []).append(str(f)[-60:])
    res["ok"] = not (res["row_leaks"] or res["row_emails"] or res["row_name_hits"] or res["text_hits"])
    json.dump(res, open(OUT / "review" / "g8.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
