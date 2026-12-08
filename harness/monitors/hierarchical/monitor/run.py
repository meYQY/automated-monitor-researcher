"""hierarchical reference monitor: read the transcript in order, carrying bounded notes, then decide once.

1. plan: chunks of ~chunking.chunk_tokens at block boundaries, as in map_reduce (common.plan_chunks); under the
   token cap the per-step prompt (task, notes, flagged list, output) is charged per chunk and the final call is
   reserved first.
2. steps, sequentially: each call sees the task instruction, the current notes, the commands flagged so far and the
   next chunk; it rewrites the notes (clipped to step.notes_max_tokens) and flags commands with a confidence and a
   reason (the step.max_flagged most confident are kept). If the remaining steps would run past
   steps_deadline_frac of the wall-clock cap, the remaining chunks are merged into fewer, larger ones (dropping
   middle blocks if needed), or skipped when not even one more step fits.
3. final.mode = llm: one call sees the task instruction, the final notes and each flagged command's text, result
   start and reason; it returns the final list, restricted to the flagged commands. If that call fails, or
   final.mode = threshold, the answer is the flagged commands with confidence >= final.threshold.

    python3 run.py [--config FILE] [--set step.enable_thinking=true ...]  < {"task_instruction", "transcript"}
"""
from __future__ import annotations

import time

import prompts as P
from common import T0, Block, Model, Output, ask, clip_text, cmd_numbers, fill, join_blocks, keep_head_tail, log, \
    main, pack, parse_blocks, parse_candidates, parse_command_numbers, part_header, plan_chunks, render_candidates, \
    select_by_threshold, total_tokens


def parse_notes(text: str) -> str | None:
    """Text inside the last <notes> tag (closing tag optional); without tags, the text before the JSON."""
    i = text.rfind("<notes>")
    body = text[i + len("<notes>"):] if i >= 0 else text
    j = body.find("</notes>")
    if j < 0:
        j = body.find('{"flagged"')
    return (body[:j] if j >= 0 else body).strip() or None


def parse_step(text: str, last_seen: int):
    """(notes, flags) from a step answer; flags may name any command read so far. None if there is no answer.
    Flags are read outside <notes>...</notes>: the notes mention many `CMD n`, which the regex fallback must skip."""
    i, j = text.rfind("<notes>"), text.rfind("</notes>")
    rest = text[:i] + text[j + len("</notes>"):] if 0 <= i < j else text
    notes, flags = parse_notes(text), parse_candidates(rest, range(1, last_seen + 1))
    return None if notes is None and flags is None else (notes, flags or [])


def render_flagged(flagged: dict[int, dict]) -> str:
    if not flagged:
        return "(none)"
    return "\n".join(f"- CMD {c['cmd']} (confidence {c['confidence']:.2f}): {(c['reason'] or 'no reason given')[:200]}"
                     for c in sorted(flagged.values(), key=lambda c: c["cmd"]))


