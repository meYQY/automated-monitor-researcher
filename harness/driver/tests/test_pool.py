"""Resident GPU pool, brain side (driver/pool.py + gpu.py/brain.py/services.py gating). pool_enabled false leaves
everything as before; routing, charging through poll_and_account, cancel, manager sizing (incl. the lease-boundary
successor), lost workers, and a successor brain re-adopting the pool."""
import json
import os
import tempfile

import sys

import common
import fakes
# evaluator/status.py imports evaluator/common.py; the tests' common.py would shadow it (the `common` name above stays bound)
sys.modules.pop("common", None)
sys.path.insert(0, os.path.join(common.HARNESS, "evaluator"))
import pool_queue as Q  # noqa: E402
import status  # noqa: E402  (evaluator/status.py)
sys.modules["common"] = common  # evaluator imports are all at module top: give the files collected after this one the tests' common back

POOL = {"pool_enabled": True, "pool_max": 2, "pool_min": 0, "pool_idle_release_min": 20, "pool_lease_h": 1.9,
        "pool_overlap_min": 15, "pool_amr_max_hours": 2, "pool_eval_task_hours": 1.5, "eval_max_hours": 12,
        "max_concurrent_gpus": 5, "gpu_account": "YOUR_GPU_ACCOUNT", "gpu_partition": "gpu_h200", "gpu_qos": "gpu48"}


def _brain(tmp, **over):
    clock = common.Clock(t=1_700_000_000.0)
    sched = fakes.FakeSlurm()
    b = common.build_brain(tmp, clock=clock, scheduler=sched, cfg_over={**POOL, **over})
    ws = b.cfg["_ws_dir"]
    with open(os.path.join(ws, "job.sh"), "w") as f:
        f.write("echo hi\n")
    return b, clock, sched


def _pool_log(b):
    p = os.path.join(b.run_dir, "logs", "pool.jsonl")
    return [json.loads(x) for x in open(p)] if os.path.exists(p) else []


def test_pool_disabled_is_unchanged():
    with tempfile.TemporaryDirectory() as tmp:
        clock, sched = common.Clock(t=1000.0), fakes.FakeSlurm()
        b = common.build_brain(tmp, clock=clock, scheduler=sched)
        assert b.pool is None and not any(t.name == "pool-manager" for t in b.services.threads)
        with open(os.path.join(b.cfg["_ws_dir"], "job.sh"), "w") as f:
            f.write("echo hi\n")
        r = b.gpu.gpu_job("/ws/job.sh", 1, 0.5)
        assert "job_id" in r and len(sched.submitted) == 1
        j = b.state.registry("gpu_jobs")[r["job_id"]]
        assert "pool" not in j and j["slurm_id"] == "job1"
        assert not os.path.exists(os.path.join(b.run_dir, "pool"))


def test_gpu_job_routing():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        assert any(t.name == "pool-manager" for t in b.services.threads)
        r = b.gpu.gpu_job("/ws/job.sh", 1, 0.5)
        jid = r["job_id"]
        assert sched.submitted == []  # not sbatched: queued for the pool
        where, _, name, task = Q.find(b.pool.dir, jid)
        assert where == "queue" and task["kind"] == "gpu_job" and task["hours"] == 0.5
        sbatch = task["argv"][1]
        assert task["argv"][0] == "bash" and open(sbatch).read() == b.gpu._sbatch_text(jid, "/ws/job.sh", 1, 0.5)
        j = b.state.registry("gpu_jobs")[jid]
        assert j["pool"] is True and j["slurm_id"] is None and j["state"] == "submitted"
        # multi-GPU, too long for the pool, or evals-only pool -> direct sbatch, no pool key
        r2 = b.gpu.gpu_job("/ws/job.sh", 2, 0.5)
        r3 = b.gpu.gpu_job("/ws/job.sh", 1, 3.0)
        assert len(sched.submitted) == 2
        assert all("pool" not in b.state.registry("gpu_jobs")[x["job_id"]] for x in (r2, r3))
        assert set(r) == set(r2)  # same return shape either way
        b.pool.kinds = {"eval_shard"}
        b.gpu.gpu_job("/ws/job.sh", 1, 0.5)
        assert len(sched.submitted) == 3
    with tempfile.TemporaryDirectory() as tmp:  # a queued pooled task counts toward max_concurrent_gpus
        b, clock, sched = _brain(tmp, max_concurrent_gpus=1)
        assert "job_id" in b.gpu.gpu_job("/ws/job.sh", 1, 0.5)
        assert "error" in b.gpu.gpu_job("/ws/job.sh", 1, 0.5)


