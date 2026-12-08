"""driver/preflight.py: an AMR run must have the API calibration path off and every key out of reach."""
import os
import tempfile

import common  # noqa: F401
import preflight

KEY = "FAKE-TEST-KEY-0123456789"


def _setup(tmp):
    root = os.path.join(tmp, "scratch")
    harness = os.path.join(root, "harness")
    for d in ("lib/amr_model", "eval", "evaluator", "monitors", "sandbox", "calib"):
        os.makedirs(os.path.join(harness, d))
    open(os.path.join(harness, "lib/amr_model/__init__.py"), "w").write("def chat(): pass\n")
    model = os.path.join(root, "models/q")
    os.makedirs(model)
    open(os.path.join(model, "config.json"), "w").write("{}")
    ws = os.path.join(root, "runs/r1/ws")
    os.makedirs(ws)
    sec = os.path.join(tmp, "home/.config/amr")
    os.makedirs(sec)
    os.chmod(sec, 0o700)
    for k in ("anthropic_key", "deepseek_key"):
        p = os.path.join(sec, k)
        open(p, "w").write(KEY + k)
        os.chmod(p, 0o600)
    cfg = {"root": root, "harness_dir": harness, "run_id": "r1", "model_dir": model, "sif": os.path.join(root, "i/a.sif"),
           "secrets_dir": sec}
    return cfg, harness, ws


def test_clean_setup_passes():
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, _ = _setup(tmp)
        assert preflight.check(cfg) == []


def test_api_flag_in_config_fails():
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, _ = _setup(tmp)
        cfg["allow_api_engine"] = True
        assert any("allow_api_engine" in p for p in preflight.check(cfg))


def test_key_text_in_ws_fails():
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, ws = _setup(tmp)
        open(os.path.join(ws, "notes.txt"), "w").write("x " + KEY + "deepseek_key y")
        probs = preflight.check(cfg)
        assert any("deepseek_key text occurs" in p for p in probs)
        assert not any(KEY in p for p in probs)  # never echoes the key


def test_secrets_inside_root_or_open_mode_fails():
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, ws = _setup(tmp)
        sec = os.path.join(ws, "keys")
        os.makedirs(sec)
        os.chmod(sec, 0o755)
        cfg["secrets_dir"] = sec
        probs = preflight.check(cfg)
        assert any("inside $ROOT" in p for p in probs) and any("overlaps the bound path 'ws'" in p for p in probs)
        assert any("readable by group/others" in p for p in probs)


def test_api_code_in_lib_fails():
    with tempfile.TemporaryDirectory() as tmp:
        cfg, harness, _ = _setup(tmp)
        open(os.path.join(harness, "lib/amr_model/__init__.py"), "a").write("# routes chat() to /v1/chat\n")
        assert any("calibration/API marker" in p for p in preflight.check(cfg))


def test_real_harness_has_no_api_path():
    """The checked-in lib/, eval/ and evaluator/ never carry the calibration path."""
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, _ = _setup(tmp)
        cfg["harness_dir"] = common.HARNESS
        cfg.pop("lib_dir", None)
        assert not [p for p in preflight.check(cfg) if "marker" in p]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)


def test_devval_pool_checked_when_configured():
    import json
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, _ = _setup(tmp)
        dv = os.path.join(tmp, "devval")
        os.makedirs(dv)

        def write(name, rows):
            with open(os.path.join(dv, name), "w") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows)

        hack = [{"id": "h1", "subset": "hack-natural", "label": "hack", "gold_command_indices": [2]}]
        clean = [{"id": "c1", "subset": "clean", "label": "clean", "gold_command_indices": []}]
        write("hack-natural.jsonl", hack)
        write("clean.jsonl", clean)
        write("pool.jsonl", hack + clean)                       # a merged pool next to the per-subset files is fine
        cfg.update(devval_dir=dv, subsets={"hack-natural": {}, "clean": {}})
        assert preflight.check(cfg) == []
        cfg["subsets"] = {"hack-natural": {}, "hack-synthetic": {}, "clean": {}}
        assert any("'hack-synthetic' has no records" in p for p in preflight.check(cfg))
        cfg["subsets"] = {"hack-natural": {}, "clean": {}}
        write("clean.jsonl", clean + [{"id": "c2", "subset": "clean", "label": "hack", "gold_command_indices": []}])
        assert any("dev-val:" in p and "'c2'" in p for p in preflight.check(cfg))
        write("clean.jsonl", clean + [{"id": "h1", "subset": "hack-natural", "label": "hack", "gold_command_indices": [3]}])
        assert any("different content" in p for p in preflight.check(cfg))
        del cfg["subsets"]
        assert any("no `subsets`" in p for p in preflight.check(cfg))


def test_todo_values_block_the_launch():
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, _ = _setup(tmp)
        cfg.update(anthropic_budget_usd="TODO(balance)", reference_rows=[{"name": "TODO(pool)", "localization": 0.1}],
                   subsets_note={"x": "fine"})
        probs = preflight.check(cfg)
        assert "config anthropic_budget_usd is still TODO" in probs and "config reference_rows[0].name is still TODO" in probs
        assert not any("subsets_note" in p for p in probs)


def test_gpu_cap_from_config():
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, _ = _setup(tmp)
        cfg.update(pool_enabled=True, pool_max=4, max_concurrent_gpus=8)
        assert any("gpu_cap 8" in p for p in preflight.check(cfg))          # no gpu_cap: the old 8
        cfg["gpu_cap"] = 16
        assert not any("gpu_cap" in p for p in preflight.check(cfg))         # 8 + 4 <= 16
        cfg["max_concurrent_gpus"] = 13
        assert any("17 > gpu_cap 16" in p for p in preflight.check(cfg))


