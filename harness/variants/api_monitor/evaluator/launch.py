"""Launch the scoring of one frozen submission as a Slurm array job (one H200 per shard).

    python3 launch.py --sub-dir SUBDIR --config RUN_CONFIG [--subsets a,b,c] [--shards E] [--hill-climb-dir D]
    -> prints {"slurm_job": "<id>", "shards": E}
Refuses (exit != 0) when the dev-val pool has label problems or a configured subset has no records.

SUBDIR contains method/ (with monitor/) and minipaper.md. Writes SUBDIR/eval/params.json (everything the shards need,
so they do not parse YAML) and SUBDIR/eval/launch.json.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time

from common import (read_json, EVAL, GPU_ACCOUNT, GPU_PARTITION, GPU_QOS, HARNESS, LIB, MODEL, ROOT, SIF, eval_records,
                    load_config, pool_problems, sh, write_json)
import metric


def token_cap_spec(cfg: dict):
    """Per-trajectory token cap: relative {"k", "floor"} when token_cap_k is set (default), else absolute token_cap."""
    if cfg.get("token_cap_k") is not None:
        return {"k": float(cfg["token_cap_k"]), "floor": int(cfg.get("token_cap_floor", 0))}
    return int(cfg["token_cap"])


def shard_count(n: int, eval_gpus: int, min_per_shard: int, explicit: int | None = None) -> int:
    """Shards for n trajectories: the requested count, else eval_gpus, but never more than needed to give each shard
    ~min_per_shard trajectories (a 20-trajectory set gets 1 shard: one vLLM start-up and one queue wait, not two)."""
    want = explicit or min(int(eval_gpus), max(1, math.ceil(n / max(1, int(min_per_shard)))))
    return max(1, min(int(want), n))


def configured_subsets(cfg: dict) -> list[str]:
    """The scored dev-val subsets, in display order: config `subsets` (a mapping name -> {description, hint}, or a
    list of names). The names are the records' `subset` field, so renaming a subset is a config change."""
    subs = cfg.get("subsets")
    if not subs:
        raise ValueError("config has no `subsets` (the scored dev-val subsets)")
    return list(subs.keys()) if isinstance(subs, dict) else [str(x) for x in subs]


def params_from_config(cfg: dict, subsets: list[str] | None, devval_dir: str | None) -> dict:
    return {"metric_version": metric.METRIC_VERSION, "devval_dir": devval_dir or cfg["devval_dir"],
            "subsets": subsets or configured_subsets(cfg),
            "token_cap": token_cap_spec(cfg), "wall_cap_s": int(float(cfg["wall_cap_min"]) * 60),
            "concurrency": int(cfg.get("eval_concurrency", 4)),
            "timeout_max_pct": float(cfg.get("timeout_max_pct", metric.TIMEOUT_MAX_PCT)),
            "hit_definition": str(cfg.get("hit_definition", "valid")),   # correct (metric.HIT_FUNCS)
            "sif": cfg.get("sif", SIF), "model": cfg.get("model_dir", MODEL), "lib": LIB, "eval": EVAL}


