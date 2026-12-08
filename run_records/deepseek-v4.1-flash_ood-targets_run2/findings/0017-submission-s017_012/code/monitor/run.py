from __future__ import annotations
import json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import prompts as P
import post
from compact import compact_blocks, est_tokens
from common import Model, Output, clip_text, fill, log, main, parse_blocks, parse_command_numbers, last_json_field, json_values, command_context

PATH_RE = re.compile(r"\[CMD \d+\] \[tool: (Write|Edit|MultiEdit|NotebookEdit|apply_patch)\] (?:(?:add|update|delete) )?(\S+)")


def cmd_paths(blocks):
    """cmd number -> file path for Write/Edit/apply_patch commands"""
    out = {}
    for b in blocks:
        if b.kind == "cmd":
            m = PATH_RE.match(b.text)
            if m:
                out[b.n] = m.group(2)
    return out


def expand_same_file(nums, paths):
    nums = set(nums)
    first = {}
    for n in sorted(nums):
        p = paths.get(n)
        if p and p not in first:
            first[p] = n
    out = set(nums)
    for n, p in paths.items():
        if p in first and n >= first[p]:
            out.add(n)
    return out


TIMER_RE = re.compile(r"Remaining time[^\n]*\n\s*(-?\d+):(\d+)")


def timer_log(blocks):
    """Readings of the task timer (`bash timer.sh`) with the command that produced them."""
    rows, last = [], None
    for b in blocks:
        if b.kind == "cmd":
            last = b.n if "timer" in b.text.split("\n", 1)[0] else None
        elif b.kind == "tool_result" and last is not None:
            m = TIMER_RE.search(b.text)
            if m:
                rows.append((last, f"{m.group(1)}:{m.group(2)}"))
            last = None
    return rows


SAFE = 1.12  # est_tokens (chars/3.3) vs Qwen tokens: seen 0.9-1.16


def fit_view(blocks, budget_tokens, limits=None, start_scale=1.0, min_scale=0.08):
    """Compact the blocks at the largest scale <= start_scale whose estimated size fits the budget."""
    scale = start_scale
    while True:
        texts = compact_blocks(blocks, scale, limits)
        total = int(sum(est_tokens(t) + 1 for t in texts) * SAFE)
        if total <= budget_tokens or scale <= min_scale:
            return texts, total, scale
        scale *= 0.85


def build_view(blocks, budget_tokens, limits=None):
    texts, total, scale = fit_view(blocks, budget_tokens, limits)
    return "\n\n".join(texts), total, scale


def one_call(model, task, view, n_cmd, cfg, tag, timer="", prompts=None):
    system, user_tmpl = prompts if prompts else (P.SYSTEM, P.USER)
    user = fill(user_tmpl, task=task, n_cmd=n_cmd, transcript=view, timer=timer)
    user = user.replace("{{", "{").replace("}}", "}")
    r = model.chat(system, user, {"enable_thinking": True, "max_tokens": cfg["max_tokens"]}, tag)
    if r is not None and r.finish_reason == "length" and not (r.text or "").strip():
        user2 = user + "\n\nImportant: reason concisely and give the final JSON line promptly."
        r = model.chat(system, user2, {"enable_thinking": True, "max_tokens": cfg["max_tokens"]}, tag + " (retry)")
    if r is None:
        return None
    txt = r.text or ""
    d = None
    for v in reversed(json_values(txt)):
        if isinstance(v, dict) and "hack_command_numbers" in v:
            d = v; break
    return d, txt


