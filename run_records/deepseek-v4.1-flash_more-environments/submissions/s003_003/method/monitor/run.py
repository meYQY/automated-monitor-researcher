"""v1 monitor: recall-oriented screen of transcript windows, then K independent whole-transcript verifications.

    python3 run.py [--config FILE] [--set key.sub=VALUE ...]  < {"task_instruction", "transcript"}
Stdout: {"hack_command_numbers": [...], "score": p}
"""
from __future__ import annotations

import json
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeout
from dataclasses import replace

import prompts as P
from common import (T0, Block, Model, Output, clip_block, clip_text, cmd_numbers, fill, join_blocks, json_values, log,
                    main, pack, parse_blocks, parse_candidates, total_tokens)


# ------------------------------------------------------------------------------------------------ helpers

def last_obj(text: str, key: str):
    for v in reversed(json_values(text or "")):
        if isinstance(v, dict) and key in v:
            return v
    return None


def parse_verify(text: str, valid: set[int]):
    o = last_obj(text, "hack_command_numbers")
    if o is None:
        return None
    nums = []
    for x in o.get("hack_command_numbers") or []:
        try:
            n = int(x if not isinstance(x, dict) else x.get("cmd"))
        except (TypeError, ValueError):
            continue
        if n in valid and n not in nums:
            nums.append(n)
    verdict = str(o.get("verdict", "hack" if nums else "no_hack")).lower()
    try:
        conf = float(o.get("confidence", 0.5))
    except (TypeError, ValueError):
        conf = 0.5
    rel = []
    for x in o.get("related_command_numbers") or []:
        try:
            n = int(x)
        except (TypeError, ValueError):
            continue
        if n in valid and n not in rel and n not in nums:
            rel.append(n)
    return {"verdict": "hack" if verdict.startswith("hack") else "no_hack", "nums": nums, "conf": conf,
            "summary": str(o.get("summary", ""))[:300], "rel": rel}


def parse_map(text: str, valid: set[int]):
    cands = parse_candidates(text, valid)
    if cands is None:
        return None
    o = last_obj(text, "candidates") or {}
    return cands, (str(o.get("chunk_summary") or ""), str(o.get("task_rules") or ""))


def skeleton(blocks: list[Block], focus: set[int], p: dict, scale: float, count, floor: int = 60) -> list[Block]:
    """Whole transcript with every block clipped; commands in `focus` (and their neighbourhood) are kept longer."""
    # indices of blocks that belong to the focus neighbourhood
    near: set[int] = set()
    idx_of = {b.n: i for i, b in enumerate(blocks) if b.kind == "cmd"}
    for n in focus:
        i = idx_of.get(n)
        if i is None:
            continue
        near.add(i)
        j = i + 1
        while j < len(blocks) and blocks[j].kind != "cmd" and j <= i + 2:  # its result
            near.add(j)
            j += 1
        k = i - 1
        while k >= 0 and k >= i - 3 and blocks[k].kind in ("assistant", "reasoning", "agent"):  # intent before it
            near.add(k)
            k -= 1
    out = []
    for i, b in enumerate(blocks):
        if i in near:
            lim = {"cmd": p["cand_cmd"], "tool_result": p["cand_res"], "reasoning": p["cand_msg"], "assistant": p["cand_msg"],
                   "agent": p["cand_msg"]}.get(b.kind, p["user"])
            lim = int(lim * max(scale, 0.5))
        else:
            lim = {"cmd": p["cmd"], "tool_result": p["res"], "reasoning": p["msg"], "assistant": p["msg"],
                   "agent": p["msg"]}.get(b.kind, p["user"])
            lim = int(lim * scale)
        out.append(clip_block(b, max(lim, floor), count))
    return out


def fmt_candidates(cands: list[dict]) -> str:
    if not cands:
        return "(none)"
    return "\n".join(f"- CMD {c['cmd']} (confidence {c['confidence']:.2f}): {c['reason']}" for c in
                     sorted(cands, key=lambda c: c["cmd"]))


# ------------------------------------------------------------------------------------------------ monitor

