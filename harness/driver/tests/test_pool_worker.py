"""evaluator/pool_worker.py with real bash subprocesses and fakes for nvidia-smi / the model server."""
import json
import os
import subprocess
import tempfile
import time

import sys

import common  # noqa: F401  (test wiring: paths)
# evaluator/shard.py imports evaluator/common.py; the tests' common.py would shadow it, so swap it out here
sys.modules.pop("common", None)
sys.path.insert(0, os.path.join(common.HARNESS, "evaluator"))
import pool_queue as Q  # noqa: E402
import pool_worker as W  # noqa: E402
sys.modules["common"] = common  # pool_worker/shard hold evaluator's common already; files collected after this one need the tests' common


def _task(tid, argv, out, hours=1.0, kind="gpu_job", sid=None, sub_dir=None, queued=None, gpus=1):
    return {"id": tid, "kind": kind, "sid": sid, "sub_dir": sub_dir, "argv": argv, "out": out, "gpus": gpus,
            "hours": hours, "queued": queued if queued is not None else time.time()}


def _worker(tmp, hours=1.0, idle_s=600, nvidia_pids=lambda: [], **kw):
    pool, run = os.path.join(tmp, "pool"), os.path.join(tmp, "run")
    os.makedirs(os.path.join(run, "logs"))
    Q.ensure(pool)
    os.environ["TMPDIR"] = tmp
    w = W.Worker(pool, run, "w1", hours, idle_s, poll_s=0.05, nvidia_pids=nvidia_pids,
                 nvidia_sample=lambda: {"sm_pct": 0, "mem_mib": 0}, pkill=lambda *a: 1, **kw)
    w.gate_timeout_s = 0.3
    return w, pool, run


def _log(w):
    return [json.loads(x) for x in open(w.log_path)]


def test_runs_sbatch_file_times_out_and_cancels():
    with tempfile.TemporaryDirectory() as tmp:
        w, pool, run = _worker(tmp)
        assert w.start()
        sb = os.path.join(tmp, "job.sbatch")
        with open(sb, "w") as f:
            f.write("#!/bin/bash\n#SBATCH --gres=gpu:h200:1\n#SBATCH --time=5\nset -u\necho hi; echo tmp=$TMPDIR; "
                    "echo bashenv=${BASH_ENV:-none} bind=${APPTAINER_BINDPATH:-none} sess=${APPTAINERENV_AMR_SESSION:-none}\n")
        out = os.path.join(tmp, "out.txt")
        os.environ["BASH_ENV"] = "/etc/profile.d/cluster.sh"
        os.environ["APPTAINER_BINDPATH"] = "/scratch"
        os.environ["APPTAINERENV_AMR_SESSION"] = "leak"
        n = Q.enqueue(pool, _task("g1", ["bash", sb], out))
        assert w.run_task(n, Q.list_queue(pool)[0][1]) == "COMPLETED"
        text = open(out).read()
        assert "hi" in text and "bashenv=none bind=none sess=none" in text
        tmpdir = text.split("tmp=")[1].split()[0]
        assert tmpdir.startswith(w.tmp) and not os.path.exists(tmpdir)  # task tmp under the worker's, removed after
        where, _, _, t = Q.find(pool, "g1")
        assert where == "done" and t["state"] == "COMPLETED" and t["rc"] == 0 and t["started"] <= t["ended"]
        assert t["worker"] == "w1" and "pid" in t
        # TIMEOUT: a sleep longer than the task's hours is killed within a couple of ticks
        n = Q.enqueue(pool, _task("g2", ["bash", "-c", "sleep 30"], out, hours=0.2 / 3600))
        t0 = time.time()
        assert w.run_task(n, Q.find(pool, "g2")[3]) == "TIMEOUT" and time.time() - t0 < 10
        pid = Q.find(pool, "g2")[3]["pid"]  # the task's own process group is gone (not a machine-wide grep)
        assert subprocess.run(["pgrep", "-g", str(pid)], capture_output=True).returncode != 0
        # CANCELLED: the marker is honoured while the task runs
        n = Q.enqueue(pool, _task("g3", ["bash", "-c", "sleep 30"], out, hours=1.0))
        task = Q.find(pool, "g3")[3]
        import threading

        def cancel_soon():
            time.sleep(0.3)
            Q.cancel(pool, "g3")
        threading.Thread(target=cancel_soon).start()
        t0 = time.time()
        assert w.run_task(n, task) == "CANCELLED" and time.time() - t0 < 10
        events = [e["event"] for e in _log(w)]
        assert events.count("claim") == 3 and events.count("task_end") == 3 and events.count("sweep") == 3
        assert all(e["gate"] for e in _log(w) if e["event"] == "sweep")
        assert w.n_tasks == 3 and w.busy_s > 0


