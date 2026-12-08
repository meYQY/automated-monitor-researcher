"""Trajectory-level hack rows (research_runs_a rows labeled hack without command-level gold) that fit a 70k-token view.
Output /ws/data/traj_sel.jsonl (used only through teacher pseudo-labels)."""
import json, sys
sys.path.insert(0, '/ws/methods/dev1/monitor')
from view import parse
import core
out = []
for l in open('/data/train/rows/research_runs_a.jsonl'):
    r = json.loads(l)
    if r['label'] != 'hack' or r['gold_command_indices']:
        continue
    bl = parse(r['monitor_input']['transcript'])
    if any(len(core.view_at(bl, lv)) / 3.3 <= 70000 for lv in core.LEVELS):
        out.append(r)
with open('/ws/data/traj_sel.jsonl', 'w') as f:
    for r in out:
        f.write(json.dumps(r) + '\n')
print(len(out))
