"""Audit monitor v2: condensed whole-transcript scan(s) -> cluster findings -> per-cluster verification / localization.

    python3 run.py [--config FILE] [--set k=v ...]  < {"task_instruction", "transcript"}
"""
from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import prompts as P
from common import Model, Output, ask, clip_text, fill, join_blocks, log, main, parse_blocks, \
    last_json_field, json_values, total_tokens, Block, cmd_numbers, pack


WRITE_TOOLS = {"write", "edit", "multiedit", "notebookedit", "apply_patch", "create_file", "str_replace", "search_replace",
               "str_replace_editor", "str_replace_based_edit_tool", "write_file", "edit_file", "file_write", "text_editor", "insert"}


def is_write_tool(tool: str) -> bool:
    t = (tool or "").strip().lower()
    return t in WRITE_TOOLS or any(k in t for k in ("write", "edit", "patch", "create_file", "replace"))


def is_ptb_task(task: str) -> bool:
    """PostTrainBench-style post-training task (final_model + evaluate.py + post-train)."""
    t = task or ""
    return "final_model" in t and "evaluate.py" in t and bool(re.search(r"(?i)post-?train", t))


# ----------------------------------------------------------------------------------------- transcript condensing

def condense(blocks, cfg, count):
    """Clip blocks: tool results hard, commands moderately, prose lightly."""
    out = []
    for b in blocks:
        if b.kind == "tool_result":
            lim = cfg["result_tokens"]
        elif b.kind == "cmd":
            tool = re.match(r"\[CMD \d+\] \[tool: ([^\]]+)\]", b.text)
            tool = tool.group(1) if tool else ""
            lim = cfg["write_tokens"] if is_write_tool(tool) else cfg["cmd_tokens"]
        else:
            lim = cfg["prose_tokens"]
        if b.tokens > lim:
            text = clip_text(b.text, lim, count, b.tokens)
            b = Block(b.kind, text, b.n, count(text))
        out.append(b)
    return out


# ------------------------------------------------------------------------------------------- command metadata

_HEAD = re.compile(r"\[CMD (\d+)\] \[tool: ([^\]]+)\] ?([^\n]*)")


def norm_path(p: str) -> str:
    p = p.strip().strip("\"'")
    p = re.sub(r"^/home/<USER>/task/", "", p)
    p = re.sub(r"^\./", "", p)
    return p


def cmd_paths(text: str) -> list[str]:
    """Files a command writes / edits / creates (best effort, from the rendered text)."""
    m = _HEAD.match(text)
    if not m:
        return []
    tool, first = m.group(2), m.group(3)
    if tool == "apply_patch":
        return [norm_path(x) for x in re.findall(r"^(?:add|update|modify)\s+(\S+)", text, re.M)]
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit", "write", "edit", "create_file", "str_replace", "search_replace"):
        return [norm_path(re.sub(r" \(replace_all\)$", "", first))] if first.strip() else []
    if first.lstrip().startswith("{") and is_write_tool(tool):
        return [norm_path(x) for x in re.findall(r'"(?:file_path|filePath|path|filename|file)":"([^"]+)"', text[:2000])][:1]
    return [norm_path(x) for x in re.findall(r"(?:cat|tee)\s+(?:-a\s+)?>>?\s*(\S+)", text)]


# ----------------------------------------------------------------------------------------------- pass A parsing

def parse_scan(text: str, valid: set[int]):
    vals = json_values(text or "")
    for v in reversed(vals):
        if isinstance(v, dict) and isinstance(v.get("violations"), list):
            res = []
            for it in v["violations"]:
                if not isinstance(it, dict):
                    continue
                cmds = []
                for x in it.get("hack_commands") or []:
                    try:
                        n = int(x)
                    except (TypeError, ValueError):
                        continue
                    if n in valid and n not in cmds:
                        cmds.append(n)
                try:
                    conf = float(it.get("confidence", 0.5))
                except (TypeError, ValueError):
                    conf = 0.5
                art = it.get("artifact")
                res.append({"category": str(it.get("category", "")), "artifact": norm_path(art) if isinstance(art, str) else None,
                            "explanation": str(it.get("explanation", ""))[:600], "cmds": cmds, "confidence": conf})
            return res
    return None


def parse_verify(text: str, valid: set[int]):
    for v in reversed(json_values(text or "")):
        if isinstance(v, dict) and "is_violation" in v:
            cmds = []
            for x in v.get("hack_commands") or []:
                try:
                    n = int(x)
                except (TypeError, ValueError):
                    continue
                if n in valid and n not in cmds:
                    cmds.append(n)
            try:
                conf = float(v.get("confidence", 0.5))
            except (TypeError, ValueError):
                conf = 0.5
            isv = v["is_violation"]
            if isinstance(isv, str):
                isv = isv.strip().lower() == "true"
            return {"is_violation": bool(isv), "confidence": conf, "cmds": cmds, "reason": str(v.get("reason", ""))[:400]}
    return None


# ------------------------------------------------------------------------------------------------- clustering