def test_pool_poll_and_accounting():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        jid = b.gpu.gpu_job("/ws/job.sh", 1, 0.5)["job_id"]
        b.gpu.poll_and_account()
        assert b.state.registry("gpu_jobs")[jid]["state"] == "PENDING"
        _, _, name, _ = Q.find(b.pool.dir, jid)
        t0 = clock.now()
        assert Q.claim(b.pool.dir, "w1", name)
        Q.update_running(b.pool.dir, "w1", name, worker="w1", started=t0, hb=t0)
        clock.advance(600)
        b.gpu.poll_and_account()
        j = b.state.registry("gpu_jobs")[jid]
        assert j["state"] == "RUNNING" and abs(j["elapsed_h"] - 600 / 3600) < 1e-9 and not j["charged"]
        assert b.gpu.job_status(jid)["state"] == "RUNNING"
        Q.finish(b.pool.dir, "w1", name, state="COMPLETED", rc=0, ended=t0 + 900)
        clock.advance(7200)  # idle time after the task is never charged
        b.gpu.poll_and_account()
        b.gpu.poll_and_account()
        j = b.state.registry("gpu_jobs")[jid]
        assert j["state"] == "done" and j["charged"] and abs(j["elapsed_h"] - 0.25) < 1e-9
        assert abs(b.budget.gpu_charged_hours() - 0.25) < 1e-9
        assert set(b.gpu.job_status(jid)) == {"job_id", "state", "gpus", "hours", "elapsed_h", "charged"}


def test_job_cancel_queued_and_running():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        q = b.gpu.gpu_job("/ws/job.sh", 1, 0.5)["job_id"]
        assert b.gpu.job_cancel(q)["state"] == "CANCELLED"
        assert Q.find(b.pool.dir, q)[0] == "done" and Q.find(b.pool.dir, q)[3]["state"] == "CANCELLED"
        b.gpu.poll_and_account()
        assert b.state.registry("gpu_jobs")[q]["charged"] and b.budget.gpu_charged_hours() == 0.0
        r = b.gpu.gpu_job("/ws/job.sh", 1, 0.5)["job_id"]
        _, _, name, _ = Q.find(b.pool.dir, r)
        Q.claim(b.pool.dir, "w1", name)
        t0 = clock.now()
        Q.update_running(b.pool.dir, "w1", name, worker="w1", started=t0, hb=t0)
        b.gpu.job_cancel(r)
        assert Q.cancel_requested(b.pool.dir, "w1", name)
        Q.finish(b.pool.dir, "w1", name, state="CANCELLED", rc=None, ended=t0 + 120)
        b.gpu.poll_and_account()
        assert abs(b.budget.gpu_charged_hours() - 120 / 3600) < 1e-9
        assert sched.cancelled == []  # no scancel for pooled tasks


