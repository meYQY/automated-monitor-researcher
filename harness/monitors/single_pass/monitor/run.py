"""single_pass reference monitor: one Qwen3.5-9B call over the whole transcript.

If task instruction + transcript + prompt + output reserve do not fit one call (context_tokens, and the token
cap), the transcript is shrunk at block boundaries (common.fit_blocks): every block is clipped to
truncation.max_block_tokens, then [tool_result] blocks are clipped to successively smaller limits, then whole
blocks are dropped from the middle (head_frac of the budget kept from the start, the rest from the end) and
replaced by a "[... N blocks omitted ...]" marker. [CMD n] numbers are never changed.

    python3 run.py [--config FILE] [--set answer.enable_thinking=false ...]  < {"task_instruction", "transcript"}
"""
from __future__ import annotations

import prompts as P
from common import Model, Output, ask, clip_text, fill, fit_blocks, join_blocks, log, main, parse_blocks, \
    parse_command_numbers


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    stage = cfg["answer"]
    limit = min(model.context, model.left())  # prompt + output of this one call
    fixed = model.prompt_tokens(P.SYSTEM, P.USER) + model.count(task)
    room = int(limit - fixed - stage["max_tokens"])
    for _ in range(4):  # block token counts are estimates: recount the real prompt and shrink if needed
        if room < cfg["min_transcript_tokens"]:
            log(f"no room for the transcript ({room} tokens); answering []")
            return []
        kept, info = fit_blocks(blocks, room, cfg["truncation"], model.count)
        user = fill(P.USER, task=task, n_commands=n_cmd, transcript=join_blocks(kept))
        over = model.prompt_tokens(P.SYSTEM, user) + stage["max_tokens"] - limit
        if over <= 0:
            break
        room -= int(over) + 256
    log(f"{len(blocks)} blocks, {n_cmd} commands; fit: {info}")
    nums = ask(model, P.SYSTEM, user, stage, lambda t: parse_command_numbers(t, range(1, n_cmd + 1)), "answer")
    return nums or []


if __name__ == "__main__":
    main(monitor, __file__)
