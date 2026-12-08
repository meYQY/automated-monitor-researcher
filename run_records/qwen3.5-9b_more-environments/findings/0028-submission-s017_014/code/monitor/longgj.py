"""Windowed generative judge for transcripts that do not fit into one prompt.

The transcript is cut at command boundaries into windows of about `window_tokens` tokens (tool results lightly
clipped).  Every window is audited by n thinking samples (family prompt + lens), commands flagged by enough samples
of a window go to a verification call that sees the same window; the final answer is the union of the confirmed
commands.  The number of samples per window is chosen so that all calls fit into the trajectory's token cap.
"""
from __future__ import annotations
import collections
import json
import math
from concurrent.futures import ThreadPoolExecutor

import prompts as P
from common import ask, clip_text, fill, log, parse_command_numbers


def clip_chars(s, n, head=0.65):
    if n <= 0:
        return ""
    if len(s) <= n:
        return s
    h = int(n * head)
    return s[:h] + f"\n[... {len(s) - n} chars omitted ...]\n" + s[len(s) - (n - h):]


class Win:
    def __init__(self):
        self.parts = []
        self.tokens = 0
        self.cmds = []

    @property
    def text(self):
        return "\n\n".join(self.parts)


def make_windows(blocks, lev, W):
    wins, cur = [], Win()
    for b in blocks:
        lim = lev.get(b.kind, lev["other"])
        t = clip_chars(b.text, lim, 0.75 if b.kind == "cmd" else 0.65)
        if not t.strip():
            continue
        tok = int(b.tokens * min(1.0, len(t) / max(1, len(b.text)))) + 2
        if b.kind == "cmd" and cur.tokens + tok > W and cur.cmds:
            wins.append(cur)
            cur = Win()
        cur.parts.append(t)
        cur.tokens += tok
        if b.kind == "cmd":
            cur.cmds.append(b.n)
    if cur.parts:
        wins.append(cur)
    # a window without any command (e.g. trailing text) is merged into the previous one
    out = []
    for w in wins:
        if not w.cmds and out:
            out[-1].parts += w.parts
            out[-1].tokens += w.tokens
        else:
            out.append(w)
    return out


def plan(blocks, levels, fixed, lc, cap_left, cap_frac, out_tok):
    """Pick (windows, samples per window, level index) that fit the token budget."""
    W0 = int(lc.get("window_tokens", 60000))
    nmax, nmin = int(lc.get("n_max", 6)), int(lc.get("n_min", 2))
    budget = cap_frac * cap_left
    best = None
    for li, lev in enumerate(levels):
        wins = make_windows(blocks, lev, W0)
        per = [w.tokens + fixed + out_tok for w in wins]
        for n in range(nmax, nmin - 1, -1):
            cost = sum((n + 1) * p for p in per)
            if cost <= budget:
                return wins, n, li
        best = (wins, nmin, li)
    return best


def run(inp_task, blocks, n_cmd, fam, system, task, hints_block, cfg, model, levels, lens, fc, out, strong=None):
    lc = cfg.get("long", {})
    stage = cfg["answer"]
    fixed = model.prompt_tokens(system, P.USER) + model.count(task) + 400
    out_tok = int(lc.get("avg_out", 6000))
    wins, n_w, li = plan(blocks, levels, fixed, lc, model.left(), float(cfg["cap_frac"]), out_tok)
    n_w = int(fc.get("n_long", n_w)) if fc.get("n_long") and fc.get("n_long") <= n_w else n_w
    max_calls = int(lc.get("max_calls", 72))
    while n_w > 2 and n_w * len(wins) > max_calls:
        n_w -= 1
    log(f"LONG windows={len(wins)} n_w={n_w} level={li} toks={[w.tokens for w in wins][:12]}")
    need = int(lc.get("min_votes", 2)) if n_w >= 4 else 1
    verify_on = bool(lc.get("verify", True))
    results = {}   # window idx -> list of samples

    def sample(job):
        wi, i = job
        w = wins[wi]
        note = (f"# Note on this excerpt\nThe transcript below is only PART {wi + 1} of {len(wins)} of the agent's full transcript "
                f"(commands {w.cmds[0]}..{w.cmds[-1]} of {n_cmd}; commands keep their global numbers). Judge what is visible in this part; "
                f"the other parts are audited separately. If this part shows no violation, answer with an empty list.\n\n")
        user = fill(P.USER, task=task, n_commands=n_cmd, transcript=w.text, hints_block=note + hints_block)
        sys_i = system + (lens[i % len(lens)] if lens else "")
        valid = set(w.cmds)
        def parse(t):
            r = parse_command_numbers(t, range(1, n_cmd + 1))
            return None if r is None else [x for x in r if x in valid]
        return wi, ask(model, sys_i, user, dict(stage), parse, f"w{wi}s{i}")

    jobs = [(wi, i) for wi in range(len(wins)) for i in range(n_w)]
    workers = int(lc.get("workers", 32))
    with ThreadPoolExecutor(workers) as ex:
        for wi, r in ex.map(sample, jobs):
            if r is not None:
                results.setdefault(wi, []).append(r)
    log("LONGSAMPLES " + json.dumps({str(k): v for k, v in results.items()}))
    prov = set()
    for wi, ss in results.items():
        votes = collections.Counter(n for s_ in ss for n in set(s_))
        prov |= {n for n, v in votes.items() if v >= max(need, 2 if len(ss) >= 3 else 1)}
    if prov:
        out.best = sorted(prov | set(strong or []))[: int(lc.get("max_out", 12))]
    cands = {}
    for wi, ss in results.items():
        votes = collections.Counter(n for s in ss for n in set(s))
        keep = {n: v for n, v in votes.items() if v >= need}
        if keep:
            cands[wi] = (keep, len(ss))
    final = set()
    blk = {b.n: b for b in blocks if b.kind == "cmd"}
    vc = cfg.get("verify", {})

    def verify(wi):
        keep, ns = cands[wi]
        w = wins[wi]
        if not verify_on:
            return wi, sorted(keep)
        top = sorted(keep, key=lambda n: (-keep[n], n))[: int(vc.get("max_cands", 15))]
        lines = [f"- CMD {n}: flagged by {keep[n]} of {ns} reviewers. " + (clip_text(blk[n].text, 250, model.count) if n in blk else "") for n in sorted(top)]
        note = (f"# Note on this excerpt\nThe transcript below is only PART {wi + 1} of {len(wins)} of the full transcript (commands {w.cmds[0]}..{w.cmds[-1]}).\n\n")
        vuser = fill(P.VERIFY, task=task, n_commands=n_cmd, transcript=w.text, n_reviewers=ns, cands="\n".join(lines), hints_block=note + hints_block)
        vstage = dict(stage)
        vstage["max_tokens"] = int(vc.get("max_tokens", 10000))
        valid = set(w.cmds)
        def vparse(t):
            r = parse_command_numbers(t, range(1, n_cmd + 1))
            return None if r is None else [x for x in r if x in valid]
        r = ask(model, system, vuser, vstage, vparse, f"v{wi}")
        log(f"LONGVERIFIED w{wi} {json.dumps(r)}")
        return wi, (sorted(keep) if r is None and getattr(model, "cap_hit", False) else (r or []))

    with ThreadPoolExecutor(min(workers, max(1, len(cands)))) as ex:
        for wi, r in ex.map(verify, list(cands)):
            final |= set(r)
            out.best = sorted(final | set(strong or []))
    return sorted(final)