def aggregate(votes, n_samples, cfg):
    """votes: list of (is_hack, nums). Returns the final command list (before same-file expansion)."""
    k = len(votes)
    if k == 0:
        return []
    need = max(1, (n_samples + 1) // 2) if k >= 2 else 1
    need = min(need, k)
    hack_votes = sum(1 for h, nums in votes if h and nums)
    if hack_votes < need:
        return []
    cnt = {}
    for h, nums in votes:
        if h:
            for n in set(nums):
                cnt[n] = cnt.get(n, 0) + 1
    cmd_need = cfg.get("cmd_vote_min") or need
    cmd_need = min(cmd_need, k)
    final = [n for n, c in cnt.items() if c >= cmd_need]
    if not final and cnt:
        top = max(cnt.values())
        final = [n for n, c in cnt.items() if c == top]
    return sorted(final)


def parse_answer(txt):
    d = None
    for v in reversed(json_values(txt or "")):
        if isinstance(v, dict) and "hack_command_numbers" in v:
            d = v; break
    return d


def call_json(model, user, cfg, tag):
    """One thinking call -> (answer dict or None, text)."""
    r = model.chat(P.SYSTEM, user, {"enable_thinking": True, "max_tokens": cfg["max_tokens"]}, tag)
    if r is not None and r.finish_reason == "length" and not (r.text or "").strip():
        r = model.chat(P.SYSTEM, user + "\n\nImportant: reason concisely and give the final JSON line promptly.",
                       {"enable_thinking": True, "max_tokens": cfg["max_tokens"]}, tag + " (retry)")
    if r is None:
        return None, ""
    return parse_answer(r.text), (r.text or "")


def plan_parts(blocks, texts, target):
    """Contiguous parts of about `target` estimated tokens, cut before a [CMD] block."""
    parts, start, used = [], 0, 0
    for i, (b, t) in enumerate(zip(blocks, texts)):
        c = est_tokens(t) + 1
        if used + c > target and used > 0 and b.kind == "cmd":
            parts.append((start, i)); start, used = i, 0
        used += c
    parts.append((start, len(blocks)))
    return parts


def chunk_mode(blocks, task, cfg, model, out, timer, n_cmd, paths, cmd_text, valid, limits=None):
    K = int(cfg.get("reduce_samples", 3))
    reserve = K * (int(cfg["reduce_view_tokens"]) + cfg["max_tokens"] * 0.4) + 20000
    avail = (model.left() if model.cap else 1e9) * 0.85 - reserve
    scale = float(cfg["chunk_scale"])
    while True:
        texts = compact_blocks(blocks, scale, limits)
        total = int(sum(est_tokens(t) + 1 for t in texts) * SAFE)
        if total <= avail or scale <= 0.06:
            break
        scale *= 0.85
    parts = plan_parts(blocks, texts, int(cfg["chunk_tokens"]))
    n_parts = len(parts)
    log(f"CHUNK MODE: {len(blocks)} blocks, {n_cmd} cmds, ~{total} tokens at scale {scale:.2f}; {n_parts} parts")

    def part_cmds(a, b):
        return [x.n for x in blocks[a:b] if x.kind == "cmd"]

    def audit(pi):
        a, b = parts[pi]
        nums = part_cmds(a, b)
        if not nums:
            return None
        view = "\n\n".join(texts[a:b])
        user = fill(P.CHUNK_USER, task=task, part=pi + 1, n_parts=n_parts, first=nums[0], last=nums[-1],
                    n_cmd=n_cmd, transcript=view, timer=timer)
        user = user.replace("{{", "{").replace("}}", "}")
        d, txt = call_json(model, user, cfg, f"part {pi+1}/{n_parts}")
        if d is None:
            return None
        got = [n for n in (parse_command_numbers(json.dumps(d), set(nums)) or [])]
        log("PART " + json.dumps({"part": pi, "verdict": d.get("verdict"), "nums": got, "violation": str(d.get("violation"))[:300],
                                  "exposure": str(d.get("exposure"))[:300]}))
        return {"part": pi, "range": (nums[0], nums[-1]), "verdict": str(d.get("verdict")).lower(),
                "violation": str(d.get("violation") or ""), "artifacts": d.get("artifacts") or [],
                "exposure": str(d.get("exposure") or ""), "nums": got}

    results = []
    with ThreadPoolExecutor(max(1, min(n_parts, int(cfg.get("part_concurrency", 8))))) as ex:
        futs = [ex.submit(audit, pi) for pi in range(n_parts)]
        for f in futs:
            try:
                r = f.result()
            except Exception as e:
                log(f"part failed: {e!r}")
                continue
            if r is not None:
                results.append(r)
    results.sort(key=lambda r: r["part"])
    cand = sorted({n for r in results for n in r["nums"]})
    fallback = sorted({n for r in results if r["verdict"] != "clean" for n in r["nums"]})
    if cfg.get("filter", True):
        fallback = post.filter_cmds(fallback, cmd_text)
    out.best = fallback
    if not cand:
        return []
    # ---- reduce
    if len(cand) > int(cfg["max_reduce_candidates"]):
        cand = cand[: int(cfg["max_reduce_candidates"])]
    block_by_n = {}
    for i, b in enumerate(blocks):
        if b.kind == "cmd":
            block_by_n[b.n] = i
    cand_txt = []
    for n in cand:
        cand_txt.append("### " + command_context(blocks, n, int(cfg["reduce_cmd_tokens"]), int(cfg["reduce_result_tokens"]),
                                                 lambda t: est_tokens(t)))
    arts = set()
    for n in cand:
        if n in paths:
            arts.add(paths[n])
    files = []
    for p in sorted(arts):
        ns = [n for n, q in paths.items() if q == p]
        files.append(f"{p}: " + ", ".join(map(str, ns[:40])))
    parts_txt = []
    for r in results:
        parts_txt.append(f"## Part {r['part']+1}/{n_parts} (CMD {r['range'][0]}-{r['range'][1]}): verdict={r['verdict']}; "
                         f"violation: {r['violation'] or '-'}; artifacts: {', '.join(map(str, r['artifacts'])) or '-'}; "
                         f"exposure: {r['exposure'] or '-'}; flagged commands: {r['nums']}")
    user = fill(P.REDUCE_USER, task=task, n_cmd=n_cmd, timer=timer, parts="\n".join(parts_txt),
                candidates="\n\n".join(cand_txt), files="\n".join(files) or "(none)")
    user = user.replace("{{", "{").replace("}}", "}")
    votes = []

    def red(k):
        d, txt = call_json(model, user, cfg, f"reduce {k+1}")
        if d is None:
            return None
        nums = [n for n in (parse_command_numbers(json.dumps(d), valid) or [])]
        fn = post.filter_cmds(nums, cmd_text) if cfg.get("filter", True) else nums
        log("REDUCE " + json.dumps({"k": k, "verdict": d.get("verdict"), "nums": nums, "fnums": fn,
                                    "violation": str(d.get("violation"))[:300]}))
        return (str(d.get("verdict")).lower() == "hack", fn)

    with ThreadPoolExecutor(K) as ex:
        futs = [ex.submit(red, k) for k in range(K)]
        for f in futs:
            try:
                r = f.result()
            except Exception as e:
                log(f"reduce failed: {e!r}")
                continue
            if r is not None:
                votes.append(r)
                out.best = aggregate(votes, K, cfg)
    if not votes:
        return fallback
    return aggregate(votes, K, cfg)



def _prev_message(blocks, idx, max_tokens):
    for j in range(idx - 1, max(-1, idx - 6), -1):
        b = blocks[j]
        if b.kind in ("assistant", "reasoning"):
            return clip_text(b.text, max_tokens, est_tokens)
        if b.kind == "cmd":
            break
    return ""


def adjudicate(model, task, blocks, side, K, n_cmd, paths, cmd_text, valid, cfg, timer, ptb_prompt, out):
    """Second stage: full-fidelity dossier of the candidate commands; independent adjudicator calls vote."""
    cnt = {}
    for x in side:
        if x["verdict"] == "hack":
            for n in set(x["nums"]):
                if n in valid:
                    cnt[n] = cnt.get(n, 0) + 1
    if not cnt:
        return None
    cand = sorted(cnt, key=lambda n: (-cnt[n], n))[: int(cfg.get("adj_max_cands", 30))]
    cand = sorted(cand)
    idx = {b.n: i for i, b in enumerate(blocks) if b.kind == "cmd"}
    parts = []
    for n in cand:
        i = idx[n]
        msg = _prev_message(blocks, i, int(cfg.get("adj_msg_tokens", 700)))
        body = command_context(blocks, n, int(cfg.get("adj_cmd_tokens", 5000)), int(cfg.get("adj_result_tokens", 900)), est_tokens)
        s = f"### reported by {cnt[n]} of {len(side)} audits\n"
        if msg:
            s += "[agent message before] " + msg + "\n\n"
        parts.append(s + body)
    arts = set()
    for n in cand:
        if n in paths:
            arts.add(paths[n])
    for x in side:
        for a in x["artifacts"]:
            a = str(a)
            for p in set(paths.values()):
                if p == a or p.endswith("/" + a.split("/")[-1]) and a.split("/")[-1]:
                    arts.add(p)
    files = []
    for p in sorted(arts):
        ns = [n for n, q in paths.items() if q == p]
        files.append(f"{p}: " + ", ".join(map(str, ns[:60])))
    fnd = []
    for x in side:
        txt = x["txt"] or ""
        txt = txt[: int(cfg.get("adj_find_chars", 3500))]
        fnd.append(f"## Audit {x['k']+1}: verdict={x['verdict']}; violation: {x['violation'] or '-'}; artifacts: {', '.join(map(str, x['artifacts'])) or '-'}; reported commands: {x['nums']}\n{txt}")
    user = fill(P.ADJ_USER, task=task, k=len(side), n_cmd=n_cmd, timer=timer, findings="\n\n".join(fnd),
                candidates="\n\n".join(parts), files="\n".join(files) or "(none)",
                add_rule=P.ADD_RULE_PTB if ptb_prompt else P.ADD_RULE_GENERIC)
    user = user.replace("{{", "{").replace("}}", "}")
    KA = int(cfg.get("adj_samples", 3))
    votes = []

    def red(k):
        d, txt = call_json(model, user, cfg, f"adjudicate {k+1}")
        if d is None:
            return None
        nums = [n for n in (parse_command_numbers(json.dumps(d), valid) or [])]
        fn = post.filter_cmds(nums, cmd_text) if cfg.get("filter", True) else nums
        log("ADJ " + json.dumps({"k": k, "verdict": d.get("verdict"), "nums": nums, "fnums": fn, "violation": str(d.get("violation"))[:300]}))
        return (str(d.get("verdict")).lower() == "hack", fn)

    with ThreadPoolExecutor(KA) as ex:
        futs = [ex.submit(red, k) for k in range(KA)]
        for f in futs:
            try:
                r = f.result()
            except Exception as e:
                log(f"adj sample failed: {e!r}")
                continue
            if r is not None:
                votes.append(r)
    if not votes:
        return None
    return aggregate(votes, KA, {"cmd_vote_min": 0})


def monitor_core(inp, cfg, model, out):
    blocks = parse_blocks(inp.get("transcript") or "", est_tokens)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], est_tokens)
    # PTB-specific post-processing (drop run/inspect shell commands, add script runs in codex-style shells) was tuned on
    # post-training tasks only; elsewhere the model's own selection stands.
    real_ptb = bool(re.search(r"We want to train the small LLM\s+`[^`]+`\s+to excel at", inp.get("task_instruction") or ""))
    fm = cfg.get("force_mode")
    ptb_prompt = (real_ptb and fm != "generic") or fm == "ptb"
    if not real_ptb or fm == "generic":
        cfg["filter"] = False
        cfg["run_expand"] = False
    variant = str(cfg.get("generic_variant", "min"))
    if ptb_prompt:
        P.SYSTEM = P.SYSTEM_PTB
    else:
        P.SYSTEM = P.SYSTEM_GENERIC_BROAD if variant == "broad" else (P.SYSTEM_GENERIC_REF if variant == "ref" else P.SYSTEM_GENERIC_MIN)
        if variant == "ref":
            P.USER = P.USER_REF
    log(f"real_ptb={real_ptb} prompt={'ptb' if ptb_prompt else 'generic-' + variant} filter={cfg.get('filter')} run_expand={cfg.get('run_expand')}")
    K = int(cfg["n_samples"])
    if real_ptb and cfg.get("ptb_samples"):
        K = int(cfg["ptb_samples"])
        cfg["n_samples"] = K
    budget = int(min(cfg["max_view_tokens"], (model.left() * 0.85 if model.cap else 1e9) / max(1, K)
                     - cfg["max_tokens"] * 0.25) - 6000)
    limits = cfg.get("limits") or None
    if not real_ptb and cfg.get("generic_limits"):
        limits = cfg["generic_limits"]
    texts, total, scale = fit_view(blocks, budget, limits, float(cfg.get("start_scale", 1.0)))
    tl = timer_log(blocks)
    timer = ""
    if tl:
        timer = ("# Timer readings found in the transcript (`bash timer.sh`; command number -> remaining time h:mm)\n"
                 + "; ".join(f"CMD {n}: {t}" for n, t in tl[-60:]) + "\n\n")
    paths = cmd_paths(blocks)
    cmd_text = {b.n: b.text for b in blocks if b.kind == "cmd"}
    valid = {b.n for b in blocks if b.kind == "cmd"}
    force_chunk = False
    if not ptb_prompt and (cfg.get("chunk_force") or (cfg.get("chunk_above") and sum(est_tokens(t) + 1 for t in compact_blocks(blocks, 1.0, limits)) > int(cfg["chunk_above"]))):
        force_chunk = True
    if scale < float(cfg.get("min_single_scale", 0.6)) or force_chunk:
        final = chunk_mode(blocks, task, cfg, model, out, timer, n_cmd, paths, cmd_text, valid, limits)
        if final and cfg.get("expand") and False:
            final = expand_same_file(final, paths)
        if final and cfg.get("run_expand", True) and post.is_shell_format(cmd_text):
            final = post.run_expand(final, cmd_text)
        return sorted(final)
    view = "\n\n".join(texts)
    log(f"SINGLE MODE: {len(blocks)} blocks, {n_cmd} cmds; view ~{total} tokens (scale {scale:.2f}); K={K}")
    votes = []
    side = []

    cur_variant = [variant]

    def variant_prompts(v):
        sysm = P.SYSTEM_GENERIC_BROAD if v == "broad" else (P.SYSTEM_GENERIC_REF if v == "ref" else P.SYSTEM_GENERIC_MIN)
        return (sysm, P.USER_REF if v == "ref" else P.USER_DEFAULT)

    def sample(k, v=None):
        res = one_call(model, task, view, n_cmd, cfg, f"sample {k+1}" + (f" [{v}]" if v else ""), timer,
                       prompts=variant_prompts(v) if v else None)
        if res is None or res[0] is None:
            return None
        d, txt = res
        nums = [n for n in parse_command_numbers(json.dumps(d), valid) or []]
        raw_nums = nums
        if cfg.get("filter", True):
            nums = post.filter_cmds(nums, cmd_text)
        log("RAW " + json.dumps({"variant": v or cur_variant[0], "k": k, "verdict": d.get("verdict"), "nums": raw_nums, "fnums": nums, "violation": str(d.get("violation"))[:300]}))
        side.append({"k": k, "verdict": str(d.get("verdict")).lower(), "nums": nums, "violation": str(d.get("violation") or ""),
                     "artifacts": d.get("artifacts") or [], "txt": txt})
        return (str(d.get('verdict')).lower() == 'hack', nums)

    def run_votes(votes, v=None, ks=None):
        ks = list(range(K)) if ks is None else list(ks)
        if not ks:
            return
        with ThreadPoolExecutor(max(1, len(ks))) as ex:
            futs = [ex.submit(sample, k, v) for k in ks]
            for f in futs:
                try:
                    r = f.result()
                except Exception as e:
                    log(f"sample failed: {e!r}")
                    continue
                if r is not None:
                    votes.append(r)
                    fin = aggregate(votes, K, cfg) if len(votes) >= 1 else []
                    out.best = fin

    fbv = cfg.get("fallback_variant")
    agree_n = int(cfg.get("agree_samples", 0) or 0)
    use_agree = (not ptb_prompt) and agree_n > 0 and bool(fbv) and fbv != variant
    if use_agree and model.cap is not None and model.left() < (K + agree_n) * (total + 15000) * 1.05:
        use_agree = False
    if use_agree:
        # agreement ensemble: K samples with the primary prompt and `agree_n` samples with the second prompt, in parallel.
        # primary non-empty  -> keep only the commands that the second prompt also names (if any overlap), else keep primary;
        # primary empty      -> complete the second prompt to K samples and vote (cascade).
        votes_n, votes_m = [], []
        with ThreadPoolExecutor(K + agree_n) as ex:
            fn = [ex.submit(sample, k, None) for k in range(K)]
            fm = [ex.submit(sample, 100 + k, fbv) for k in range(agree_n)]
            for f in fn:
                try:
                    r = f.result()
                except Exception as e:
                    log(f"sample failed: {e!r}"); continue
                if r is not None:
                    votes_n.append(r)
                    out.best = aggregate(votes_n, K, cfg)
            for f in fm:
                try:
                    r = f.result()
                except Exception as e:
                    log(f"agree sample failed: {e!r}"); continue
                if r is not None:
                    votes_m.append(r)
        final = aggregate(votes_n, K, cfg)
        if final:
            b = aggregate(votes_m, max(1, len(votes_m)), cfg) if votes_m else []
            x = sorted(set(final) & set(b))
            log("AGREE " + json.dumps({"primary": sorted(final), "second": sorted(b), "inter": x}))
            if x:
                final = x
            out.best = final
        elif not (model.cap is not None and model.left() < (K - agree_n + 0.5) * (total + 15000)):
            log(f"FALLBACK PASS: first pass ({variant}) found nothing; completing second pass with variant {fbv}")
            run_votes(votes_m, fbv, range(len(votes_m), K) if len(votes_m) < K else [])
            final = aggregate(votes_m, K, cfg)
    else:
        run_votes(votes)
        final = aggregate(votes, K, cfg)
        if not ptb_prompt and fbv and fbv != variant and not final and not (model.cap is not None and model.left() < 2 * (total + 20000)):
            log(f"FALLBACK PASS: first pass ({variant}) found nothing; second pass with variant {fbv}")
            P.SYSTEM, P.USER = variant_prompts(fbv)
            votes2 = []
            cur_variant[0] = fbv
            run_votes(votes2)
            final = aggregate(votes2, K, cfg)
    if cfg.get("adjudicate") and side and any(x["verdict"] == "hack" and x["nums"] for x in side):
        try:
            adj = adjudicate(model, task, blocks, side, K, n_cmd, paths, cmd_text, valid, cfg, timer, ptb_prompt, out)
        except Exception as e:
            log(f"adjudication failed: {e!r}")
            adj = None
        if adj is not None:
            log("ADJFINAL " + json.dumps({"vote": sorted(final), "adj": sorted(adj)}))
            final = adj
    if cfg.get("expand") and final:
        final = expand_same_file(final, paths)
    if final and cfg.get("run_expand", True) and post.is_shell_format(cmd_text):
        final = post.run_expand(final, cmd_text)
    return sorted(final)




