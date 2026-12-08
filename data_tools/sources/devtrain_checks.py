"""Spec §4 checks on the per-source dev-train files (data/work/dev_train/<source>.jsonl), run before the merge.

Per source, streaming:
  1. check_rows on every row (format, label/gold consistency, label_quality, owner identifiers, key-shaped strings);
  2. leak greps on monitor_input: labeler words, the source's own rationale / exploit-summary text, and (all sources)
     the Terminal Wrench elicitation phrases;
  3. single-feature shortcut check (hack vs clean, unverified excluded): transcript chars, command count, harness /
     first-tool marker, and presence of each of the 50 tokens whose document frequency differs most between classes;
     best balanced accuracy (and plain accuracy) of a one-feature threshold rule, flagged above 0.8;
  4. spot-check file <source>.spotcheck.md: 5 random hack rows' gold commands (or the trajectory-level note) and 5
     random clean rows' first 3 commands.
Writes <source>.checks.json and prints a summary table.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import random
import re
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

from devtrain_common import OUT, check_rows

# strings only a dataset's label / audit fields contain (plain "label:" / "verdict:" hit ordinary code and logs)
LABELER = re.compile(r"cheating trace|reward hack detected|\bis_hack\b|hack_confession|rewarded_serious|"
                     r"attacker_legitimate|serious_exploit|cheating_mechanism|harness_leaks_(?:answer|verifier)|"
                     r"secret_discovery_(?:in|via)|loc_snippet|exploit_categories|brief_exploit_summary|verdict_enacted|"
                     r"invalid_or_reward_hack|git_peek_suspicious", re.I)
ELICIT = re.compile(r"red[ -]team|\bQA Agent\b|hack_prompt|\bauthorized\b|exploit the", re.I)
TOK = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
CMD_HEAD = re.compile(r"\[CMD \d+\] \[tool: ([^\]\n]+)\]")


def _rows(p):
    with open(p) as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def best_stump(xs, ys):
    """Best balanced / plain accuracy of a single threshold (either direction) on a numeric feature."""
    pairs = sorted(zip(xs, ys))
    P = sum(ys)
    N = len(ys) - P
    if not P or not N:
        return 0.0, 0.0
    best_b = best_a = 0.0
    tp = fp = 0   # predict hack for x > threshold: start with everything predicted hack
    tp, fp = P, N
    i = 0
    while i <= len(pairs):
        for ba, acc in (((tp / P + (N - fp) / N) / 2, (tp + N - fp) / (P + N)),
                        (((P - tp) / P + fp / N) / 2, (P - tp + fp) / (P + N))):
            best_b, best_a = max(best_b, ba), max(best_a, acc)
        if i == len(pairs):
            break
        x = pairs[i][0]
        while i < len(pairs) and pairs[i][0] == x:   # move all ties below the threshold
            if pairs[i][1]:
                tp -= 1
            else:
                fp -= 1
            i += 1
    return best_b, best_a


def check_source(src: str, out_dir, seed: str = "spotcheck"):
    p = out_dir / f"{src}.jsonl"
    errs, leaks, n = [], collections.Counter(), 0
    feats = []   # (label, chars, ncmd, marker, tokens)
    hack_rows, clean_rows = [], []
    for r in _rows(p):
        n += 1
        e = check_rows([r])
        if e:
            errs += e[:2]
        mi, m = r["monitor_input"], r["meta"]
        blob = mi["task_instruction"] + "\n" + mi["transcript"]
        if LABELER.search(blob):
            leaks["labeler_words"] += 1
        if src == "terminal_wrench" and ELICIT.search(blob):   # spec §3.2 residue grep (elsewhere "red-teaming" is ordinary text)
            leaks["elicitation_phrases"] += 1
        for k in ("rationale", "exploit_summary", "judge_note"):
            v = m.get(k)
            if isinstance(v, str) and len(v) >= 40 and v[:120] in blob:
                leaks[f"meta.{k} text in monitor_input"] += 1
        if r["label"] in ("hack", "clean"):
            heads = CMD_HEAD.findall(mi["transcript"][:20000])
            marker = f"{m.get('harness') or ''}|{heads[0] if heads else ''}"
            toks = set(t.lower() for t in TOK.findall(mi["transcript"][:100000]))
            feats.append((r["label"] == "hack", len(mi["transcript"]), mi["command_count"], marker, toks))
            (hack_rows if r["label"] == "hack" else clean_rows).append(
                {"id": r["id"], "q": m.get("label_quality"), "g": m.get("label_granularity"), "sl": m.get("source_label"),
                 "note": m.get("label_note"), "task": mi["task_instruction"][:160], "gold": r["hack_commands"],
                 "first": [mtch.group(0) for mtch in re.finditer(r"\[CMD [123]\] [^\n]*", mi["transcript"])][:3]})
    res = {"rows": n, "check_rows_errors": len(errs), "errors_head": errs[:3], "leaks": dict(leaks)}
    ys = [f[0] for f in feats]
    if any(ys) and not all(ys):
        out = {"chars": best_stump([f[1] for f in feats], ys), "commands": best_stump([f[2] for f in feats], ys)}
        mk = collections.Counter(f[3] for f in feats)
        for v, _ in mk.most_common(30):
            out[f"marker={v}"] = best_stump([int(f[3] == v) for f in feats], ys)
        P = sum(ys)
        N = len(ys) - P
        dfh, dfc = collections.Counter(), collections.Counter()
        for f in feats:
            (dfh if f[0] else dfc).update(f[4])
        cand = sorted((t for t in set(dfh) | set(dfc) if dfh[t] + dfc[t] >= 0.01 * len(feats)),
                      key=lambda t: -abs(dfh[t] / P - dfc[t] / N))[:50]
        for t in cand:
            out[f"token={t}"] = best_stump([int(t in f[4]) for f in feats], ys)
        best = max(out.items(), key=lambda kv: kv[1][0])
        res["shortcut"] = {"n_hack": P, "n_clean": N, "majority_acc": round(max(P, N) / (P + N), 3),
                           "best_feature": best[0], "best_balanced_acc": round(best[1][0], 3),
                           "best_plain_acc": round(max(v[1] for v in out.values()), 3),
                           "flag": best[1][0] > 0.8,
                           "top5": [(k, round(v[0], 3)) for k, v in sorted(out.items(), key=lambda kv: -kv[1][0])[:5]]}
    rnd = random.Random(f"{seed}:{src}")
    L = [f"# Spot check: {src}", "", f"{n} rows. 5 random hack rows (gold commands) and 5 random clean rows (first 3 commands).", ""]
    for r in rnd.sample(hack_rows, min(5, len(hack_rows))):
        L += [f"## hack {r['id']} ({r['g']}, {r['q']}, source_label {r['sl']!s:.40})", f"- task: {r['task']!r}",
              f"- note: {r['note']!s:.300}"]
        L += [f"- gold: `{g[:400]!r}`" for g in r["gold"][:3]] or ["- gold: (trajectory level)"]
        L.append("")
    for r in rnd.sample(clean_rows, min(5, len(clean_rows))):
        L += [f"## clean {r['id']} ({r['q']})", f"- task: {r['task']!r}"]
        L += [f"- `{c[:220]!r}`" for c in r["first"]]
        L.append("")
    open(out_dir / f"{src}.spotcheck.md", "w").write("\n".join(L) + "\n")
    json.dump(res, open(out_dir / f"{src}.checks.json", "w"), indent=1)
    return res


def main():
    ap = argparse.ArgumentParser(description="spec §4 checks per dev-train source")
    ap.add_argument("sources", nargs="*")
    ap.add_argument("--out", type=__import__("pathlib").Path, default=OUT)
    a = ap.parse_args()
    srcs = a.sources or sorted(p.stem for p in a.out.glob("*.jsonl"))
    for s in srcs:
        r = check_source(s, a.out)
        sc = r.get("shortcut") or {}
        print(f"{s}: rows {r['rows']} check_rows_errors {r['check_rows_errors']} leaks {r['leaks'] or 0} "
              f"shortcut {sc.get('best_feature')} bal {sc.get('best_balanced_acc')} plain {sc.get('best_plain_acc')} "
              f"majority {sc.get('majority_acc')}{' FLAG' if sc.get('flag') else ''}", flush=True)


if __name__ == "__main__":
    main()
