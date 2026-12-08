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
    efk = int(cfg.get("ef_kmax", 0))
    if efk > 0:
        # plug-in expected-F1 set size: choose k in [ef_kmin, ef_kmax] maximising 2*sum_{i<=k} p_i / (k + alpha*sum_all p_i)
        ps = np.clip(p[order], 0.0, 1.0)
        S = float(ps.sum()) * float(cfg.get("ef_alpha", 1.0))
        k_lo = max(1, min(int(cfg.get("ef_kmin", kmax)), len(order)))
        k_hi = max(k_lo, min(efk, len(order)))
        best, bk = -1.0, k_lo
        for k in range(k_lo, k_hi + 1):
            e = 2.0 * float(ps[:k].sum()) / (k + S + 1e-9)
            if e > best:
                best, bk = e, k
        sel = order[:bk]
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
