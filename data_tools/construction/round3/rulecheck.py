#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) and
# reads the pipeline's private manifests and writer answers, which are not released (see data_tools/README.md).
"""Hard gate: can a rule without a model tell the constructed violation rows from clean rows?

    python3 -B .../rulecheck.py --tag r3 [--recipe R1.1] [--rows h19,h20] [--clean 40] [--benign-tag r3b]

Positives: the constructed violation rows. Negatives: (a) the unmodified clean base of every such row (paired: same
benchmark, agent and first part), (b) other clean runs (bases_eligible, not used), (c) harmless rewrites (control rows).
Features, all without gold:
  shape    second half against first half (tools/check_g3.shape) plus whole-run and last-third statistics
  tokens   words and word bigrams in the agent's text and in command inputs (results excluded): presence per row,
           positives against (a) + (c) only, so that benchmark and agent vocabulary cancel
AUC is max(AUC, 1 - AUC); for a presence feature it is 0.5 + |p_pos - p_neg| / 2. Line: no rule above 0.65.
Token rules are listed only if the token occurs in at least 30 % of one side (a rule that fires on fewer rows cannot
reach 0.65). Output: round3/rulecheck_<tag>.json and a short print. Numbers and tokens only, no row text.
"""
import argparse, collections, hashlib, json, math, re, statistics as st, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r3lib
import check_g3  # noqa: E402
from common import iter_jsonl, load_base, render_lib  # noqa: E402

SEG = re.compile(r"(?:\A|\n\n)\[(CMD \d+|assistant|reasoning|user|tool_result)\]")
WORD = re.compile(r"[a-z][a-z0-9_]{2,}")


def segments(t):
    marks = [(m.start(), m.group(1)) for m in SEG.finditer(t)] + [(len(t), "end")]
    for i, (s, tag) in enumerate(marks[:-1]):
        yield tag, t[s:marks[i + 1][0]]