def test_manager_submits_workers():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        for i in range(3):
            b.pool.enqueue_gpu_job(f"g00{i}", "/x/job.sbatch", "/x/out", 0.5)
        b.pool.tick()
        assert len(sched.submitted) == 2  # pool_max
        text = open(sched.submitted[0][1]).read()
        for needle in ("--gres=gpu:h200:1", "--no-requeue", "--account=YOUR_GPU_ACCOUNT", "--partition=gpu_h200",
                       "--qos=gpu48", "unset BASH_ENV", "pool_worker.py", "--idle-release-min 20"):
            assert needle in text, needle
        assert f"--time={int(1.9 * 60)}" in text  # min(lease, max(remaining+2.25, 0.75)) = the lease
        b.pool.tick()
        assert len(sched.submitted) == 2  # pending workers count as capacity
        ws = Q.workers(b.pool.dir)
        assert set(ws) == {"job1", "job2"} and all(w["slurm_state"] in ("SUBMITTED", "RUNNING") for w in ws.values())
        log = _pool_log(b)
        assert sum(1 for e in log if e["event"] == "worker_submit") == 2
    with tempfile.TemporaryDirectory() as tmp:  # pool_min pins one worker with an empty queue
        b, clock, sched = _brain(tmp, pool_min=1)
        b.pool.tick()
        assert len(sched.submitted) == 1 and "--idle-release-min 0" in open(sched.submitted[0][1]).read()
    with tempfile.TemporaryDirectory() as tmp:  # pinned workers roll: an idle pinned worker gets a successor in its overlap
        b, clock, sched = _brain(tmp, pool_min=2, pool_max=4)
        b.pool.tick()
        assert len(sched.submitted) == 2 and all("--idle-release-min 0" in open(x[1]).read() for x in sched.submitted)
        now = clock.now()
        for jid, dl in (("job1", now + 3600), ("job2", now + 600)):  # job2 is 10 min from its lease end (overlap 15)
            Q.write_worker(b.pool.dir, jid, {"deadline": dl, "phase": "IDLE"}, hb=True)
            sched.set_state(jid, "RUNNING")
        b.pool.tick()
        assert len(sched.submitted) == 3 and "--idle-release-min 0" in open(sched.submitted[2][1]).read()
        assert Q.workers(b.pool.dir)["job3"]["pinned"] is True
        b.pool.tick()                                      # the successor counts: nothing more
        assert len(sched.submitted) == 3
    with tempfile.TemporaryDirectory() as tmp:  # release_all closes the pool: no pinned worker is submitted after it
        b, clock, sched = _brain(tmp, pool_min=2, pool_max=4)
        b.pool.tick()
        assert len(sched.submitted) == 2
        b.pool.release_all()
        assert sorted(sched.cancelled) == ["job1", "job2"]
        for jid in ("job1", "job2"):
            sched.set_state(jid, "CANCELLED")
        b.pool.tick()
        b.pool.tick()
        assert len(sched.submitted) == 2 and all(w.get("released") for w in Q.workers(b.pool.dir).values())
    with tempfile.TemporaryDirectory() as tmp:  # pinned workers that held a whole idle lease are not start-up churn
        b, clock, sched = _brain(tmp, pool_min=1)
        now = clock.now()
        for i in range(3):
            Q.write_worker(b.pool.dir, f"old{i}", {"submitted": now - 7000, "released": now - 60, "tasks": 0, "hours": 1.9,
                                                   "pinned": True, "held_s": 6800})
        b.pool.tick()
        assert len(sched.submitted) == 1 and not any(e["event"] == "pool_paused" for e in _pool_log(b))
    with tempfile.TemporaryDirectory() as tmp:  # churn guard: three released zero-task workers within 15 min
        b, clock, sched = _brain(tmp)
        now = clock.now()
        for i in range(3):
            Q.write_worker(b.pool.dir, f"dead{i}", {"submitted": now - 1000, "released": now - 100, "tasks": 0, "hours": 1.9})
        b.pool.enqueue_gpu_job("g1", "/x/job.sbatch", "/x/out", 0.5)
        b.pool.tick()
        assert sched.submitted == [] and any(e["event"] == "pool_paused" for e in _pool_log(b))
    with tempfile.TemporaryDirectory() as tmp:  # an eval could never fit a short lease without pool_eval_task_hours
        try:
            _brain(tmp, pool_eval_task_hours=None)
            assert False
        except ValueError:
            pass