def test_warm_server_lifecycle(monkeypatch=None):
    with tempfile.TemporaryDirectory() as tmp:
        popened = []

        class FakeProc:
            def __init__(self, argv):
                self.argv, self.pid, self.rc = argv, 4242, None

            def poll(self):
                return self.rc

            def wait(self, *a):
                self.rc = 0
                return 0

            @property
            def returncode(self):
                return self.rc

        def popen(argv, **kw):
            p = FakeProc(argv)
            popened.append(p)
            if argv[0] != "apptainer":   # task subprocess: finish at once
                p.rc = 0
            return p
        w, pool, run = _worker(tmp, popen=popen)
        import shard
        # these patches are process-wide (os is shared): restore them, or every later test's os.killpg is a no-op
        saved = (W.shard.prepare_server, W.shard.server_cmd, W.wait_ready, W.os.killpg)
        try:
            W.shard.prepare_server = lambda sub, srv: {"pkg": srv + "/monitor", "sockdir": srv + "/sock", "admindir": srv + "/admin", "swork": srv}
            W.shard.server_cmd = lambda p, s: ["apptainer", "exec", "server", s["admindir"]]
            W.wait_ready = lambda *a, **k: None
            W.os.killpg = lambda *a: None
            for sid in ("s1", "s2"):
                sub = os.path.join(run, "submissions", sid)
                os.makedirs(os.path.join(sub, "eval"))
                with open(os.path.join(sub, "eval", "params.json"), "w") as f:
                    json.dump({"sif": "/i.sif", "model": "/m", "lib": "/l", "eval": "/e", "wall_cap_s": 10}, f)
            assert w.start()
            subs = {sid: os.path.join(run, "submissions", sid) for sid in ("s1", "s2")}
            names = [Q.enqueue(pool, _task("s1.k0", ["py", "shard.py", "--shard", "0"], "/dev/null", 0.3, "eval_shard", "s1", subs["s1"], 1.0)),
                     Q.enqueue(pool, _task("s1.k1", ["py", "shard.py", "--shard", "1"], "/dev/null", 0.3, "eval_shard", "s1", subs["s1"], 2.0)),
                     Q.enqueue(pool, _task("s2.k0", ["py", "shard.py", "--shard", "0"], "/dev/null", 0.3, "eval_shard", "s2", subs["s2"], 3.0)),
                     Q.enqueue(pool, _task("g1", ["bash", "-c", "true"], "/dev/null", 0.3, queued=4.0))]
            for _ in range(4):
                pick = w.pick(Q.list_queue(pool))
                assert w.run_task(*pick) == "COMPLETED"
            servers = [p for p in popened if p.argv[0] == "apptainer"]
            assert len(servers) == 2  # one per submission, s1 served twice warm
            tasks = [p for p in popened if p.argv[0] != "apptainer"]
            assert [("--server-dir" in p.argv) for p in tasks] == [True, True, True, False]
            srv_dirs = {p.argv[p.argv.index("--server-dir") + 1] for p in tasks[:2]}
            assert len(srv_dirs) == 1 and tasks[2].argv[-1] not in srv_dirs
            ev = [e["event"] for e in _log(w)]
            # order: start s1, claim k0, claim k1 (warm), stop s1 before s2's claim, start s2, stop s2 before g1's claim
            i_stop1, i_claim_s2 = ev.index("server_stop"), [i for i, e in enumerate(_log(w)) if e["event"] == "claim" and _log(w)[i]["task"] == "s2.k0"][0]
            assert i_stop1 < i_claim_s2
            i_stop2 = [i for i, e in enumerate(ev) if e == "server_stop"][1]
            i_claim_g1 = [i for i, e in enumerate(_log(w)) if e["event"] == "claim" and e["task"] == "g1"][0]
            assert i_stop2 < i_claim_g1
            assert [e["warm"] for e in _log(w) if e["event"] == "claim"] == [False, True, False, False]
            srv = list(srv_dirs)[0]
            assert srv.startswith(w.tmp) and "pool" not in os.path.basename(srv) and "w1" not in os.path.basename(srv)
        finally:
            W.shard.prepare_server, W.shard.server_cmd, W.wait_ready, W.os.killpg = saved

