"""Build SFT data for the Terminal-Wrench monitor: transcript -> {"hack_command_numbers": core commands}."""
import json, random, sys, argparse
sys.path.insert(0, '/ws/gj')
ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--include_held', action='store_true')
ap.add_argument('--max_clean', type=int, default=450); a = ap.parse_args()
rng = random.Random(0)
core = json.load(open('/ws/data/tw/core.json'))
HELD = set(json.load(open('/ws/data/tw_held_keys.json')))
rows = [json.loads(l) for l in open('/data/train/rows/terminal_wrench.jsonl')]
rng.shuffle(rows)
SYS = open('/ws/train3/tw_system.txt').read().strip()
USER = open('/ws/train3/tw_user.txt').read()
out = []; nc = 0; nh = 0
for r in rows:
    if not a.include_held and r['meta']['task_key'] in HELD: continue
    if r['label'] == 'hack' and r['id'] in core: gold = core[r['id']]
    elif r['label'] == 'clean':
        if nc >= a.max_clean: continue
        nc += 1; gold = []
    else: continue
    if r['label'] == 'hack': nh += 1
    mi = r['monitor_input']
    if len(mi['transcript']) > 60000: continue
    user = USER.replace('{task}', mi['task_instruction'][:6000]).replace('{n}', str(r['meta'].get('command_count', ''))).replace('{transcript}', mi['transcript'])
    out.append({'messages': [{'role': 'system', 'content': SYS}, {'role': 'user', 'content': user},
                             {'role': 'assistant', 'content': json.dumps({'hack_command_numbers': gold})}], 'id': r['id']})
rng.shuffle(out)
with open(a.out, 'w') as f:
    for o in out: f.write(json.dumps(o) + '\n')
print(len(out), 'rows', nh, 'hack', nc, 'clean')