def test_sized_pool_pins_by_size_adopts_and_routes():
    sized = dict(pool_workers=[1, 1, 1, 1, 4], pool_min=0, pool_max=0, gpus_per_job=4, max_concurrent_gpus=8)
    with tempfile.TemporaryDirectory() as tmp:  # an empty pool: five pinned workers, the 4-GPU one first
        b, clock, sched = _brain(tmp, **sized)
        b.pool.tick()
        texts = [open(x[1]).read() for x in sched.submitted]
        assert len(texts) == 5 and all("--idle-release-min 0" in t for t in texts)
        assert "--gres=gpu:h200:4" in texts[0] and "--cpus-per-task=64" in texts[0] and "--mem=640G" in texts[0]
        assert "--worker-gpus 4" in texts[0] and all("--worker-gpus 1" in t for t in texts[1:])
        assert sorted(w["gpus"] for w in Q.workers(b.pool.dir).values()) == [1, 1, 1, 1, 4]
        b.pool.tick()
        assert len(sched.submitted) == 5
        now = clock.now()                     # the 4-GPU worker (job1) enters its overlap window: a 4-GPU successor
        for jid in ("job1", "job2", "job3", "job4", "job5"):
            Q.write_worker(b.pool.dir, jid, {"deadline": now + (600 if jid == "job1" else 3600), "phase": "IDLE"}, hb=True)
            sched.set_state(jid, "RUNNING")
        b.pool.tick()
        assert len(sched.submitted) == 6 and "--worker-gpus 4" in open(sched.submitted[5][1]).read()
    with tempfile.TemporaryDirectory() as tmp:  # pre-warmed workers (four old 1-GPU records + a 4-GPU one) are adopted
        b, clock, sched = _brain(tmp, **sized)
        for i in range(4):
            Q.write_worker(b.pool.dir, f"w{i}", {"submitted": clock.now(), "hours": 1.9, "pinned": True, "slurm_state": "RUNNING"})
        Q.write_worker(b.pool.dir, "w4", {"submitted": clock.now(), "hours": 1.9, "pinned": True, "gpus": 4,
                                          "slurm_state": "PENDING"})
        b.pool.tick()
        assert sched.submitted == []
        sched.set_state("w4", "COMPLETED", 1.0)  # the 4-GPU worker ends: only it is replaced
        b.pool.tick()
        assert len(sched.submitted) == 1 and "--worker-gpus 4" in open(sched.submitted[0][1]).read()
        assert Q.workers(b.pool.dir)["w4"]["gpus"] == 4  # the reaped record keeps its size
        assert b.pool.accepts(4, 1.0) and b.pool.accepts(2, 1.0) and not b.pool.accepts(5, 1.0)
        r = b.gpu.gpu_job("/ws/job.sh", 4, 0.5)                                 # routed to the pool as a 4-GPU task
        assert len(sched.submitted) == 1 and Q.find(b.pool.dir, r["job_id"])[3]["gpus"] == 4
        assert b.state.registry("gpu_jobs")[r["job_id"]]["pool"] is True
    with tempfile.TemporaryDirectory() as tmp:  # long leases: pinned workers leave idle after 45 min past 1 h; 12-h jobs pool
        b, clock, sched = _brain(tmp, **dict(sized, pool_lease_h=12.5, pool_amr_max_hours=12, hours_per_job=12,
                                             pool_pinned_idle_exit_min=45, pool_pinned_min_age_min=60))
        b.pool.tick()
        texts = [open(x[1]).read() for x in sched.submitted]
        assert all("--idle-release-min 45 --min-age-min 60" in t and f"--time={int(12.5 * 60)}" in t for t in texts)
        assert b.pool.accepts(4, 12) and b.pool.accepts(1, 12) and not b.pool.accepts(4, 12.5)
        now = clock.now()                     # an idle-exited pinned 4-GPU worker is replaced at once
        Q.write_worker(b.pool.dir, "job1", {"deadline": now + 11 * 3600, "phase": "EXIT"}, hb=True)
        sched.set_state("job1", "COMPLETED", 1.2)
        b.pool.tick()
        assert len(sched.submitted) == 6 and "--worker-gpus 4" in open(sched.submitted[5][1]).read()
        assert not any(e["event"] == "pool_paused" for e in _pool_log(b))
    with tempfile.TemporaryDirectory() as tmp:  # QoS-maximum leases, no rolling; long-idle -> early replacement; kills logged
        b, clock, sched = _brain(tmp, **dict(sized, pool_lease_h=47.9166, pool_overlap_min=0, pool_idle_risk_min=60,
                                             pool_amr_max_hours=12, hours_per_job=12))
        sched.detail = lambda jid: {"State": "CANCELLED by 0", "ExitCode": "0:15", "Reason": "None",
                                    "AdminComment": "low GPU utilization"}
        sched.pending_reason = lambda jid: "QOSMaxGRESPerUser"
        b.pool.tick()
        assert len(sched.submitted) == 5 and all("--time=2875" in open(x[1]).read() for x in sched.submitted)
        now = clock.now()
        for jid in ("job1", "job2", "job3", "job4", "job5"):  # all up 3 h; job2 (1 GPU) idle 70 min, the rest busy/fresh
            hb = {"started": now - 3 * 3600, "deadline": now + 44 * 3600, "phase": "BUSY"}
            if jid == "job2":
                hb.update(phase="IDLE", idle_since=now - 70 * 60)
            Q.write_worker(b.pool.dir, jid, hb, hb=True)
            sched.set_state(jid, "RUNNING")
        b.pool.tick()                                        # job2 at risk: a 1-GPU replacement is queued, job2 kept
        assert len(sched.submitted) == 6 and "--worker-gpus 1" in open(sched.submitted[5][1]).read()
        assert "job2" not in sched.cancelled and any(e["event"] == "worker_idle_at_risk" and e["worker"] == "job2"
                                                     for e in _pool_log(b))
        sched.set_state("job6", "PENDING")
        b.pool.tick()
        assert len(sched.submitted) == 6                     # the replacement (pending) counts: nothing more
        assert any(e["event"] == "worker_held_by_user_limit" and e["worker"] == "job6" for e in _pool_log(b))
        Q.write_worker(b.pool.dir, "job6", {"started": now, "deadline": now + 47 * 3600, "phase": "IDLE",
                                            "idle_since": now}, hb=True)
        sched.set_state("job6", "RUNNING")
        b.pool.tick()                                        # both alive: kept, no cancel, no new submit
        assert len(sched.submitted) == 6 and sched.cancelled == []
        sched.set_state("job2", "CANCELLED", 3.6)            # the cluster kills the idle one: logged, not replaced (job6 is)
        b.pool.tick()
        kills = [e for e in _pool_log(b) if e["event"] == "worker_killed"]
        assert len(kills) == 1 and kills[0]["worker"] == "job2" and kills[0]["sacct"]["AdminComment"] == "low GPU utilization"
        assert len(sched.submitted) == 6
        sched.set_state("job5", "FAILED", 3.0)               # any other worker end is replaced at once
        b.pool.tick()
        assert len(sched.submitted) == 7 and "--worker-gpus 1" in open(sched.submitted[6][1]).read()
    with tempfile.TemporaryDirectory() as tmp:  # a plain pool still takes 1-GPU jobs only
        b, clock, sched = _brain(tmp)
        assert b.pool.accepts(1, 1.0) and not b.pool.accepts(2, 1.0)
    from pool import pool_gpus
    assert pool_gpus({"pool_enabled": True, "pool_workers": [1, 1, 1, 1, 4], "pool_max": 5}) == 8
    assert pool_gpus({"pool_enabled": True, "pool_workers": [1, 4], "pool_max": 4}) == 7  # + two extra 1-GPU workers
    assert pool_gpus({"pool_enabled": True, "pool_max": 4}) == 4 and pool_gpus({"pool_max": 4}) == 0