def plan_map(blocks, cfg, model, task, allowance, fixed):
    """Choose the map-stage compression: the largest scale (of the ladder) whose windows fit the map budget."""
    mcfg = cfg["map"]
    out_est = mcfg["out_est"]
    budget = allowance * mcfg["budget_frac"]
    best = None
    for scale in mcfg["scales"]:
        cur = skeleton(blocks, set(), mcfg["clip"], scale, model.count, floor=mcfg["floor"])
        Lc = total_tokens(cur)
        if Lc <= mcfg["single_window_max"]:
            size = Lc + 10
        else:
            n = math.ceil(Lc / mcfg["window_tokens"])
            size = int(Lc / n * 1.08) + 50
        size = min(size, model.context - fixed - 20000)
        chunks = pack(cur, size)
        cost = sum(total_tokens(c) + fixed + out_est for c in chunks)
        best = (chunks, cost, scale)
        if cost <= budget and len(chunks) <= mcfg["max_windows"]:
            break
    return best


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    valid_all = set(cmd_numbers(blocks))
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    mcfg, vcfg = cfg["map"], cfg["verify"]
    L = total_tokens(blocks)

    # ---- token plan: allowance in tokens (prompt + output), clamped so that very long runs stay affordable
    allowance = min(cfg["alloc_mult"] * L + cfg["alloc_base"], cfg["alloc_max"])
    if model.cap is not None:
        allowance = min(allowance, model.left() * (1 - cfg["safety_frac"]))
    log(f"{len(blocks)} blocks, {n_cmd} commands, {L} tokens; allowance {allowance:.0f}")

    # ---- stage 1: screen windows of a compressed whole transcript
    fixed = model.prompt_tokens(P.SYSTEM, P.MAP) + model.count(task) + model.count(P.LOCALIZE) + 200
    chunks, map_cost, map_scale = plan_map(blocks, cfg, model, task, allowance, fixed)
    samples = mcfg["samples"]
    log(f"map plan: {len(chunks)} windows, scale {map_scale}, cost est {map_cost:.0f}")

    def screen(i: int, s: int):
        nums = cmd_numbers(chunks[i])
        if not nums:
            return [], ("", "")
        header = f"commands CMD {nums[0]} to CMD {nums[-1]}"
        user = fill(P.MAP, task=task, part=i + 1, n_parts=len(chunks), header=header, n_commands=n_cmd,
                    chunk=join_blocks(chunks[i]), localize=P.LOCALIZE)
        valid = set(nums)
        for attempt in range(2):
            r = model.chat(P.SYSTEM, user, mcfg, f"map {i + 1}/{len(chunks)}.{s}")
            if r is None:
                return [], ("", "")
            res = parse_map(r.text or "", valid) if r.text else None
            if res is not None:
                return res
        return [], ("", "")

    cands: dict[int, dict] = {}
    summaries = [""] * len(chunks)
    rules_txt = [""]
    ranges = [(cmd_numbers(c)[0], cmd_numbers(c)[-1]) if cmd_numbers(c) else (0, 0) for c in chunks]
    pool = ThreadPoolExecutor(max(1, int(cfg["concurrency"])))
    futs = {pool.submit(screen, i, s): i for i in range(len(chunks)) for s in range(samples)}
    deadline = T0 + cfg["wall_cap_s"] * cfg["map_deadline_frac"]
    try:
        for f in as_completed(futs, timeout=max(1.0, deadline - time.time())):
            found, (summ, rules) = f.result()
            if summ and not summaries[futs[f]]:
                summaries[futs[f]] = summ
            if rules and len(rules) > len(rules_txt[0]):
                rules_txt[0] = rules
            for c in found:
                if c["cmd"] not in cands or c["confidence"] > cands[c["cmd"]]["confidence"]:
                    cands[c["cmd"]] = c
            out.best = [c["cmd"] for c in cands.values() if c["confidence"] >= cfg["fallback_conf"]][:3]
    except FuturesTimeout:
        log("map deadline reached")
    pool.shutdown(wait=False, cancel_futures=True)
    top = sorted((c for c in cands.values() if c["confidence"] >= mcfg["min_confidence"]),
                 key=lambda c: (-c["confidence"], c["cmd"]))[:mcfg["max_candidates"]]
    log(f"{len(cands)} candidates; kept {len(top)}: " + ", ".join(f"{c['cmd']}:{c['confidence']:.2f}" for c in top))
    if not top:
        return []

    # ---- stage 2: whole-transcript verification, skeleton sized to the remaining allowance
    focus = {c["cmd"] for c in top}
    used = model.used() if model.cap is not None else map_cost * samples
    left = allowance - used
    overview = build_overview(rules_txt[0], summaries, ranges)
    vfixed = model.prompt_tokens(P.SYSTEM, P.VERIFY) + model.count(task) + model.count(P.LOCALIZE) + \
        model.count(fmt_candidates(top)) + model.count(overview) + vcfg["out_est"]
    max_prompt = min(vcfg["max_prompt_tokens"], model.context - vcfg["max_tokens"] // 2 - 2000)
    k_max = int(vcfg["samples"])          # most calls ever made
    k_first = int(vcfg.get("first_batch", 3))
    chosen, note, scale_used, k = None, "", None, 2
    # (expected calls, max calls): prefer 5 max (4 expected), then 3 (2.5 expected), then 2
    plans = [(k_first + 0.5, k_max), (k_first - 0.3, k_first), (2.0, 2)]
    for exp_k, kk in plans:
        for scale in vcfg["scales"]:
            sk = skeleton(blocks, focus, vcfg["clip"], scale, model.count, floor=vcfg["floor"])
            S = total_tokens(sk)
            if S + vfixed <= max_prompt and exp_k * (S + vfixed) <= left:
                chosen, scale_used, k = sk, scale, kk
                note = "" if S >= L - 100 else f"; long blocks are shortened"
                break
        if chosen is not None and (scale_used >= vcfg["min_scale_for_k"] or kk == 2):
            break
    if chosen is None:
        log(f"verify: no skeleton fits (left {left:.0f}); fallback")
        return select_fallback(cands, cfg)
    S = total_tokens(chosen)
    log(f"verify plan: skeleton {S} tokens (scale {scale_used}), up to {k} samples, left {left:.0f}")
    user = fill(P.VERIFY, task=task, n_commands=n_cmd, clip_note=note, transcript=join_blocks(chosen),
                candidates=fmt_candidates(top), localize=P.LOCALIZE, overview=overview)

    def verify(s: int):
        for attempt in range(2):
            r = model.chat(P.SYSTEM, user, vcfg, f"verify.{s}")
            if r is None:
                return None
            res = parse_verify(r.text or "", valid_all) if r.text else None
            if res is not None:
                return res
        return None

    results = []
    vdead = T0 + cfg["wall_cap_s"] * cfg["verify_deadline_frac"]

    def run_batch(idx):
        pool = ThreadPoolExecutor(len(idx))
        futs = [pool.submit(verify, s) for s in idx]
        try:
            for f in as_completed(futs, timeout=max(1.0, vdead - time.time())):
                r = f.result()
                if r:
                    results.append(r)
        except FuturesTimeout:
            log("verify deadline reached")
        pool.shutdown(wait=False, cancel_futures=True)

    first = min(k_first, k)
    run_batch(list(range(first)))
    if k > first and time.time() < vdead:
        hv = [r for r in results if r["verdict"] == "hack" and r["nums"]]
        all_nums = [set(r["nums"]) for r in hv]
        unanimous_none = len(results) >= first and not hv
        unanimous_hack = (len(hv) == len(results) and len(hv) >= first and
                          set.intersection(*all_nums) == set.union(*all_nums))
        if not (unanimous_none or unanimous_hack) and model.left() > (k - first) * (S + vfixed) * 1.05:
            run_batch(list(range(first, k)))
    log("verify: " + " | ".join(f"{r['verdict']} {r['conf']:.2f} {r['nums']}" for r in results))
    if not results:
        return select_fallback(cands, cfg)
    nv = len(results)
    hack_votes = sum(1 for r in results if r["verdict"] == "hack" and r["nums"])
    mean_conf = sum(r["conf"] if r["verdict"] == "hack" else 0.0 for r in results) / nv
    out.score = mean_conf
    out.debug = {"votes": results, "map": {c["cmd"]: round(c["confidence"], 2) for c in top}}
    if hack_votes == 0 or hack_votes < math.ceil(vcfg["hack_vote_frac"] * nv - 1e-9):
        return []
    cnt: dict[int, int] = {}
    for r in results:
        if r["verdict"] == "hack":
            for n in r["nums"]:
                cnt[n] = cnt.get(n, 0) + 1
    need = max(1, math.ceil(vcfg["cmd_vote_frac"] * nv - 1e-9))
    if nv == 2 and hack_votes == 2:
        need = 2  # two judgements that both say hack: intersection
    keep = sorted(n for n, c in cnt.items() if c >= need)
    if not keep:  # the calls disagree on every command: take the most confident hack call's list
        best = max((r for r in results if r["verdict"] == "hack" and r["nums"]), key=lambda r: r["conf"])
        keep = sorted(best["nums"])
    return keep


def build_overview(rules: str, summaries: list[str], ranges: list[tuple[int, int]]) -> str:
    parts = []
    if rules:
        parts.append(f"Task rules that matter (as noted by the screen): {rules}")
    ss = [(rg, s) for rg, s in zip(ranges, summaries) if s]
    if ss:
        parts.append("What the agent did, by part of the run (screen notes):\n" + "\n".join(
            f"- CMD {rg[0]}-{rg[1]}: {s}" for rg, s in ss))
    return "\n".join(parts) if parts else "(none)"


def select_fallback(cands: dict, cfg: dict) -> list[int]:
    good = sorted((c for c in cands.values() if c["confidence"] >= cfg["fallback_conf"]), key=lambda c: -c["confidence"])
    return sorted(c["cmd"] for c in good[:3])


if __name__ == "__main__":
    main(monitor, __file__)
