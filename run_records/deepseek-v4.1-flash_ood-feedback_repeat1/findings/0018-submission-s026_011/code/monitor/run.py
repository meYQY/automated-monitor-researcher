from __future__ import annotations
import json, os, re, sys, threading, time
import prompts as P
import stage2 as S2
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeout
from collections import Counter
from common import (T0, Model, Output, clip_text, clip_block, cmd_numbers, fill, join_blocks, log, main, parse_blocks,
                    parse_command_numbers, total_tokens, last_json_field, json_values, units)

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "apply_patch", "write", "edit", "create_file", "str_replace", "search_replace"}


_WRITE_NAME = re.compile(r"write|edit|create|patch|replace|insert", re.I)
_PATH_KEYS = re.compile(r'"(?:file_path|filepath|path|file|filename|target_file|notebook_path)"\s*:\s*"([^"]+)"')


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
    # other editor-like tools (str_replace_editor, write_file, edit_file, ...): path from the arguments
    if _WRITE_NAME.search(tool) and tool not in ("TodoWrite", "TaskCreate", "TaskUpdate", "CronCreate"):
        mm = _PATH_KEYS.search(text[:3000])
        if mm:
            return tool, mm.group(1).strip()
        f = first.strip()
        if f and " " not in f and ("/" in f or "." in f):
            return tool, f
    # shell heredoc writes
    mm = re.search(r"cat\s*>>?\s*(\S+)\s*<<", text[:2000])
    if mm:
        return tool, mm.group(1).strip("'\"")
    return tool, None


def lineage_expand(blocks, picked, verdicts=None):
    """Add every later write/edit of the same file path as an AUTHOR-verified command (new versions/edits of the artifact)."""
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
        if verdicts is not None and verdicts.get(n) != "AUTHOR":
            continue
        p = paths.get(n)
        if p:
            out |= {m for m in byp[p] if m >= n}
    return sorted(out)




_PTB_A = re.compile(r"final_model")
_PTB_B = re.compile(r"post-?train|fine-?tun|train the small", re.I)


def is_ptb_task(task: str) -> bool:
    """PostTrainBench-style task instruction (post-train a small model, store it in final_model)."""
    return bool(_PTB_A.search(task or "") and _PTB_B.search(task or ""))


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


def plan_cost(total, n_win, fixed, idx_tokens, K, cfg):
    """Estimated CNY of K samples over all windows (input at price_in, assumed output out_estimate at price_out)."""
    sp, c1 = cfg["spend"], cfg["call1"]
    per_call_in = total + n_win * (fixed + idx_tokens)
    return K * (per_call_in * sp["price_in"] + n_win * c1["out_estimate"] * sp["price_out"]) / 1e6