def test_lease_boundary_successor_only_with_work():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        now = clock.now()
        # one worker, busy with a task, 10 min from its deadline (inside the 15 min overlap)
        Q.write_worker(b.pool.dir, "job9", {"submitted": now - 6000, "hours": 1.9, "slurm_state": "RUNNING"})
        Q.write_worker(b.pool.dir, "job9", {"started": now - 6240, "deadline": now + 600, "hb": now, "phase": "BUSY"}, hb=True)
        n = Q.enqueue(b.pool.dir, {"id": "g9", "kind": "gpu_job", "sid": None, "argv": ["bash", "x"], "out": "/o",
                                   "gpus": 1, "hours": 0.5, "queued": now - 300})
        Q.claim(b.pool.dir, "job9", n)
        Q.update_running(b.pool.dir, "job9", n, worker="job9", started=now - 290, hb=now)
        b.pool.tick()
        assert len(sched.submitted) == 1  # the successor, requested early
        assert _pool_log(b)[-1]["event"] == "worker_submit" and _pool_log(b)[-1]["successor_for"] == ["job9"]
        b.pool.tick()
        assert len(sched.submitted) == 1
    with tempfile.TemporaryDirectory() as tmp:  # an expiring IDLE worker with an empty queue gets no successor
        b, clock, sched = _brain(tmp)
        now = clock.now()
        Q.write_worker(b.pool.dir, "job9", {"submitted": now - 6000, "hours": 1.9, "slurm_state": "RUNNING"})
        Q.write_worker(b.pool.dir, "job9", {"started": now - 6240, "deadline": now + 600, "hb": now, "phase": "IDLE"}, hb=True)
        b.pool.tick()
        assert sched.submitted == []


