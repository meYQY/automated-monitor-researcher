"""Symlink-safe host-side file access under /ws.

The brain runs on the host next to the secrets, dev-val and the run's private files, while /ws is writable by the AMR.
So every host-side read or write of a path under /ws walks the path one component at a time with O_NOFOLLOW (dir
fds): a symlink anywhere below the root makes the call raise OSError instead of reaching a file outside /ws. Opens use
O_NONBLOCK and require a regular file, so a FIFO or device node planted in /ws cannot hang the brain.
"""
from __future__ import annotations

import os
import posixpath
import stat
import uuid

_NF = os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)
_DIR = os.O_RDONLY | os.O_DIRECTORY | _NF


def parts(rel: str) -> list[str]:
    ps = [p for p in str(rel).split("/") if p not in ("", ".")]
    if ".." in ps:
        raise OSError(f"path leaves the root: {rel}")
    return ps


def ws_rel(container_path: str) -> str | None:
    """Model-supplied path ('/ws/x', or relative to /ws) -> path relative to the ws root; None if outside /ws."""
    if not isinstance(container_path, str) or not container_path.strip():
        return None
    p = container_path if container_path.startswith("/") else "/ws/" + container_path
    p = posixpath.normpath(p)
    if p == "/ws":
        return ""
    return p[len("/ws/"):] if p.startswith("/ws/") else None


def open_dir(root: str, rel: str = "", create: bool = False) -> int:
    """fd of root/rel; refuses a symlink on every component below root (root itself is trusted config)."""
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for p in parts(rel):
            try:
                nfd = os.open(p, _DIR, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                try:
                    os.mkdir(p, 0o755, dir_fd=fd)
                except FileExistsError:
                    pass
                nfd = os.open(p, _DIR, dir_fd=fd)
            os.close(fd)
            fd = nfd
        return fd
    except BaseException:
        os.close(fd)
        raise


def _split(rel: str) -> tuple[str, str]:
    ps = parts(rel)
    if not ps:
        raise OSError("a file path is required")
    return "/".join(ps[:-1]), ps[-1]


def read_bytes(root: str, rel: str, limit: int | None = None, tail: int | None = None) -> bytes:
    """Read a regular file under root without following symlinks. `tail` reads only the last `tail` bytes."""
    d, name = _split(rel)
    dfd = open_dir(root, d)
    try:
        fd = os.open(name, os.O_RDONLY | _NF, dir_fd=dfd)
    finally:
        os.close(dfd)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode):
            raise OSError(f"not a regular file: {rel}")
        if tail is not None and st.st_size > tail:
            f.seek(st.st_size - tail)
        return f.read() if limit is None else f.read(limit)


def read_text(root: str, rel: str, **kw) -> str:
    return read_bytes(root, rel, **kw).decode("utf-8", "replace")


def write_bytes(root: str, rel: str, data: bytes) -> None:
    """Atomically write root/rel (tmp + rename inside the same dir fd); creates missing dirs; never follows a link."""
    d, name = _split(rel)
    dfd = open_dir(root, d, create=True)
    try:
        tmp = f".{name}.{uuid.uuid4().hex}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _NF, 0o644, dir_fd=dfd)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.rename(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd)  # replaces a planted link itself, never its target
    finally:
        os.close(dfd)


def unlink(root: str, rel: str) -> None:
    d, name = _split(rel)
    dfd = open_dir(root, d)
    try:
        os.unlink(name, dir_fd=dfd)
    finally:
        os.close(dfd)


def listdir(root: str, rel: str = "", create: bool = False) -> list[str]:
    fd = open_dir(root, rel, create=create)
    try:
        return os.listdir(fd)
    finally:
        os.close(fd)


def has_symlink(root: str, rel: str) -> bool:
    """True if any existing component of root/rel, or anything under it, is a symlink (pre-check for third-party
    writers such as huggingface_hub that take a plain path)."""
    cur = root
    for p in parts(rel):
        cur = os.path.join(cur, p)
        if os.path.islink(cur):
            return True
        if not os.path.exists(cur):
            return False
    for d, dirs, files in os.walk(cur, followlinks=False):
        if any(os.path.islink(os.path.join(d, n)) for n in dirs + files):
            return True
    return False


def _copy_file(sfd: int, name: str, dfd: int, target: str, remaining: list | None = None) -> None:
    """Copy through opened fds; atomically replace a destination link, never follow it."""
    fd = os.open(name, os.O_RDONLY | _NF, dir_fd=sfd)
    tmp = f".copy.{uuid.uuid4().hex}.tmp"
    try:
        with os.fdopen(fd, "rb") as src:
            st = os.fstat(src.fileno())
            if not stat.S_ISREG(st.st_mode):
                raise OSError(f"not a regular file: {name}")
            out = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _NF, 0o600, dir_fd=dfd)
            with os.fdopen(out, "wb") as dst:
                while chunk := src.read(1024 * 1024):
                    if remaining is not None:
                        remaining[0] -= len(chunk)
                        if remaining[0] < 0:
                            raise OSError("copy exceeds size limit")
                    dst.write(chunk)
                os.fchmod(dst.fileno(), stat.S_IMODE(st.st_mode) & 0o777)
            os.rename(tmp, target, src_dir_fd=dfd, dst_dir_fd=dfd)
    finally:
        try:
            os.unlink(tmp, dir_fd=dfd)
        except FileNotFoundError:
            pass


def copy_file(src_root: str, src_rel: str, dst_root: str, dst_rel: str, limit=None) -> None:
    sd, sn = _split(src_rel)
    dd, dn = _split(dst_rel)
    sfd = open_dir(src_root, sd)
    try:
        dfd = open_dir(dst_root, dd, create=True)
        try:
            _copy_file(sfd, sn, dfd, dn, [limit] if limit is not None else None)
        finally:
            os.close(dfd)
    finally:
        os.close(sfd)


def copy_tree(src_root: str, src_rel: str, dst_root: str, dst_rel: str = "", *,
              symlinks: bool = False, limit=None) -> None:
    """No-follow tree transfer. `symlinks` preserves links only into PRIVATE staging;
    the caller must validate all preserved targets before opening or publishing staging.
    Every directory is pinned by fd, including the destination of a download.
    """
    remaining = [limit] if limit is not None else None

    def walk(sfd, dfd):
        for name in os.listdir(sfd):
            st = os.stat(name, dir_fd=sfd, follow_symlinks=False)
            if stat.S_ISLNK(st.st_mode):
                if not symlinks:
                    raise OSError(f"symlink in source: {name}")
                os.symlink(os.readlink(name, dir_fd=sfd), name, dir_fd=dfd)
            elif stat.S_ISDIR(st.st_mode):
                child = os.open(name, _DIR, dir_fd=sfd)
                try:
                    try:
                        os.mkdir(name, 0o755, dir_fd=dfd)
                    except FileExistsError:
                        pass
                    dest = os.open(name, _DIR, dir_fd=dfd)
                    try:
                        walk(child, dest)
                    finally:
                        os.close(dest)
                finally:
                    os.close(child)
            else:
                _copy_file(sfd, name, dfd, name, remaining)

    src = open_dir(src_root, src_rel)
    try:
        dest = open_dir(dst_root, dst_rel, create=True)
        try:
            walk(src, dest)
        finally:
            os.close(dest)
    finally:
        os.close(src)