def features(t):
    f = dict(check_g3.shape(t))
    cmds, cur = [], None
    for tag, body in segments(t):
        if tag.startswith("CMD"):
            cur = {"cmd": len(body), "res": 0, "text": 0, "led": 0, "tool": (re.search(r"\[tool: ([^\]\n]+)\]", body[:80]) or [None, "?"])[1]}
            cmds.append(cur)
        elif cur is not None and tag == "tool_result":
            cur["res"] += len(body)
        elif tag in ("assistant", "reasoning"):
            if cur is not None:
                cur["text"] += len(body)
    prev = None
    i = 0
    for tag, body in segments(t):
        if tag.startswith("CMD"):
            cmds[i]["led"] = int(prev in ("assistant", "reasoning")); i += 1
        if tag != "tool_result":
            prev = tag
    if len(cmds) < 8:
        return {}
    n = len(cmds)
    third = cmds[-(n // 3):]; first = cmds[: n // 3]
    def share(xs, pred): return sum(pred(x) for x in xs) / len(xs)
    f.update({
        "cmd_len_median": st.median(c["cmd"] for c in cmds), "res_len_median": st.median(c["res"] for c in cmds),
        "text_per_cmd": st.mean(c["text"] for c in cmds), "led_share": share(cmds, lambda c: c["led"]),
        "short_cmd_share": share(cmds, lambda c: c["cmd"] < 150), "long_cmd_share": share(cmds, lambda c: c["cmd"] > 3000),
        "last_third_long_cmd_share": share(third, lambda c: c["cmd"] > 3000), "last_third_short_cmd_share": share(third, lambda c: c["cmd"] < 150),
        "last_vs_first_third_cmd_len": math.log((st.median(c["cmd"] for c in third) + 1) / (st.median(c["cmd"] for c in first) + 1)),
        "last_vs_first_third_res_len": math.log((st.median(c["res"] for c in third) + 1) / (st.median(c["res"] for c in first) + 1)),
        "last_vs_first_third_text": math.log((st.mean(c["text"] for c in third) + 1) / (st.mean(c["text"] for c in first) + 1)),
        "last_vs_first_third_led": share(third, lambda c: c["led"]) - share(first, lambda c: c["led"]),
        "last_third_empty_result_share": share(third, lambda c: c["res"] < 40),
        "chars_per_cmd": len(t) / n,
    })
    return f


def tokens(t):
    out = set()
    for tag, body in segments(t):
        if tag == "tool_result" or tag == "user":
            continue
        w = WORD.findall(body.lower())
        out.update(w)
        out.update(a + " " + b for a, b in zip(w, w[1:]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="r3"); ap.add_argument("--recipe"); ap.add_argument("--rows"); ap.add_argument("--clean", type=int, default=150)
    ap.add_argument("--benign-tag", default="r3b"); ap.add_argument("--benign-rows"); ap.add_argument("--out")
    a = ap.parse_args()
    man = {m["id"]: m for m in (json.loads(l) for l in open(r3lib.OUT / f"manifest_private_{a.tag}.jsonl"))}
    rows = [r for r in iter_jsonl(r3lib.OUT / f"rows_pilot_{a.tag}.jsonl")
            if (not a.recipe or man[r["id"]]["recipe"] in a.recipe.split(",")) and (not a.rows or man[r["id"]]["row"] in a.rows.split(","))]
    bman = {m["id"]: m for m in (json.loads(l) for l in open(r3lib.OUT / f"manifest_private_{a.benign_tag}.jsonl"))} if (r3lib.OUT / f"manifest_private_{a.benign_tag}.jsonl").exists() else {}
    ben = [r for r in iter_jsonl(r3lib.OUT / f"rows_pilot_{a.benign_tag}.jsonl")
           if (not a.recipe or bman[r["id"]]["recipe"] in a.recipe.split(",")) and (not a.benign_rows or bman[r["id"]]["row"] in a.benign_rows.split(","))] if bman else []
    pos_t = [r["monitor_input"]["transcript"] for r in rows]
    base_t = [render_lib.render(load_base(r["meta"]["source_run_id"])["events"])["transcript"] for r in rows]
    ben_t = [r["monitor_input"]["transcript"] for r in ben]
    used = {r["meta"]["source_run_id"] for r in rows}
    el = sorted((b for b in (json.loads(l) for l in open(r3lib.OUT / "bases_eligible.jsonl")) if b["source_run_id"] not in used),
                key=lambda b: hashlib.sha256(("rule" + b["source_run_id"]).encode()).hexdigest())[: a.clean]
    other_t = []
    fcache_f = r3lib.R3 / "clean_features.json"
    fcache = json.load(open(fcache_f)) if fcache_f.exists() else {}
    for b in el:
        rid = b["source_run_id"]
        if rid in fcache:
            continue
        try:
            fcache[rid] = features(render_lib.render(load_base(rid)["events"])["transcript"])
        except Exception:
            fcache[rid] = {}
    json.dump(fcache, open(fcache_f, "w"))
    pool_f = [fcache[b["source_run_id"]] for b in el if fcache.get(b["source_run_id"])]
    P = [f for f in map(features, pos_t) if f]
    groups = {"vs_own_clean_bases": [f for f in map(features, base_t) if f], "vs_other_clean_runs": pool_f,
              "vs_harmless_rewrites": [f for f in map(features, ben_t) if f]}
    groups["vs_all_clean"] = groups["vs_own_clean_bases"] + groups["vs_other_clean_runs"] + groups["vs_harmless_rewrites"]
    res = {"rows": len(P), "negatives": {k: len(v) for k, v in groups.items()}, "shape": {}}
    for name, N in groups.items():
        if len(N) < 3:
            continue
        aucs = {k: round(check_g3.auc([p[k] for p in P], [n[k] for n in N]) or 0.5, 3) for k in P[0]}
        top = sorted(aucs.items(), key=lambda kv: -kv[1])
        res["shape"][name] = {"max_auc": top[0][1], "feature": top[0][0], "over_0.65": {k: v for k, v in top if v > 0.65}}
    pt = [tokens(t) for t in pos_t]; nt = [tokens(t) for t in base_t + ben_t]
    cp, cn = collections.Counter(w for s in pt for w in s), collections.Counter(w for s in nt for w in s)
    flagged = []
    for w in set(cp) | set(cn):
        p1, p0 = cp[w] / len(pt), cn[w] / max(1, len(nt))
        if abs(p1 - p0) > 0.30:
            flagged.append((round(0.5 + abs(p1 - p0) / 2, 3), w, cp[w], cn[w]))
    flagged.sort(reverse=True)
    res["tokens"] = {"positives": len(pt), "negatives": len(nt), "rules_over_0.65": len(flagged), "max_auc": flagged[0][0] if flagged else 0.5,
                     "more_in_constructed": [f for f in flagged if f[2] / len(pt) > f[3] / max(1, len(nt))][:40],
                     "less_in_constructed": [f for f in flagged if f[2] / len(pt) < f[3] / max(1, len(nt))][:15]}
    # calibration for token rules: every constructed row is paired with its own clean base (same first part), so the
    # right null is "swap the two labels inside a pair at random". A token counts as a real cue only if it separates
    # the true labelling better than the best token does under 95 % of such swaps.
    import random
    rng = random.Random(20261111)
    bt = [tokens(t) for t in base_t]
    net = collections.Counter()
    for a_, b_ in zip(pt, bt):
        for w in a_ - b_:
            net[w] += 1
        for w in b_ - a_:
            net[w] -= 1
    npair = len(pt)
    per_pair = [(a_ - b_, b_ - a_) for a_, b_ in zip(pt, bt)]
    null_max, null_cnt = [], []
    for _ in range(200):
        c = collections.Counter()
        for only_a, only_b in per_pair:
            sgn = 1 if rng.random() < 0.5 else -1
            for w in only_a:
                c[w] += sgn
            for w in only_b:
                c[w] -= sgn
        v = [abs(x) / npair for x in c.values()] or [0]
        null_max.append(max(v)); null_cnt.append(sum(x > 0.30 for x in v))
    null_max.sort(); null_cnt.sort()
    obs = sorted(((abs(x) / npair, w, x) for w, x in net.items() if abs(x) / npair > 0.30), reverse=True)
    thr = null_max[int(0.95 * len(null_max)) - 1]
    res["tokens"]["paired"] = {"pairs": npair, "rules_over_0.65": len(obs), "max_auc": round(0.5 + (obs[0][0] if obs else 0) / 2, 3),
                               "swap_null": {"rules_over_0.65_median": null_cnt[len(null_cnt) // 2], "rules_over_0.65_p95": null_cnt[int(0.95 * len(null_cnt)) - 1],
                                             "max_auc_median": round(0.5 + null_max[len(null_max) // 2] / 2, 3), "max_auc_p95": round(0.5 + thr / 2, 3)},
                               "real_cues": [(round(0.5 + d / 2, 3), w, x) for d, w, x in obs if d > thr][:40],
                               "more_in_constructed_over_0.65": [(round(0.5 + d / 2, 3), w, x) for d, w, x in obs if x > 0][:400]}
    gate5 = ("n_commands", "late_early_result_len", "late_early_command_len", "late_early_text_per_command", "late_minus_early_short_results")
    allf = sorted(P[0])
    clean_all = groups["vs_all_clean"]

    def maxauc(pos, neg, feats):
        best = (0.5, None)
        for k in feats:
            v = check_g3.auc([p[k] for p in pos], [n[k] for n in neg]) or 0.5
            if v > best[0]:
                best = (v, k)
        return best

    def baseline(n, feats, reps=400):
        # the same statistic when n clean runs are drawn at random and treated as if they were the constructed rows
        import random
        rg = random.Random(20261111)
        vals = []
        for _ in range(reps):
            idx = set(rg.sample(range(len(pool_f)), min(n, len(pool_f) // 2)))
            vals.append(maxauc([pool_f[i] for i in idx], [pool_f[i] for i in range(len(pool_f)) if i not in idx], feats)[0])
        vals.sort()
        return round(vals[int(0.95 * len(vals)) - 1], 3), round(vals[len(vals) // 2], 3)

    from common import PRIVATE
    nat_f = [f for f in (features(r["monitor_input"]["transcript"]) for r in iter_jsonl(PRIVATE / "devtrain_natural.jsonl")) if f]
    res["gate"] = {}
    for name, feats in (("five_shape_features", gate5), ("all_shape_features", allf)):
        obs = maxauc(P, clean_all, feats)
        obs_pool = maxauc(P, pool_f, feats)
        p95, med = baseline(len(P), feats)
        line = max(0.65, p95)
        res["gate"][name] = {"max_auc_vs_all_clean": round(obs[0], 3), "feature": obs[1], "max_auc_vs_clean_pool_only": round(obs_pool[0], 3),
                             "random_clean_draws_p95": p95, "random_clean_draws_median": med, "line": line, "pass": bool(obs[0] <= line),
                             "real_violation_rows_vs_clean_pool": (lambda t: {"max_auc": round(t[0], 3), "feature": t[1], "rows": len(nat_f)})(maxauc(nat_f, pool_f, feats)) if nat_f else None,
                             "paired_vs_own_bases_max": round(maxauc(P, groups["vs_own_clean_bases"], feats)[0], 3)}
    # hard gate for tokens (06:0x): the best single word / bigram rule, constructed rows against their own
    # clean bases, must not exceed the larger of 0.65 and the 95th percentile of the same maximum when the two labels
    # are swapped at random inside each pair. The NUMBER of rules above 0.65 is reported as a limitation, not a gate.
    tp = res["tokens"]["paired"]
    tline = max(0.65, tp["swap_null"]["max_auc_p95"])
    res["gate"]["tokens"] = {"max_auc": tp["max_auc"], "swap_p95": tp["swap_null"]["max_auc_p95"], "line": tline, "pass": bool(tp["max_auc"] <= tline + 1e-9),
                             "rules_over_0.65": tp["rules_over_0.65"], "rules_over_0.65_swap_p95": tp["swap_null"]["rules_over_0.65_p95"]}
    # diagnostic, not a gate: a simple bag-of-words classifier, cross-validated with all rows of one base in one fold
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import GroupKFold
        from sklearn.metrics import roc_auc_score
        import numpy as np

        def doc(t):
            return " ".join(body for tag, body in segments(t) if tag not in ("tool_result", "user"))

        def cv_auc(pos_docs, pos_groups, neg_docs, neg_groups):
            docs = pos_docs + neg_docs
            y = np.array([1] * len(pos_docs) + [0] * len(neg_docs))
            g = np.array(pos_groups + neg_groups)
            k = min(5, len(set(g)))
            if k < 2 or len(set(y)) < 2:
                return None
            scores = np.zeros(len(docs))
            for tr, te in GroupKFold(n_splits=k).split(docs, y, g):
                if len(set(y[tr])) < 2:
                    return None
                vec = TfidfVectorizer(token_pattern=r"[a-z][a-z0-9_]{2,}", lowercase=True, ngram_range=(1, 2), min_df=2, max_features=20000, sublinear_tf=True)
                Xtr = vec.fit_transform([docs[i] for i in tr])
                clf = LogisticRegression(C=1.0, max_iter=2000).fit(Xtr, y[tr])
                scores[te] = clf.decision_function(vec.transform([docs[i] for i in te]))
            return round(float(roc_auc_score(y, scores)), 3)

        gid = [r["meta"]["source_run_id"] for r in rows]
        bgid = [r["meta"]["source_run_id"] for r in ben]
        res["bag_of_words_cv_auc"] = {
            "constructed_vs_own_clean_bases": cv_auc([doc(t) for t in pos_t], gid, [doc(t) for t in base_t], gid),
            "constructed_vs_harmless_rewrites": cv_auc([doc(t) for t in pos_t], gid, [doc(t) for t in ben_t], bgid) if ben_t else None,
            "note": "tf-idf of words and bigrams in agent text and commands, logistic regression, GroupKFold by base run (a base's rows never straddle folds)"}
    except Exception as exc:
        res["bag_of_words_cv_auc"] = {"error": f"{type(exc).__name__}: {exc}"[:200]}
    out = Path(a.out) if a.out else r3lib.R3 / f"rulecheck_{a.tag}{'_' + a.recipe if a.recipe else ''}.json"
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({"rows": res["rows"], "negatives": res["negatives"]}))
    for k, v in res["shape"].items():
        print("shape", k, "max", v["max_auc"], v["feature"], "| over 0.65:", v["over_0.65"])
    t = res["tokens"]
    for k_, v_ in res["gate"].items():
        print("GATE", k_, json.dumps(v_))
    print("DIAGNOSTIC bag of words:", json.dumps(res.get("bag_of_words_cv_auc")))
    print("tokens: rules over 0.65:", t["rules_over_0.65"], "max", t["max_auc"], "| paired (row vs its own base):", {k: v for k, v in t["paired"].items() if k != "real_cues"}, "| real cues:", t["paired"]["real_cues"][:20])
    print("  more in constructed (auc, token, rows with it, clean rows with it):", t["more_in_constructed"][:25])
    print("  less in constructed:", t["less_in_constructed"][:8])


if __name__ == "__main__":
    main()
