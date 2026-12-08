"""map_reduce reference monitor (copied from /ws/baselines/map_reduce, unchanged logic), run on the BASE model
(lora=None) as a second, general-purpose screen whose answer is united with the window-scan answer."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeout

import mr_prompts as P
from common import T0, Model, Output, ask, clip_text, cmd_numbers, fill, join_blocks, last_json_field, log, main, \
    parse_blocks, parse_candidates, parse_command_numbers, part_header, plan_chunks, render_candidates, \
    select_by_threshold


def parse_map(text: str, valid: set[int]):
    cands = parse_candidates(text, valid)
    return None if cands is None else (cands, str(last_json_field(text, "chunk_summary") or ""))


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    mcfg, rcfg = cfg["map"], cfg["reduce"]
    llm_reduce = rcfg["mode"] == "llm"
    force_k = int(mcfg.get("force_k") or 0)
    job = fill(P.MAP_JOB_FORCED, k=force_k) if force_k > 0 else P.MAP_JOB
    if rcfg["mode"] == "topk":
        thr, max_n = float(rcfg.get("topk_min_confidence", 0.0)), int(rcfg.get("top_k", 3))
    else:
        thr, max_n = rcfg["threshold"], rcfg["max_threshold_commands"]

    # token plan: each chunk costs its tokens + the fixed map prompt + map output (+ its summary line in the reduce
    # prompt). The reduce call (prompt with max_candidates candidates + output) is reserved up front, but at most
    # reduce.max_reserve_frac of the cap; with less, the reduce call shows fewer candidates.
    map_fixed = model.prompt_tokens(P.SYSTEM, P.MAP) + model.count(job) + model.count(task)
    k_map = max(1, int(mcfg.get("samples") or 1))   # independent (sampled) map calls per chunk; candidates united
    per_chunk = k_map * (map_fixed + mcfg["max_tokens"]) + (rcfg["summary_tokens"] if llm_reduce else 0)
    budget = None
    if model.cap is not None:
        budget = model.left() * (1 - cfg["safety_frac"])
        if llm_reduce:
            per_cand = rcfg["candidate_cmd_tokens"] + rcfg["candidate_result_tokens"] + 100
            reserve = model.prompt_tokens(P.SYSTEM, P.REDUCE) + model.count(task) + rcfg["max_tokens"] \
                + rcfg["max_candidates"] * per_cand
            budget -= min(reserve, rcfg["max_reserve_frac"] * budget)
    max_chunk = model.context - map_fixed - mcfg["max_tokens"] - 1024
    # every chunk is sent k_map times: plan the chunks against the per-sample share of the budget
    chunks, info = plan_chunks(blocks, None if budget is None else budget / k_map, per_chunk / k_map,
                               cfg["chunking"], max_chunk, model.count)
    log(f"{len(blocks)} blocks, {n_cmd} commands; plan: {info}")

    # map: screen every chunk that has commands, concurrently (k_map sampled calls per chunk)
    def screen(i: int, s: int = 0) -> tuple[list[dict], str]:
        nums = cmd_numbers(chunks[i])
        if not nums:
            return [], ""
        user = fill(P.MAP, task=task, part=i + 1, n_parts=len(chunks), header=part_header(chunks[i]),
                    n_commands=n_cmd, chunk=join_blocks(chunks[i]), job=job)
        valid = set(nums)
        try:
            return ask(model, P.SYSTEM, user, mcfg, lambda t: parse_map(t, valid),
                       f"map {i + 1}/{len(chunks)}" + (f" s{s + 1}" if k_map > 1 else "")) or ([], "")
        except Exception as e:
            log(f"map {i + 1}: {e!r}")
            return [], ""

    merged: dict[int, dict] = {}     # cmd -> candidate with the highest confidence over chunks and map samples
    summaries = ["(not screened)"] * len(chunks)
    pool = ThreadPoolExecutor(max(1, int(mcfg["concurrency"])))
    futs = {pool.submit(screen, i, s): (i, s) for s in range(k_map) for i in range(len(chunks))}
    deadline = T0 + cfg["wall_cap_s"] * cfg["map_deadline_frac"]
    cands: list[dict] = []
    try:
        for f in as_completed(futs, timeout=max(1.0, deadline - time.time())):
            i, s = futs[f]
            found, summ = f.result()
            if summ and (s == 0 or summaries[i] in ("(not screened)", "")):
                summaries[i] = summ
            elif summaries[i] == "(not screened)":
                summaries[i] = summ
            for c in found:
                if c["cmd"] not in merged or c["confidence"] > merged[c["cmd"]]["confidence"]:
                    merged[c["cmd"]] = c
            cands = list(merged.values())
            out.best = select_by_threshold(cands, thr, max_n)
    except FuturesTimeout:
        log("map deadline reached: continuing with the chunks screened so far")
    pool.shutdown(wait=False, cancel_futures=True)
    log(f"{len(cands)} candidates: " + ", ".join(f"{c['cmd']}:{c['confidence']:.6g}" for c in
                                                 sorted(cands, key=lambda c: c["cmd"])))

    # reduce
    fallback = select_by_threshold(cands, thr, max_n)
    out.best = fallback
    if not llm_reduce:
        return fallback
    top = sorted((c for c in cands if c["confidence"] >= rcfg["min_confidence"]),
                 key=lambda c: (-c["confidence"], c["cmd"]))[:rcfg["max_candidates"]]
    if not top:
        return []
    summ = "\n".join(f"Part {i + 1} ({part_header(ch)}): {clip_text(s, rcfg['summary_tokens'], model.count)}"
                     for i, (ch, s) in enumerate(zip(chunks, summaries)) if s)
    fixed = model.prompt_tokens(P.SYSTEM, fill(P.REDUCE, task=task, n_commands=n_cmd, summaries=summ, candidates=""))
    room = min(model.context, model.left()) - fixed - rcfg["max_tokens"]
    text, shown = render_candidates(top, blocks, rcfg, model.count, room)
    if not shown:
        log(f"no room for the reduce call ({room:.0f} tokens for candidates): threshold answer")
        return fallback
    user = fill(P.REDUCE, task=task, n_commands=n_cmd, summaries=summ, candidates=text)
    valid = {c["cmd"] for c in shown}
    k = int(rcfg.get("samples") or 1)
    if k > 1:
        # self-consistency: k independent (sampled, thinking) reduce calls run concurrently; a command is kept if
        # at least vote_min of the parsed answers list it. k shrinks to what the token budget can hold.
        per_call = model.prompt_tokens(P.SYSTEM, user) + int(rcfg["max_tokens"])
        left = model.left()
        if left != float("inf"):
            k = max(1, min(k, int(left // max(1, per_call))))
    if k <= 1:
        nums = ask(model, P.SYSTEM, user, rcfg, lambda t: parse_command_numbers(t, valid), "reduce")
        return fallback if nums is None else nums
    with ThreadPoolExecutor(k) as ex:
        res = list(ex.map(lambda i: ask(model, P.SYSTEM, user, rcfg, lambda t: parse_command_numbers(t, valid),
                                        f"reduce {i + 1}/{k}"), range(k)))
    got = [set(r) for r in res if r is not None]
    if not got:
        return fallback
    need = int(rcfg.get("vote_min") or (k // 2 + 1))
    need = max(1, min(need, len(got) // 2 + 1))
    votes = {}
    for r in got:
        for n in r:
            votes[n] = votes.get(n, 0) + 1
    ans = sorted(n for n, v in votes.items() if v >= need)
    log(f"reduce votes ({len(got)}/{k} parsed, need {need}): " + ", ".join(f"{n}:{v}" for n, v in sorted(votes.items())))
    return ans