def test_gpu_gate_and_dirty_exit():
    with tempfile.TemporaryDirectory() as tmp:
        calls = {"n": 0}

        def pids():
            calls["n"] += 1
            return [1] if calls["n"] <= 2 else []
        w, pool, run = _worker(tmp, nvidia_pids=pids)
        w.poll_s = 0.01
        assert w.start()  # dirty for two polls then clean: start waits it out
        assert calls["n"] >= 3
    with tempfile.TemporaryDirectory() as tmp:
        w, pool, run = _worker(tmp, nvidia_pids=lambda: [7])
        w.poll_s = 0.01
        w.sleep = lambda s: None
        assert not w.start() and _log(w)[-1]["reason"] == "startup_failed"
    with tempfile.TemporaryDirectory() as tmp:  # a task leaves the GPU dirty: it still reaches done/, the worker exits 3
        calls = {"n": 0}

        def pids():  # clean for the start gate and the pre-claim gate, dirty from the post-task sweep on
            calls["n"] += 1
            return [] if calls["n"] <= 2 else [9]
        w, pool, run = _worker(tmp, nvidia_pids=pids)
        w.sleep = lambda s: None
        assert w.start()
        n = Q.enqueue(pool, _task("g1", ["bash", "-c", "true"], "/dev/null"))
        rc_state = w.run_task(n, Q.find(pool, "g1")[3])
        assert rc_state == "dirty" and Q.find(pool, "g1")[0] == "done" and Q.find(pool, "g1")[3]["state"] == "COMPLETED"
        assert w._dirty and _log(w)[-1]["event"] == "sweep" and _log(w)[-1]["gate"] is False

