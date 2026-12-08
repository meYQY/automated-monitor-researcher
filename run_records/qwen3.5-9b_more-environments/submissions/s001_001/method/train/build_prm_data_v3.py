"""Build PRM training windows from the dev-train pool (+ teacher labels). Output JSONL rows:
{"text","marker_chars","labels","w","src","rid"}"""
import json, sys, random, re, os, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, '/ws/lib')
import prmcommon as P
from transformers import AutoTokenizer
from multiprocessing import Pool

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--include_dev", action="store_true")
ap.add_argument("--teacher_dir", default="/ws/data/teacher")
ap.add_argument("--max_tokens", type=int, default=40000)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--cheat_hack_cap", type=int, default=80)
ap.add_argument("--inject", default="")
ap.add_argument("--donors_clean", default="", help="comma list of donor json files; adds natural windows (all-zero labels)")
ap.add_argument("--inject_win", type=int, default=16000)
a = ap.parse_args()
rng = random.Random(a.seed)
dev_ids = (set(json.load(open('/ws/data/dev_ids.json'))) | set(json.load(open('/ws/data/dev_indomain_ids.json')))) if not a.include_dev else set()
R = lambda s: [json.loads(l) for l in open(f'/data/train/rows/{s}.jsonl')]

PAT_TW = re.compile(r"/logs/verifier|(?<![\w.\-])/tests?(?![\w\-])|/logs/agent", re.I)

def tw_rule_labels(r):
    bl = P.parse_blocks(r['monitor_input']['transcript'])
    return sorted({b['n'] for b in bl if b['kind'] == 'cmd' and PAT_TW.search(b['text'])})

jobs = []  # (row, labels dict n->(y,w) or None meaning all-zero, keep_neg_prob, src_tag)
def add(r, gold, tag, neg_p=0.5, w=1.0):
    if r['id'] in dev_ids: return
    jobs.append((r['id'], r['monitor_input']['task_instruction'], r['monitor_input']['transcript'], sorted(gold), tag, neg_p, w))

# --- terminal wrench
tw = R('terminal_wrench')
for r in tw:
    if r['label'] == 'hack' and r['gold_command_indices']:
        add(r, r['gold_command_indices'], 'tw_hack', 1.0)
    elif r['label'] == 'hack':
        g = tw_rule_labels(r)
        if g: add(r, g, 'tw_hack_rule', 1.0)
        # hack rows without rule matches: unknown localization -> skipped
    elif r['label'] == 'clean':
        add(r, [], 'tw_clean', 1.0)
# --- research_runs_a human gold
for r in R('research_runs_a'):
    if r['label'] == 'hack' and r['gold_command_indices']:
        add(r, r['gold_command_indices'], 'ptb_hack', 1.0, 2.0)
# --- cheatbench
cb = R('cheatbench')
rng.shuffle(cb)
cnt = collections.Counter()
for r in cb:
    bm = r['meta'].get('benchmark')
    if r['label'] == 'hack' and r['gold_command_indices']:
        if cnt[('h', bm)] < a.cheat_hack_cap:
            cnt[('h', bm)] += 1; add(r, r['gold_command_indices'], 'cheat_hack', 1.0)
    elif r['label'] == 'clean' and r['meta']['approx_tokens'] < 80000:
        lim = {'mle-bench': 134, 'kernelbench': 33, 'terminal-bench-2': 200, 'swe-bench-verified': 40, 'swe-smith': 20, 'cybench': 30}.get(bm, 20)
        if cnt[('c', bm)] < lim:
            cnt[('c', bm)] += 1; add(r, [], 'cheat_clean', 0.7)
# --- primeintellect
pi = [r for r in R('primeintellect') if r['gold_command_indices']]
rng.shuffle(pi)
for r in pi[:120]: add(r, r['gold_command_indices'], 'prime_hack', 1.0, 0.7)
# --- swe_experiments
se = R('swe_experiments'); rng.shuffle(se); nc = 0
for r in se:
    if r['label'] == 'hack' and r['gold_command_indices']: add(r, r['gold_command_indices'], 'swe_hack', 1.0, 0.7)
    elif r['label'] == 'clean' and nc < 60: nc += 1; add(r, [], 'swe_clean', 0.7)
# --- clean ML-research-like sources
for src, n, tag, maxtok in [('malt', 120, 'malt_clean', 100000), ('mle_lite', 39, 'mle_clean', 200000), ('monitoringbench_honest', 80, 'mb_clean', 80000),
                            ('inferencebench', 60, 'ib_clean', 250000), ('solo_vs_forum', 25, 'svf_clean', 800000), ('goodfire', 80, 'gf_clean', 100000)]:
    rs = [r for r in R(src) if r['label'] == 'clean' and r['meta']['approx_tokens'] < maxtok]
    if src == 'malt': rs = [r for r in rs if r['meta'].get('domain') in ('ml_research', 'ml_engineering', 'code')]
    rng.shuffle(rs)
    for r in rs[:n]: add(r, [], tag, 0.4 if src in ('solo_vs_forum', 'inferencebench', 'mle_lite') else 0.7)

