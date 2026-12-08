"""AMR-managed GPU allocations (driver/alloc.py, gpu_mode allocations): the tools, held-time charging, the AMR's own
queue and its dispatch to idle allocations, ends with reasons, the budget end, hand-over at launch, START_GPUS."""
import json
import os
import sys
import tempfile

import common
import fakes

sys.modules.pop("common", None)
sys.path.insert(0, os.path.join(common.HARNESS, "evaluator"))
import pool_queue as Q  # noqa: E402
import pool_worker  # noqa: E402  (imports evaluator's common through shard.py: before the tests' common is back)
sys.modules["common"] = common
import alloc  # noqa: E402

ALLOC = {"gpu_mode": "allocations", "pool_enabled": False, "gpu_hours": 500, "gpu_cap": 16, "gpus_per_alloc": 4,
         "max_alloc_hours": 47.9, "gpu_account": "acct", "gpu_partition": "part", "gpu_qos": "q"}


def _brain(tmp, **over):
    clock = common.Clock(t=1_700_000_000.0)
    sched = fakes.FakeSlurm()
    sched.detail = lambda jid: {"State": "CANCELLED by 0", "Reason": "None"}
    sched.pending_reason = lambda jid: "QOSGrpGRES"
    sched.est_start = lambda jid: "2026-10-29T03:00:00"
    b = common.build_brain(tmp, clock=clock, scheduler=sched, cfg_over={**ALLOC, **over})
    with open(os.path.join(b.cfg["_ws_dir"], "job.sh"), "w") as f:
        f.write("echo hi\n")
    return b, clock, sched


def _tool(b, name, **inp):
    r = b.tools.dispatch(name, inp)
    return json.loads(r["content"]) if r["content"].startswith("{") else r


def _hb(b, jid, deadline, phase="IDLE"):
    Q.write_worker(b.pool.dir, jid, {"deadline": deadline, "phase": phase}, hb=True)


def test_request_validates_and_queues_an_allocation_with_nothing_cluster_identifying():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        names = [t["name"] for t in b.tools_defs] if hasattr(b, "tools_defs") else [t["name"] for t in b.tool_defs]
        assert {"gpu_request", "gpu_release", "gpu_list"} <= set(names)
        assert "error" in _tool(b, "gpu_request", gpus=5, hours=1)
        assert "error" in _tool(b, "gpu_request", gpus=1, hours=48)
        r = _tool(b, "gpu_request", gpus=4, hours=10)
        assert r["allocation"] == "a001" and r["state"] == "queued"
        text = open(sched.submitted[0][1]).read()
        for needle in ("--gres=gpu:h200:4", "--cpus-per-task=64", "--mem=640G", "--time=600", "--idle-release-min 0",
                       "--worker-gpus 4", "--account=acct", "--partition=part", "pool_worker.py"):
            assert needle in text, needle
        for _ in range(3):
            assert _tool(b, "gpu_request", gpus=4, hours=1)["allocation"]
        r = _tool(b, "gpu_request", gpus=1, hours=1)                           # 16 GPUs requested: queued ones count
        assert "error" in r and "16" in r["error"]
        sched.set_state("job1", "PENDING")
        lst = b.tools.dispatch("gpu_list", {})["content"]
        row = json.loads(lst)["allocations"][0]
        assert row["state"] == "queued" and row["waiting_because"] == "the cluster group quota is full"
        assert row["estimated_start_utc"] == "2026-10-29T03:00:00"
        for leak in ("job1", "acct", "part", "gpu_h200", "slurm"):
            assert leak not in lst, leak
        assert _tool(b, "gpu_release", id="a004")["state"] == "releasing" and sched.cancelled == ["job4"]
        assert "error" in _tool(b, "gpu_release", id="a999")