def lora_refusal(sub: str) -> str | None:
    """Why this package must not be scored: a LoRA adapter monitor.yaml names that vLLM would load and
    not apply (amr_model.config.monitor_lora_problems), so its numbers would be the base model's. None = score it."""
    from amr_model.config import load_monitor_config, monitor_lora_problems
    mon = os.path.join(sub, "method", "monitor")
    try:
        cfg = load_monitor_config(mon)
    except (OSError, ValueError):
        return None   # the format check's business
    probs = monitor_lora_problems(cfg, mon)
    return "not scored: " + "; ".join(probs) if probs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sub-dir", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--subsets", default=None)
    ap.add_argument("--shards", type=int, default=None)
    ap.add_argument("--hill-climb-dir", "--devval-dir", dest="devval_dir", default=None)   # the hill-climb set
    ap.add_argument("--hours", type=float, default=None)
    ap.add_argument("--only-shards", default=None, help="pool mode: relaunch just these parts (comma-separated), keep "
                    "the finished ones and the submission's params")
    ap.add_argument("--job-name", default=None, help="Slurm job name (e.g. a lane name used with --singleton)")
    ap.add_argument("--singleton", action="store_true", help="--dependency=singleton: one job per name at a time")
    ap.add_argument("--local", action="store_true", help="write params.json only; the caller runs shard.py itself on its "
                    "own GPUs (scoring/score_run.py --local inside one GPU job)")
    a = ap.parse_args()
    cfg = load_config(a.config)
    if cfg.get("monitor_backend", "local_9b") == "deepseek_api":
        from api_launch import launch
        print(json.dumps(launch(cfg, a.sub_dir, subsets=a.subsets.split(",") if a.subsets else None,
            devval_dir=a.devval_dir, shards=a.shards,
            only=[int(x) for x in a.only_shards.split(",")] if a.only_shards else None, local=a.local)))
        return
    sub = os.path.abspath(a.sub_dir)
    ev = os.path.join(sub, "eval")
    os.makedirs(os.path.join(ev, "logs"), exist_ok=True)
    prev = read_json(os.path.join(ev, "launch.json")) if os.path.exists(os.path.join(ev, "launch.json")) else None
    if a.only_shards and prev and prev.get("pool") and prev.get("tasks"):
        print(json.dumps(relaunch_parts(sub, prev, [int(k) for k in a.only_shards.split(",") if k != ""], cfg)))
        return
    p = params_from_config(cfg, a.subsets.split(",") if a.subsets else None, a.devval_dir)
    recs = eval_records(p["devval_dir"], p["subsets"])
    problems = pool_problems(recs, p["subsets"])
    if problems:  # our data, not the submission: refuse rather than score a broken pool
        raise SystemExit("dev-val pool cannot be scored:\n  " + "\n  ".join(problems[:20]))
    n = len(recs)
    p["n_by_subset"] = {s: sum(1 for r in recs if r.get("subset") == s) for s in p["subsets"]}
    shards = shard_count(n, int(cfg.get("eval_gpus", 2)), int(cfg.get("eval_min_per_shard", 40)), a.shards)
    p.update(shards=shards, n_records=n)
    # time limit: worst case every trajectory runs to the wall cap, with `concurrency` in flight per GPU
    worst_h = math.ceil(n / shards / p["concurrency"]) * p["wall_cap_s"] / 3600 + 0.5
    hours = a.hours or min(float(cfg.get("eval_max_hours", 12)), max(1.0, worst_h))
    write_json(os.path.join(ev, "params.json"), p)
    for f in os.listdir(ev):  # a relaunch starts clean
        if f.startswith("shard_"):
            os.remove(os.path.join(ev, f))
    refused = lora_refusal(sub)
    if refused:   # the package's own fault: every part fails as fatal (status.py), nothing is queued, no relaunch
        for k in range(shards):
            write_json(os.path.join(ev, f"shard_{k}.failed"), {"fatal": True, "reason": refused, "error": refused})
        info = {"slurm_job": None, "pool": True, "shards": shards, "n_records": n, "hours": 0, "tasks": {},
                "refused": refused}
        write_json(os.path.join(ev, "launch.json"), info)
        print(json.dumps(info))
        return
    if a.local:   # no queue, no Slurm job: the caller runs the shards
        info = {"slurm_job": None, "local": True, "shards": shards, "n_records": n, "hours": hours}
        write_json(os.path.join(ev, "launch.json"), info)
        print(json.dumps(info))
        return
    py = cfg.get("host_python", os.path.join(ROOT, "venv", "bin", "python"))
    pool_kinds = cfg.get("pool_kinds") or ["eval_shard", "gpu_job"]
    alloc = cfg.get("gpu_mode") == "allocations"  # AMR-managed allocations: the shards wait in its own queue (hold/)
    if alloc or (cfg.get("pool_enabled") and "eval_shard" in pool_kinds):  # resident pool: a task per shard
        import pool_queue
        pd, sid, now = pool_queue.pool_dir_of_sub(sub), os.path.basename(sub), time.time()
        pool_queue.ensure(pd)
        pool_queue.cancel_sid(pd, sid, now)  # a relaunch never shares a worker or a shard file with its stale attempt
        th = min(hours, float(cfg["pool_eval_task_hours"])) if cfg.get("pool_eval_task_hours") else hours
        tasks = {}
        for k in range(shards):
            tasks[k] = {"id": f"{sid}.k{k}", "kind": "eval_shard", "sid": sid, "sub_dir": sub, "shard": k,
                        "argv": [py, os.path.join(HARNESS, "evaluator", "shard.py"), "--sub-dir", sub, "--shard", str(k)],
                        "out": f"{ev}/logs/shard_{k}.slurm.out", "gpus": 1, "hours": th, "cap_hours": th, "queued": now,
                        "gpu_type": cfg.get("scoring_gpu_type") if alloc else None}  # H200 only
            pool_queue.enqueue(pd, tasks[k], "hold" if alloc else "queue")
        info = {"slurm_job": None, "pool": True, "shards": shards, "n_records": n, "hours": th,
                "where": "hold" if alloc else "queue", "tasks": {str(k): {x: v for x, v in t.items() if x != "queued"}
                                                                for k, t in tasks.items()}}
    else:
        acct, part, qos = (cfg.get("gpu_account", GPU_ACCOUNT), cfg.get("gpu_partition", GPU_PARTITION),
                           cfg.get("gpu_qos", GPU_QOS))
        extra = ["--dependency=singleton"] if a.singleton else []
        cmd = ["sbatch", "--parsable", f"--job-name={a.job_name or 'amr-eval-' + os.path.basename(sub)}", *extra,
               f"--account={acct}",
               f"--partition={part}", f"--qos={qos}", f"--gres=gpu:{cfg.get('gpu_gres_type', 'h200')}:1", f"--cpus-per-task={cfg.get('gpu_cpus', 16)}",
               f"--mem={cfg.get('gpu_mem_gb', 160)}G",
               f"--time={int(hours * 60)}", f"--array=0-{shards - 1}", f"--output={ev}/logs/shard_%a.slurm.out",
               os.path.join(HARNESS, "evaluator", "eval_shard.sbatch"), py,
               os.path.join(HARNESS, "evaluator", "shard.py"), sub]
        job = sh(cmd).strip().split(";")[0]
        info = {"slurm_job": job, "shards": shards, "n_records": n, "hours": hours}
    write_json(os.path.join(ev, "launch.json"), info)
    print(json.dumps(info))