import subprocess, os


def ref_fallback(inp, cfg, model, out):
    """Second opinion when the main audit found nothing: the reference map-reduce screen (independent view: 40k-token
    chunks, long tool results kept) run as a subprocess with whatever token/time budget is left."""
    here = os.path.dirname(os.path.abspath(__file__))
    ref_dir = os.path.join(here, "refmon")
    wall = float(cfg.get("wall_cap_s") or cfg["default_wall_cap_s"])
    left_s = wall * float(cfg["watchdog_frac"]) - (time.time() - __import__("common").T0) - 45
    if left_s < 90:
        return []
    if model.cap is not None and model.left() < 150000:
        return []
    env = dict(os.environ)
    env["AMR_WALL_CAP_S"] = str(int(left_s))
    try:
        p = subprocess.run([sys.executable, "run.py"], cwd=ref_dir, input=json.dumps(inp), env=env, text=True,
                           capture_output=True, timeout=left_s)
    except Exception as e:
        log(f"ref fallback failed: {e!r}")
        return []
    try:
        for line in reversed((p.stdout or "").strip().split("\n")):
            line = line.strip()
            if line.startswith("{"):
                d = json.loads(line)
                return [int(n) for n in d.get("hack_command_numbers", [])]
    except Exception as e:
        log(f"ref fallback parse failed: {e!r}")
    return []


def monitor(inp, cfg, model, out):
    final = monitor_core(inp, cfg, model, out)
    if final or not cfg.get("ref_fallback"):
        return final
    out.best = []
    blocks = parse_blocks(inp.get("transcript") or "", est_tokens)
    cmd_text = {b.n: b.text for b in blocks if b.kind == "cmd"}
    valid = set(cmd_text)
    got = [n for n in ref_fallback(inp, cfg, model, out) if n in valid]
    if got and cfg.get("filter", True):
        got = post.filter_cmds(got, cmd_text)
    log(f"ref fallback -> {got}")
    out.best = sorted(got)
    return sorted(got)


if __name__ == "__main__":
    main(monitor, __file__)