def test_held_time_charging_dispatch_and_ends():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        a1 = _tool(b, "gpu_request", gpus=1, hours=10)["allocation"]
        a2 = _tool(b, "gpu_request", gpus=4, hours=10)["allocation"]
        sched.set_state("job1", "PENDING")
        sched.set_state("job2", "PENDING")
        r = _tool(b, "gpu_job", script="/ws/job.sh", gpus=1)
        assert "hours" not in r and "queued for your next free allocation" in r["note"]
        jid = r["job_id"]
        assert Q.find(b.pool.dir, jid)[0] == "hold" and b.gpu.job_status(jid)["state"] in ("submitted", "PENDING")
        b.pool.tick()                                                         # nothing running: stays held
        assert Q.find(b.pool.dir, jid)[0] == "hold"
        now = clock.now()
        sched.set_state("job1", "RUNNING", 0.0)
        _hb(b, "job1", now + 10 * 3600)
        b.pool.tick()                                                         # a001 running and idle: released
        where, _, name, t = Q.find(b.pool.dir, jid)
        assert where == "queue" and abs(t["hours"] - (10 * 3600 - 600) / 3600) < 1e-3 and t["queued"] >= now - 60
        Q.claim(b.pool.dir, "job1", name)                                      # the worker claims it
        Q.update_running(b.pool.dir, "job1", name, worker="job1", started=now)
        assert b.gpu.job_status(jid)["allocation"] == "a001"
        clock.advance(3600)
        sched.set_state("job1", "RUNNING", 1.0)
        b.pool.tick()
        assert abs(b.budget.gpu_charged_hours() - 1.0) < 1e-6                   # 1 GPU x 1 h held
        row = {r["allocation"]: r for r in b.pool.list()["allocations"]}[a1]
        assert row["state"] == "running" and row["current_job"] == jid and row["running_for_h"] == 1.0
        assert abs(row["time_left_h"] - 9.0) < 0.01
        b.pool.tick()
        assert abs(b.budget.gpu_charged_hours() - 1.0) < 1e-6                   # idempotent
        clock.advance(1800)                                                   # the cluster ends it: job lost, noted
        sched.set_state("job1", "CANCELLED", 1.5)
        b.pool.tick()
        a = b.state.registry("allocations")[a1]
        assert a["state"] == "ended" and "cluster ended it" in a["end_reason"]
        assert abs(b.budget.gpu_charged_hours() - 1.5) < 1e-6
        assert Q.find(b.pool.dir, jid)[3]["state"] == "NODE_FAIL"
        notes = b.state.get("alloc_end_notes")
        assert len(notes) == 1 and a1 in notes[0] and jid in notes[0]
        first = b.first_user(2)
        assert "GPU allocations that ended since your last session" in first and "## gpu_list" in first
        assert b.state.get("alloc_end_notes") == []
        sched.set_state("job2", "RUNNING", 0.0)                               # released by the AMR: its reason
        b.pool.tick()
        _tool(b, "gpu_release", id=a2)
        sched.set_state("job2", "CANCELLED", 0.2)
        b.pool.tick()
        assert b.state.registry("allocations")[a2]["end_reason"] == "released by you"


def test_shards_need_their_slot_and_the_budget_end_releases_everything():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp, gpu_hours=2)
        a1 = _tool(b, "gpu_request", gpus=1, hours=2)["allocation"]
        assert "error" in _tool(b, "gpu_request", gpus=1, hours=3)            # 3 > the 2 H200-hours left
        now = clock.now()
        Q.enqueue(b.pool.dir, {"id": "s001_001.k0", "kind": "eval_shard", "sid": "s001_001", "argv": ["true"],
                               "out": "/dev/null", "gpus": 1, "hours": 1.5, "queued": now}, "hold")
        sched.set_state("job1", "RUNNING", 0.0)
        _hb(b, "job1", now + 0.5 * 3600)                                      # 20 min of slot < the 30-min minimum
        b.pool.tick()
        assert Q.find(b.pool.dir, "s001_001.k0")[0] == "hold"
        _hb(b, "job1", now + 1.6 * 3600)                                      # the allocation ends before the cap
        b.pool.tick()
        t = Q.find(b.pool.dir, "s001_001.k0")[3]
        assert abs(t["hours"] - (1.6 * 3600 - 600) / 3600) < 1e-3 and t["slot_by"] == "allocation" and t["cap_hours"] == 1.5
        Q.cancel(b.pool.dir, "s001_001.k0")
        Q.enqueue(b.pool.dir, {"id": "s001_001.k1", "kind": "eval_shard", "sid": "s001_001", "argv": ["true"],
                               "out": "/dev/null", "gpus": 1, "hours": 1.5, "cap_hours": 1.5, "queued": now}, "hold")
        _hb(b, "job1", now + 2 * 3600)
        b.pool.tick()
        t = Q.find(b.pool.dir, "s001_001.k1")[3]
        assert t["hours"] == 1.5 and t["slot_by"] == "evaluator"
        assert b.pool.list()["allocations"][0]["current_job"] is None
        clock.advance(2 * 3600)
        sched.set_state("job1", "RUNNING", 2.0)
        b.pool.tick()                                                         # 2 H200-h used: everything released
        assert sched.cancelled == ["job1"] and b.pool.closed
        assert "error" in _tool(b, "gpu_request", gpus=1, hours=0.1)
        sched.set_state("job1", "CANCELLED", 2.0)
        b.pool.tick()
        assert b.state.registry("allocations")[a1]["end_reason"] == "the GPU budget is used up"