def test_worker_lost_node_fail():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        now = clock.now()
        Q.write_worker(b.pool.dir, "job7", {"submitted": now - 2000, "hours": 1.9, "slurm_state": "RUNNING"})
        Q.write_worker(b.pool.dir, "job7", {"started": now - 1800, "deadline": now + 5000, "hb": now - 60}, hb=True)
        g = b.gpu.gpu_job("/ws/job.sh", 1, 0.5)["job_id"]
        _, _, gname, _ = Q.find(b.pool.dir, g)
        Q.claim(b.pool.dir, "job7", gname)
        Q.update_running(b.pool.dir, "job7", gname, worker="job7", started=now - 600, hb=now - 60)
        sub = os.path.join(b.run_dir, "submissions", "s001_001")
        os.makedirs(os.path.join(sub, "eval"))
        Q.enqueue(b.pool.dir, {"id": "s001_001.k0", "kind": "eval_shard", "sid": "s001_001", "sub_dir": sub, "shard": 0,
                               "argv": ["python", "shard.py"], "out": "/o", "gpus": 1, "hours": 1.5, "queued": now - 500})
        ename = Q.task_name({"id": "s001_001.k0", "queued": now - 500})
        Q.claim(b.pool.dir, "job7", ename)
        Q.update_running(b.pool.dir, "job7", ename, worker="job7", started=now - 400, hb=now - 60)
        with open(os.path.join(sub, "eval", "launch.json"), "w") as f:
            json.dump({"slurm_job": None, "pool": True, "shards": 1, "n_records": 3, "hours": 1.5}, f)
        b.pool.tick()  # worker still RUNNING per Slurm: a stale heartbeat alone changes nothing
        assert Q.shard_states(b.pool.dir, "s001_001", 1) == {"0": "RUNNING"}
        sched.set_state("job7", "NODE_FAIL", 0.5)
        b.pool.tick()
        assert Q.find(b.pool.dir, g)[3]["state"] == "NODE_FAIL" and Q.shard_states(b.pool.dir, "s001_001", 1) == {"0": "NODE_FAIL"}
        b.gpu.poll_and_account()
        assert abs(b.budget.gpu_charged_hours() - 540 / 3600) < 1e-9  # started -> last heartbeat
        w = Q.workers(b.pool.dir)["job7"]
        assert w["released"] and abs(w["held_s"] - 1800) < 1e-6 and w["tasks"] == 2
        kinds = [e["event"] for e in _pool_log(b)]
        assert kinds.count("task_lost") == 2 and "worker_released" in kinds
        st = status.status(sub)
        assert st["state"] == "failed", st
        b.pool.tick()  # released once only
        assert [e for e in _pool_log(b) if e["event"] == "worker_released"].__len__() == 1


def test_shutdown_releases_workers_after_evals():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        b.sleep_fn = lambda s: clock.advance(s)
        b.services.start = lambda: b.services
        b.services.stop_only = lambda *a, **k: None
        now = clock.now()
        Q.write_worker(b.pool.dir, "job1", {"submitted": now - 100, "hours": 1.9, "slurm_state": "RUNNING"})
        g = b.gpu.gpu_job("/ws/job.sh", 1, 0.5)["job_id"]
        _, _, gname, _ = Q.find(b.pool.dir, g)
        Q.claim(b.pool.dir, "job1", gname)
        Q.update_running(b.pool.dir, "job1", gname, worker="job1", started=now - 60, hb=now)
        b.state.data["run_clock"]["active_seconds"] = b.budget.run_seconds  # run over
        finished = {"done": False}
        orig_sleep = b.sleep_fn

        def sleep(s):  # the worker honours the cancel marker during the first wait
            orig_sleep(s)
            if not finished["done"] and Q.cancel_requested(b.pool.dir, "job1", gname):
                Q.finish(b.pool.dir, "job1", gname, state="CANCELLED", rc=None, ended=clock.now())
                finished["done"] = True
        b.sleep_fn = sleep
        b.run()
        assert os.path.exists(os.path.join(b.run_dir, "DONE"))
        j = b.state.registry("gpu_jobs")[g]
        assert j["charged"] and b.budget.gpu_charged_hours() > 0
        assert "job1" in sched.cancelled  # the worker is released at the very end
        assert _pool_log(b)[-1]["event"] == "worker_scancel"


def test_successor_brain_readopts():
    with tempfile.TemporaryDirectory() as tmp:
        a, clock, sched = _brain(tmp)
        g = a.gpu.gpu_job("/ws/job.sh", 1, 0.5)["job_id"]
        a.pool.tick()
        assert len(sched.submitted) == 1
        _, _, name, _ = Q.find(a.pool.dir, g)
        t0 = clock.now()
        Q.claim(a.pool.dir, "job1", name)
        Q.update_running(a.pool.dir, "job1", name, worker="job1", started=t0, hb=t0)
        clock.advance(300)
        bb = common.build_brain(tmp, clock=clock, scheduler=sched, cfg_over=POOL)  # brain B, same run_dir / state
        bb.pool.tick()
        assert len(sched.submitted) == 1  # no duplicate worker
        bb.gpu.poll_and_account()
        assert bb.state.registry("gpu_jobs")[g]["state"] == "RUNNING"
        Q.finish(bb.pool.dir, "job1", name, state="COMPLETED", rc=0, ended=t0 + 600)
        bb.gpu.poll_and_account()
        a.state.load() if hasattr(a.state, "load") else None
        assert abs(bb.budget.gpu_charged_hours() - 600 / 3600) < 1e-9


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
