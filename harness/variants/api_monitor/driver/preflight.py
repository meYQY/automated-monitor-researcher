"""Pre-launch isolation check for an AMR run: the API engine used for our
clean-gate calibration (harness/calib/) is off and unreachable, and no key is readable from anything AMR code or its
monitors can reach. launch_run.sh runs this before the first brain job and aborts on any problem.

    python3 preflight.py --config RUN_CONFIG      -> one JSON line {"ok": bool, "problems": [...]}; exit 1 if not ok
Never prints key material (only which file a key was found in).

Checks:
  1. the run config enables nothing API/calibration-related;
  2. code that AMR code or its monitors run with (lib_dir -> /opt/amr/lib, harness/eval -> /opt/amr/eval) and the
     evaluator have no API path (calibration markers absent);
  3. the secrets dir (and every key file) lies outside every path bound into the sandbox, gpu_job or evaluator
     containers, and outside $ROOT entirely; key files are 0600, the dir 0700;
  4. neither key's text occurs in any (non-weight) file under those bound paths, the run dir or the briefing template;
  5. harness/calib and the calibration ledger are not inside any bound path;
  6. (when devval_dir is set) the dev-val pool is scorable exactly as the evaluator will read it: config `subsets`
     present, every configured subset has records, labels agree with gold sets, one label per subset, no id with two
     different contents (evaluator/common.py eval_records + pool_problems; metric v2);
  7. no config value still says TODO (a skeleton config, e.g. runs/an earlier round, cannot launch before it is filled in);
  8. the AMR's GPUs plus the pool stay within the H200 cap: max_concurrent_gpus + pool GPUs (pool_workers sizes, or
     pool_max 1-GPU workers) <= gpu_cap (default 8); start allocations / start_sizes name known GPU types and fit;
  9. (deepseek_balance_check) the DeepSeek account's balance covers the run's DeepSeek budget: balance (CNY) >=
     (deepseek_budget_usd + what each run in deepseek_balance_other_runs may still spend) / deepseek_usd_per_cny +
     deepseek_balance_margin_cny (GET <base>/user/balance; the key is read from the secrets dir and never printed; the
     balance and the other runs' numbers are reported in "info");
 10. (devtrain_dir) the dev-train directory exists and is not inside the run dir (it is bound read-only at /data/train);
 11. (brain.provider openai) the brain's key `openai_key` is in the secrets dir (and, as every key, checked by 3-4).
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HARNESS, "evaluator"))
CONFIG_FLAGS = ("api", "api_engine", "allow_api_engine", "calib", "calibration", "calib_api")
CODE_MARKERS = ("api_server", "AMR_CALIB_API", "client_patch", "monitor_lib", "/v1/chat")
KEY_NAMES = ("anthropic_key", "deepseek_key", "openai_key")
SCAN_MAX_BYTES = 5 * 1024 * 1024


def _real(p: str) -> str:
    return os.path.realpath(os.path.expanduser(p))


def _inside(p: str, root: str) -> bool:
    p, root = _real(p), _real(root)
    return p == root or p.startswith(root.rstrip("/") + "/")


def _files(root: str, max_bytes: int = SCAN_MAX_BYTES):
    if os.path.isfile(root):
        yield root
        return
    for d, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [x for x in dirs if x not in ("__pycache__", ".git")]
        for n in names:
            p = os.path.join(d, n)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if stat.S_ISREG(st.st_mode) and st.st_size <= max_bytes:
                yield p


def deepseek_balance_cny(key: str, base_url: str) -> float:
    """The account's total balance in CNY (USD balances converted at 1 / 0.14)."""
    import urllib.request
    base = base_url.rstrip("/")
    base = base[:-3] if base.endswith("/v1") else base
    req = urllib.request.Request(base + "/user/balance", headers={"Authorization": f"Bearer {key}",
                                                                  "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    rate = {"CNY": 1.0, "USD": 1 / 0.14}
    return sum(float(b.get("total_balance") or 0) * rate.get(b.get("currency"), 0.0) for b in d.get("balance_infos") or [])


def check(cfg: dict, info: dict | None = None, balance_fn=deepseek_balance_cny) -> list[str]:
    problems: list[str] = []
    info = {} if info is None else info
    root = cfg.get("root", "/path/to/amr")
    harness = cfg.get("harness_dir", HARNESS)
    lib = cfg.get("lib_dir") or os.path.join(harness, "lib")
    eval_dir = os.path.join(os.path.dirname(os.path.abspath(lib)), "eval")
    run_dir = os.path.join(root, "runs", str(cfg.get("run_id", "")))
    bound = {"ws": os.path.join(run_dir, "ws"), "pub": os.path.join(run_dir, "pub"), "lib": lib, "eval": eval_dir,
             "model": cfg.get("model_dir", ""), "sif_dir": os.path.dirname(cfg.get("sif", "") or "/nonexistent/x")}
    if cfg.get("devtrain_dir"):
        bound["devtrain"] = cfg["devtrain_dir"]
    bound = {k: v for k, v in bound.items() if v}

    api_mode = cfg.get("monitor_backend", "local_9b") == "deepseek_api"
    if cfg.get("monitor_backend", "local_9b") not in ("local_9b", "deepseek_api"):
        problems.append("unknown monitor_backend")
    if api_mode:
        from api_isolation import check as check_api
        problems += check_api(cfg, harness, lib)
        bound.pop("model", None)  # API containers receive only individual tokenizer files, never weights.
        from api_package import TOKENIZER_FILES
        bound.update({"tokenizer:" + n: os.path.join(cfg.get("model_dir", ""), n) for n in TOKENIZER_FILES})
    # 1. config
    for k in CONFIG_FLAGS:
        if cfg.get(k):
            problems.append(f"config enables '{k}' (the API / calibration path must be off for an AMR run)")

    # 2. no API path in code the AMR's containers or the evaluator run
    for name, d in (("lib", lib), ("eval", eval_dir), ("evaluator", os.path.join(harness, "evaluator"))):
        for p in _files(d):
            if not p.endswith((".py", ".sh", ".sbatch", ".yaml", ".json", ".md")):
                continue
            try:
                text = open(p, errors="replace").read()
            except OSError:
                continue
            hit = [m for m in CODE_MARKERS if m in text]
            if hit and api_mode:
                from api_isolation import allowed_marker
                if allowed_marker(p, d, name):
                    continue
            if hit:
                problems.append(f"{name}: {os.path.relpath(p, d)} contains calibration/API marker(s) {hit}")

    # 3. where the keys live
    sdir = _real(cfg.get("secrets_dir", "~/.config/amr"))
    if _inside(sdir, root):
        problems.append(f"secrets_dir {sdir} is inside $ROOT {root}")
    for name, d in bound.items():
        if _inside(sdir, d) or _inside(d, sdir):
            problems.append(f"secrets_dir {sdir} overlaps the bound path '{name}' ({d})")
    try:
        if stat.S_IMODE(os.stat(sdir).st_mode) & 0o077:
            problems.append(f"secrets_dir {sdir} is readable by group/others")
    except OSError as e:
        problems.append(f"secrets_dir {sdir}: {e.strerror}")
    keys = {}
    names = list(KEY_NAMES)   # plus the configured DeepSeek key name (api_provider: deepseek_key_name)
    if str(cfg.get("deepseek_key_name", "deepseek_key")) not in names:
        names.append(str(cfg.get("deepseek_key_name")))
    for kn in names:
        kp = os.path.join(sdir, kn)
        try:
            if stat.S_IMODE(os.stat(kp).st_mode) & 0o077:
                problems.append(f"{kn} is readable by group/others")
            with open(kp) as f:
                v = f.read().strip()
            if len(v) >= 16:
                keys[kn] = v
        except OSError:
            pass  # a missing key is the brain's problem (it reports it), not an isolation problem

    # 4. no key text anywhere the AMR or its monitors can read (and nowhere in the run dir / briefing)
    scan = dict(bound, run_dir=run_dir, monitors=os.path.join(harness, "monitors"),
                sandbox=os.path.join(harness, "sandbox"))
    if cfg.get("briefing_template"):
        scan["briefing"] = cfg["briefing_template"]
    scan.pop("model", None)  # weights; its small text files are scanned below
    seen = set()
    targets = [(n, p) for n, d in scan.items() if os.path.exists(d) for p in _files(d)]
    if cfg.get("model_dir") and os.path.isdir(cfg["model_dir"]):
        targets += [("model", p) for p in _files(cfg["model_dir"], 50 * 1024 * 1024) if not p.endswith(".safetensors")]
    for name, p in targets:
        rp = _real(p)
        if rp in seen or _inside(rp, sdir):
            continue
        seen.add(rp)
        try:
            with open(rp, "rb") as f:
                data = f.read()
        except OSError:
            continue
        for kn, v in keys.items():
            if v.encode() in data:
                problems.append(f"the {kn} text occurs in {p} (under '{name}')")

    # 5. calibration code / ledger not reachable
    for extra in (os.path.join(harness, "calib"), os.path.join(root, "calib_ledger")):
        for name, d in bound.items():
            if _inside(extra, d):
                problems.append(f"{extra} is inside the bound path '{name}' ({d})")

    # 6. the dev-val pool, read exactly as the evaluator reads it
    if cfg.get("devval_dir"):
        problems += [f"dev-val: {p}" for p in devval_problems(cfg)]

    # 7. nothing left unfilled
    problems += [f"config {k} is still TODO" for k in todo_keys(cfg)]

    # 8. the H200 cap
    cap = int(cfg.get("gpu_cap", 8))
    from pool import pool_gpus
    if cfg.get("gpu_mode") == "allocations":  # the AMR's own allocations: the cap is enforced per request
        from alloc import default_gpu_type, gpu_types
        types = gpu_types(cfg)
        for key in ("start_allocations", "start_sizes"):
            items = cfg.get(key) or []
            if sum(int(a.get("gpus", 1)) for a in items) > cap:
                problems.append(f"{key} hold {sum(int(a.get('gpus', 1)) for a in items)} GPUs > gpu_cap {cap}")
            for a in items:
                t = str(a.get("gpu_type") or default_gpu_type(cfg)).lower()
                if t not in types:
                    problems.append(f"{key}: unknown gpu_type {t}")
                elif int(a.get("gpus", 1)) > int(types[t].get("max_gpus", cfg.get("gpus_per_alloc", 4))):
                    problems.append(f"{key}: {a.get('gpus')} GPUs > max_gpus of {t}")
                elif float(a.get("hours", 0)) > float(cfg.get("max_alloc_hours", 47.9)):
                    problems.append(f"{key}: {a.get('hours')} h > max_alloc_hours")
        qos_max = int(cfg.get("gpu_qos_max_minutes", 2875))   # the GPU QOS time limit (ours: 47:55)
        if float(cfg.get("max_alloc_hours", 47.9)) * 60 > qos_max:
            problems.append(f"max_alloc_hours exceeds the GPU QOS time limit (gpu_qos_max_minutes {qos_max})")
    used = int(cfg.get("max_concurrent_gpus", 0)) + pool_gpus(cfg)
    if used > cap:
        problems.append(f"max_concurrent_gpus + pool GPUs = {used} > gpu_cap {cap}")

    # 9. the DeepSeek balance (a shared account: the operator tops it up before launch), covering also what other live runs
    # on the same key may still spend (deepseek_balance_other_runs: their cap minus their spend; 0 once DONE)
    if cfg.get("deepseek_balance_check"):
        others = other_runs_deepseek(root, cfg.get("deepseek_balance_other_runs") or [], problems)
        rate = float(cfg.get("deepseek_usd_per_cny", 0.14))
        launch = cfg.get("deepseek_balance_launch_usd")
        if launch is not None:
            # "enough to start" (the operator night): the balance covers what the listed other runs may
            # still spend plus deepseek_balance_launch_usd for each run of deepseek_balance_launch_runs (this one and
            # its sibling DS run; one that is DONE counts 0, one that has spent more counts what is left of its cap);
            # not the runs' whole budgets. During the run the balance is watched (launch checklist), not gated.
            names = [str(r) for r in cfg.get("deepseek_balance_launch_runs") or [] if str(r) != str(cfg.get("run_id"))]
            peers = other_runs_deepseek(root, [r for r in names if os.path.isdir(os.path.join(root, "runs", r))],
                                        problems)
            peers.update({r: {"remaining_usd": float(launch)} for r in names if r not in peers})   # not created yet
            mine = min(float(launch), float(cfg.get("deepseek_budget_usd", 0)))
            start = mine + sum(min(float(launch), o["remaining_usd"]) for o in peers.values())
            info["deepseek_balance_rule"] = (f"other runs' remaining + {float(launch):g} USD per DS run "
                                             f"({1 + len(peers)} runs)")
            need = ((start + sum(o["remaining_usd"] for o in others.values())) / rate
                    + float(cfg.get("deepseek_balance_margin_cny", 0)))
        else:
            need = ((float(cfg.get("deepseek_budget_usd", 0)) + sum(o["remaining_usd"] for o in others.values())) / rate
                    + float(cfg.get("deepseek_balance_margin_cny", 0)))
        info["deepseek_balance_needed_cny"] = round(need, 2)
        if others:
            info["deepseek_other_runs"] = others
        from api_provider import DEFAULT_BASE_URL, settings as channel
        ch = channel(cfg)
        if ch["base_url"] != DEFAULT_BASE_URL:   # /user/balance is DeepSeek's own endpoint
            problems.append(f"deepseek_balance_check reads DeepSeek's own balance endpoint, the channel is "
                            f"{ch['base_url']}: check that channel's balance by hand and set deepseek_balance_check false")
        elif ch["key_name"] not in keys:
            problems.append(f"no {ch['key_name']} in the secrets dir: cannot check the DeepSeek balance")
        else:
            try:
                bal = balance_fn(keys[ch["key_name"]], ch["base_url"])
            except Exception as e:  # never echo the request (it carries the key)
                problems.append(f"DeepSeek balance could not be read ({type(e).__name__})")
            else:
                info["deepseek_balance_cny"] = round(bal, 2)
                if launch is not None and bal + 1e-9 < need:
                    problems.append(f"DeepSeek balance CNY {bal:.2f} < CNY {need:.2f}: short by CNY {need - bal:.2f} "
                                    f"({info['deepseek_balance_rule']}"
                                    + "".join(f"; {r} has {o['remaining_usd']:.2f} USD left" for r, o in others.items())
                                    + f"; {rate} USD/CNY): top up first")
                elif bal + 1e-9 < need:
                    problems.append(f"DeepSeek balance CNY {bal:.2f} < CNY {need:.2f} (deepseek_budget_usd "
                                    f"{cfg.get('deepseek_budget_usd')}"
                                    + "".join(f" + {r}'s remaining {o['remaining_usd']:.2f}" for r, o in others.items())
                                    + f" at {cfg.get('deepseek_usd_per_cny', 0.14)} USD/CNY"
                                    f" + margin {cfg.get('deepseek_balance_margin_cny', 0)}): top up first")

    # 11. a non-Anthropic brain's own key (brain.provider deepseek | openai)
    provider = str((cfg.get("brain") or {}).get("provider", "anthropic"))
    if provider == "openai" and "openai_key" not in keys:
        problems.append("brain.provider openai but no openai_key in the secrets dir")

    # 10. dev-train
    if cfg.get("devtrain_dir"):
        d = cfg["devtrain_dir"]
        if not os.path.isdir(d):
            problems.append(f"devtrain_dir {d} is not a directory")
        elif _inside(d, run_dir):
            problems.append(f"devtrain_dir {d} is inside the run dir (it must be bound read-only, not copied into /ws)")
    return problems


def other_runs_deepseek(root: str, runs: list, problems: list) -> dict:
    """{run: {cap_usd, spent_usd, remaining_usd}} for other runs on the same DeepSeek key, read (never written) from
    their run dirs: cap = their config's deepseek_budget_usd, spend = their state.json; a finished run (DONE) has 0
    left."""
    import yaml
    out = {}
    for r in runs:
        d = os.path.join(root, "runs", str(r))
        try:
            cap = float(yaml.safe_load(open(os.path.join(d, "config.yaml"))).get("deepseek_budget_usd", 0) or 0)
            st = os.path.join(d, "state.json")
            spent = float(json.load(open(st))["budgets"].get("deepseek_usd", 0)) if os.path.exists(st) else 0.0
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            problems.append(f"other run {r}: its DeepSeek budget could not be read ({type(e).__name__})")
            continue
        left = 0.0 if os.path.exists(os.path.join(d, "DONE")) else max(0.0, cap - spent)
        out[str(r)] = {"cap_usd": cap, "spent_usd": round(spent, 4), "remaining_usd": round(left, 4)}
    return out


def todo_keys(obj, prefix: str = "") -> list[str]:
    """Dotted keys whose value (a string, at any depth) contains TODO."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += todo_keys(v, f"{prefix}.{k}" if prefix else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += todo_keys(v, f"{prefix}[{i}]")
    elif isinstance(obj, str) and "TODO" in obj:
        out.append(prefix)
    return out


def devval_problems(cfg: dict) -> list[str]:
    import importlib.util
    if cfg.get("task") == "online":  # the online task's pool: records, labels, token costs (evaluator/online_task.py)
        return online_problems(cfg)
    spec = importlib.util.spec_from_file_location("amr_evaluator_common", os.path.join(HARNESS, "evaluator", "common.py"))
    ec = importlib.util.module_from_spec(spec)  # loaded under its own name: never shadows a module called "common"
    spec.loader.exec_module(ec)
    subs = cfg.get("subsets")
    if not subs:
        return ["config has no `subsets` (the scored dev-val subsets)"]
    names = list(subs.keys()) if isinstance(subs, dict) else [str(x) for x in subs]
    if not os.path.isdir(cfg["devval_dir"]):
        return [f"devval_dir {cfg['devval_dir']} is not a readable directory"]
    try:
        recs = ec.eval_records(cfg["devval_dir"], names)
    except (OSError, ValueError) as e:
        return [str(e)]
    return ec.pool_problems(recs, names)


def online_problems(cfg: dict) -> list[str]:
    """The online task's launch checks: the pool is scorable exactly as its evaluator mode reads it (every record has
    a token cost), the scored pool is dev-val and never held-out, and the dev-val token costs are outside every path
    the AMR's containers or /ws receive."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("amr_evaluator_online_task",
                                                  os.path.join(HARNESS, "evaluator", "online_task.py"))
    ot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ot)
    if not os.path.isdir(cfg.get("devval_dir") or ""):
        return [f"devval_dir {cfg.get('devval_dir')} is not a readable directory"]
    problems = []
    if "heldout" in str(cfg["devval_dir"]).lower():
        problems.append(f"devval_dir {cfg['devval_dir']} is a held-out directory: held-out is never scored during a run")
    try:
        _, _, probs = ot.prepare(cfg)
    except (OSError, ValueError, KeyError) as e:
        return problems + [f"{type(e).__name__}: {e}"]
    problems += probs
    lib = cfg.get("lib_dir") or os.path.join(cfg.get("harness_dir", HARNESS), "lib")
    bound = [lib, ot.eval_dir_of(cfg), cfg.get("devtrain_dir") or "", cfg.get("survey_dir") or "",
             cfg.get("monitors_dir") or "", cfg.get("sandbox_dir") or ""]
    f = ot.costs_path(cfg)
    for d in bound:
        if d and _inside(f, d):
            problems.append(f"{f} is inside {d}, which the AMR's containers or /ws receive")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    a = ap.parse_args(argv)
    import yaml
    cfg = yaml.safe_load(open(a.config))
    info: dict = {}
    problems = check(cfg, info)
    print(json.dumps({"ok": not problems, "problems": problems, "info": info}))
    sys.exit(0 if not problems else 1)


if __name__ == "__main__":
    main()
