"""gpu_job validation (budget, concurrency, limits, script-under-/ws), sbatch build, submit and accounting."""
import os
import tempfile

import common
import fakes


def _brain(tmp, **over):
    return common.build_brain(tmp, cfg_over=over)


def _script(ws):
    os.makedirs(ws, exist_ok=True)
    p = os.path.join(ws, "train.sh")
    with open(p, "w") as f:
        f.write("echo hi\n")
    return "/ws/train.sh"


def test_rejects_script_outside_ws():
    with tempfile.TemporaryDirectory() as tmp:
        b = _brain(tmp)
        r = b.gpu.gpu_job("/etc/passwd", 1, 1)
        assert "error" in r and "/ws" in r["error"]


def test_rejects_too_many_gpus_and_hours():
    with tempfile.TemporaryDirectory() as tmp:
        b = _brain(tmp)
        s = _script(b.cfg["_ws_dir"])
        assert "error" in b.gpu.gpu_job(s, 99, 1)
        assert "error" in b.gpu.gpu_job(s, 1, 999)


def test_rejects_over_gpu_budget():
    with tempfile.TemporaryDirectory() as tmp:
        b = _brain(tmp, gpu_hours=2, hours_per_job=12, gpus_per_job=4)
        s = _script(b.cfg["_ws_dir"])
        r = b.gpu.gpu_job(s, 2, 4)   # 8 H200-h > 2
        assert "error" in r and "budget" in r["error"]


def test_concurrency_cap():
    with tempfile.TemporaryDirectory() as tmp:
        b = _brain(tmp, max_concurrent_gpus=2, gpus_per_job=4)
        s = _script(b.cfg["_ws_dir"])
        assert "job_id" in b.gpu.gpu_job(s, 2, 1)     # 2 in flight
        r = b.gpu.gpu_job(s, 2, 1)                     # would be 4 > 2
        assert "error" in r and "concurrent" in r["error"]


def test_submit_writes_sbatch_and_registers():
    with tempfile.TemporaryDirectory() as tmp:
        sched = fakes.FakeSlurm()
        b = common.build_brain(tmp, scheduler=sched)
        s = _script(b.cfg["_ws_dir"])
        r = b.gpu.gpu_job(s, 2, 3)
        assert "job_id" in r and sched.submitted
        sbatch = open(sched.submitted[0][1]).read()
        assert "--gres=gpu:h200:2" in sbatch and "--network none" in sbatch and "deepseek_shim" in sbatch
        assert "--partition=gpu_h200_preempt" in sbatch and "--qos=gpu48" in sbatch
        reg = b.state.registry("gpu_jobs")[r["job_id"]]
        assert reg["gpus"] == 2 and reg["state"] == "submitted"


def test_accounting_charges_on_completion():
    with tempfile.TemporaryDirectory() as tmp:
        sched = fakes.FakeSlurm()
        b = common.build_brain(tmp, scheduler=sched)
        s = _script(b.cfg["_ws_dir"])
        jid = b.gpu.gpu_job(s, 2, 3)["job_id"]
        sched.poll_result = {"state": "COMPLETED", "elapsed_h": 1.5}
        b.gpu.poll_and_account()
        assert abs(b.budget.gpu_charged_hours() - 3.0) < 1e-9     # 2 gpus x 1.5 h
        assert b.state.registry("gpu_jobs")[jid]["charged"] is True



def test_devtrain_bound_read_only_in_gpu_jobs_and_sandbox_only_when_configured():
    """an earlier round: the provided dev-train is bound read-only at /data/train in every gpu_job and in the sandbox, never
    copied into /ws; without devtrain_dir nothing changes."""
    import gpu
    with tempfile.TemporaryDirectory() as tmp:
        sched = fakes.FakeSlurm()
        train = os.path.join(tmp, "devtrain")
        os.makedirs(train)
        b = common.build_brain(tmp, scheduler=sched, cfg_over={"devtrain_dir": train})
        b.gpu.gpu_job(_script(b.cfg["_ws_dir"]), 1, 1)
        assert f"-B {train}:/data/train:ro" in open(sched.submitted[0][1]).read()
        assert gpu._bind_lines("w", "m", "/x/lib", "p")[-1] == "-B /x/eval:/opt/amr/eval:ro"
        assert gpu._bind_lines("w", "m", "/x/lib", "p", train)[-1] == f"-B {train}:/data/train:ro"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