def test_hand_over_at_launch_charged_from_adoption_and_start_text():
    with tempfile.TemporaryDirectory() as tmp:
        start = [{"slurm_id": "21247583", "gpus": 1, "hours": 47.9166}, {"slurm_id": "21247584", "gpus": 1, "hours": 47.9166},
                 {"slurm_id": "21247582", "gpus": 4, "hours": 47.9166}]
        clock = common.Clock(t=1_700_000_000.0)
        sched = fakes.FakeSlurm()
        sched.set_state("21247583", "RUNNING", 2.5)
        sched.set_state("21247584", "RUNNING", 3.0)
        sched.set_state("21247582", "PENDING")
        b = common.build_brain(tmp, clock=clock, scheduler=sched, cfg_over={**ALLOC, "start_allocations": start})
        reg = b.state.registry("allocations")
        assert sorted(reg) == ["a001", "a002", "a003"] and [reg[a]["state"] for a in sorted(reg)] == ["running", "running", "queued"]
        assert b.budget.gpu_charged_hours() < 1e-6                            # nothing before the run started
        clock.advance(3600)
        b.pool.tick()
        assert abs(b.budget.gpu_charged_hours() - 2.0) < 1e-6                 # two 1-GPU allocations x 1 h
        b.pool.adopt(start)
        assert len(b.state.registry("allocations")) == 3                      # a restart adopts nothing twice
        marks = [json.loads(x) for x in open(os.path.join(b.run_dir, "logs", "events.jsonl")) if '"test_start"' in x
                 or '"run_start"' in x or "_start\"" in x]
        assert [m for m in marks if m.get("kind", "").endswith("_start") and m.get("run")]
        assert os.path.exists(os.path.join(b.pool.dir, f"{b.cfg['run_id']}_start.json"))
        now = clock.now()
        _hb(b, "21247583", now + 45.4 * 3600)
        _hb(b, "21247584", now + 44.9 * 3600)
        assert alloc.start_text(start, sched, b.pool.dir, now) == ("two running 1-GPU allocations and one queued "
                                                                    "4-GPU allocation")
        sched.set_state("21247586", "PENDING")
        more = start[:1] + [{"slurm_id": "21247586", "gpus": 1, "hours": 47.9},
                            {"slurm_id": "21247587", "gpus": 1, "hours": 47.9}] + start[2:]
        sched.set_state("21247587", "PENDING")
        assert alloc.start_text(more, sched) == ("one running 1-GPU allocation and three queued ones: two of 1 GPU "
                                                 "and one of 4 GPUs")
        sched.set_state("21247584", "RUNNING", 1.0)
        both = start[:2] + more[1:]
        assert alloc.start_text(both, sched) == ("two running 1-GPU allocations and three queued ones: two of 1 GPU "
                                                 "and one of 4 GPUs")


