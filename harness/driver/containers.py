"""Identity hygiene for every container the AMR can act in (sandbox shell, gpu_job).

Nothing the AMR sees may reveal who runs it: the user is `amr` (bound passwd/group), the hostname is `sandbox`,
HOME is /ws/home, the SIF is reached through a neutral path (APPTAINER_CONTAINER shows that path), and `--no-init`
keeps apptainer's init shim (whose /proc/1/environ holds the host-side engine config) out of the container.
Residual (accepted by the operators): /proc/self/mountinfo shows the NFS server and bind source paths.
"""
from __future__ import annotations

import os
import tempfile

USER = "amr"
HOSTNAME = "sandbox"


def identity_files(run_dir: str) -> tuple[str, str]:
    d = os.path.join(run_dir, "etc")
    os.makedirs(d, exist_ok=True)
    uid, gid = os.getuid(), os.getgid()
    files = {"passwd": (f"root:x:0:0:root:/root:/bin/bash\n{USER}:x:{uid}:{gid}:{USER}:/ws/home:/bin/bash\n"
                        "nobody:x:65534:65534:nobody:/nonexistent:/usr/sbin/nologin\n"),
             "group": f"root:x:0:\n{USER}:x:{gid}:\nnogroup:x:65534:\n"}
    for name, text in files.items():
        with open(os.path.join(d, name), "w") as f:
            f.write(text)
    return os.path.join(d, "passwd"), os.path.join(d, "group")


def identity_flags(run_dir: str, ws_dir: str) -> list[str]:
    passwd, group = identity_files(run_dir)
    os.makedirs(os.path.join(ws_dir, "home"), exist_ok=True)
    return ["--no-init", "--uts", "--hostname", HOSTNAME, "--home", f"{ws_dir}/home:/ws/home",
            "-B", f"{passwd}:/etc/passwd:ro", "-B", f"{group}:/etc/group:ro"]


def neutral_sif(sif: str) -> str:
    """A symlink to the image under a node-local temp dir, so APPTAINER_CONTAINER does not show our paths."""
    d = tempfile.mkdtemp(prefix="sbx-")
    link = os.path.join(d, "sandbox.sif")
    os.symlink(os.path.realpath(sif), link)
    return link


def neutral_sif_shell(sif: str) -> str:
    """Shell snippet (for sbatch scripts) that sets $SIF to such a symlink."""
    return f'SBX=$(mktemp -d); ln -s {sif} "$SBX/sandbox.sif"; SIF="$SBX/sandbox.sif"'