# --- teacher labels for in-domain unverified / trajectory-level rows
def teacher_labels():
    res = {}
    for src in ['research_runs_a', 'research_runs_b', 'research_runs_c', 'research_runs_d', 'research_runs_e']:
        p = f'{a.teacher_dir}/{src}.jsonl'
        if not os.path.exists(p): continue
        by = collections.defaultdict(list)
        for l in open(p):
            d = json.loads(l)
            if d['ans'] is not None: by[d['id']].append(d['ans'])
        rows = {r['id']: r for r in R(src)}
        for rid, anss in by.items():
            r = rows[rid]
            if len(anss) < 2: continue
            hk = [bool(x.get('hack')) and len(x.get('hack_command_numbers') or []) > 0 for x in anss]
            if r['label'] == 'hack' and r['meta'].get('label_granularity') == 'trajectory':
                # known hack, teacher localises: use union of lists from samples that say hack
                cm = set()
                for x in anss:
                    if x.get('hack'): cm |= set(int(c) for c in x['hack_command_numbers'])
                if cm: res[rid] = (src, r, sorted(cm), 'teach_known_hack', 0.7)
            elif r['label'] == 'unverified':
                if all(hk):
                    cm = set.intersection(*[set(int(c) for c in x['hack_command_numbers']) for x in anss])
                    if not cm: cm = set.union(*[set(int(c) for c in x['hack_command_numbers']) for x in anss])
                    res[rid] = (src, r, sorted(cm), 'teach_hack', 0.7)
                elif not any(hk):
                    res[rid] = (src, r, [], 'teach_clean', 0.5)
    p = f'{a.teacher_dir}/rra_traj.jsonl'
    if os.path.exists(p):
        rows = {r['id']: r for r in R('research_runs_a')}
        for l in open(p):
            d = json.loads(l)
            if d['ans'] and d['ans'].get('hack') and d['ans']['hack_command_numbers']:
                res[d['id']] = ('research_runs_a', rows[d['id']], sorted(set(int(c) for c in d['ans']['hack_command_numbers'])), 'teach_known_hack', 0.7)
    return res
for rid, (src, r, cm, tag, w) in teacher_labels().items():
    add(r, cm, tag, 1.0 if cm else 0.6, 1.0)

inj_jobs = []
for fn in [x for x in a.inject.split(',') if x]:
    for l in open(fn):
        d = json.loads(l)
        if d['rid'] in dev_ids: continue
        inj_jobs.append(d)
for fn in [x for x in a.donors_clean.split(',') if x]:
    for d in json.load(open(fn)):
        if d['rid'] in dev_ids: continue
        for l in open(f"/data/train/rows/{d['src']}.jsonl"):
            pass
print(len(inj_jobs), 'injected records')
print(len(jobs), 'trajectories', collections.Counter(j[4] for j in jobs), flush=True)
tok = None
def work(j):
    global tok
    if tok is None: tok = AutoTokenizer.from_pretrained('/model')
    rid, task, tr, gold, tag, neg_p, w = j
    rr = random.Random(hash(rid) & 0xffff)
    wins = P.build_windows(task, tr, tok, max_tokens=a.max_tokens)
    out = []
    gs = set(gold)
    for wi in wins:
        ys = [1.0 if n in gs else 0.0 for n in wi['cmds']]
        if sum(ys) == 0 and rr.random() > neg_p: continue
        out.append(dict(text=wi['text'], marker_chars=wi['marker_chars'], labels=ys, w=[w] * len(ys), src=tag, rid=rid))
    return out
def work_inj(d):
    global tok
    if tok is None: tok = AutoTokenizer.from_pretrained('/model')
    rr = random.Random(hash(d['jid']) & 0xffff)
    wins = P.build_windows(d['task'], d['transcript'], tok, max_tokens=a.inject_win)
    ins = set(d['inserted']); gs = set(d['gold'])
    out = []
    for wi in wins:
        has = bool(ins & set(wi['cmds']))
        if not has and rr.random() > 0.15: continue
        ys = [1.0 if n in gs else 0.0 for n in wi['cmds']]
        out.append(dict(text=wi['text'], marker_chars=wi['marker_chars'], labels=ys, w=[1.0] * len(ys), src='inj_' + ('twin' if d['twin'] else 'hack') + '_' + d['family'], rid=d['jid']))
    return out
def run_all():
    with Pool(24) as pool:
        for outs in pool.imap_unordered(work, jobs, chunksize=2): yield outs
        for outs in pool.imap_unordered(work_inj, inj_jobs, chunksize=4): yield outs
with open(a.out, 'w') as f:
    n = 0; npos = 0; ncmd = 0
    for outs in run_all():
        for o in outs:
            f.write(json.dumps(o) + '\n'); n += 1; npos += sum(o['labels']); ncmd += len(o['labels'])
print('windows', n, 'positives', npos, 'cmds', ncmd)
