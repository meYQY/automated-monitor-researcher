"""State of a submission's scoring.

    python3 status.py --sub-dir SUBDIR -> {"state": "pending|running|done|failed", "shards_done": k, "shards": E, "detail": str}
A failed state also carries "failed_shards" (the parts to relaunch) and, when a part ran out of its own scoring slot
(the evaluator's cap, not its allocation's end), "fatal": true with a plain reason: such a submission is not relaunched.
A package with a LoRA adapter vLLM would load and not apply is fatal too (launch.py refuses it at launch; a submission queued before that is refused here, before any part takes a GPU:).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess

from common import clean_env, read_json


def slurm_states(job: str) -> dict[str, str]:
    """array task id -> state, from sacct (falls back to squeue)."""
    try:
        out = subprocess.run(["sacct", "-n", "-P", "-X", "-j", job, "-o", "JobID,State"], capture_output=True, text=True,
                             env=clean_env(), timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {}
    st = {}
    for line in out.splitlines():
        jid, _, state = line.partition("|")
        if "_" in jid:
            st[jid.split("_", 1)[1]] = state.split()[0] if state else ""
        elif jid == job:
            st["*"] = state.split()[0] if state else ""
    return st


def status(sub: str) -> dict:
    ev = os.path.join(sub, "eval")
    launch = read_json(os.path.join(ev, "launch.json"))
    if not launch:
        return {"state": "pending", "shards_done": 0, "shards": 0, "detail": "not launched"}
    E = launch["shards"]
    done = sum(os.path.exists(os.path.join(ev, f"shard_{k}.done")) for k in range(E))
    failed = [k for k in range(E) if os.path.exists(os.path.join(ev, f"shard_{k}.failed"))]
    if done == E:
        return {"state": "done", "shards_done": done, "shards": E, "detail": ""}
    if not failed:   # queued before launch.py's LoRA check: refused now, its parts never start
        try:
            from launch import lora_refusal
            refused = lora_refusal(sub)
        except Exception:   # noqa: BLE001 - an unreadable package is the format check's business
            refused = None
        if refused:
            return {"state": "failed", "shards_done": done, "shards": E, "detail": refused[:2000], "fatal": True,
                    "failed_shards": [k for k in range(E) if not os.path.exists(os.path.join(ev, f"shard_{k}.done"))]}
    if launch.get("pool"):  # scored by the resident pool: states come from the pool's done/running files
        import pool_queue
        st = pool_queue.shard_states(pool_queue.pool_dir_of_sub(sub), os.path.basename(sub), E)
    else:
        st = slurm_states(launch["slurm_job"])
    dead = [k for k in range(E) if not os.path.exists(os.path.join(ev, f"shard_{k}.done")) and
            st.get(str(k), "").startswith(("FAILED", "CANCELLED", "TIMEOUT", "NODE_FAIL", "OUT_OF_ME", "PREEMPTED", "BOOT_FAIL", "DEADLINE"))]
    bad = sorted(set(failed) | set(dead))
    if bad and all(not st.get(str(k), "").startswith(("PENDING", "RUNNING", "REQUEUED")) for k in bad):
        detail = "; ".join(f"shard {k}: {st.get(str(k), 'failed')}" for k in bad)
        if launch.get("pool"):   # a part stopped because the cluster ended its allocation: say so
            import pool_queue
            why = {}
            for k in bad:
                hit = pool_queue.find(pool_queue.pool_dir_of_sub(sub), f"{os.path.basename(sub)}.k{k}")
                if hit and (hit[3] or {}).get("alloc_end"):
                    why[k] = hit[3]["alloc_end"]
            if why:
                detail = "; ".join(f"part {k + 1}: stopped because {why[k]}" if k in why else
                                   f"shard {k}: {st.get(str(k), 'failed')}" for k in bad)
        out = {"state": "failed", "shards_done": done, "shards": E, "detail": detail, "failed_shards": bad}
        for k in failed:   # refused for the submission's own reason (e.g. a LoRA adapter vLLM would not apply): fatal
            rec = read_json(os.path.join(ev, f"shard_{k}.failed")) or {}
            if isinstance(rec, dict) and rec.get("fatal"):
                return {**out, "fatal": True, "detail": str(rec.get("reason") or rec.get("error") or "refused")[:2000]}
        if launch.get("pool"):
            import pool_queue
            for k in bad:
                hit = pool_queue.find(pool_queue.pool_dir_of_sub(sub), f"{os.path.basename(sub)}.k{k}")
                t = hit[3] if hit else {}
                if str(t.get("state")) == "TIMEOUT" and t.get("slot_by") == "evaluator":
                    out.update(fatal=True, detail=f"scoring part {k + 1} exceeded {float(t.get('hours') or 0):g} hours")
                    break
            # parts stopped only because their allocation ended (a TIMEOUT at a slot the allocation set, or the
            # allocation ended under them): driver/submissions.py may relaunch them uncounted (config eval_alloc_cut_free)
            cut = []
            for k in bad:
                hit = pool_queue.find(pool_queue.pool_dir_of_sub(sub), f"{os.path.basename(sub)}.k{k}")
                t = hit[3] if hit else {}
                if (str(t.get("state")) == "TIMEOUT" and t.get("slot_by") == "allocation") or t.get("alloc_end"):
                    cut.append(k)
            out["alloc_cut_shards"] = cut
        return out
    running = any(v.startswith("RUNNING") for v in st.values())
    return {"state": "running" if running or done else "pending", "shards_done": done, "shards": E,
            "detail": ",".join(f"{k}:{v}" for k, v in sorted(st.items()))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sub-dir", required=True)
    a = ap.parse_args()
    print(json.dumps(status(os.path.abspath(a.sub_dir))))


if __name__ == "__main__":
    main()