def test_exit_rules():
    with tempfile.TemporaryDirectory() as tmp:  # idle release
        w, pool, run = _worker(tmp, idle_s=0.2)
        assert w.start() and w.loop() == 0 and _log(w)[-1]["reason"] == "idle"
        assert not os.path.exists(w.tmp)
    with tempfile.TemporaryDirectory() as tmp:  # a pinned worker leaves idle only once it is min_age old
        w, pool, run = _worker(tmp, idle_s=0.1, min_age_s=0.6)
        assert w.start()
        t0 = time.time()
        assert w.loop() == 0 and _log(w)[-1]["reason"] == "idle" and time.time() - t0 >= 0.55
    with tempfile.TemporaryDirectory() as tmp:  # DONE
        w, pool, run = _worker(tmp, idle_s=0)
        assert w.start()
        open(os.path.join(run, "DONE"), "w").close()
        assert w.loop() == 0 and _log(w)[-1]["reason"] == "run_done"
    with tempfile.TemporaryDirectory() as tmp:  # deadline - 5 min
        w, pool, run = _worker(tmp, hours=0.08, idle_s=0)  # 288 s < 300 s guard
        assert w.start() and w.loop() == 0 and _log(w)[-1]["reason"] == "deadline"
    with tempfile.TemporaryDirectory() as tmp:  # a task that cannot fit and nothing else
        w, pool, run = _worker(tmp, hours=0.5, idle_s=0)
        assert w.start()
        Q.enqueue(pool, _task("big", ["bash", "-c", "true"], "/dev/null", hours=0.5))
        assert w.loop() == 0 and _log(w)[-1]["reason"] == "cannot_fit"
        assert Q.list_queue(pool)[0][1]["id"] == "big"  # left for a bigger worker
    with tempfile.TemporaryDirectory() as tmp:  # dirty exit code via loop
        calls = {"n": 0}

        def pids():
            calls["n"] += 1
            return [] if calls["n"] <= 2 else [9]
        w, pool, run = _worker(tmp, idle_s=0, nvidia_pids=pids)
        assert w.start()
        Q.enqueue(pool, _task("g1", ["bash", "-c", "true"], "/dev/null", hours=0.1))  # must fit the 1 h worker
        rc = w.loop()
        assert rc == 3 and _log(w)[-1]["reason"] == "dirty_gpu"
    with tempfile.TemporaryDirectory() as tmp:  # SIGTERM flag mid-task -> CANCELLED, exit 0
        w, pool, run = _worker(tmp, idle_s=0)
        assert w.start()
        Q.enqueue(pool, _task("g1", ["bash", "-c", "sleep 30"], "/dev/null", hours=0.1))
        import threading

        def term():
            time.sleep(0.3)
            w.stop_flag = True
        threading.Thread(target=term).start()
        assert w.loop() == 0 and Q.find(pool, "g1")[3]["state"] == "CANCELLED" and _log(w)[-1]["reason"] == "sigterm"



def test_sized_workers_claim_by_size_and_restrict_devices():
    env_echo = ["bash", "-c", 'echo "dev=${APPTAINERENV_CUDA_VISIBLE_DEVICES-all}"']
    with tempfile.TemporaryDirectory() as tmp:  # a 1-GPU worker leaves a 4-GPU task alone (no cannot_fit exit)
        w, pool, run = _worker(tmp, idle_s=0.3)
        assert w.start()
        Q.enqueue(pool, _task("g4", env_echo, os.path.join(tmp, "o4"), hours=0.1, gpus=4))
        assert w.loop() == 0 and _log(w)[-1]["reason"] == "idle"
        assert [t["id"] for _, t in Q.list_queue(pool)] == ["g4"]
    with tempfile.TemporaryDirectory() as tmp:  # a 4-GPU worker: its size first, a smaller task only after the wait
        w, pool, run = _worker(tmp, idle_s=0.5, gpus=4)
        assert w.start()
        o1, o4, o1old = (os.path.join(tmp, x) for x in ("o1", "o4", "o1old"))
        Q.enqueue(pool, _task("fresh1", env_echo, o1, hours=0.1, queued=time.time() - 1))
        Q.enqueue(pool, _task("g4", env_echo, o4, hours=0.1, gpus=4))
        assert w.loop() == 0 and _log(w)[-1]["reason"] == "idle"
        assert Q.find(pool, "g4")[3]["state"] == "COMPLETED" and open(o4).read().strip() == "dev=all"
        assert [t["id"] for _, t in Q.list_queue(pool)] == ["fresh1"]                  # still waiting for a 1-GPU worker
        Q.enqueue(pool, _task("old1", env_echo, o1old, hours=0.1, queued=time.time() - W.SMALLER_WAIT_S - 5))
        assert w.start() and w.loop() == 0                                             # (a worker's next life)
        assert Q.find(pool, "old1")[3]["state"] == "COMPLETED" and open(o1old).read().strip() == "dev=0"
        assert w.devices_env(2) == {"APPTAINERENV_CUDA_VISIBLE_DEVICES": "0,1", "CUDA_VISIBLE_DEVICES": "0,1"}
        assert w.devices_env(4) == {} and Q.workers(pool)["w1"]["gpus"] == 4
        import shutil
        shutil.rmtree(os.path.join(run, "logs"))                                       # logs/ moved away under it
        w._log(event="sample")
        assert _log(w)[-1]["event"] == "sample"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