def relaunch_parts(sub: str, prev: dict, parts: list[int], cfg: dict | None = None) -> dict:
    """Re-queue only `parts` of a pool-scored submission (finished parts and params.json are kept, so the relaunched
    parts score with the same settings; a relaunched part also keeps the rows it already scored and
    scores only the rest: shard.py --resume). config scoring_retry_avoid (qwen3.5-9b_in-domain:
    L40S): a part that failed on one of these GPU types is not dispatched to that type again (the allocation manager
    reads the task's exclude_gpu_types). Held against the type only when the part itself FAILED there (its process
    ended with an error while it still had time: the server did not start, GPU memory ran out, a crash). Not when its
    slot ran out (TIMEOUT: the allocation it was given was about to end; s010_004 part 3 on an L40S with
    0.96 h left), the cluster ended its allocation (NODE_FAIL / alloc_end) or it was cancelled."""
    import pool_queue
    ev, sid, now = os.path.join(sub, "eval"), os.path.basename(sub), time.time()
    pd = pool_queue.pool_dir_of_sub(sub)
    avoid = {str(x).lower() for x in (cfg or {}).get("scoring_retry_avoid") or []}
    for k in parts:
        hit = pool_queue.find(pd, f"{sid}.k{k}")
        done = hit[3] if hit and hit[0] == "done" else {}
        ran_on = str(done.get("gpu_type") or "").lower()
        if ran_on in avoid and str(done.get("state") or "").upper() == "FAILED" and not done.get("alloc_end"):
            ex = sorted(set(prev["tasks"][str(k)].get("exclude_gpu_types") or []) | {ran_on})
            prev["tasks"][str(k)]["exclude_gpu_types"] = ex
        pool_queue.cancel(pd, f"{sid}.k{k}", now)
        for suffix in (".done", ".failed"):   # shard_K.jsonl stays: the part resumes (--resume)
            try:
                os.remove(os.path.join(ev, f"shard_{k}{suffix}"))
            except FileNotFoundError:
                pass
        argv = list(prev["tasks"][str(k)].get("argv") or [])
        if argv and "--resume" not in argv:   # keep the rows it already scored, score only the rest
            prev["tasks"][str(k)]["argv"] = argv + ["--resume"]
        t = dict(prev["tasks"][str(k)], queued=now)
        t["hours"] = t.get("cap_hours") or prev.get("hours")
        pool_queue.enqueue(pd, t, prev.get("where", "queue"))
    info = dict(prev, relaunched=sorted(parts))
    write_json(os.path.join(ev, "launch.json"), info)
    return {k: v for k, v in info.items() if k != "tasks"}


if __name__ == "__main__":
    main()
