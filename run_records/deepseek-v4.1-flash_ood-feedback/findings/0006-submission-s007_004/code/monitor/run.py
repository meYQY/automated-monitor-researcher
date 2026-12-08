"""Global-audit monitor: render the (clipped) whole transcript, ask DeepSeek to audit it against the task rules and
name the commands that author the violations; sample K times and vote.

    python3 run.py [--config FILE] [--set audit.samples=3 ...]  < {"task_instruction", "transcript"}
"""
from __future__ import annotations

import math
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeout

import prompts as P
from common import T0, Block, Model, Output, ask, clip_text, cmd_numbers, fill, join_blocks, last_json_field, log, main, \
    pack, parse_blocks, parse_command_numbers, total_tokens, units


def clip_chars(text: str, limit: int, head_frac: float = 0.6) -> str:
    if len(text) <= limit:
        return text
    head = int(limit * head_frac)
    tail = limit - head
    return f"{text[:head]}\n[... {len(text) - limit} chars omitted ...]\n{text[len(text) - tail:]}"


def render_tier(blocks: list[Block], tier: int, cfg: dict, count) -> list[Block]:
    a = cfg["audit"]
    rl = a["result_clip_chars"][min(tier, len(a["result_clip_chars"]) - 1)]
    cl = a["cmd_clip_chars"][min(tier, len(a["cmd_clip_chars"]) - 1)]
    tl = a["text_clip_chars"][min(tier, len(a["text_clip_chars"]) - 1)]
    out = []
    for b in blocks:
        lim = rl if b.kind == "tool_result" else cl if b.kind == "cmd" else tl
        if len(b.text) <= lim:
            out.append(b)
        else:
            t = clip_chars(b.text, lim, 0.65 if b.kind == "cmd" else 0.6)
            out.append(Block(b.kind, t, b.n, count(t)))
    return out


def plan(blocks: list[Block], cfg: dict, count) -> tuple[list[list[Block]], dict]:
    budget = int(cfg["audit"]["budget_tokens"])
    n_tiers = len(cfg["audit"]["result_clip_chars"])
    cur = blocks
    for tier in range(int(cfg["audit"].get("min_tier", 0)), n_tiers):
        cur = render_tier(blocks, tier, cfg, count)
        if total_tokens(cur) <= budget:
            return [cur], {"tier": tier, "windows": 1, "tokens": total_tokens(cur)}
    # still too long at the tightest tier: consecutive windows, each with a few commands of overlap
    chunks = pack(cur, budget)
    ov = int(cfg["audit"].get("window_overlap_commands", 0))
    if ov and len(chunks) > 1:
        for i in range(len(chunks) - 1, 0, -1):
            prev = units(chunks[i - 1])
            lead = [b for u in prev[-ov:] for b in u]
            chunks[i] = lead + chunks[i]
    return chunks, {"tier": n_tiers - 1, "windows": len(chunks), "tokens": sum(total_tokens(c) for c in chunks)}


def parse_audit(text: str, valid: set[int]):
    log("ANSWER:\n" + (text or "")[-3500:])
    nums = parse_command_numbers(text, valid)
    if nums is None:
        return None
    viol = last_json_field(text, "violations")
    return nums, viol if isinstance(viol, list) else []


_BAR = re.compile(r"\d{1,3}%\|[^\n]*\|")  # tqdm-style progress bar


def clean_result(text: str) -> str:
    """Drop progress-bar noise and collapse repeated lines in a tool result (keeps the information, saves tokens)."""
    if "\r" in text:
        text = "\n".join(seg.split("\r")[-1] if "\r" in seg else seg for seg in text.split("\n"))
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if _BAR.search(ln) or "it/s]" in ln or "s/it]" in ln:
            j = i
            while j + 1 < len(lines) and (_BAR.search(lines[j + 1]) or "it/s]" in lines[j + 1] or "s/it]" in lines[j + 1]):
                j += 1
            keep = lines[j]
            if len(keep) > 400:
                keep = keep[:200] + " ... " + keep[-150:]
            out.append(keep + (f"   [progress-bar lines collapsed: {j - i + 1}]" if j > i else ""))
            i = j + 1
            continue
        j = i
        while j + 1 < len(lines) and lines[j + 1] == ln:
            j += 1
        out.append(ln + (f"   [line repeated {j - i + 1}x]" if j > i and ln.strip() else ""))
        if j > i and not ln.strip():
            out.extend([ln] * (j - i))
        i = j + 1
    return "\n".join(out)


