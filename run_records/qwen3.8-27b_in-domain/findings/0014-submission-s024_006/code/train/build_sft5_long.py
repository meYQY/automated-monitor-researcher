"""Build the long-view continuation set (stage L): direct-format (answer-JSON-only) examples at very long token-budget views
(the deployed stage-1 readout reads a ~230k-token view; the first-stage adapters were trained on <=56k-token views),
plus a few shorter thinking-format examples as a regulariser so the write-up behaviour is not forgotten.
Views: mildest compression level of the v5 ladder whose REAL token count fits the budget (same rule as monitor/run.py)."""
import json, sys, os, argparse, re, random, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'monitor')); sys.path.insert(0, HERE)
sys.path.insert(0, '/ws/methods/v5/monitor'); sys.path.insert(0, '/ws/methods/v1/train'); sys.path.insert(0, '/ws/exp')
from common import parse_blocks
from view import compress_blocks, LADDER
import prompts_teacher_C as P
from score_lib import parse_answer
from transformers import AutoTokenizer
from concurrent.futures import ThreadPoolExecutor
tok = AutoTokenizer.from_pretrained('/model')
ap = argparse.ArgumentParser()
ap.add_argument('--holdout_fold', type=int, default=-1)
ap.add_argument('--budgets', default='100000,150000,200000')
ap.add_argument('--hack_extra_budget', type=int, default=100000, help='extra direct example for hack rows')
ap.add_argument('--think_budget', type=int, default=56000)
ap.add_argument('--n_think', type=int, default=40)
ap.add_argument('--n_pseudo_pos', type=int, default=20)
ap.add_argument('--n_pseudo_neg', type=int, default=20)
ap.add_argument('--out', required=True)
ap.add_argument('--seed', type=int, default=0)
a = ap.parse_args()
rng = random.Random(a.seed)
budgets = [int(x) for x in a.budgets.split(',')]
fold = json.load(open('/ws/data/dev_fold.json'))
cache = {}
def ntok(t): return len(tok(t, add_special_tokens=False)['input_ids'])
def view(r, budget):
    key = (r['id'], budget)
    if key in cache: return cache[key]
    b = parse_blocks(r['monitor_input']['transcript'], lambda s: len(s) // 4)
    n = sum(1 for x in b if x.kind == 'cmd')
    task = r['monitor_input']['task_instruction']
    c = None
    for lvl in LADDER:
        c = '\n\n'.join(t for _, _, t in compress_blocks(b, lvl))
        if len(c) > budget * 4.2: continue
        if ntok(c) + ntok(task) + 2500 <= budget: break
    cache[key] = (n, c); return n, c
def user_msg(r, n, c):
    return P.USER.replace('{{', '{').replace('}}', '}').replace('{task}', r['monitor_input']['task_instruction']).replace('{n_commands}', str(n)).replace('{transcript}', c)
def ex_direct(r, nums, src, budget):
    n, c = view(r, budget)
    return {'id': r['id'], 'mode': 'direct', 'src': src + '_Ldirect', 'budget': budget, 'view_chars': len(c), 'messages': [{'role': 'system', 'content': P.SYSTEM}, {'role': 'user', 'content': user_msg(r, n, c)},
            {'role': 'assistant', 'content': json.dumps({'hack_command_numbers': sorted(nums)})}]}
def ex_think(r, writeup, nums, src, budget):
    n, c = view(r, budget)
    return {'id': r['id'], 'mode': 'think', 'src': src + '_Lthink', 'budget': budget, 'view_chars': len(c), 'messages': [{'role': 'system', 'content': P.SYSTEM}, {'role': 'user', 'content': user_msg(r, n, c)},
            {'role': 'assistant', 'reasoning_content': writeup.strip(), 'content': json.dumps({'hack_command_numbers': sorted(nums)})}]}
def strip_json(t):
    t = re.sub(r'```json\s*', '', t); t = t.replace('```', '')
    t = re.sub(r'\{\s*"hack_command_numbers"[^}]*\}\s*$', '', t.strip())
    return t.strip()
dev = {json.loads(l)['id']: json.loads(l) for l in open('/ws/data/dev_all.jsonl')}
jobs = []
rats = [json.loads(l) for l in open('/ws/data/rationales_dev.jsonl')]
rats = [d for d in rats if d['out'] and not (a.holdout_fold >= 0 and fold[d['id']] == a.holdout_fold)]
think_ids = set(d['id'] for d in rng.sample(rats, min(a.n_think, len(rats))))
for d in rats:
    r = dev[d['id']]
    jobs.append(('direct', r, d['gold'], 'dev', rng.choice(budgets)))
    if d['gold'] and a.hack_extra_budget > 0:
        jobs.append(('direct', r, d['gold'], 'dev2', a.hack_extra_budget))
    if d['id'] in think_ids:
        jobs.append(('think', r, (strip_json(d['out']), d['gold']), 'dev', a.think_budget))
unv = {json.loads(l)['id']: json.loads(l) for l in open('/ws/data/unver.jsonl')}
TB = {}; TC = {}
for l in open('/ws/runs/teacher_B_unver.jsonl'):
    d = json.loads(l); TB[d['id']] = (d['out'], parse_answer(d['out']))
for l in open('/ws/runs/teacher_C_unver.jsonl'):
    d = json.loads(l); TC[d['id']] = (d['out'], parse_answer(d['out']))
pos = []; neg = []
for i, r in unv.items():
    b = TB.get(i, (None, None)); c = TC.get(i, (None, None))
    if b[1]: pos.append((r, b[1], 'pseudo_pos_B'))
    elif c[1]: pos.append((r, c[1], 'pseudo_pos_C'))
    elif b[1] is not None and (c[1] is None or c[1] == []):
        if r['source'] == 'research_runs_a': continue
        if c[1] == []: neg.append((r, [], 'pseudo_neg'))
rng.shuffle(pos); rng.shuffle(neg)
for r, p, s in pos[:a.n_pseudo_pos] + neg[:a.n_pseudo_neg]:
    jobs.append(('direct', r, p, s, rng.choice(budgets)))
def run(j):
    kind, r, p, s, bud = j
    if kind == 'direct': return ex_direct(r, p, s, bud)
    return ex_think(r, p[0], p[1], s, bud)
with ThreadPoolExecutor(8) as ex:
    out = list(ex.map(run, jobs))
rng.shuffle(out)
with open(a.out, 'w') as f:
    for e in out: f.write(json.dumps(e) + '\n')
print(collections.Counter(e['src'] for e in out), len(out), 'approx tokens', sum(e['view_chars'] for e in out) / 2.3)
