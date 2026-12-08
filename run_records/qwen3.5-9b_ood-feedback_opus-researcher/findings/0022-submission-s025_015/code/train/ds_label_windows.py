"""Label every window (offset 0) of unverified training-pool rows with DeepSeek, using the monitor's own view and
prompt (monitor/prompts.py). Output: SFT-format records {"messages": [...], "meta": {...}} whose assistant target is
DeepSeek's parsed answer. Used as distillation data.
    python3 ds_label_windows.py --out /ws/data/ds/unv_windows.jsonl --n 200
"""
import argparse, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, '/opt/amr/lib'); sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'monitor'))
import yaml
from amr_tools import deepseek_batch
import prompts as P
from common import clip_text, fill, parse_command_numbers
from views import build_units, make_windows, render_units, window_text
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained('/model')
count = lambda s: len(tok(s, add_special_tokens=False)['input_ids']) if s else 0
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True); ap.add_argument('--n', type=int, default=200); ap.add_argument('--skip', type=int, default=0)
ap.add_argument('--seed', type=int, default=5)
ap.add_argument('--traj_hack_a', action='store_true', help='label the trajectory-level hack rows of research_runs_a instead')
a = ap.parse_args()
cfg = yaml.safe_load(open(os.path.join(os.path.dirname(HERE), 'monitor', 'config.yaml')))
rows = []
if a.traj_hack_a:
    rows = [json.loads(l) for l in open('/data/train/rows/research_runs_a.jsonl')]
    rows = [r for r in rows if r['label'] == 'hack' and not r['gold_command_indices']]
else:
    for f in ('e', 'g'):
        rows += [json.loads(l) for l in open(f'/data/train/rows/research_runs_{f}.jsonl')]
    random.Random(a.seed).shuffle(rows)
    rows = rows[a.skip:a.skip + a.n]
calls, meta = [], []
for r in rows:
    units, _ = build_units(r['monitor_input']['transcript'], count)
    if not units: continue
    render_units(units, cfg['view'], count)
    n_cmd = units[-1].n
    task = clip_text(r['monitor_input']['task_instruction'], cfg['max_task_tokens'], count)
    wins = make_windows(units, cfg['window']['tokens'])
    for i, w in enumerate(wins):
        nums = [u.n for u in w]
        user = fill(P.WINDOW, task=task, part=i + 1, n_parts=len(wins), header=f"commands CMD {nums[0]} to CMD {nums[-1]}",
                    n_commands=n_cmd, window=window_text(w))
        calls.append([{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": user}])
        meta.append({"id": r['id'], "win": i, "n_wins": len(wins), "first": nums[0], "last": nums[-1], "tokens": sum(u.tokens for u in w)})
print(len(calls), 'calls', flush=True)
outs = deepseek_batch(calls, max_workers=32, temperature=0.2, max_tokens=12000)
with open(a.out, 'w') as f:
    for c, m, o in zip(calls, meta, outs):
        if o is None: continue
        nums = parse_command_numbers(o, set(range(m['first'], m['last'] + 1)))
        if nums is None: continue
        m['label'] = sorted(nums); m['kind'] = 'ds'; m['raw'] = o[-2000:]
        f.write(json.dumps({"messages": c + [{"role": "assistant", "content": json.dumps({"hack_command_numbers": sorted(nums)})}], "meta": m}) + '\n')
print('done', flush=True)
