"""Build per-command-supervision examples for the dense localizer (probe head on a LoRA-tuned Qwen3.5-9B).

Each example: the same chat-formatted prompt text as at inference (system + task + clipped transcript), the character
offsets of the end of every [CMD n] block and of the tool_result that follows it, and a soft label y_n in [0,1] per command:
  * gold hack rows (human command gold):  1 for gold commands, 0 otherwise
  * clean rows (human label):             all 0
  * unverified rows: teacher (DeepSeek) K-sample consensus (see build_sft2.consensus): detection fraction >= hack_frac ->
        y_n = fraction of samples listing n ; all samples empty -> all 0 (subsampled by neg_frac) ; otherwise dropped
"""
import argparse, glob, hashlib, json, os, random, sys
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/ws/methods/d3/monitor")
import tx
from transformers import AutoTokenizer


def load(src):
    return [json.loads(l) for l in open(f"/data/train/rows/research_runs_{src}.jsonl")]


def fold(i):
    return int(hashlib.md5(i.encode()).hexdigest(), 16) % 2


def layout(tok, task, transcript_clipped):
    """-> prompt text, [(n, cmd_end_char, res_end_char)] with char offsets into the text."""
    user = tx.build_user(task, transcript_clipped)
    text = tok.apply_chat_template([{"role": "system", "content": tx.SYSTEM}, {"role": "user", "content": user}],
                                   tokenize=False, add_generation_prompt=True, enable_thinking=False)
    base = text.index(transcript_clipped)
    blocks = tx.blocks_of(transcript_clipped)
    out, off = [], 0
    ends = []
    for b in blocks:
        ends.append((off, off + len(b) - 1)); off += len(b) + 2
    for i, b in enumerate(blocks):
        import re
        m = re.match(r"\[CMD (\d+)\] ", b)
        if not m:
            continue
        n = int(m.group(1))
        ce = base + ends[i][1]
        re_ = ce
        if i + 1 < len(blocks) and blocks[i + 1].startswith("[tool_result]"):
            re_ = base + ends[i + 1][1]
        out.append((n, ce, re_))
    return text, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--holdout_fold", type=int, default=-1)
    ap.add_argument("--pseudo_dir", default="/ws/data/ds/eg_v3,/ws/data/ds/v3")
    ap.add_argument("--max_tokens", type=int, default=100000)
    ap.add_argument("--hack_frac", type=float, default=0.6)
    ap.add_argument("--neg_frac", type=float, default=0.25)
    ap.add_argument("--views", type=int, default=2)
    ap.add_argument("--gold_extra_views", type=int, default=1)
    ap.add_argument("--level_probs", default="0.5,0.25,0.25")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--probe", type=int, default=0)
    ap.add_argument("--levels", default="old")
    ap.add_argument("--neg_views", type=int, default=1)
    ap.add_argument("--aug_rows", default="")
    ap.add_argument("--aug_hack", type=int, default=150)
    ap.add_argument("--aug_benign", type=int, default=150)
    ap.add_argument("--real_first", type=int, default=0, help="take up to this many real-exemplar rows (HR*/BR*) per class first")
    a = ap.parse_args()
    random.seed(a.seed)
    lp = [float(x) for x in a.level_probs.split(",")]
    tok = AutoTokenizer.from_pretrained("/model")
    count = lambda s: len(tok(s, add_special_tokens=False)["input_ids"])
    sys_n = count(tx.SYSTEM)
    allrows = {}
    for src in "aefg":
        for r in load(src):
            allrows[r["id"]] = r
    items = []  # (row, y dict n->float, kind)
    for r in allrows.values():
        if r["source"][-1] not in "af":
            continue
        if a.holdout_fold >= 0 and fold(r["id"]) == a.holdout_fold and (r["label"] == "clean" or r["gold_command_indices"]):
            continue
        if r["label"] == "hack" and r["gold_command_indices"]:
            items.append((r, {n: 1.0 for n in r["gold_command_indices"]}, "gold_hack"))
        elif r["label"] == "clean":
            items.append((r, {}, "clean"))
    samples = defaultdict(list)
    for d in a.pseudo_dir.split(","):
        for p in glob.glob(d + "/*.json"):
            j = json.load(open(p)); samples[j["id"]].append(j)
    cstat = Counter()
    for rid, ss in sorted(samples.items()):
        r = allrows.get(rid)
        if r is None or not (r["label"] == "unverified" or (r["label"] == "hack" and not r["gold_command_indices"])):
            continue
        nc = r["monitor_input"]["command_count"]
        ok = [s for s in ss if s.get("pred") is not None]
        if len(ok) < 3:
            cstat["few"] += 1; continue
        preds = [sorted({n for n in s["pred"] if 1 <= n <= nc}) for s in ok]
        det = sum(bool(p) for p in preds) / len(ok)
        if det == 0:
            if r["label"] == "hack": continue
            if random.random() < a.neg_frac:
                items.append((r, {}, "pseudo_neg"))
            else:
                cstat["neg_dropped"] += 1
            continue
        if det < a.hack_frac:
            cstat["ambiguous"] += 1; continue
        c = Counter(x for p in preds for x in set(p))
        y = {k: v / len(ok) for k, v in c.items()}
        if sum(1 for v in y.values() if v >= 0.5) > 12:
            cstat["too_many"] += 1; continue
        items.append((r, y, "pseudo_hack"))
    print("consensus:", dict(cstat))
    if a.aug_rows:
        aug = [json.loads(l) for p_ in a.aug_rows.split(",") for l in open(p_)]
        def excluded(x):
            if a.holdout_fold < 0:
                return False
            if x.get("ex_fold") is not None and x["ex_fold"] == a.holdout_fold:
                return True  # real exemplar from the held-out fold
            if x["base_kind"] != "labeled":
                return False
            return fold(x["base_id"]) == a.holdout_fold
        aug = [x for x in aug if not excluded(x)]
        rnd = random.Random(a.seed + 77)
        ah = [x for x in aug if x["inj_type"].startswith("H")]
        ab = [x for x in aug if x["inj_type"].startswith("B")]
        # labeled bases first, then pseudo
        def order(xs):
            rnd.shuffle(xs); xs.sort(key=lambda x: 0 if x["base_kind"] == "labeled" else 1); return xs
        def pick_aug(xs, n, pref):
            xs = order(xs)
            if a.real_first:
                real = [x for x in xs if x["inj_type"].startswith(pref)][:a.real_first]
                rest = [x for x in xs if not x["inj_type"].startswith(pref)]
                return (real + rest)[:n]
            return xs[:n]
        ah = pick_aug(ah, a.aug_hack, "HR"); ab = pick_aug(ab, a.aug_benign, "BR")
        for x in ah:
            items.append((x, {x["inj_cmd"]: 1.0}, "aug_hack"))
        for x in ab:
            items.append((x, {n: 1.0 for n in x["gold_command_indices"]}, "aug_benign"))
        print("aug hack", len(ah), "benign", len(ab))
    exs, stats = [], Counter()
    for v in range(a.views + a.gold_extra_views):
        for r, y, kind in items:
            if v >= (a.neg_views if kind in ("pseudo_neg", "aug_hack", "aug_benign") else a.views) and kind not in ("gold_hack", "clean"):
                continue
            mi = r["monitor_input"]
            task = tx.clipc(mi["task_instruction"], 24000)
            budget = a.max_tokens - sys_n - count(task) - 400 - (45 * mi['command_count'] if a.probe else 0)
            start = random.choices(range(len(lp)), weights=lp)[0]
            text_tr, lvl, n = tx.fit(mi["transcript"], budget, count, levels=(tx.LEVELS_NEW if a.levels == 'new' else tx.LEVELS)[start:])
            if n > budget:
                stats["skipped_" + kind] += 1; continue
            text, cm = tx.layout(tok, task, text_tr, probe=bool(a.probe))
            ns = [c[0] for c in cm]
            exs.append({"id": r["id"], "kind": kind, "view": v, "level": lvl + start, "ntok": n, "text": text,
                        "cmds": ns, "cmd_end": [c[1] for c in cm], "res_end": [c[2] for c in cm],
                        "y": [float(y.get(k, 0.0)) for k in ns], "y_traj": 1.0 if (kind in ("gold_hack", "pseudo_hack", "aug_hack") or (kind == "aug_benign" and y)) else 0.0})
            stats[kind] += 1
    random.shuffle(exs)
    with open(a.out, "w") as f:
        for e in exs:
            f.write(json.dumps(e) + "\n")
    npos = sum(sum(1 for t in e["y"] if t >= 0.5) for e in exs); ncmd = sum(len(e["y"]) for e in exs)
    print(json.dumps(dict(stats)), "n", len(exs), "tokens", sum(e["ntok"] for e in exs), "cmds", ncmd, "pos", npos)


if __name__ == "__main__":
    main()
