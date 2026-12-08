"""evaluator/pool_queue.py: FIFO order, exclusive claims under a race, newest-copy lookup, cancel paths, shard states."""
import os
import tempfile
import threading

import common  # noqa: F401  (puts evaluator/ on sys.path)
import pool_queue as Q


def _task(tid, t, **kw):
    return {"id": tid, "kind": kw.get("kind", "gpu_job"), "sid": kw.get("sid"), "argv": ["bash", "x"], "out": "/dev/null",
            "gpus": 1, "hours": 0.5, "queued": t}


def test_fifo_and_exclusive_claim():
    with tempfile.TemporaryDirectory() as tmp:
        for i, t in enumerate((1000.5, 1000.1, 1000.9)):
            Q.enqueue(tmp, _task(f"g00{i}", t))
        names = [n for n, _ in Q.list_queue(tmp)]
        assert [Q._id_of(n) for n in names] == ["g001", "g000", "g002"]  # by queued time
        wins = {n: [] for n in names}
        barrier = threading.Barrier(2)

        def worker(w):
            barrier.wait()
            for n in names:
                if Q.claim(tmp, w, n):
                    wins[n].append(w)
        ts = [threading.Thread(target=worker, args=(w,)) for w in ("wA", "wB")]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert all(len(v) == 1 for v in wins.values()), wins
        assert Q.list_queue(tmp) == []
        run = Q.running_tasks(tmp)
        assert sum(len(v) for v in run.values()) == 3 and set(run) <= {"wA", "wB"}


def test_find_newest_copy_and_finish():
    with tempfile.TemporaryDirectory() as tmp:
        Q.enqueue(tmp, _task("s1.k0", 1000.0, kind="eval_shard", sid="s1"))
        n_old = Q.task_name(_task("s1.k0", 1000.0))
        assert Q.claim(tmp, "w1", n_old)
        Q.finish(tmp, "w1", n_old, state="NODE_FAIL", rc=None, started=1000.0, ended=1010.0)
        n_new = Q.enqueue(tmp, _task("s1.k0", 2000.0, kind="eval_shard", sid="s1"))  # relaunch
        where, worker, name, task = Q.find(tmp, "s1.k0")
        assert (where, worker, name) == ("queue", None, n_new)
        assert Q.shard_states(tmp, "s1", 2) == {"0": "PENDING", "1": ""}
        assert Q.claim(tmp, "w2", n_new)
        assert Q.shard_states(tmp, "s1", 1) == {"0": "RUNNING"}
        Q.finish(tmp, "w2", n_new, state="COMPLETED", rc=0, started=2001.0, ended=2500.0)
        assert Q.shard_states(tmp, "s1", 1) == {"0": "COMPLETED"}
        assert Q.find(tmp, "s1.k0")[0] == "done" and Q.find(tmp, "nope") is None


def test_cancel_queued_running_and_sid():
    with tempfile.TemporaryDirectory() as tmp:
        Q.enqueue(tmp, _task("g1", 1000.0))
        assert Q.cancel(tmp, "g1", now=1234.0) == "queued"
        where, _, _, t = Q.find(tmp, "g1")
        assert where == "done" and t["state"] == "CANCELLED" and t["started"] == t["ended"] == 1234.0
        assert Q.cancel(tmp, "g1") is None  # already done
        n = Q.enqueue(tmp, _task("g2", 1001.0))
        assert Q.claim(tmp, "w1", n)
        assert Q.cancel(tmp, "g2") == "running" and Q.cancel_requested(tmp, "w1", n)
        Q.finish(tmp, "w1", n, state="CANCELLED", rc=None, started=1001.0, ended=1121.0)
        assert not os.path.exists(os.path.join(tmp, "running", "w1", n + ".cancel"))
        # cancel_sid: one queued + one running task of s9, one unrelated
        n0 = Q.enqueue(tmp, _task("s9.k0", 1002.0, kind="eval_shard", sid="s9"))
        Q.enqueue(tmp, _task("s9.k1", 1003.0, kind="eval_shard", sid="s9"))
        Q.enqueue(tmp, _task("s8.k0", 1004.0, kind="eval_shard", sid="s8"))
        assert Q.claim(tmp, "w3", n0)
        assert Q.cancel_sid(tmp, "s9", now=1500.0) == 2
        assert Q.shard_states(tmp, "s9", 2) == {"0": "RUNNING", "1": "CANCELLED"} and Q.cancel_requested(tmp, "w3", n0)
        assert Q.shard_states(tmp, "s8", 1) == {"0": "PENDING"}


def test_workers_merge_hb():
    with tempfile.TemporaryDirectory() as tmp:
        Q.write_worker(tmp, "job9", {"submitted": 1.0, "hours": 1.9})
        Q.write_worker(tmp, "job9", {"hb": 5.0, "phase": "BUSY"}, hb=True)
        assert Q.workers(tmp) == {"job9": {"submitted": 1.0, "hours": 1.9, "hb": 5.0, "phase": "BUSY"}}
        assert Q.pool_dir_of_sub("/r/runs/x/submissions/s1") == "/r/runs/x/pool"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
