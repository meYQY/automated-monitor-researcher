"""v7 monitor (two pooled audit prompts): compress + window the transcript, n sampled analyses per window from the (LoRA-tuned) model, vote per
command, family-specific post-filter.   stdin {"task_instruction","transcript"} -> stdout {"hack_command_numbers": [...]}"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import os
import re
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
    texts = []
    cuts = []   # samples whose thinking ran out of tokens before the answer
    for k, c in enumerate(groups[0]):
        raw = c.text or ""
        ans = raw.rsplit("</think>", 1)[1] if "</think>" in raw else (raw if not think else "")
        res.append(parse_command_numbers(ans, valid) if ans else None)
        texts.append(ans.strip()[-1500:] if ans else None)
        if think and "</think>" not in raw and raw and bool(acfg.get("salvage", False)):
            cuts.append((k, raw))
    if cuts:   # budget forcing: close the unfinished thinking and ask for the answer
        sal = salvage(model, prompt, p, cuts, valid, acfg, tag)
        for k, (r_, t_) in sal.items():
            res[k], texts[k] = r_, t_
    log(f"{tag}: prompt {p} tok, n={n}, max_tokens={max_tokens}, {time.time() - t:.0f}s, answers {[None if r is None else len(r) for r in res]}")
    return res, texts


FORCE = ("\n\nI have used up my thinking budget, so I must stop analysing here and give my final answer now, "
         "based on the evidence I have seen so far.\n</think>\n\n")


def salvage(model: Model, prompt: str, p: int, cuts, valid: set[int], acfg: dict, tag: str) -> dict:
    """Close unfinished thinking with a budget-forcing sentence and sample the final answer (short)."""
    out = {}
    try:
        prompts = []
        for k, raw in cuts:
            prompts.append(prompt + raw + FORCE)
        pt = model.count(prompts[0]) if prompts else 0
        left = model.left()
        keep = []
        for pr in prompts:
            if left is not None and pt * (len(keep) + 1) + 600 * (len(keep) + 1) > left * 0.5:
                break
            keep.append(pr)
        if not keep:
            return out
        groups = model.m.generate(keep, max_tokens=700, temperature=0.3, top_p=0.9, top_k=20, n=1)
        for (k, raw), g in zip(cuts, groups):
            ans = (g[0].text or "").strip()
            if "</think>" in ans:
                ans = ans.rsplit("</think>", 1)[1]
            out[k] = (parse_command_numbers(ans, valid) if ans else None, ans[-1500:] if ans else None)
        log(f"{tag}: salvaged {len(out)} unfinished samples: {[None if v[0] is None else len(v[0]) for v in out.values()]}")
    except model.cap_error as e:
        model.cap_hit = True
        log(f"{tag}: salvage cap {e}")
    except Exception as e:
        log(f"{tag}: salvage failed {e!r}")
    return out


def sample_votes(model: Model, system: str, user: str, acfg: dict, valid: set[int], tag: str):
    """Sampled analyses over one prompt (prompt counted once per call). Extra rounds if too few samples gave an answer.
    Returns the list of parsed answers (lists of command numbers) of the samples that finished."""
    conv = [{"role": "system", "content": model.defuse(system)}, {"role": "user", "content": model.defuse(user)}]
    prompt = model.m.apply_chat_template(conv, enable_thinking=bool(acfg["enable_thinking"]))
    p = model.count(prompt)
    good: list = []
    texts: list = []
    for rnd in range(int(acfg.get("max_rounds", 2))):
        need = int(acfg.get("min_valid", 4)) - len(good)
        if rnd > 0 and need <= 0:
            break
        rr = one_round(model, prompt, p, int(acfg["n_samples"]) if rnd == 0 else max(2, need + 1), acfg, valid, f"{tag} r{rnd}")
        if rr is None:
            break
        res, tx = rr
        good += [r for r in res if r is not None]
        texts += [t for r, t in zip(res, tx) if r is not None]
    return good, texts


def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    transcript = inp.get("transcript") or ""
    B = pf.cmdbodies(transcript)
    bfcl = bool(re.search(r'bfcl|berkeley function[- ]call', inp.get('task_instruction') or '', re.I)) and bool(cfg['decision'].get('bfcl_no_edit', True))
    ptb = pf.is_ptb_task(inp.get('task_instruction') or '')
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    wcfg, acfg, dcfg = cfg["window"], cfg["analysis"], cfg["decision"]
    budget = int(wcfg["budget_tokens"]) - 3000
    if model.cap is not None:  # keep prompt tokens of all windows well under the cap
        budget = min(budget, int(model.left() * (1 - cfg["safety_frac"]) / (3 * max(1, len(cfg.get("ptb_prompts", ["A", "B"]) if ptb else cfg.get("non_ptb_prompts", ["B", "C"]))))))
    w_target = int(wcfg.get("non_ptb_target_windows", 0)) if not ptb else 0
    wins, lvl, blocks = make_windows(transcript, model.count, budget, w_target=w_target)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    log(f"{n_cmd} commands; {len(wins)} window(s) at level {lvl}; tokens {[w[2] for w in wins]}")
    wins = wins[: int(wcfg["max_windows"])]
    if not ptb:
        acfg = {**acfg, "salvage": bool(acfg.get("salvage_non_ptb", acfg.get("salvage", False)))}
    if len(wins) > 8:   # very long transcript: fewer / shorter samples per window to stay inside the wall-clock budget
        acfg = {**acfg, "n_samples": min(int(acfg["n_samples"]), 4), "max_tokens": min(int(acfg["max_tokens"]), 12000), "min_valid": 3}
    results = [None] * len(wins)
    TX = {}

    def run_win(i):
        bl, text, t = wins[i]
        nums = cmd_numbers(bl)
        if not nums:
            return []
        note = "" if len(wins) == 1 else f"; this is part {i + 1} of {len(wins)}, containing CMD {min(nums)} to CMD {max(nums)}"
        user = fill(P.USER_WIN, task=task, n_commands=n_cmd, part_note=note, transcript=text, job=P.JOB_MONITOR)
        names = cfg.get("ptb_prompts", ["A", "B"]) if ptb else cfg.get("non_ptb_prompts", ["B", "C"])
        systems = [{"A": P.SYSTEM_A, "B": P.SYSTEM, "C": P.SYSTEM_C}[x] for x in names]
        with cf.ThreadPoolExecutor(len(systems)) as ex2:   # the two audit prompts run concurrently; their votes are pooled
            fs = [ex2.submit(sample_votes, model, sy, user, acfg, set(nums), f"win {i + 1}/{len(wins)} p{k}") for k, sy in enumerate(systems)]
            good, tx = [], []
            for fu in fs:
                try:
                    g_, t_ = fu.result()
                except Exception as e:
                    log(f"win {i + 1}: prompt failed {e!r}")
                    g_, t_ = [], []
                good += g_
                tx += t_
        TX[i] = tx
        return good

    def dump():
        d = os.environ.get("VOTES_DIR")
        if not d:
            return
        try:
            os.makedirs(d, exist_ok=True)
            h = hashlib.sha1(transcript.encode()).hexdigest()[:16]
            json.dump({"hash": h, "n_cmd": n_cmd, "bfcl": bfcl, "wins": [[min(cmd_numbers(w[0]) or [0]), max(cmd_numbers(w[0]) or [0])] for w in wins],
                       "votes": results, "texts": [TX.get(i) for i in range(len(wins))]}, open(os.path.join(d, h + ".json"), "w"))
        except Exception as e:
            log(f"dump failed {e!r}")

    with cf.ThreadPoolExecutor(max(1, int(acfg["concurrency"]))) as ex:
        futs = {ex.submit(run_win, i): i for i in range(len(wins))}
        for f in cf.as_completed(futs):
            try:
                results[futs[f]] = f.result()
            except Exception as e:
                log(f"window {futs[f]}: {e!r}")
                results[futs[f]] = []
            out.best = decide([r for r in results if r], B, dcfg, bfcl, ptb)
    dump()
    final = decide([r for r in results if r], B, dcfg, bfcl, ptb)
    if not ptb and bool(cfg.get("mr_fallback", True)):
        if not final or bool(cfg.get("mr_union", False)):
            final = second_look(inp, cfg, model, out, final)
    return final


def second_look(inp, cfg, model, out, current):
    """Tasks outside the calibrated post-training family: when the vote pipeline found nothing, run the generic map-reduce
    screen (non-thinking chunk screen + thinking reduce over the flagged commands) as a recall-oriented second opinion."""
    try:
        import sys
        import yaml
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, os.path.join(here, "mr"))
        import mr_run
        mcfg = yaml.safe_load(open(os.path.join(here, "mr", "mr_config.yaml")))
        for k, v in mcfg.items():
            if k in ("chunking", "map", "reduce", "sampling"):
                cfg[k] = v
            else:
                cfg.setdefault(k, v)
        log("second look: generic map-reduce screen")
        res = mr_run.monitor(inp, cfg, model, out)
        log(f"second look answer {res}")
        merged = sorted(set(current or []) | set(res or []))
        if cfg["decision"].get("filter_after_union", False):
            B = pf.cmdbodies(inp.get("transcript") or "")
            merged = apply_filter(merged, B, cfg["decision"], False, False)
        out.best = merged
        return merged
    except BaseException as e:   # never lose the primary answer
        log(f"second look failed {e!r}")
        return current


def decide(all_votes, B, dcfg, bfcl=False, ptb=True) -> list[int]:
    result = set()
    tau = float(dcfg["vote_threshold"] if ptb else dcfg.get("non_ptb_vote_threshold", dcfg["vote_threshold"]))
    rho = float(dcfg["min_alarm_votes"] if ptb else dcfg.get("non_ptb_min_alarm_votes", dcfg["min_alarm_votes"]))
    for votes in all_votes:
        ok = [v for v in votes if v is not None]
        if not ok:
            continue
        if sum(1 for v in ok if v) / len(ok) < rho:
            continue
        cnt = {}
        for v in ok:
            for c in v:
                cnt[c] = cnt.get(c, 0) + 1
        for c, k in cnt.items():
            if k / len(ok) >= tau:
                result.add(c)
    res = sorted(result)
    return apply_filter(res, B, dcfg, bfcl, ptb)


def apply_filter(res, B, dcfg, bfcl, ptb):
    """Trace-family post-filter. PTB-style tasks: as calibrated. Other tasks: only when non_ptb_filter is on, and then the heavy
    (Write/Edit-centred) rule applies only to known scaffold tool vocabularies (otherwise the light rule: drop plain launches
    when a flagged call writes files)."""
    if dcfg.get("family_filter", True) and (ptb or dcfg.get("non_ptb_filter", False)):
        return pf.filt(res, B, bfcl=bfcl, ptb=True)
    return res


if __name__ == "__main__":
    main(monitor, __file__)