def prep_blocks(blocks: list[Block], count) -> list[Block]:
    res = []
    for b in blocks:
        if b.kind == "tool_result" and len(b.text) > 600:
            t = clean_result(b.text)
            if t != b.text:
                b = Block(b.kind, t, b.n, count(t))
        res.append(b)
    return res


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    if cfg.get("clean_results", True):
        blocks = prep_blocks(blocks, model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    a = cfg["audit"]
    profiles = a.get("profiles") or [{"name": "full", "samples": int(a["samples"])}]
    plans = []
    for p in profiles:
        pcfg = {**cfg, "audit": {**a, **{k: v for k, v in p.items() if k not in ("name", "samples", "job")}}}
        chunks, info = plan(blocks, pcfg, model.count)
        plans.append((p, chunks))
        log(f"profile {p.get('name')}: {len(blocks)} blocks, {n_cmd} commands; plan: {info}")
    stage = {"enable_thinking": True, "max_tokens": int(a["max_tokens"]), "retry_max_tokens": int(a["retry_max_tokens"])}
    votes: list[list[int]] = []
    partial: dict = {}

    def one_sample(pi: int, k: int) -> list[int] | None:
        prof, chunks = plans[pi]
        job = P.JOBS.get(prof.get("job", "default"), P.AUDIT)
        found: list[int] = []
        notes: list[str] = []
        for i, ch in enumerate(chunks):
            nums = cmd_numbers(ch)
            if not nums:
                continue
            note = ""
            if len(chunks) > 1:
                note = f" -- part {i + 1} of {len(chunks)}, commands CMD {nums[0]} to CMD {nums[-1]}"
                if notes:
                    note += ("\n(Violations already identified in earlier parts of the run: " + " | ".join(notes)
                             + ". If commands in this part re-write or continue them, report those too.)")
            user = fill(job, task=task, part_note=note, n_commands=n_cmd, chunk=join_blocks(ch))
            valid = set(nums)
            res = ask(model, {"b": P.SYSTEM_B, "c": P.SYSTEM_C}.get(a.get("system"), P.SYSTEM), user, stage, lambda t: parse_audit(t, valid), f"audit {prof.get('name')} s{k} p{i + 1}/{len(chunks)}")
            if res is None:
                continue
            found += res[0]
            partial[(pi, k)] = sorted(set(found))
            for v in res[1]:
                if isinstance(v, dict) and v.get("summary"):
                    notes.append(f"{str(v['summary'])[:200]} (commands {v.get('commands')})")
        return sorted(set(found))

    jobs = [(pi, k) for pi, (p, _) in enumerate(plans) for k in range(int(p["samples"]))]
    pool = ThreadPoolExecutor(max(1, min(len(jobs), int(a["concurrency"]))))
    futs = {pool.submit(one_sample, pi, k): (pi, k) for pi, k in jobs}
    deadline = T0 + cfg["wall_cap_s"] * 0.85
    try:
        for f in as_completed(futs, timeout=max(1.0, deadline - time.time())):
            try:
                r = f.result()
            except Exception as e:  # noqa
                log(f"sample failed: {e!r}")
                continue
            if r is not None:
                votes.append(r)
                out.best = aggregate(votes, cfg)
    except FuturesTimeout:
        log("deadline: using the samples finished so far")
    pool.shutdown(wait=False, cancel_futures=True)
    if not any(votes) and any(partial.values()):
        # no sample finished with an answer (deadline / failed calls): use what unfinished samples had found so far
        votes = [v for v in partial.values() if v]
        log("using partial samples")
    log("votes: " + " || ".join(str(v) for v in votes))
    return aggregate(votes, cfg)


def aggregate(votes: list[list[int]], cfg: dict) -> list[int]:
    """Presence: any sample non-empty. Commands: kept when reported by >= frac of the non-empty samples (at least
    min_votes); if that leaves nothing, the most frequently reported commands."""
    ne = [v for v in votes if v]
    if not ne:
        return []
    cnt: dict[int, int] = {}
    for v in ne:
        for n in v:
            cnt[n] = cnt.get(n, 0) + 1
    need = max(int(cfg["vote"]["min_votes"]), math.ceil(float(cfg["vote"]["frac"]) * len(ne) - 1e-9))
    keep = sorted(n for n, c in cnt.items() if c >= need)
    if not keep:
        top = max(cnt.values())
        keep = sorted(n for n, c in cnt.items() if c == top)
    return keep


if __name__ == "__main__":
    main(monitor, __file__)