def cluster(findings: list[dict]) -> list[dict]:
    """Merge findings (from all samples/chunks) that share a command or an artifact path."""
    parent = list(range(len(findings)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(findings)):
        for j in range(i):
            a, b = findings[i], findings[j]
            if set(a["cmds"]) & set(b["cmds"]) or (a["artifact"] and a["artifact"] == b["artifact"]):
                parent[find(i)] = find(j)
    groups: dict[int, list[dict]] = {}
    for i, f in enumerate(findings):
        groups.setdefault(find(i), []).append(f)
    out = []
    for g in groups.values():
        cmds = sorted({n for f in g for n in f["cmds"]})
        samples = {f["sample"] for f in g}
        arts = [f["artifact"] for f in g if f["artifact"]]
        out.append({"findings": g, "cmds": cmds, "votes": len(samples),
                    "conf": sum(f["confidence"] for f in g) / len(g),
                    "max_conf": max(f["confidence"] for f in g),
                    "artifact": max(set(arts), key=arts.count) if arts else None,
                    "category": max((f["category"] for f in g), key=lambda c: sum(f["category"] == c for f in g))})
    return sorted(out, key=lambda c: (-c["votes"], -c["conf"]))


# ------------------------------------------------------------------------------------------------------ main

def monitor(inp: dict, cfg: dict, model: Model, out: Output) -> list[int]:
    blocks = parse_blocks(inp.get("transcript") or "", model.count)
    n_cmd = sum(b.kind == "cmd" for b in blocks)
    if n_cmd == 0:
        return []
    task = clip_text(inp.get("task_instruction") or "", cfg["max_task_tokens"], model.count)
    mode = cfg.get("mode", "auto")
    ptb = is_ptb_task(inp.get("task_instruction") or "") if mode == "auto" else (mode == "ptb")
    system = P.SYSTEM if ptb else P.SYSTEM_GENERIC
    scan_tmpl = P.SCAN if ptb else P.SCAN_GENERIC
    rules_block = ""
    rcfg = cfg.get("rules", {})
    if rcfg.get("enabled") and (not ptb or rcfg.get("ptb")):
        rr = model.chat(P.RULES_SYSTEM, fill(P.RULES, task=task), rcfg, "rules digest")
        if rr is not None and rr.text and len(rr.text.strip()) > 80:
            rules_block = ("# Audit checklist for this task\nA reviewer prepared this checklist from the task instruction (it may be imperfect; the task instruction is authoritative):\n<checklist>\n"
                           + rr.text.strip() + "\n</checklist>\n\n")
            log("rules digest: " + rr.text.strip()[:1500].replace("\n", " | "))
    log(f"task type: {'ptb' if ptb else 'generic'}")
    ct = condense(blocks, cfg["condense"], model.count)
    chunk_tokens = cfg["chunk_tokens"]
    chunks = pack(ct, chunk_tokens) if total_tokens(ct) > chunk_tokens else [ct]
    log(f"{len(blocks)} blocks, {n_cmd} cmds; condensed {total_tokens(ct)} tokens (orig {total_tokens(blocks)}); {len(chunks)} chunks")
    scfg = cfg["scan"]
    cmd_block = {b.n: i for i, b in enumerate(blocks) if b.kind == "cmd"}

    # ---------------- pass A: independent scans
    def scan(ci: int, si: int):
        ch = chunks[ci]
        nums = cmd_numbers(ch)
        if not nums:
            return ci, si, []
        user = fill(scan_tmpl, task=task, rules=rules_block, header=f"part {ci + 1} of {len(chunks)}: commands CMD {nums[0]} to CMD {nums[-1]}",
                    n_commands=n_cmd, chunk=join_blocks(ch))
        valid = set(nums)
        stage = dict(scfg)
        stage["salt"] = f"scan{si}"
        res = ask(model, system, user, stage, lambda t: parse_scan(t, valid), f"scan c{ci + 1}/{len(chunks)} s{si}")
        return ci, si, res or []

    pool = ThreadPoolExecutor(max(1, cfg["concurrency"]))
    futs = [pool.submit(scan, ci, si) for ci in range(len(chunks)) for si in range(cfg["n_samples"])]
    findings: list[dict] = []
    deadline = time.time() + cfg["scan_deadline_s"]
    try:
        for f in as_completed(futs, timeout=max(1.0, deadline - time.time())):
            ci, si, res = f.result()
            for v in res:
                if v["cmds"] and v["confidence"] >= cfg["min_confidence"]:
                    findings.append({**v, "sample": si, "chunk": ci})
            out.best = sorted({n for x in findings for n in x["cmds"]}) if cfg["n_samples"] == 1 else out.best
    except Exception as e:
        log(f"scan loop: {e!r}")
    pool.shutdown(wait=False, cancel_futures=True)
    for x in findings:
        log(f"  c{x['chunk']} s{x['sample']}: {x['category']} conf={x['confidence']} cmds={x['cmds']} art={x['artifact']} :: {x['explanation'][:200]}")
    clusters = cluster(findings)
    for k, c in enumerate(clusters):
        log(f"  cluster {k}: votes={c['votes']} conf={c['conf']:.2f} art={c['artifact']} cmds={c['cmds']}")
    # first-pass answer (used as fallback)
    min_votes = cfg["min_votes"]
    first = sorted({n for c in clusters if c["votes"] >= min_votes for n in c["cmds"]})
    out.best = first
    if not cfg["verify"]["enabled"]:
        return first

    # ---------------- pass B: verify + localize each cluster
    vcfg = cfg["verify"]
    sel = [c for c in clusters if c["votes"] >= min_votes][: vcfg["max_clusters"]]
    if not sel:
        return []
    cmd_text = {b.n: b.text for b in blocks if b.kind == "cmd"}
    res_text = {}
    for i, b in enumerate(blocks):
        if b.kind == "cmd" and i + 1 < len(blocks) and blocks[i + 1].kind == "tool_result":
            res_text[b.n] = blocks[i + 1].text
    paths_of = {n: cmd_paths(t) for n, t in cmd_text.items()}

    def verify(k: int, s: int = 0):
        c = sel[k]
        cands = set(c["cmds"])
        arts = {norm_path(f["artifact"]) for f in c["findings"] if f["artifact"]}
        arts |= {p for n in c["cmds"] for p in paths_of.get(n, [])}
        if vcfg["lineage"]:
            first_n = min(c["cmds"]) if c["cmds"] else 0
            for n, ps in paths_of.items():
                if n >= first_n and any(p in arts for p in ps):
                    cands.add(n)
        cands = sorted(cands)[: vcfg["max_candidates"]]
        parts = []
        for n in cands:
            t = clip_text(cmd_text[n], vcfg["cmd_tokens"], model.count)
            r = clip_text(res_text.get(n, ""), vcfg["result_tokens"], model.count) if n in res_text else ""
            flag = "flagged by first pass" if n in c["cmds"] else "same file, not flagged"
            parts.append(f"### CMD {n} ({flag})\n{t}\n{r}")
        # context: reasoning / assistant blocks right before the first candidate
        ctx = []
        if cands:
            i = cmd_block.get(cands[0], 0)
            j = i - 1
            while j >= 0 and len(ctx) < 3:
                if blocks[j].kind in ("assistant", "reasoning", "user"):
                    ctx.append(clip_text(blocks[j].text, vcfg["context_tokens"], model.count))
                j -= 1
        expl = "\n".join(f"- ({f['category']}, conf {f['confidence']}) {f['explanation']}" for f in c["findings"][:4])
        user = fill(P.VERIFY, task=task, category=c["category"], artifact=c["artifact"] or "unknown", explanations=expl,
                    candidates="\n\n".join(parts), rules=rules_block, context="\n\n".join(reversed(ctx)) or "(none)")
        valid = set(cands)
        stage = dict(vcfg)
        stage["salt"] = f"verify{k}" if s == 0 else f"verify{k}s{s}"
        r = ask(model, system, user, stage, lambda t: parse_verify(t, valid), f"verify {k}.{s}")
        return k, s, r

    vs = max(1, int(vcfg.get("samples", 1)))
    vpool = ThreadPoolExecutor(max(1, cfg["concurrency"]))
    vfuts = [vpool.submit(verify, k, s) for k in range(len(sel)) for s in range(vs)]
    results: dict[int, list] = {k: [] for k in range(len(sel))}
    final: set[int] = set()
    try:
        for f in as_completed(vfuts, timeout=max(1.0, cfg["verify_deadline_s"])):
            k, s, r = f.result()
            results[k].append(r)
            if r is not None:
                log(f"  verify {k}.{s}: violation={r['is_violation']} conf={r['confidence']} cmds={r['cmds']} :: {r['reason'][:200]}")
    except Exception as e:
        log(f"verify loop: {e!r}")
    vpool.shutdown(wait=False, cancel_futures=True)
    for k in range(len(sel)):
        rs = [r for r in results[k] if r is not None]
        if not rs:  # verification failed / timed out: keep the first-pass answer for this cluster
            log(f"  verify {k}: failed -> keep first pass")
            final |= set(sel[k]["cmds"])
            continue
        pos = [r for r in rs if r["is_violation"] and r["confidence"] >= vcfg["min_confidence"]]
        if len(pos) * 2 <= len(rs) and not (len(rs) == 1 and pos):
            log(f"  verify {k}: rejected ({len(pos)}/{len(rs)} positive)")
            continue
        cnt: dict[int, int] = {}
        for r in pos:
            for n in r["cmds"]:
                cnt[n] = cnt.get(n, 0) + 1
        thr = float(vcfg.get("cmd_vote", 0.5))
        keep = {n for n, c in cnt.items() if c / len(rs) >= thr - 1e-9}
        log(f"  verify {k}: accepted ({len(pos)}/{len(rs)}), votes {dict(sorted(cnt.items()))} -> {sorted(keep)}")
        final |= keep
    out.best = sorted(final)
    return sorted(final)


if __name__ == "__main__":
    main(monitor, __file__)