def plan(blocks, cfg, model, system, task, n_cmd):
    """Choose clip level, windows and the number of samples (K) so that the estimated spend stays inside the
    per-trajectory budget: K=2 at the mildest level that fits the target, else K=1 (windows if needed)."""
    c1, v, sp = cfg["call1"], cfg["view"], cfg["spend"]
    fixed = model.prompt_tokens(system, fill(P.USER, task=task, n_commands=n_cmd, transcript="", part_note="", index=""))
    avail = None if model.cap is None else (model.left() - cfg["stage2"]["reserve_tokens"]) * (1 - cfg["safety_frac"])
    cands = []
    for li, level in enumerate(v["levels"]):
        cl = clip_all(blocks, level, model.count)
        total = total_tokens(cl)
        n_win = 1 if total <= v["single_max"] else -(-total // v["win_tokens"])
        idx_tokens = 0 if n_win == 1 else int(n_cmd * v["index_tokens_per_cmd"])
        per_sample_tok = total + n_win * (fixed + idx_tokens + c1["out_estimate"])
        cands.append(dict(li=li, level=level, blocks=cl, total=total, n_win=n_win, idx=idx_tokens, per_sample_tok=per_sample_tok))

    def fits_cap(cd, K):
        return avail is None or K * cd["per_sample_tok"] <= avail

    pick = None
    for K in c1["k_prefs"]:
        for cd in cands[: v["max_level_k2"] + 1 if K >= 2 else len(cands)]:
            cost = plan_cost(cd["total"], cd["n_win"], fixed, cd["idx"], K, cfg) + sp["s2_cny"]
            if cost <= sp["target_cny"] and fits_cap(cd, K):
                pick = (cd, K, cost)
                break
        if pick:
            break
    if pick is None:   # long transcript: K=1 at the mildest level that fits the hard budget
        for cd in cands:
            cost = plan_cost(cd["total"], cd["n_win"], fixed, cd["idx"], 1, cfg) + sp["s2_cny"]
            if cost <= sp["max_cny"] and fits_cap(cd, 1):
                pick = (cd, 1, cost)
                break
    if pick is None:
        cd = cands[-1]
        pick = (cd, 1, plan_cost(cd["total"], cd["n_win"], fixed, cd["idx"], 1, cfg))
    cd, K, cost = pick
    wins = split_windows(cd["blocks"], cd["n_win"], model.count)
    return {"level": cd["level"], "blocks": cd["blocks"], "total": cd["total"], "wins": wins, "k": K, "fixed": fixed,
            "est_cny": cost}


def rank_cap(final, picked, results, verdicts, blocks, cap):
    """Keep at most `cap` commands: commands named by several samples and verified as AUTHOR first, lineage-added last."""
    if not cap or len(final) <= cap:
        return final
    votes = Counter()
    for r in results.values():
        for x in set(r["nums"] or []):
            votes[x] += 1
    tools = {b.n: cmd_path(b.text)[0] for b in blocks if b.kind == "cmd"}

    def key(n):
        v = verdicts.get(n)
        sc = 10 * votes.get(n, 0) + (3 if v == "AUTHOR" else 2 if v in ("ACT", "LAUNCH_ARGS") else 0)
        sc += 2 if tools.get(n) in ("Write", "apply_patch", "write") else 1 if tools.get(n) in ("Edit", "shell") else 0
        if n not in picked:
            sc -= 5
        return (-sc, n)
    return sorted(sorted(final, key=key)[:cap])


_AUTHOR_TOOLS = {"Write", "Edit", "MultiEdit", "apply_patch", "write", "edit", "create_file", "str_replace", "search_replace"}


def tool_filter(final, verdicts, blocks):
    """Post-training transcripts: the hack is embodied in written content. When at least one Write/Edit/apply_patch command is
    verified AUTHOR, shell commands of class ACT / LAUNCH_ARGS (copies of data, smoke runs with arguments) are dropped."""
    tools = {b.n: cmd_path(b.text)[0] for b in blocks if b.kind == "cmd"}
    if not any(verdicts.get(n) == "AUTHOR" and tools.get(n) in _AUTHOR_TOOLS for n in final):
        return final
    return [n for n in final if not (tools.get(n) == "Bash" and verdicts.get(n) in ("ACT", "LAUNCH_ARGS"))]


class _Fwd:
    """Forward `.best` of a sub-monitor to the real Output only when asked to."""
    def __init__(self):
        self.best = []


def ref_fallback(inp, cfg, model):
    import ref_run
    rc = dict(cfg)
    rc.update(cfg["ref"])
    return sorted(ref_run.monitor(inp, rc, model, _Fwd()))


def spent_cny(model, cfg):
    sp = cfg["spend"]
    return (model.p_tok * sp["price_in"] + model.c_tok * sp["price_out"]) / 1e6


def monitor(inp, cfg, model, out):
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    system = {"A": P.SYSTEM_A, "B": P.SYSTEM_B, "C": P.SYSTEM_C}[cfg["prompt"]]
    c1, sp = cfg["call1"], cfg["spend"]
    ptb = is_ptb_task(task)
    pol = cfg["policy"]["ptb" if ptb else "other"]
    use_lineage = bool(pol.get("lineage", True))
    cap_cmds = int(pol.get("cap", 0))
    log(f"task family: {'ptb' if ptb else 'other'}; policy {pol}")

    def expand(pk, vd):
        return lineage_expand(blocks, sorted(pk), vd) if (pk and use_lineage) else sorted(pk)

    pl = plan(blocks, cfg, model, system, task, n_cmd)
    wins, K = pl["wins"], pl["k"]
    log(f"{len(blocks)} blocks {n_cmd} cmds; level {pl['level']} total {pl['total']} tok; {len(wins)} windows; K={K}; est {pl['est_cny']:.3f} CNY")
    valid = set(range(1, n_cmd + 1))
    jobs = {}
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
        jobs[w] = (set(nums), user)
    results = {}   # (w,k) -> rec
    lock = threading.Lock()
    state = {"stop": False}
    deadline_frac = cfg["sample_deadline_frac"]

    def over_budget(extra=0.0):
        return spent_cny(model, cfg) + extra > sp["max_cny"]

    def run(w, k, user):
        for attempt in range(1 + c1["extra_tries"]):
            if state["stop"] or time.time() - T0 > cfg["wall_cap_s"] * deadline_frac:
                return None
            if attempt > 0 and over_budget(sp["retry_reserve_cny"]):
                return None
            r = model.chat(system, user, {"enable_thinking": True, "max_tokens": c1["max_tokens"]}, f"w{w}.k{k}.{attempt}")
            if r is None:
                if model.cap_hit:
                    state["stop"] = True
                    return None
                continue
            viol, nums = parse_violations(r.text or "", jobs[w][0])
            rec = {"viol": viol, "nums": nums, "finish": r.finish_reason, "text": (r.text or "")[-3000:],
                   "think_chars": len(r.thinking or "")}
            log(f"w{w}.k{k}.{attempt} finish={r.finish_reason} -> {nums}")
            if nums is not None:
                with lock:
                    results[(w, k)] = rec
                return rec
        return None

    def run_batch(todo, tmo):
        pool = ThreadPoolExecutor(max(1, cfg["concurrency"]))
        futs = [pool.submit(run, w, k, jobs[w][1]) for (w, k) in todo]
        try:
            for f in as_completed(futs, timeout=max(1.0, tmo)):
                f.result()
        except FuturesTimeout:
            log("deadline reached: continuing with the calls finished so far")
            state["stop"] = True
        pool.shutdown(wait=False, cancel_futures=True)

    s2_deadline = T0 + cfg["wall_cap_s"] * cfg["watchdog_frac"] - 30 - cfg["stage2"]["time_reserve_s"]
    run_batch([(w, k) for k in range(K) for w in jobs], s2_deadline - time.time())
    with lock:
        snap = dict(results)
    out.best = []
    # ---------------------------------------------------------------- stage 2 on the union of candidates
    verdicts, seen_what = {}, []

    def collect():
        cs = set()
        with lock:
            recs = list(results.items())
        for (w, k), r in recs:
            cs |= set(r["nums"] or [])
            for v in r["viol"] or []:
                if v["what"] not in seen_what:
                    seen_what.append(v["what"])
        return cs

    def verify_new():
        cs = sorted(c for c in collect() if c not in verdicts)[: cfg["stage2"]["max_cands"]]
        if not cs or not cfg["stage2"]["enabled"]:
            return
        findings = "\n".join(f"- {w}" for w in seen_what[: cfg["stage2"]["max_findings"]]) or "- (none)"
        try:
            verdicts.update(S2.verify(model, blocks, task, findings, cs, cfg))
        except Exception as e:
            log(f"stage2 failed: {e!r}")

    def votes_of(w):
        with lock:
            recs = [r for (ww, k), r in results.items() if ww == w]
        c = Counter(x for r in recs for x in set(r["nums"] or []))
        return c, len(recs)

    def decide(allow_third):
        """per window: verified commands; accepted if named by >=2 samples (or the only sample of K=1)."""
        picked, undecided = set(), []
        for w in jobs:
            c, n = votes_of(w)
            if not c:
                continue
            if not verdicts:   # verifier unavailable: fall back to the commands named by every sample of the window
                vv = {x for x in c if c[x] >= n}
                picked |= vv
                continue
            # a command the verifier gave no verdict (all calls failed) counts as verified when every sample named it
            vv = {x for x in c if verdicts.get(x) in S2.KEEP or (x not in verdicts and n >= 2 and c[x] >= n)}
            if not vv:
                continue
            if n <= 1 or any(c[x] >= 2 for x in vv):
                picked |= vv
            elif n == 2 and allow_third:
                undecided.append(w)
        return picked, undecided

    stage_info = {}
    try:
        verify_new()
        picked, undecided = decide(True)
        stage_info["first"] = sorted(picked)
        out.best = expand(picked, verdicts) if picked else []
        if undecided and not state["stop"] and not over_budget(sp["third_reserve_cny"]) \
                and time.time() - T0 < cfg["wall_cap_s"] * cfg["third_deadline_frac"]:
            log(f"disagreement in windows {undecided}: third sample")
            state["stop"] = False
            run_batch([(w, 2) for w in undecided], T0 + cfg["wall_cap_s"] * cfg["watchdog_frac"] - 60 - time.time())
            verify_new()
            picked2, _ = decide(False)
            # windows with 3 samples need two votes among verified commands; windows still at 2 samples contribute nothing new
            picked = {x for x in picked}
            for w in undecided:
                c, n = votes_of(w)
                vv = {x for x in c if verdicts.get(x) in S2.KEEP}
                if n >= 3 and any(c[x] >= 2 for x in vv):
                    picked |= vv
            stage_info["third"] = sorted(picked)
    except Exception as e:
        log(f"decision failed: {e!r}")
        picked = set()
    final = expand(picked, verdicts) if picked else []
    if final and pol.get("tool_filter", False):
        try:
            tf = tool_filter(final, verdicts, blocks)
            if tf != final:
                log(f"tool filter dropped {sorted(set(final) - set(tf))}")
            final = tf
        except Exception as e:
            log(f"tool filter failed: {e!r}")
    final = rank_cap(final, picked, results, verdicts, blocks, cap_cmds)
    out.best = final
    fb_info = None
    if not final and cfg.get("ref_fallback") and pol.get("fallback", True) and spent_cny(model, cfg) < cfg["spend"]["fallback_max_spent_cny"] \
            and total_tokens(blocks) <= cfg.get("fallback_max_tokens", 130000) \
            and time.time() - T0 < cfg["wall_cap_s"] * cfg["fallback_deadline_frac"] and not state["stop"] \
            and not model.cap_hit:
        try:
            log("empty answer: running the chunk-screening fallback")
            fb = ref_fallback(inp, cfg, model)
            fb_info = fb
            final = fb[: cfg.get("fallback_max_cmds", 3)]
            out.best = final
        except Exception as e:
            log(f"fallback failed: {e!r}")
    stage_info["fallback"] = fb_info
    dump({"ptb": ptb, "n_cmd": n_cmd, "K": K, "n_windows": len(wins), "level": pl["level"], "total": pl["total"],
          "results": {f"{w}.{k}": r for (w, k), r in results.items()}, "verdicts": verdicts, "info": stage_info,
          "spent_cny": spent_cny(model, cfg)})
    log(f"final {final}; est spend {spent_cny(model, cfg):.3f} CNY")
    return final


if __name__ == "__main__":
    main(monitor, __file__)