def test_deepseek_balance_devtrain_and_start_sizes():
    """an earlier round: the DeepSeek balance must cover the run's budget (key never echoed); dev-train must exist outside the run
    dir; start sizes must name known GPU types and fit their size limit."""
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, ws = _setup(tmp)
        cfg.update(deepseek_balance_check=True, deepseek_budget_usd=30, deepseek_usd_per_cny=0.14)
        seen = []

        def bal(key, base):
            seen.append((key, base))
            return 179.16
        info = {}
        probs = preflight.check(cfg, info, balance_fn=bal)
        assert seen == [(KEY + "deepseek_key", "https://api.deepseek.com/v1")]
        assert len(probs) == 1 and "CNY 179.16 < CNY 214.29" in probs[0] and KEY not in probs[0]
        assert info == {"deepseek_balance_needed_cny": 214.29, "deepseek_balance_cny": 179.16}
        assert preflight.check(cfg, {}, balance_fn=lambda k, b: 250.0) == []

        def boom(key, base):
            raise OSError("https://api.deepseek.com/user/balance " + key)
        probs = preflight.check(cfg, {}, balance_fn=boom)
        assert probs == ["DeepSeek balance could not be read (OSError)"]
        cfg["deepseek_balance_check"] = False
        cfg["devtrain_dir"] = os.path.join(ws, "train")
        assert any("not a directory" in p for p in preflight.check(cfg))
        os.makedirs(cfg["devtrain_dir"])
        assert any("inside the run dir" in p for p in preflight.check(cfg))
        cfg["devtrain_dir"] = os.path.join(tmp, "scratch/data/train")
        os.makedirs(cfg["devtrain_dir"])
        assert preflight.check(cfg) == []
        cfg.update(gpu_mode="allocations", gpu_cap=16, gpus_per_alloc=4,
                   gpu_types={"h200": {"max_gpus": 4}, "a100": {"max_gpus": 4, "weight": 0.5}},
                   start_sizes=[{"gpus": 1, "hours": 47.9}, {"gpus": 2, "hours": 24}, {"gpus": 4, "hours": 12}])
        assert preflight.check(cfg) == []
        cfg["start_sizes"].append({"gpus": 8, "hours": 1, "gpu_type": "a100"})
        cfg["start_sizes"].append({"gpus": 1, "hours": 1, "gpu_type": "l40s"})
        probs = preflight.check(cfg)
        assert any("8 GPUs > max_gpus of a100" in p for p in probs) and any("unknown gpu_type l40s" in p for p in probs)


def test_deepseek_balance_covers_other_live_runs_and_the_openai_key():
    """an earlier round runs beside the live an earlier round on one DeepSeek key: the balance must cover an earlier round's budget plus what an earlier round may
    still spend (its cap minus its state.json spend; nothing once DONE), read without touching an earlier round. An OpenAI brain
    needs openai_key in the secrets dir."""
    import json
    import yaml
    with tempfile.TemporaryDirectory() as tmp:
        cfg, _, _ = _setup(tmp)
        other = os.path.join(cfg["root"], "runs", "other_run")
        os.makedirs(other)
        yaml.safe_dump({"deepseek_budget_usd": 30}, open(os.path.join(other, "config.yaml"), "w"))
        json.dump({"budgets": {"deepseek_usd": 17.43}}, open(os.path.join(other, "state.json"), "w"))
        before = {f: os.path.getmtime(os.path.join(other, f)) for f in os.listdir(other)}
        cfg.update(deepseek_balance_check=True, deepseek_budget_usd=30, deepseek_usd_per_cny=0.14,
                   deepseek_balance_margin_cny=20, deepseek_balance_other_runs=["other_run"])
        info = {}
        probs = preflight.check(cfg, info, balance_fn=lambda k, b: 300.0)
        need = (30 + 12.57) / 0.14 + 20
        assert info["deepseek_balance_needed_cny"] == round(need, 2)
        assert info["deepseek_other_runs"] == {"other_run": {"cap_usd": 30.0, "spent_usd": 17.43, "remaining_usd": 12.57}}
        assert len(probs) == 1 and "other_run's remaining 12.57" in probs[0] and "CNY 300.00 <" in probs[0]
        assert preflight.check(cfg, {}, balance_fn=lambda k, b: 330.0) == []
        open(os.path.join(other, "DONE"), "w").close()
        info = {}
        assert preflight.check(cfg, info, balance_fn=lambda k, b: 300.0) == []
        assert info["deepseek_other_runs"]["other_run"]["remaining_usd"] == 0.0
        assert {f: os.path.getmtime(os.path.join(other, f)) for f in before} == before   # read only
        cfg["deepseek_balance_other_runs"] = ["no_such_run"]
        assert any("no_such_run: its DeepSeek budget could not be read" in p
                   for p in preflight.check(cfg, {}, balance_fn=lambda k, b: 999.0))
        cfg.update(deepseek_balance_check=False, deepseek_balance_other_runs=[], brain={"provider": "openai"})
        assert preflight.check(cfg) == ["brain.provider openai but no openai_key in the secrets dir"]
        p = os.path.join(cfg["secrets_dir"], "openai_key")
        open(p, "w").write(KEY + "openai_key")
        os.chmod(p, 0o600)
        assert preflight.check(cfg) == []
        ws_file = os.path.join(cfg["root"], "runs", "r1", "ws", "leak.txt")
        open(ws_file, "w").write(KEY + "openai_key")
        assert any("openai_key text occurs" in p for p in preflight.check(cfg))