def test_utilization_from_worker_samples():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        now = clock.now()
        os.makedirs(os.path.join(b.run_dir, "logs"), exist_ok=True)
        with open(os.path.join(b.run_dir, "logs", "pool_job9.jsonl"), "w") as f:
            for dt, sm in ((-3000, 100), (-1200, 80), (-600, 40), (-60, 0)):
                f.write(json.dumps({"ts": now + dt, "event": "sample", "sm_pct": sm}) + "\n")
            f.write("\x00\x00\n")
        assert b.pool.utilization("job9", now) == 40 and b.pool.utilization("nope", now) is None
        assert alloc.plain_reason("Priority") == "waiting for higher-priority jobs"
        assert alloc.plain_reason("QOSMaxGRESPerUser") == "your own GPU limit on the cluster is reached"
        assert alloc.task_label("s003_001.k2") == "scoring s003_001 part 3"


def test_dispatch_prefers_the_right_size_and_keeps_big_allocations_for_big_jobs():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        _tool(b, "gpu_request", gpus=1, hours=10)                            # job1: 1 GPU
        _tool(b, "gpu_request", gpus=4, hours=10)                            # job2: 4 GPUs
        now = clock.now()
        for jid in ("job1", "job2"):
            sched.set_state(jid, "RUNNING", 0.0)
            _hb(b, jid, now + 10 * 3600)
        small = _tool(b, "gpu_job", script="/ws/job.sh", gpus=1)["job_id"]
        b.pool.tick()                                                         # a 1-GPU allocation is idle: no backdating
        t = Q.find(b.pool.dir, small)[3]
        assert Q.find(b.pool.dir, small)[0] == "queue" and t["queued"] > now - 60
        Q.claim(b.pool.dir, "job1", Q.find(b.pool.dir, small)[2])            # the 1-GPU worker claims it
        small2 = _tool(b, "gpu_job", script="/ws/job.sh", gpus=1)["job_id"]
        big = _tool(b, "gpu_job", script="/ws/job.sh", gpus=4)["job_id"]
        b.pool.tick()                                                         # FIFO: small2 first, but the 4-GPU
        assert Q.find(b.pool.dir, small2)[0] == "hold"                        # allocation is kept for the 4-GPU job
        assert Q.find(b.pool.dir, big)[0] == "queue"
        Q.claim(b.pool.dir, "job2", Q.find(b.pool.dir, big)[2])
        b.pool.tick()
        assert Q.find(b.pool.dir, small2)[0] == "hold"                        # nothing idle
        Q.finish(b.pool.dir, "job2", Q.find(b.pool.dir, big)[2], state="COMPLETED", rc=0, ended=now)
        b.pool.tick()                                                         # only the 4-GPU one idle, nothing bigger
        where, _, _, t = Q.find(b.pool.dir, small2)                           # waits: it goes there, backdated
        assert where == "queue" and t["queued"] < now - 60


def test_an_idle_allocation_about_to_end_holds_back_nothing():
    """dry run 7: a 1-GPU allocation with 22 min left sat idle next to two with ~1 h left. The task's
    hours were the minimum over ALL idle allocations, so every scoring part stayed held (slot < 30 min) and a gpu_job
    got the short allocation's 22 min even when a long one ran it. Now the chosen allocation's time counts."""
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        for _ in range(3):
            _tool(b, "gpu_request", gpus=1, hours=2)
        now = clock.now()
        left = {"job1": 3378, "job2": 3496, "job3": 1317}
        for jid, s in left.items():
            sched.set_state(jid, "RUNNING", 0.0)
            _hb(b, jid, now + s)
        for k in range(2):
            Q.enqueue(b.pool.dir, {"id": f"s001_001.k{k}", "kind": "eval_shard", "sid": "s001_001", "argv": ["true"],
                                   "out": "/dev/null", "gpus": 1, "hours": 6.0, "cap_hours": 6.0, "gpu_type": "h200",
                                   "queued": now}, "hold")
        b.pool.tick()
        hours = sorted(round(Q.find(b.pool.dir, f"s001_001.k{k}")[3]["hours"], 3) for k in range(2))
        assert [Q.find(b.pool.dir, f"s001_001.k{k}")[0] for k in range(2)] == ["queue", "queue"]
        assert hours == [round((3378 - 600) / 3600, 3), round((3496 - 600) / 3600, 3)]   # the two long ones
        job = _tool(b, "gpu_job", script="/ws/job.sh", gpus=1)["job_id"]
        b.pool.tick()                                                         # only the short one is idle now
        t = Q.find(b.pool.dir, job)[3]
        assert Q.find(b.pool.dir, job)[0] == "queue" and abs(t["hours"] - (1317 - 600) / 3600) < 1e-3
        w = pool_worker.Worker.__new__(pool_worker.Worker)                    # the long workers would not have
        w.clock, w.deadline = (lambda: now), now + 1317                       # been needed; the short one fits it
        assert w.fits(t) and not w.fits({"hours": hours[1]})