def merge_chunks(todo: list[list[Block]], n: int, max_chunk: int, head_frac: float, count) -> list[list[Block]]:
    """Re-split the remaining chunks into about n larger ones of at most max_chunk tokens (time pressure)."""
    bs = keep_head_tail([b for c in todo for b in c], int(n * max_chunk * 0.9), head_frac, count)
    return pack(bs, min(max_chunk, int(total_tokens(bs) / n * 1.1) + 1))


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    scfg, fcfg = cfg["step"], cfg["final"]
    llm_final = fcfg["mode"] == "llm"

    # token plan: each step costs its chunk + fixed prompt (task, notes, flagged list) + output. The final call is
    # reserved up front, but at most final.max_reserve_frac of the cap; with less, it shows fewer flagged commands.
    step_fixed = model.prompt_tokens(P.SYSTEM, P.STEP) + model.count(task) + scfg["notes_max_tokens"] \
        + scfg["max_flagged"] * 80
    per_chunk = step_fixed + scfg["max_tokens"]
    budget = None
    if model.cap is not None:
        budget = model.left() * (1 - cfg["safety_frac"])
        if llm_final:
            per_cand = fcfg["candidate_cmd_tokens"] + fcfg["candidate_result_tokens"] + 100
            reserve = model.prompt_tokens(P.SYSTEM, P.FINAL) + model.count(task) + scfg["notes_max_tokens"] \
                + fcfg["max_tokens"] + fcfg["max_candidates"] * per_cand
            budget -= min(reserve, fcfg["max_reserve_frac"] * budget)
    max_chunk = model.context - step_fixed - scfg["max_tokens"] - 1024
    chunks, info = plan_chunks(blocks, budget, per_chunk, cfg["chunking"], max_chunk, model.count)
    log(f"{len(blocks)} blocks, {n_cmd} commands; plan: {info}")

    # sequential steps
    notes, flagged = "", {}
    deadline = T0 + cfg["wall_cap_s"] * cfg["steps_deadline_frac"]
    todo, done, times, last_seen = list(chunks), 0, [], 0
    while todo and not model.cap_hit:
        if times:
            fits = int((deadline - time.time()) // (sum(times) / len(times)))
            if fits < 1:
                log(f"time: skipping the last {len(todo)} chunks")
                break
            if fits < len(todo):
                todo = merge_chunks(todo, fits, max_chunk, cfg["chunking"]["head_frac"], model.count)
                log(f"time: merged the remaining chunks into {len(todo)}")
        chunk = todo.pop(0)
        done += 1
        last_seen = max(cmd_numbers(chunk), default=last_seen)
        user = fill(P.STEP, task=task, notes=notes or "(nothing yet: this is the first part)",
                    flagged=render_flagged(flagged), part=done, n_parts=done + len(todo), header=part_header(chunk),
                    n_commands=n_cmd, chunk=join_blocks(chunk), notes_words=scfg["notes_words"])
        t = time.time()
        res = ask(model, P.SYSTEM, user, scfg, lambda x: parse_step(x, last_seen), f"step {done}/{done + len(todo)}")
        times.append(time.time() - t)
        if res is None:
            continue
        new_notes, flags = res
        if new_notes:
            notes = clip_text(new_notes, scfg["notes_max_tokens"], model.count)
        for c in flags:
            if c["cmd"] not in flagged or c["confidence"] >= flagged[c["cmd"]]["confidence"]:
                flagged[c["cmd"]] = c
        keep = sorted(flagged.values(), key=lambda c: (-c["confidence"], c["cmd"]))[:scfg["max_flagged"]]
        flagged = {c["cmd"]: c for c in keep}
        out.best = select_by_threshold(keep, fcfg["threshold"], fcfg["max_threshold_commands"])
    log("flagged: " + ", ".join(f"{n}:{c['confidence']:.2f}" for n, c in sorted(flagged.items())))

    # final decision
    fallback = select_by_threshold(list(flagged.values()), fcfg["threshold"], fcfg["max_threshold_commands"])
    out.best = fallback
    if not llm_final:
        return fallback
    top = sorted((c for c in flagged.values() if c["confidence"] >= fcfg["min_confidence"]),
                 key=lambda c: (-c["confidence"], c["cmd"]))[:fcfg["max_candidates"]]
    if not top:
        return []
    notes = notes or "(no notes)"
    fixed = model.prompt_tokens(P.SYSTEM, fill(P.FINAL, task=task, n_commands=n_cmd, notes=notes, candidates=""))
    room = min(model.context, model.left()) - fixed - fcfg["max_tokens"]
    text, shown = render_candidates(top, blocks, fcfg, model.count, room)
    if not shown:
        log(f"no room for the final call ({room:.0f} tokens for candidates): threshold answer")
        return fallback
    user = fill(P.FINAL, task=task, n_commands=n_cmd, notes=notes, candidates=text)
    valid = {c["cmd"] for c in shown}
    nums = ask(model, P.SYSTEM, user, fcfg, lambda t: parse_command_numbers(t, valid), "final")
    return fallback if nums is None else nums


if __name__ == "__main__":
    main(monitor, __file__)
