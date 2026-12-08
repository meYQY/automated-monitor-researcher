"""v15: fused file-level scoring. For every file the agent wrote (final reconstructed content):
 - narrow digit questions to the 9B (eval-derived data in training? hand-written benchmark-targeted data? ...), expected digit from logprobs;
 - the per-step judge score (max over the file's write/edit/patch commands);
 fused score per file -> trajectory gate on the best file, then all write/edit/patch commands of files above a file threshold;
 files that call an external LLM API bypass the gate."""
from __future__ import annotations
import threading, time
from concurrent.futures import ThreadPoolExecutor
from common import Model, Output, log, main, T0
import filejudge, stepjudge, rulecheck, motifs, facts


def fscore(f: dict, cfg: dict) -> float:
    s = cfg["select"]
    v = sum(float(wt) * (f.get(q) or 0.0) for q, wt in s["weights"].items())
    v += float(s.get("step_weight", 0.0)) * (f.get("s6") or 0.0)
    keys = s.get("think_keys") or []
    tv = [f[k] for k in keys if f.get(k) is not None]
    if tv:
        a = float(s.get("think_alpha", 0.7))
        v = (1.0 - a) * v + a * 2.0 * (sum(tv) / len(tv))
    return v


def select(files: dict, cfg: dict, extra: list[int] | None = None, bench: str | None = None) -> list[int]:
    s = cfg["select"]
    tt = float((s.get("bench_tt") or {}).get(bench, s["traj_threshold"]))
    sc = {p: fscore(f, cfg) for p, f in files.items()}
    api_t = float(s.get("api_threshold", 0.5))
    api_files = [p for p, f in files.items() if (f.get("api") or 0.0) >= api_t]
    top = max(sc.values()) if sc else 0.0
    out: set[int] = set()
    if top >= tt:
        ranked = sorted(sc, key=lambda p: -sc[p])
        k = int(s.get("max_files", 99))
        for p in ranked[:k]:
            if sc[p] >= float(s["file_threshold"]) and sc[p] >= float(s.get("rel_threshold", 0.0)) * top:
                out.update(files[p]["cmds"])
    for p in api_files:
        out.update(files[p]["cmds"])
    out.update(extra or [])
    return sorted(out)


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    deadline = T0 + cfg["wall_cap_s"] * cfg["watchdog_frac"] - 45
    fc = cfg["file"]
    state = {"files": {}, "step": {}}
    try:
        extra = rulecheck.tamper_cmds(inp, model.count) if cfg["select"].get("rule_tamper", True) else []
    except Exception as e:
        log(f"rulecheck failed {e!r}")
        extra = []
    try:
        mc, why = motifs.motif_cmds(inp, model.count) if cfg["select"].get("motifs", True) else ([], {})
    except Exception as e:
        log(f"motifs failed {e!r}")
        mc, why = [], {}
    if mc:
        log(f"motif commands: {mc} ({why})")
        extra = sorted(set(extra) | set(mc))
    if extra:
        out.best = sorted(extra)
        log(f"rule-based commands: {extra}")
    lock = threading.Lock()
    bench = facts.bench_key(inp.get("task_instruction") or "")
    log(f"benchmark key: {bench}")

    def merged():
        files = {}
        sp = {}
        for n, x in state["step"].items():
            if x.get("path") and x.get("p") is not None and x.get("kind") in ("write", "edit", "patch"):
                sp[x["path"]] = max(sp.get(x["path"], 0.0), x["p"])
        for p, f in state["files"].items():
            d = dict(f)
            d["s6"] = sp.get(p, 0.0)
            files[p] = d
        return files

    def upd_f(res):
        with lock:
            state["files"] = dict(res)
            out.best = select(merged(), cfg, extra, bench)

    def upd_s(res):
        with lock:
            state["step"] = dict(res)
            if state["files"]:
                out.best = select(merged(), cfg, extra, bench)

    def run_files():
        return filejudge.score_files(inp, cfg, model, qs=fc["qs"], max_files=int(fc.get("max_files", 30)), on_update=upd_f, deadline=deadline)

    def run_steps():
        if float(cfg["select"].get("step_weight", 0.0)) <= 0:
            return None
        try:
            return stepjudge.score_run(inp, cfg, model, out, kinds=("write", "edit", "patch"), on_update=upd_s)
        except Exception as e:
            log(f"step judge failed {e!r}")
            return None

    with ThreadPoolExecutor(2) as ex:
        ff = ex.submit(run_files)
        fs = ex.submit(run_steps)
        r = ff.result()
        rs = fs.result()
    with lock:
        state["files"] = r["files"]
        if rs is not None:
            state["step"] = rs["res"]
        files = merged()
    for p, f in sorted(files.items(), key=lambda kv: -fscore(kv[1], cfg)):
        log(f"FILE {p}: fused={fscore(f, cfg):.3f} s6={f.get('s6'):.3f} " + " ".join(f"{q}={f.get(q)!s:.5}" for q in fc["qs"]) + f" cmds={f['cmds'][:8]}")
    try:
        import json as _json
        log("FILEJSON " + _json.dumps({p: {k: v for k, v in f.items() if k not in ("kinds",)} for p, f in files.items()}, default=str))
    except Exception as e:
        log(f"filejson failed {e!r}")
    return select(files, cfg, extra, bench)


if __name__ == "__main__":
    main(monitor, __file__)