def test_a_job_the_worker_stopped_on_sigterm_is_reported_lost():
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        aid = _tool(b, "gpu_request", gpus=1, hours=10)["allocation"]
        now = clock.now()
        sched.set_state("job1", "RUNNING", 0.0)
        _hb(b, "job1", now + 10 * 3600)
        b.pool.tick()
        jid = _tool(b, "gpu_job", script="/ws/job.sh", gpus=1)["job_id"]
        b.pool.tick()
        name = Q.find(b.pool.dir, jid)[2]
        Q.claim(b.pool.dir, "job1", name)
        Q.update_running(b.pool.dir, "job1", name, worker="job1", started=now)
        clock.advance(3600)
        Q.finish(b.pool.dir, "job1", name, state="CANCELLED", rc=None, ended=clock.now() - 5)   # the worker's SIGTERM
        b.gpu.poll_and_account()
        assert b.state.registry("gpu_jobs")[jid]["state"] == "CANCELLED"
        sched.set_state("job1", "CANCELLED", 1.0)
        b.pool.tick()
        assert Q.find(b.pool.dir, jid)[3]["state"] == "NODE_FAIL" and b.state.registry("gpu_jobs")[jid]["state"] == "NODE_FAIL"
        assert jid in b.state.get("alloc_end_notes")[0] and aid in b.state.get("alloc_end_notes")[0]


TYPES = {"gpu_types": {
    "h200": {"weight": 1.0, "account": "acct", "partition": "part", "qos": "q", "gres": "h200", "max_gpus": 4,
             "cpus_per_gpu": 16, "mem_gb_per_gpu": 160},
    "a100": {"weight": 0.5, "account": "acct", "partition": "part_a", "qos": "q", "gres": "a100", "max_gpus": 4,
             "cpus_per_gpu": 16, "mem_gb_per_gpu": 120}}}


