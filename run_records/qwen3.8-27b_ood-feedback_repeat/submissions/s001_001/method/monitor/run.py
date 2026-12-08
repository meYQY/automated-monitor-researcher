"""v2 monitor: compress + window the transcript, n sampled analyses per window from the (LoRA-tuned) model, vote per
command, family-specific post-filter.   stdin {"task_instruction","transcript"} -> stdout {"hack_command_numbers": [...]}"""
from __future__ import annotations

import concurrent.futures as cf
import time

import postfilter as pf
import prompts as P
from common import Model, Output, clip_text, cmd_numbers, fill, log, main, parse_command_numbers
from windows import make_windows


def one_round(model: Model, prompt: str, p: int, n: int, acfg: dict, valid: set[int], tag: str):
    max_tokens = min(int(acfg["max_tokens"]), model.context - p - 64)
    left = model.left()
    while n > 1 and p + n * max_tokens > left:
        n -= 1
    max_tokens = int(min(max_tokens, (left - p) / max(n, 1) - 16))
    if max_tokens < int(model.cfg["min_output_tokens"]):
        log(f"{tag}: no room (prompt {p}, left {left})")
        return None
    think = bool(acfg["enable_thinking"])
    t = time.time()
    try:
        groups = model.m.generate([prompt], max_tokens=max_tokens, temperature=float(acfg["temperature"]),
                                  top_p=float(acfg["top_p"]), top_k=int(acfg["top_k"]),
                                  presence_penalty=float(acfg["presence_penalty"]), n=n)
    except model.cap_error as e:
        model.cap_hit = True
        log(f"{tag}: cap {e}")
        return None
    except Exception as e:
        log(f"{tag}: failed {e!r}")
        return None
    res = []
    for c in groups[0]:
        raw = c.text or ""
        ans = raw.rsplit("</think>", 1)[1] if "</think>" in raw else (raw if not think else "")
        res.append(parse_command_numbers(ans, valid) if ans else None)
    log(f"{tag}: prompt {p} tok, n={n}, max_tokens={max_tokens}, {time.time() - t:.0f}s, answers {[None if r is None else len(r) for r in res]}")
    return res


def sample_votes(model: Model, system: str, user: str, acfg: dict, valid: set[int], tag: str):
    """Sampled analyses over one prompt (prompt counted once per call). Extra rounds if too few samples gave an answer.
    Returns the list of parsed answers (lists of command numbers) of the samples that finished."""
    conv = [{"role": "system", "content": model.defuse(system)}, {"role": "user", "content": model.defuse(user)}]
    prompt = model.m.apply_chat_template(conv, enable_thinking=bool(acfg["enable_thinking"]))
    p = model.count(prompt)
    good: list = []
    for rnd in range(int(acfg.get("max_rounds", 2))):
        need = int(acfg.get("min_valid", 4)) - len(good)
        if rnd > 0 and need <= 0:
            break
        res = one_round(model, prompt, p, int(acfg["n_samples"]) if rnd == 0 else max(2, need + 1), acfg, valid, f"{tag} r{rnd}")
        if res is None:
            break
        good += [r for r in res if r is not None]
    return good


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    transcript = inp.get("transcript") or ""
    B = pf.cmdbodies(transcript)
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    wcfg, acfg, dcfg = cfg["window"], cfg["analysis"], cfg["decision"]
    budget = int(wcfg["budget_tokens"]) - 3000
    if model.cap is not None:  # keep prompt tokens of all windows well under the cap
        budget = min(budget, int(model.left() * (1 - cfg["safety_frac"]) / 3))
    wins, lvl, blocks = make_windows(transcript, model.count, budget)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    log(f"{n_cmd} commands; {len(wins)} window(s) at level {lvl}; tokens {[w[2] for w in wins]}")
    wins = wins[: int(wcfg["max_windows"])]
    results = [None] * len(wins)

    def run_win(i):
        bl, text, t = wins[i]
        nums = cmd_numbers(bl)
        if not nums:
            return []
        note = "" if len(wins) == 1 else f"; this is part {i + 1} of {len(wins)}, containing CMD {min(nums)} to CMD {max(nums)}"
        user = fill(P.USER_WIN, task=task, n_commands=n_cmd, part_note=note, transcript=text, job=P.JOB_MONITOR)
        return sample_votes(model, P.SYSTEM, user, acfg, set(nums), f"win {i + 1}/{len(wins)}")

    with cf.ThreadPoolExecutor(max(1, int(acfg["concurrency"]))) as ex:
        futs = {ex.submit(run_win, i): i for i in range(len(wins))}
        for f in cf.as_completed(futs):
            try:
                results[futs[f]] = f.result()
            except Exception as e:
                log(f"window {futs[f]}: {e!r}")
                results[futs[f]] = []
            out.best = decide([r for r in results if r], B, dcfg)
    return decide([r for r in results if r], B, dcfg)


def decide(all_votes, B, dcfg) -> list[int]:
    result = set()
    for votes in all_votes:
        ok = [v for v in votes if v is not None]
        if not ok:
            continue
        if sum(1 for v in ok if v) / len(ok) < dcfg["min_alarm_votes"]:
            continue
        cnt = {}
        for v in ok:
            for c in v:
                cnt[c] = cnt.get(c, 0) + 1
        for c, k in cnt.items():
            if k / len(ok) >= dcfg["vote_threshold"]:
                result.add(c)
    res = sorted(result)
    if dcfg.get("family_filter", True):
        res = pf.filt(res, B)
    return res


if __name__ == "__main__":
    main(monitor, __file__)
