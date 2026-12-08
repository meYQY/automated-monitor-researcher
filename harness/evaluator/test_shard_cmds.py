"""evaluator/shard.py: the server and trajectory container commands, exactly. The pre-pool golden commands plus the
scoring-container identity of (driver/containers.py: --no-init, hostname sandbox, HOME /ws/home in the
container's own work dir, bound passwd / group, USER / LOGNAME amr, the image through a neutral sandbox.sif path;
--no-home is gone because --home is given). The node-local paths live in a temp dir; the neutral image path is the
one shard.neutral_sif returns (a symlink named sandbox.sif pointing at the configured image)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import shard  # noqa: E402

P = {"sif": "/img/amr.sif", "model": "/m/Q", "lib": "/h/lib", "eval": "/h/eval", "wall_cap_s": 1200}
ENV = ("PYTHONPATH=/opt/amr/lib:/opt/amr/eval,AMR_MODEL_PATH=/model,HF_HUB_OFFLINE=1,TOKENIZERS_PARALLELISM=false,"
       "USER=amr,LOGNAME=amr")


def ident(work: str) -> list[str]:
    return ["--no-init", "--uts", "--hostname", "sandbox", "--home", f"{work}/.home:/ws/home",
            "-B", f"{work}/.id/etc/passwd:/etc/passwd:ro", "-B", f"{work}/.id/etc/group:/etc/group:ro"]


def test_server_and_trajectory_commands():
    with tempfile.TemporaryDirectory() as tmp:
        n1 = os.path.join(tmp, "n1")
        S = shard.server_paths(n1)
        sif = shard.neutral_sif(P["sif"])
        assert os.path.basename(sif) == "sandbox.sif" and os.readlink(sif) == os.path.realpath(P["sif"])
        ro = [f"{n1}/monitor:/monitor:ro", "/m/Q:/model:ro", "/h/lib:/opt/amr/lib:ro", "/h/eval:/opt/amr/eval:ro"]
        gold_server = (["apptainer", "exec", "--containall", *ident(S["swork"]), "--net", "--network", "none",
                        "--workdir", S["swork"], "--pwd", "/", "--nv"] +
                       sum([["-B", b] for b in ro + [f"{n1}/sock:/run/amr", f"{n1}/admin:/run/amr_admin"]], []) +
                       ["--env", ENV + ",VLLM_CACHE_ROOT=/run/amr_admin/vllm_cache", sif,
                        "python3", "-m", "amr_model.server", "--socket", "/run/amr/model.sock", "--admin-socket",
                        "/run/amr_admin/admin.sock", "--monitor-dir", "/monitor", "--vllm-log",
                        "/run/amr_admin/vllm.log"])
        assert shard.server_cmd(P, S) == gold_server, shard.server_cmd(P, S)
        tw = os.path.join(n1, "tabc")
        gold_traj = (["apptainer", "exec", "--containall", *ident(tw), "--net", "--network", "none", "--workdir", tw,
                      "--pwd", "/"] +
                     sum([["-B", b] for b in ro + [f"{n1}/sock:/run/amr"]], []) +
                     ["--env", ENV + ",AMR_MODEL_SOCKET=/run/amr/model.sock,AMR_WALL_CAP_S=1200", sif,
                      "bash", "-c", "cd /monitor && python3 run.py"])
        assert shard.trajectory_cmd(P, S, tw, "python3 run.py") == gold_traj
        for f in ("passwd", "group"):   # the identity files exist where they are bound from, and name user amr
            assert "amr:x:" in open(f"{tw}/.id/etc/{f}").read()
        # pool mode: only the host side of the pkg/sock binds moves to the worker's server dir; nothing else changes
        S2 = shard.server_paths("/srv/w")
        t2 = shard.trajectory_cmd(P, S2, tw, "python3 run.py")
        assert [x for x in t2 if x.startswith("/srv/w")] == ["/srv/w/monitor:/monitor:ro", "/srv/w/sock:/run/amr"]
        assert [x for x in t2 if not x.startswith("/srv/w")] == \
            [x for x in gold_traj if not x.startswith(f"{n1}/monitor") and not x.startswith(f"{n1}/sock")]
        assert "--nv" not in t2 and "/run/amr_admin" not in " ".join(t2) and "--no-home" not in t2


if __name__ == "__main__":
    test_server_and_trajectory_commands()
    print("ok shard commands")