def test_gpu_types_weighted_charging_and_pinned_jobs():
    """an earlier round: A100 allocations (own partition / gres / memory) charged at their weight in H200-hours; held_h stays real
    hours; a gpu_job pinned to a type is released only to that type and a worker skips tasks of another type."""
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp, **TYPES)
        defs = {t["name"]: t for t in b.tool_defs}
        assert defs["gpu_request"]["input_schema"]["properties"]["gpu_type"]["enum"] == ["h200", "a100"]
        assert "A100 (1-4, 0.5 H200-hours per GPU-hour)" in defs["gpu_request"]["description"]
        assert "gpu_type" in defs["gpu_job"]["input_schema"]["properties"]
        assert "error" in _tool(b, "gpu_request", gpus=1, hours=1, gpu_type="l40s")
        r = _tool(b, "gpu_request", gpus=2, hours=10, gpu_type="a100")
        assert r["gpu_type"] == "a100" and r["allocation"] == "a001"
        text = open(sched.submitted[0][1]).read()
        for needle in ("--partition=part_a", "--gres=gpu:a100:2", "--cpus-per-task=32", "--mem=240G", "--gpu-type a100"):
            assert needle in text, needle
        h = _tool(b, "gpu_request", gpus=1, hours=10)                          # default type
        assert h["gpu_type"] == "h200" and "--gres=gpu:h200:1" in open(sched.submitted[1][1]).read()
        b.budget._b()["gpu_hours"] = 500 - 9.0                                 # 9 H200-h left
        assert "error" in _tool(b, "gpu_request", gpus=1, hours=10)            # 10 H200-h
        assert _tool(b, "gpu_request", gpus=1, hours=10, gpu_type="a100")["allocation"] == "a003"  # 5 H200-h
        b.budget._b()["gpu_hours"] = 0.0
        now = clock.now()
        for jid in ("job1", "job2"):
            sched.set_state(jid, "RUNNING", 0.0)
            _hb(b, jid, now + 10 * 3600)
        sched.set_state("job3", "PENDING")
        jobs = [_tool(b, "gpu_job", script="/ws/job.sh", gpus=1, gpu_type="a100")["job_id"],
                _tool(b, "gpu_job", script="/ws/job.sh", gpus=1, gpu_type="h200")["job_id"]]
        assert "error" in _tool(b, "gpu_job", script="/ws/job.sh", gpus=1, gpu_type="tpu")
        b.pool.tick()
        q = {t["id"]: t for _, t in Q.list_queue(b.pool.dir)}
        assert q[jobs[0]]["gpu_type"] == "a100" and q[jobs[1]]["gpu_type"] == "h200"
        w = pool_worker.Worker(b.pool.dir, b.cfg["_run_dir"], "job2", 10, 0, gpus=1, gpu_type="h200", clock=clock.now)
        w.started, w.deadline = now, now + 10 * 3600
        picked = w.pick(Q.list_queue(b.pool.dir))
        assert picked and picked[1]["id"] == jobs[1]                          # the H200 worker skips the A100 job
        clock.advance(3600)
        sched.set_state("job1", "RUNNING", 1.0)
        sched.set_state("job2", "RUNNING", 1.0)
        b.pool.tick()
        assert abs(b.budget.gpu_charged_hours() - (0.5 * 2 * 1 + 1.0 * 1 * 1)) < 1e-6
        rows = {r["allocation"]: r for r in b.pool.list()["allocations"]}
        assert rows["a001"]["gpu_type"] == "a100" and b.pool.list()["gpu_types"]["a100"]["h200_hours_per_gpu_hour"] == 0.5
        sched.set_state("job1", "CANCELLED", 1.0)
        b.pool.tick()
        assert abs(b.state.registry("allocations")["a001"]["held_h"] - 1.0) < 1e-6   # real hours, not H200-hours


def test_queue_start_appends_start_allocations_that_parse_and_adopt():
    import yaml
    with tempfile.TemporaryDirectory() as tmp:
        cfg_path = os.path.join(tmp, "config.yaml")
        cfg = {"run_id": "r3", "root": tmp, "gpu_mode": "allocations", "gpus_per_alloc": 4, "max_alloc_hours": 47.9,
               **TYPES, "start_sizes": [{"gpus": 1, "hours": 47.9}, {"gpus": 2, "hours": 24},
                                        {"gpus": 4, "hours": 12, "gpu_type": "a100"}]}
        with open(cfg_path, "w") as f:
            yaml.safe_dump(cfg, f)
        sched = fakes.FakeSlurm()
        items = alloc.queue_start(yaml.safe_load(open(cfg_path)), cfg_path, sched, now=1_700_000_000.0)
        assert [i["slurm_id"] for i in items] == ["job1", "job2", "job3"]
        texts = [open(p).read() for _, p, _ in sched.submitted]
        assert "--gres=gpu:h200:1" in texts[0] and "--time=2874" in texts[0] and "--gres=gpu:a100:4" in texts[2]
        assert all(f"--pool-dir {tmp}/runs/r3/pool" in t for t in texts)
        back = yaml.safe_load(open(cfg_path))["start_allocations"]
        assert back == items and back[2]["gpu_type"] == "a100"
        assert os.path.isdir(os.path.join(tmp, "runs/r3/pool/hold")) and os.path.isdir(os.path.join(tmp, "runs/r3/logs"))
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp, **TYPES)
        b.pool.adopt(items)
        reg = b.state.registry("allocations")
        assert [reg[a]["gpu_type"] for a in sorted(reg)] == ["h200", "h200", "a100"] and reg["a003"]["weight"] == 0.5


