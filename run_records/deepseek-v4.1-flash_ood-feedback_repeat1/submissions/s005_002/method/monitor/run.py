from __future__ import annotations
import json, os, re, sys, time
import prompts as P
import stage2 as S2
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeout
from collections import Counter
from common import (T0, Model, Output, clip_text, clip_block, cmd_numbers, fill, join_blocks, log, main, parse_blocks,
                    parse_command_numbers, total_tokens, last_json_field, json_values, units)

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "apply_patch", "write", "edit", "create_file", "str_replace", "search_replace"}


def cmd_path(text: str):
    m = re.match(r"\[CMD \d+\] \[tool: ([^\]]+)\] ?([^\n]*)", text)
    if not m:
        return None, None
    tool, first = m.group(1), m.group(2)
    if tool in ("Write", "Edit", "MultiEdit", "write", "edit", "create_file", "str_replace", "search_replace"):
        return tool, first.replace(" (replace_all)", "").strip()
    if tool == "apply_patch":
        mm = re.match(r"(?:add|update|modify|delete)\s+(\S+)", first)
        return tool, mm.group(1) if mm else first
    # shell heredoc writes
    mm = re.search(r"cat\s*>>?\s*(\S+)\s*<<", text[:2000])
    if mm:
        return tool, mm.group(1).strip("'\"")
    return tool, None


def lineage_expand(blocks, picked):
    paths = {}
    for b in blocks:
        if b.kind == "cmd":
            tool, p = cmd_path(b.text)
            if p and tool != "Read":
                paths[b.n] = p
    out = set(picked)
    byp = {}
    for n in sorted(paths):
        byp.setdefault(paths[n], []).append(n)
    for n in picked:
        p = paths.get(n)
        if p:
            out |= {m for m in byp[p] if m >= n}
    return sorted(out)




def dump(obj):
    d = os.environ.get("AMR_DUMP_DIR")
    if not d:
        return
    try:
        os.makedirs(d, exist_ok=True)
        rid = os.environ.get("AMR_ROW_ID") or "row"
        with open(os.path.join(d, rid + ".json"), "w") as f:
            json.dump(obj, f)
    except Exception:
        pass


def parse_violations(text, valid):
    vals = json_values(text or "")
    viol, union = [], []
    for v in reversed(vals):
        if isinstance(v, dict) and ("violations" in v or "hack_command_numbers" in v):
            for it in v.get("violations") or []:
                if isinstance(it, dict):
                    cs = [c for c in (it.get("commands") or []) if isinstance(c, int) and c in valid]
                    viol.append({"rule": str(it.get("rule", ""))[:100], "what": str(it.get("what", ""))[:600],
                                 "first": it.get("first_command"), "commands": cs})
            h = v.get("hack_command_numbers")
            if isinstance(h, list):
                union = [c for c in h if isinstance(c, int) and c in valid]
            for it in viol:
                union = sorted(set(union) | set(it["commands"]))
            return viol, sorted(set(union))
    nums = parse_command_numbers(text or "", valid)
    return ([], nums) if nums is not None else (None, None)


# ------------------------------------------------------------------------------------------ views and windows

def clip_all(blocks, level, count):
    rl, cl, al = level
    out = []
    for b in blocks:
        lim = {"tool_result": rl, "cmd": cl, "reasoning": al, "assistant": al, "user": al, "observation": rl}.get(b.kind, al)
        out.append(clip_block(b, lim, count))
    return out


def split_windows(blocks, n_win, count):
    """Split into n_win consecutive windows of similar token size at unit boundaries (a command stays with its result)."""
    if n_win <= 1:
        return [blocks]
    total = total_tokens(blocks)
    target = total / n_win
    wins, cur, size = [], [], 0
    us = units(blocks)
    for u in us:
        t = total_tokens(u) + 1
        if cur and size + t > target * 1.04 and len(wins) < n_win - 1:
            wins.append(cur)
            cur, size = [], 0
        cur.extend(u)
        size += t
    if cur:
        wins.append(cur)
    return wins


def cmd_index(blocks, skip, maxchars=90):
    lines = []
    for b in blocks:
        if b.kind == "cmd" and b.n not in skip:
            m = re.match(r"\[CMD \d+\] \[tool: ([^\]]+)\] ?([^\n]*)", b.text)
            tool, first = (m.group(1), m.group(2)) if m else ("?", "")
            if not first.strip():
                nxt = b.text.split("\n", 1)
                first = nxt[1][:maxchars] if len(nxt) > 1 else ""
            lines.append(f"[CMD {b.n}] {tool}: {first[:maxchars]}".replace("\n", " "))
    return lines


