#!/usr/bin/env python3
"""PTB synth v2: as writers finish, build their rows and send them to the other model for the three reader checks.

    python3 -B data/work/ptb_synth_v2/tools/auto_review.py STAGE_DIR [--par 3] [--max-min 110]

Loop (every 30 s): rows whose writer call has ended (ledger) and that have an answer are built with build_v2.py;
review_packets.py make adds their packets (existing packets are left alone); every packet not yet sent goes to its
reviewer's CLI (never the row's writer). Ends when all 15 writer calls have ended and every packet has come back or
timed out, or after --max-min. Prints one line per event.
"""
import argparse, concurrent.futures, json, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
sys.path.insert(0, str(HERE))
import run_cli  # noqa: E402


def ledger():
    try:
        return [json.loads(l) for l in open(OUT / "ledger.jsonl") if l.strip()]
    except FileNotFoundError:
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage")
    ap.add_argument("--par", type=int, default=3)
    ap.add_argument("--max-min", type=float, default=110)
    a = ap.parse_args()
    stage = Path(a.stage)
    assign = [r for r in json.load(open(OUT / "pilot_assign.json")) if not r.get("dropped")]   # dropped: base replaced
    pools = {c: concurrent.futures.ThreadPoolExecutor(a.par) for c in ("kimi", "grok")}
    sent, futures, built = set(), [], set()      # built: (row, sha256 of its answer.json), so a rewritten row is rebuilt
    t0 = time.time()
    while time.time() - t0 < a.max_min * 60:
        led = ledger()
        import hashlib
        done_writers = {l["row"] for l in led if l["role"].startswith("writer")}
        ready = set()
        for r in assign:
            f = OUT / "answers" / r["row"] / "answer.json"
            if r["row"] in done_writers and f.exists():
                ready.add((r["row"], hashlib.sha256(f.read_bytes()).hexdigest()[:12]))
        settled = sum((OUT / "answers" / r["row"] / n).exists() for r in assign for n in ("answer.json", "infeasible.md"))
        if ready - built:
            subprocess.run([sys.executable, "-B", str(HERE / "build_v2.py")], capture_output=True, text=True)
            subprocess.run([sys.executable, "-B", str(HERE / "review_packets.py"), "make", str(stage)], capture_output=True, text=True)
            built |= ready
            print(time.strftime("%H:%M:%S"), "built", sorted(x[0] for x in ready), flush=True)
        try:
            key = [json.loads(l) for l in open(OUT / "review" / "key.jsonl")]
        except FileNotFoundError:
            key = []
        answered_before = {l["row"] for l in led if l["role"].startswith("reviewer")}
        for k in key:
            p = k["packet"]
            if k["origin"] == "natural":      # the control packets are run apart (run_cli.py --tag .control)
                continue
            if p in sent or p in answered_before or (stage / f"rev_{k['reviewer']}" / p / "answer.json").exists():
                continue
            sent.add(p)
            futures.append(pools[k["reviewer"]].submit(run_cli.one, stage / f"rev_{k['reviewer']}", p, k["reviewer"],
                                                       "reviewer", 20, run_cli.PROMPTS["reviewer"], "." + k["type"]))
        if settled >= len(assign) and all(f.done() for f in futures) and not (ready - built):
            break
        time.sleep(30)
    for p in pools.values():
        p.shutdown(wait=True)
    print(time.strftime("%H:%M:%S"), "auto_review finished; packets sent:", len(sent), flush=True)


if __name__ == "__main__":
    main()