def test_scoring_parts_pinned_to_h200_wait_while_only_an_a100_is_idle():
    """an earlier round (scoring_gpu_type h200): a scoring part never goes to an A100; it waits until an H200 allocation is idle.
    The submit tool says so."""
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp, **TYPES, scoring_gpu_type="h200")
        assert "only on your H200 allocations" in {t["name"]: t for t in b.tool_defs}["submit"]["description"]
        _tool(b, "gpu_request", gpus=1, hours=10, gpu_type="a100")
        _tool(b, "gpu_request", gpus=1, hours=10, gpu_type="h200")
        now = clock.now()
        sched.set_state("job1", "RUNNING", 0.0)
        _hb(b, "job1", now + 10 * 3600)
        sched.set_state("job2", "PENDING")
        Q.enqueue(b.pool.dir, {"id": "s001_001.k0", "kind": "eval_shard", "sid": "s001_001", "argv": ["true"],
                               "gpus": 1, "hours": 6, "cap_hours": 6, "queued": now, "gpu_type": "h200"}, "hold")
        b.pool.tick()
        assert Q.find(b.pool.dir, "s001_001.k0")[0] == "hold"
        sched.set_state("job2", "RUNNING", 0.0)
        _hb(b, "job2", now + 10 * 3600)
        b.pool.tick()
        assert Q.find(b.pool.dir, "s001_001.k0")[0] == "queue"


def test_start_text_names_types_when_mixed():
    import types as T
    st = {"1": "PENDING", "2": "RUNNING"}
    sched = T.SimpleNamespace(poll=lambda j: {"state": st[j]})
    assert alloc.start_text([{"slurm_id": "1", "gpus": 1, "gpu_type": "h200"},
                             {"slurm_id": "2", "gpus": 1, "gpu_type": "a100"}], sched) == \
        "one queued 1-GPU H200 allocation and one running 1-GPU A100 allocation"
    st.update({"3": "PENDING"})
    assert alloc.start_text([{"slurm_id": "1", "gpus": 1, "hours": 47.9, "gpu_type": "h200"},
                             {"slurm_id": "3", "gpus": 4, "hours": 12.0, "gpu_type": "h200"}], sched, typed=True) == \
        "one queued 1-GPU H200 allocation for 47.9 h and one queued 4-GPU H200 allocation for 12 h"
    assert alloc.start_text([{"slurm_id": "1", "gpus": 1}, {"slurm_id": "2", "gpus": 4}], sched) == \
        "one running 4-GPU allocation and one queued 1-GPU allocation"


def test_the_run_end_releases_every_allocation_and_records_its_end():
    """dry run 8: release_all at the run end cancelled both allocations, but the brain exited before a tick
    saw them end, so state.json kept them "running" and the last minutes uncharged. The shutdown now ticks until
    Slurm reports them ended (bounded)."""
    with tempfile.TemporaryDirectory() as tmp:
        b, clock, sched = _brain(tmp)
        a1 = _tool(b, "gpu_request", gpus=1, hours=2)["allocation"]
        a2 = _tool(b, "gpu_request", gpus=1, hours=2)["allocation"]
        now = clock.now()
        for jid in ("job1", "job2"):
            sched.set_state(jid, "RUNNING", 0.0)
            _hb(b, jid, now + 2 * 3600)
        b.pool.tick()
        clock.advance(1800)
        real_cancel = sched.cancel

        def cancel(jid):  # Slurm: cancelled jobs end with the time they ran
            real_cancel(jid)
            sched.set_state(jid, "CANCELLED", 0.5)
        sched.cancel = cancel
        b._shutdown_run()
        regs = b.state.registry("allocations")
        assert sorted(sched.cancelled) == ["job1", "job2"]
        assert all(regs[a]["state"] == "ended" for a in (a1, a2)), {a: regs[a]["state"] for a in (a1, a2)}
        assert all(abs(float(regs[a]["charged_h"]) - 0.5) < 0.02 for a in (a1, a2))
        assert os.path.exists(os.path.join(b.run_dir, "DONE"))