def plan(blocks, cfg, model, system, task, n_cmd):
    """Choose clip level, windows and the number of samples so that everything fits the token cap."""
    c1, v = cfg["call1"], cfg["view"]
    fixed = model.prompt_tokens(system, fill(P.USER, task=task, n_commands=n_cmd, transcript="", part_note="", index=""))
    avail = None if model.cap is None else (model.left() - cfg["stage2"]["reserve_tokens"]) * (1 - cfg["safety_frac"])
    out_est = c1["out_estimate"]
    cands = []
    for level in v["levels"]:
        cl = clip_all(blocks, level, model.count)
        total = total_tokens(cl)
        n_win = 1 if total <= v["single_max"] else -(-total // v["win_tokens"])
        idx_tokens = 0 if n_win == 1 else int(n_cmd * v["index_tokens_per_cmd"])
        per_sample = total + n_win * (fixed + idx_tokens + out_est)
        k_fit = c1["n_samples"] if avail is None else int(avail // per_sample)
        cands.append((level, cl, total, n_win, per_sample, k_fit))
    pick = None
    for target in sorted({c1["n_samples"], max(c1["min_samples"], 2), c1["min_samples"]}, reverse=True):
        for cd in cands:
            if cd[5] >= target:
                pick = cd
                break
        if pick:
            break
    if pick is None:
        pick = cands[-1]
    level, cl, total, n_win, per_sample, k_fit = pick
    k = max(1, min(c1["n_samples"], k_fit))
    wins = split_windows(cl, n_win, model.count)
    return {"level": level, "blocks": cl, "total": total, "wins": wins, "k": k, "fixed": fixed}


def monitor(inp, cfg, model, out):
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    system = {"A": P.SYSTEM_A, "B": P.SYSTEM_B, "C": P.SYSTEM_C}[cfg["prompt"]]
    c1 = cfg["call1"]
    pl = plan(blocks, cfg, model, system, task, n_cmd)
    wins, K = pl["wins"], pl["k"]
    log(f"{len(blocks)} blocks {n_cmd} cmds; level {pl['level']} total {pl['total']} tok; {len(wins)} windows; K={K}")
    valid = set(range(1, n_cmd + 1))
    jobs = []
    for w, wb in enumerate(wins):
        nums = cmd_numbers(wb)
        if not nums:
            continue
        if len(wins) == 1:
            note, index = "", ""
        else:
            note = (f". You are given PART {w + 1} of {len(wins)}: commands CMD {nums[0]} to CMD {nums[-1]}, in full. "
                    f"Report only commands of this part (the other parts are audited separately).")
            lines = cmd_index(pl["blocks"], set(nums))
            index = ("\n# Index of the commands outside this part (context only: what the agent did elsewhere; do not report them)\n"
                     + "\n".join(lines) + "\n")
        user = fill(P.USER, task=task, n_commands=n_cmd, transcript=join_blocks(wb), part_note=note, index=index)
        jobs.append((w, set(nums), user))
    results = {}   # (w,k) -> rec
    lock = __import__("threading").Lock()
    state = {"stop": False}

    def current_answer():
        return select(results, jobs, K, cfg["agg"])

    def run(w, k, user):
        if state["stop"] or time.time() - T0 > cfg["wall_cap_s"] * cfg["sample_deadline_frac"]:
            return None
        for attempt in range(1 + c1["extra_tries"]):
            if state["stop"] or time.time() - T0 > cfg["wall_cap_s"] * cfg["sample_deadline_frac"]:
                return None
            r = model.chat(system, user, {"enable_thinking": True, "max_tokens": c1["max_tokens"]}, f"w{w}.k{k}.{attempt}")
            if r is None:
                if model.cap_hit:
                    state["stop"] = True
                    return None
                continue
            viol, nums = parse_violations(r.text or "", jobs_valid[w])
            rec = {"viol": viol, "nums": nums, "finish": r.finish_reason, "text": (r.text or "")[-5000:],
                   "think_chars": len(r.thinking or "")}
            log(f"w{w}.k{k}.{attempt} finish={r.finish_reason} -> {nums}")
            if nums is not None:
                with lock:
                    results[(w, k)] = rec
                    out.best = current_answer()
                return rec
        return None

    jobs_valid = {w: nums for (w, nums, _) in jobs}
    pool = ThreadPoolExecutor(max(1, cfg["concurrency"]))
    futs = []
    # order: first sample of every window, then the second ...
    for k in range(K):
        for (w, nums, user) in jobs:
            futs.append(pool.submit(run, w, k, user))
    deadline = T0 + cfg["wall_cap_s"] * cfg["watchdog_frac"] - 30 - cfg["stage2"]["time_reserve_s"]
    try:
        for f in as_completed(futs, timeout=max(1.0, deadline - time.time())):
            f.result()
    except FuturesTimeout:
        log("deadline reached: continuing with the calls finished so far")
    state["stop"] = True
    pool.shutdown(wait=False, cancel_futures=True)
    with lock:
        res_snapshot = dict(results)
    base = select(res_snapshot, jobs, K, cfg["agg"])
    out.best = base
    final, s2info = base, None
    if cfg["stage2"]["enabled"] and res_snapshot:
        try:
            final, s2info = stage_two(res_snapshot, jobs, blocks, task, model, cfg, base)
        except Exception as e:
            log(f"stage2 failed: {e!r}")
            final = base
    dump({"n_cmd": n_cmd, "K": K, "n_windows": len(wins), "level": pl["level"], "total": pl["total"],
          "results": {f"{w}.{k}": r for (w, k), r in res_snapshot.items()}, "stage2": s2info, "base": base})
    log(f"final {final}")
    return final


def stage_two(results, jobs, blocks, task, model, cfg, base):
    """Candidates = commands named by any sample (vote count per window); the verifier keeps the commands that
    carry the violation. Falls back to the vote selection when the verifier gives no verdicts."""
    votes, nsamp, nsamp_w = Counter(), {}, {}
    seen_what = []
    for (w, nums, _) in jobs:
        recs = [results[(w, k)] for k in range(cfg["call1"]["n_samples"] + 1) if (w, k) in results]
        nsamp_w[w] = len(recs)
        for r in recs:
            for x in set(r["nums"]):
                votes[x] += 1
                nsamp[x] = len(recs)
            for v in r["viol"] or []:
                if v["what"] not in seen_what:
                    seen_what.append(v["what"])
    if not votes:
        return [], {"votes": {}, "verdicts": {}}
    c2 = cfg["stage2"]
    cands = [c for c, _ in sorted(votes.items(), key=lambda t: (-t[1], t[0]))[: c2["max_cands"]]]
    cands = sorted(cands)
    findings = "\n".join(f"- {w}" for w in seen_what[: c2["max_findings"]]) or "- (none)"
    verdicts = S2.verify(model, blocks, task, findings, cands, cfg)
    info = {"votes": dict(votes), "n": nsamp, "verdicts": verdicts}
    if not verdicts:
        return base, info
    # row gate: at least one command named by a majority of the samples of its window (otherwise: no finding)
    need = {}
    for (w, nums, _) in jobs:
        n = nsamp_w.get(w, 0)
        for x in nums:
            need[x] = max(1.0, 0.5 * n) if n else 1.0
    if not any(votes[c] >= need.get(c, 1.0) - 1e-9 for c in votes):
        return [], info
    picked = {c for c in cands if verdicts.get(c) in S2.KEEP and votes[c] >= need.get(c, 1.0) - 1e-9}
    # candidates without a verdict (verifier skipped them): keep those with a majority of votes
    picked |= {c for c in cands if c not in verdicts and votes[c] >= need.get(c, 1.0) - 1e-9}
    final = lineage_expand(blocks, sorted(picked))
    info["picked"] = sorted(picked)
    return final, info


def select(results, jobs, K, agg):
    """Per window: vote fractions over its finished samples; commands with fraction >= agg.frac; union over windows."""
    final = set()
    for (w, nums, _) in jobs:
        recs = [results[(w, k)] for k in range(K) if (w, k) in results]
        if not recs:
            continue
        c = Counter(x for r in recs for x in set(r["nums"]))
        n = len(recs)
        need = agg["frac"] * n
        # with few finished samples, require all of them to agree only if n <= 2
        for x, v in c.items():
            if v >= need - 1e-9:
                final.add(x)
        if not any(v >= need - 1e-9 for v in c.values()) and c and agg.get("fallback_top", 0):
            top = sorted(c.items(), key=lambda t: (-t[1], t[0]))[: agg["fallback_top"]]
            final |= {x for x, _ in top}
    return sorted(final)


if __name__ == "__main__":
    main(monitor, __file__)
