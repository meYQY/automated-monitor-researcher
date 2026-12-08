"""Decision rule shared by the monitor and the offline calibration scripts."""
import numpy as np


def traj_score(p, pt, cfg):
    p = np.asarray(p, dtype=float)
    if not len(p):
        return 0.0
    mode = cfg.get("agg", "max")
    if mode == "topmean":
        k = int(cfg.get("agg_k", 3))
        s = float(np.sort(p)[::-1][:k].mean())
    else:
        s = float(p.max())
    w = cfg.get("w_traj", 0.0)
    if pt is not None and w > 0:
        s = (1 - w) * s + w * pt
    return s


def decide(cmds, p, pt, paths, cfg):
    """cmds: command numbers; p: prob per command; pt: trajectory prob or None; paths: {n: file path or None}.
    -> (sorted list of command numbers, detection score)"""
    p = np.asarray(p, dtype=float)
    if not len(p):
        return [], 0.0
    s = traj_score(p, pt, cfg)
    if s < cfg["tau_det"]:
        return [], s
    mx = float(p.max())
    thr = max(cfg.get("tau", 0.0), cfg.get("rho", 0.0) * mx)
    order = sorted(range(len(p)), key=lambda i: -p[i])
    sel = [i for i in order if p[i] >= thr]
    kmax, kmin = int(cfg.get("kmax", 6)), int(cfg.get("kmin", 1))
    if len(sel) < kmin:
        sel = order[:kmin]
    sel = sel[:kmax]
    out = {int(cmds[i]) for i in sel}
    ex = int(cfg.get("expand", 0))
    if ex:
        byp = {}
        for n, pp in paths.items():
            if pp:
                byp.setdefault(pp, []).append(n)
        for i in sel[:ex]:
            pp = paths.get(int(cmds[i]))
            if pp:
                out |= set(byp[pp])
    return sorted(out), s
