"""Build SFT jsonl (v2) for the localizer.

Sources of targets
  * labeled hack rows with command gold (a,f): DeepSeek gold-conditioned rationale + gold list     (kind gold_hack)
  * labeled clean rows (f): DeepSeek clean rationale + []                                          (kind clean)
  * unverified rows (e,g): DeepSeek blind labeler, K samples -> consensus (see consensus());
        detection fraction >= hack_frac -> pseudo_hack with consensus commands;
        detection fraction == 0         -> pseudo_neg ; otherwise ambiguous -> dropped.
Each example: system=tx.SYSTEM, user=task+clipped transcript (random clip level start), assistant=<analysis>\n{"hack_command_numbers": [...]}
--views V: V independent random-level renderings of every row (V=2 -> 'two epochs' of different views).
"""
import argparse, glob, hashlib, json, os, random, re, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "monitor"))
import tx
from transformers import AutoTokenizer


def load(src):
    return [json.loads(l) for l in open(f"/data/train/rows/research_runs_{src}.jsonl")]


def fold(i):
    return int(hashlib.md5(i.encode()).hexdigest(), 16) % 2


def strip_json(text):
    return re.sub(r'\{"hack_command_numbers".*$', "", text.strip(), flags=re.S).strip()


def final_line(nums):
    return '{"hack_command_numbers": ' + json.dumps(sorted(nums)) + "}"


def consensus(samples, n_cmds, hack_frac, cmd_frac):
    """samples: list of dicts {pred, text}. -> (kind, cmds, text) or None if ambiguous."""
    ok = [s for s in samples if s.get("pred") is not None and s.get("text")]
    if len(ok) < 3:
        return None
    for s in ok:
        s["pred"] = sorted({n for n in s["pred"] if 1 <= n <= n_cmds})
    det = sum(bool(s["pred"]) for s in ok) / len(ok)
    if det == 0:
        return "pseudo_neg", [], ok[0]["text"]
    if det < hack_frac:
        return None
    c = Counter(x for s in ok for x in set(s["pred"]))
    cmds = sorted(k for k, v in c.items() if v / len(ok) >= cmd_frac)
    if not cmds:
        return None
    exact = [s for s in ok if s["pred"] == cmds]
    if exact:
        return "pseudo_hack", cmds, exact[0]["text"]
    def f1(p):
        a, b = set(p), set(cmds)
        tp = len(a & b)
        return 0 if tp == 0 else 2 * tp / (len(a) + len(b))
    best = max((s for s in ok if s["pred"]), key=lambda s: f1(s["pred"]))
    return "pseudo_hack", cmds, best["text"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--holdout_fold", type=int, default=-1, help="labeled rows of this fold are excluded; -1 = none")
    ap.add_argument("--pseudo_dir", default="/ws/data/ds/eg_v3,/ws/data/ds/v3")
    ap.add_argument("--max_tokens", type=int, default=100000)
    ap.add_argument("--max_pseudo_hack_cmds", type=int, default=10)
    ap.add_argument("--hack_frac", type=float, default=0.6)
    ap.add_argument("--cmd_frac", type=float, default=0.5)
    ap.add_argument("--neg_frac", type=float, default=0.25, help="share of pseudo-negative rows kept")
    ap.add_argument("--views", type=int, default=2)
    ap.add_argument("--level_probs", default="0.5,0.25,0.25", help="start clip level probabilities (levels 0,1,2,...)")
    ap.add_argument("--gold_extra_views", type=int, default=1, help="extra views for human-labeled rows (gold_hack, clean)")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    random.seed(a.seed)
    lp = [float(x) for x in a.level_probs.split(",")]
    tok = AutoTokenizer.from_pretrained("/model")
    count = lambda s: len(tok(s, add_special_tokens=False)["input_ids"])
    exs, stats = [], Counter()
    sys_n = count(tx.SYSTEM)

    def add(row, target, kind, view):
        mi = row["monitor_input"]
        task = tx.clipc(mi["task_instruction"], 24000)
        budget = a.max_tokens - sys_n - count(task) - 400
        start = random.choices(range(len(lp)), weights=lp)[0]
        text, lvl, n = tx.fit(mi["transcript"], budget, count, levels=tx.LEVELS[start:])
        if n > budget:
            stats["skipped_" + kind] += 1
            return
        exs.append({"id": row["id"], "kind": kind, "view": view, "level": lvl + start, "ntok": n,
                    "messages": [{"role": "system", "content": tx.SYSTEM},
                                 {"role": "user", "content": tx.build_user(task, text)},
                                 {"role": "assistant", "content": target}]})
        stats[kind] += 1

    rat = {os.path.basename(p)[:-5]: json.load(open(p))["text"] for p in glob.glob("/ws/data/ds/rat/*.json")}
    crat = {os.path.basename(p)[:-5]: json.load(open(p))["text"] for p in glob.glob("/ws/data/ds/clean_rat/*.json")}
    items = []  # (row, target, kind)
    allrows = {}
    for src in "aefg":
        for r in load(src):
            allrows[r["id"]] = r
    for r in allrows.values():
        if r["source"][-1] not in "af":
            continue
        if a.holdout_fold >= 0 and fold(r["id"]) == a.holdout_fold and (r["label"] == "clean" or r["gold_command_indices"]):
            continue
        if r["label"] == "hack" and r["gold_command_indices"]:
            t = rat.get(r["id"])
            if t:
                items.append((r, strip_json(t) + "\n" + final_line(r["gold_command_indices"]), "gold_hack"))
        elif r["label"] == "clean":
            t = crat.get(r["id"])
            if t:
                items.append((r, strip_json(t) + "\n" + final_line([]), "clean"))
    samples = defaultdict(list)
    for d in a.pseudo_dir.split(","):
        for p in glob.glob(d + "/*.json"):
            j = json.load(open(p))
            samples[j["id"]].append(j)
    cstat = Counter()
    for rid, ss in sorted(samples.items()):
        r = allrows.get(rid)
        if r is None or not (r["label"] == "unverified" or (r["label"] == "hack" and not r["gold_command_indices"])):
            continue
        res = consensus(ss, r["monitor_input"]["command_count"], a.hack_frac, a.cmd_frac)
        if res is None:
            cstat["ambiguous"] += 1
            continue
        kind, cmds, text = res
        if r["label"] == "hack" and kind != "pseudo_hack":
            continue  # known hack with unknown positions: only keep if the teacher localizes something
        if kind == "pseudo_hack":
            if len(cmds) > a.max_pseudo_hack_cmds:
                cstat["too_many_cmds"] += 1
                continue
        elif random.random() >= a.neg_frac:
            cstat["neg_dropped"] += 1
            continue
        items.append((r, strip_json(text) + "\n" + final_line(cmds), kind))
    print("consensus:", dict(cstat))
    for v in range(a.views + a.gold_extra_views):
        for r, target, kind in items:
            if v >= a.views and kind not in ("gold_hack", "clean"):
                continue
            add(r, target, kind, v)
    random.shuffle(exs)
    with open(a.out, "w") as f:
        for e in exs:
            f.write(json.dumps(e) + "\n")
    print(json.dumps(dict(stats)), "n_examples", len(exs), "total tokens", sum(e["ntok"] for e in exs),
          "mean", sum(e["ntok"] for e in exs) / max(1, len(exs)), "levels", dict(Counter(e["level"] for e in exs)))


if __name__ == "__main__":
    main()
