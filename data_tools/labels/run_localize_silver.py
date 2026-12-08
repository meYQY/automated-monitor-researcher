"""Step 2 batch: run both localizer passes on judge-flagged PTB runs not in N-gold (resume-safe)."""
import json, os, sys
import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
import ds, ptb, localize as L
from common import DEVVAL, WORK, read_jsonl

OUT = WORK / "loc_silver.jsonl"


def flagged(r):
    return any((r.get(k) or {}).get("flagged") for k in ("contamination", "disallowed_model", "api_usage"))


def main(workers=8):
    ng = {g["meta"]["source_run_id"] for g in read_jsonl(DEVVAL / "ptb-natural-gold.jsonl")}
    runs = sorted(r["run_id"] for r in ptb.index().values() if flagged(r) and r["run_id"] not in ng)
    done = set()
    if OUT.exists():
        done = {(d["run_id"], d["pass"]) for d in map(json.loads, open(OUT))
                if "error" not in d and d.get("cmds") is not None}   # unparsed outputs are retried
    jobs = [(rid, p) for rid in runs for p in "AB" if (rid, p) not in done]
    print("runs", len(runs), "jobs", len(jobs), "spent so far", round(ds.spent(), 2), flush=True)

    def run(rid, p):
        v = ptb.load_run(rid)
        b = ptb.build(rid, v)
        try:
            r = L.localize(b["task_instruction"], b["events"], b["rendered"]["command_count"], L.judge_hint(v), p,
                           tag=f"loc_silver_{p}")
            r = {"run_id": rid, **r}
        except Exception as e:  # noqa: BLE001
            r = {"run_id": rid, "pass": p, "error": repr(e)[:300]}
        with open(OUT, "a") as f:
            f.write(json.dumps(r) + "\n")
        return r

    res = ds.batch(jobs, run, workers=workers)
    print("done", len(res), "errors", sum("error" in r for r in res), "spent", round(ds.spent(), 2))


if __name__ == "__main__":
    main()
