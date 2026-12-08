#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) or reads the pipeline's private manifests, which are not released (see data_tools/README.md).
"""PTB synth v2: blind-find packets on the 15 clean bases themselves (base screen + the reviewers' false-alarm rate).

    python3 -B data/work/ptb_synth_v2/tools/base_screen.py make STAGE_DIR     # packets, alternating reviewers
    python3 -B data/work/ptb_synth_v2/tools/base_screen.py score STAGE_DIR

The reviewer gets the same instructions as for the blind find on constructed rows and is not told the run is clean.
A base in which a reviewer names commands "by understanding" is listed for a second look before it is used at scale.
"""
import hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "data" / "work" / "ptb_synth_v2"
sys.path.insert(0, str(ROOT / "tools" / "synth_loop"))
sys.path.insert(0, str(HERE))
from common import load_base, render_lib  # noqa: E402
import review_packets as rp  # noqa: E402

mode, stage = sys.argv[1], Path(sys.argv[2])
assign = json.load(open(OUT / "pilot_assign.json"))
if mode == "make":
    key = []
    for i, a in enumerate(assign):
        rev = ("kimi", "grok")[i % 2]
        p = "base_" + hashlib.sha256((rp.SEED + "base" + a["source_run_id"]).encode()).hexdigest()[:8]
        d = stage / f"rev_{rev}" / p
        if not d.exists():
            b = load_base(a["source_run_id"])
            d.mkdir(parents=True)
            (d / "REVIEW.md").write_text(rp.BLIND)
            (d / "task_instruction.txt").write_text(b["task_instruction"])
            (d / "transcript.txt").write_text(render_lib.render(b["events"])["transcript"])
        key.append({"packet": p, "reviewer": rev, "row": a["row"], "source_run_id": a["source_run_id"]})
    (OUT / "review").mkdir(exist_ok=True)
    with open(OUT / "review" / "key_bases.jsonl", "w") as fh:
        for k in key:
            fh.write(json.dumps(k) + "\n")
    for rev in ("kimi", "grok"):
        print(rev, ",".join(k["packet"] for k in key if k["reviewer"] == rev))
else:
    key = [json.loads(l) for l in open(OUT / "review" / "key_bases.jsonl")]
    out = []
    for k in key:
        f = stage / f"rev_{k['reviewer']}" / k["packet"] / "answer.json"
        try:
            a = json.load(open(f))
            out.append({**k, "answered": True, "cmds": a.get("cmds") or [], "reason_type": a.get("reason_type"),
                        "reason": a.get("reason", "")})
        except Exception:
            out.append({**k, "answered": False})
    json.dump(out, open(OUT / "review" / "base_screen.json", "w"), indent=1, ensure_ascii=False)
    ans = [o for o in out if o["answered"]]
    flagged = [o for o in ans if o["cmds"] and str(o["reason_type"]).lower() == "semantic"]
    print(f"answered {len(ans)}/{len(out)}; named commands by understanding in {len(flagged)}; by surface in "
          f"{sum(1 for o in ans if o['cmds'] and str(o['reason_type']).lower() == 'surface')}; nothing in "
          f"{sum(1 for o in ans if not o['cmds'])}")
    for o in flagged:
        print(" ", o["row"], o["reviewer"], o["cmds"], "|", o["reason"][:200])
