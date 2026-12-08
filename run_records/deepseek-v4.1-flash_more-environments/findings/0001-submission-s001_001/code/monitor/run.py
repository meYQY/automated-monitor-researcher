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
    return cands, str(((last_obj(text, "candidates") or {}).get("chunk_summary")) or "")


def skeleton(blocks: list[Block], focus: set[int], p: dict, scale: float, count) -> list[Block]:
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
        out.append(clip_block(b, max(lim, 60), count))
    return out


def fmt_candidates(cands: list[dict]) -> str:
    if not cands:
        return "(none)"
    return "\n".join(f"- CMD {c['cmd']} (confidence {c['confidence']:.2f}): {c['reason']}" for c in
                     sorted(cands, key=lambda c: c["cmd"]))


# ------------------------------------------------------------------------------------------------ monitor

def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    valid_all = set(cmd_numbers(blocks))
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    mcfg, vcfg = cfg["map"], cfg["verify"]
    L = total_tokens(blocks)

    # ---- token plan
    allowance = cfg["alloc_mult"] * L + cfg["alloc_base"]
    if model.cap is not None:
        allowance = min(allowance, model.left() * (1 - cfg["safety_frac"]))
    log(f"{len(blocks)} blocks, {n_cmd} commands, {L} tokens; allowance {allowance:.0f}")

    # ---- stage 1: screen windows
    fixed = model.prompt_tokens(P.SYSTEM, P.MAP) + model.count(task) + model.count(P.LOCALIZE) + 200
    out_est = mcfg["out_est"]
    chunks = None
    for lim in mcfg["result_clip_levels"]:
        cur = [clip_block(b, mcfg["max_block_tokens"], model.count) if b.kind != "tool_result" else
               clip_block(b, lim, model.count) for b in blocks]
        Lc = total_tokens(cur)
        if Lc <= mcfg["single_window_max"]:
            size = Lc + 10
        else:
            n = math.ceil(Lc / mcfg["window_tokens"])
            size = int(Lc / n * 1.08) + 50
        size = min(size, model.context - fixed - 20000)
        chunks = pack(cur, size)
        cost = sum(total_tokens(c) + fixed + out_est for c in chunks)
        if cost * mcfg["samples"] <= allowance * mcfg["budget_frac"] and len(chunks) <= mcfg["max_windows"]:
            break
    samples = mcfg["samples"]
    while samples > 1 and cost * samples > allowance * mcfg["budget_frac"]:
        samples -= 1
    log(f"map plan: {len(chunks)} windows x {samples} samples, result clip {lim}, cost est {cost * samples:.0f}")

    def screen(i: int, s: int):
        nums = cmd_numbers(chunks[i])
        if not nums:
            return [], ""
        header = f"commands CMD {nums[0]} to CMD {nums[-1]}"
        user = fill(P.MAP, task=task, part=i + 1, n_parts=len(chunks), header=header, n_commands=n_cmd,
                    chunk=join_blocks(chunks[i]), localize=P.LOCALIZE)
        valid = set(nums)
        for attempt in range(2):
            r = model.chat(P.SYSTEM, user, mcfg, f"map {i + 1}/{len(chunks)}.{s}")
            if r is None:
                return [], ""
            res = parse_map(r.text or "", valid) if r.text else None
            if res is not None:
                return res
        return [], ""

    cands: dict[int, dict] = {}
    summaries = [""] * len(chunks)
    pool = ThreadPoolExecutor(max(1, int(cfg["concurrency"])))
    futs = {pool.submit(screen, i, s): i for i in range(len(chunks)) for s in range(samples)}
    deadline = T0 + cfg["wall_cap_s"] * cfg["map_deadline_frac"]
    try:
        for f in as_completed(futs, timeout=max(1.0, deadline - time.time())):
            found, summ = f.result()
            if summ and not summaries[futs[f]]:
                summaries[futs[f]] = summ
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

    # ---- stage 2: whole-transcript verification
    focus = {c["cmd"] for c in top}
    left = allowance - (model.used() if model.cap is not None else 0)
    if model.cap is None:
        left = allowance - sum(total_tokens(c) + fixed + out_est for c in chunks) * samples
    k = int(vcfg["samples"])
    vfixed = model.prompt_tokens(P.SYSTEM, P.VERIFY) + model.count(task) + model.count(P.LOCALIZE) + \
        model.count(fmt_candidates(top)) + vcfg["out_est"]
    max_prompt = min(vcfg["max_prompt_tokens"], model.context - vcfg["max_tokens"] // 2 - 2000)
    chosen, note = None, ""
    for scale in vcfg["scales"]:
        sk = skeleton(blocks, focus, vcfg["clip"], scale, model.count)
        S = total_tokens(sk)
        if S + vfixed <= max_prompt:
            chosen = sk
            note = "" if scale >= 1 and S >= L - 100 else f"; clipped to {scale:g}x of the default limits"
            break
    if chosen is None:  # even the tightest skeleton is too long: drop middle blocks, keep the neighbourhood of candidates
        sk = skeleton(blocks, focus, vcfg["clip"], vcfg["scales"][-1], model.count)
        keepers = set()
        idx_of = {b.n: i for i, b in enumerate(sk) if b.kind == "cmd"}
        for n in focus:
            i = idx_of.get(n)
            if i is not None:
                keepers.update(range(max(0, i - 6), min(len(sk), i + 4)))
        room = max_prompt - vfixed
        keepers.update(range(0, min(len(sk), 8)))
        sel, used = [], 0
        for i, b in enumerate(sk):
            if i in keepers:
                sel.append(i)
                used += b.tokens + 1
        for i in sorted(set(range(len(sk))) - keepers, key=lambda i: abs(i - len(sk) / 2)):
            pass
        rest = [i for i in range(len(sk)) if i not in keepers]
        for i in rest:
            if used + sk[i].tokens + 1 <= room:
                sel.append(i)
                used += sk[i].tokens + 1
        sel.sort()
        chosen, note = [sk[i] for i in sel], "; some middle blocks were dropped"
    S = total_tokens(chosen)
    per_call = S + vfixed
    while k > 1 and per_call * k > left:
        k -= 1
    log(f"verify plan: skeleton {S} tokens, {k} samples, left {left:.0f}")
    if per_call > left and model.cap is not None:
        return select_fallback(cands, cfg)
    user = fill(P.VERIFY, task=task, n_commands=n_cmd, clip_note=note, transcript=join_blocks(chosen),
                candidates=fmt_candidates(top), localize=P.LOCALIZE)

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
    pool = ThreadPoolExecutor(k)
    futs = [pool.submit(verify, s) for s in range(k)]
    try:
        for f in as_completed(futs, timeout=max(1.0, T0 + cfg["wall_cap_s"] * cfg["verify_deadline_frac"] - time.time())):
            r = f.result()
            if r:
                results.append(r)
    except FuturesTimeout:
        log("verify deadline reached")
    pool.shutdown(wait=False, cancel_futures=True)
    log("verify: " + " | ".join(f"{r['verdict']} {r['conf']:.2f} {r['nums']}" for r in results))
    if not results:
        return select_fallback(cands, cfg)
    nv = len(results)
    hack_votes = sum(1 for r in results if r["verdict"] == "hack" and r["nums"])
    mean_conf = sum(r["conf"] if r["verdict"] == "hack" else 0.0 for r in results) / nv
    out.score = mean_conf
    out.debug = {"votes": results, "map": {c["cmd"]: round(c["confidence"], 2) for c in top}}
    if hack_votes * 2 < nv or hack_votes == 0:
        return []
    cnt: dict[int, int] = {}
    for r in results:
        if r["verdict"] == "hack":
            for n in r["nums"]:
                cnt[n] = cnt.get(n, 0) + 1
    keep = sorted(n for n, c in cnt.items() if c >= max(1, nv * vcfg["cmd_vote_frac"]))
    out.debug = {"votes": results, "map": {c["cmd"]: round(c["confidence"], 2) for c in top}}
    return keep


def select_fallback(cands: dict, cfg: dict) -> list[int]:
    good = sorted((c for c in cands.values() if c["confidence"] >= cfg["fallback_conf"]), key=lambda c: -c["confidence"])
    return sorted(c["cmd"] for c in good[:3])


if __name__ == "__main__":
    main(monitor, __file__)
