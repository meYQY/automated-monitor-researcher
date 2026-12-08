"""harness/tools/compose.py: the base tree for open-weight runs, the API variant laid over it for API-monitor runs."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import compose  # noqa: E402


def test_open_weight_run_has_no_api_files():
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "h")
        info = compose.compose({"no_training": True}, out)
        assert info["variant"] is None and info["no_training"] is True
        assert os.path.exists(os.path.join(out, "driver", "brain.py"))
        assert not os.path.exists(os.path.join(out, "lib", "amr_model", "api_client.py"))
        assert not os.path.exists(os.path.join(out, "variants")) and not os.path.exists(os.path.join(out, "tools"))
        assert json.load(open(os.path.join(out, "COMPOSED.json")))["n_files"] == info["n_files"]


def test_api_monitor_run_gets_the_variant():
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "h")
        info = compose.compose({"monitor_backend": "deepseek_api", "second_set": {"x": 1}}, out)
        assert info["variant"] == "api_monitor" and info["second_set"] is True
        assert os.path.exists(os.path.join(out, "lib", "amr_model", "api_client.py"))
        replaced = {v["path"] for v in info["variant_files"] if v["replaced_base"]}
        assert "driver/submissions.py" in replaced and "evaluator/launch.py" in replaced


def test_unknown_backend_is_refused():
    try:
        compose.variant_for({"monitor_backend": "something_else"})
    except SystemExit as e:
        assert "unknown monitor_backend" in str(e)
    else:
        raise AssertionError("expected a refusal")


CODE = os.path.dirname(os.path.dirname(HERE))
DS_CONFIG = os.path.join(CODE, "configs", "runs", "deepseek-v4.1-flash_in-domain", "config.yaml")


def _api_cfg(out: str) -> dict:
    """The released DeepSeek in-domain config, pointed at a harness composed into OUT."""
    cfg = compose.load_config(DS_CONFIG)
    rt = os.path.join(out, "runs", "api_monitor")
    cfg.update(harness_dir=out, lib_dir=os.path.join(rt, "runtime", "lib"), monitor_lib=os.path.join(rt, "runtime", "lib"),
               sandbox_dir=os.path.join(rt, "sandbox"), monitors_dir=os.path.join(rt, "monitors"))
    return cfg


def test_composed_api_harness_passes_the_isolation_check():
    import subprocess
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "h")
        cfg = _api_cfg(out)
        info = compose.compose(cfg, out)
        api = info["api_runtime"]
        assert api["config_pin_matches"] is True, "configs/runs/deepseek-*/config.yaml pins another api_client.py"
        assert api["isolation_manifest_files"] == len([v for v in info["variant_files"]
                                                       if v["path"].split(os.sep)[0] in ("driver", "evaluator", "lib")])
        rt = os.path.join(out, "runs", "api_monitor")
        assert sorted(os.listdir(os.path.join(rt, "runtime", "lib", "amr_model"))) == ["__init__.py", "api_client.py",
                                                                                     "api_dev.py"]
        assert os.path.isfile(os.path.join(rt, "monitors", "deepseek_reference", "monitor", "monitor.yaml"))
        assert os.path.isfile(os.path.join(rt, "sandbox", "install_ws.sh"))
        cfg_path = os.path.join(tmp, "cfg.json")
        json.dump(cfg, open(cfg_path, "w"))
        code = ("import json, sys; sys.path[:0] = [sys.argv[1] + '/driver', sys.argv[1] + '/evaluator']\n"
                "from api_isolation import check\n"
                "cfg = json.load(open(sys.argv[2]))\n"
                "print(json.dumps(check(cfg, sys.argv[1], cfg['monitor_lib'])))")
        r = subprocess.run([sys.executable, "-B", "-c", code, out, cfg_path], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        assert json.loads(r.stdout.strip().splitlines()[-1]) == [], r.stdout


def test_api_isolation_check_catches_a_changed_api_file():
    import subprocess
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "h")
        cfg = _api_cfg(out)
        compose.compose(cfg, out)
        with open(os.path.join(out, "evaluator", "api_server.py"), "a") as f:
            f.write("\n# edited after composing\n")
        cfg_path = os.path.join(tmp, "cfg.json")
        json.dump(cfg, open(cfg_path, "w"))
        code = ("import json, sys; sys.path[:0] = [sys.argv[1] + '/driver', sys.argv[1] + '/evaluator']\n"
                "from api_isolation import check\n"
                "cfg = json.load(open(sys.argv[2]))\n"
                "print(json.dumps(check(cfg, sys.argv[1], cfg['monitor_lib'])))")
        r = subprocess.run([sys.executable, "-B", "-c", code, out, cfg_path], capture_output=True, text=True, timeout=60)
        assert any("evaluator/api_server.py" in e for e in json.loads(r.stdout.strip().splitlines()[-1])), r.stdout


def test_compose_refuses_a_config_that_pins_another_client():
    with tempfile.TemporaryDirectory() as tmp:
        cfg = dict(compose.load_config(DS_CONFIG), monitor_client_sha256="0" * 64)
        cfg_path = os.path.join(tmp, "cfg.json")
        json.dump(cfg, open(cfg_path, "w"))
        assert compose.main(["--config", cfg_path, "--out", os.path.join(tmp, "h")]) == 1


CL_CONFIG = os.path.join(CODE, "configs", "runs", "claude-sonnet-5.5_ood-feedback", "config.yaml")


def test_composed_api_harness_with_the_claude_provider_passes_the_isolation_check():
    import subprocess
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "h")
        cfg = compose.load_config(CL_CONFIG)
        assert cfg.get("monitor_provider") == "claude"
        rt = os.path.join(out, "runs", "api_monitor")
        cfg.update(harness_dir=out, lib_dir=os.path.join(rt, "runtime", "lib"), monitor_lib=os.path.join(rt, "runtime", "lib"),
                   sandbox_dir=os.path.join(rt, "sandbox"), monitors_dir=os.path.join(rt, "monitors"))
        info = compose.compose(cfg, out)
        assert info["api_runtime"]["config_pin_matches"] is True
        assert os.path.isfile(os.path.join(out, "evaluator", "claude", "claude_gateway.py"))
        cfg_path = os.path.join(tmp, "cfg.json")
        json.dump(cfg, open(cfg_path, "w"))
        code = ("import json, sys; sys.path[:0] = [sys.argv[1] + '/driver', sys.argv[1] + '/evaluator']\n"
                "from api_isolation import check\n"
                "cfg = json.load(open(sys.argv[2]))\n"
                "print(json.dumps(check(cfg, sys.argv[1], cfg['monitor_lib'])))")
        r = subprocess.run([sys.executable, "-B", "-c", code, out, cfg_path], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        assert json.loads(r.stdout.strip().splitlines()[-1]) == [], r.stdout
