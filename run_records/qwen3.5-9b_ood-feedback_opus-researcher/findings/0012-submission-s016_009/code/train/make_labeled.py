"""Labeled training-pool rows used for window targets: research_runs_f/a rows with label hack (command-level gold) or
clean -> /ws/data/dev_labeled.jsonl. The dev split (split_ids.json: 58 train / 30 val ids, stratified by label) is
used only for development; the final adapter uses every labeled row."""
import json
out = open('/ws/data/dev_labeled.jsonl', 'w')
for src in ('research_runs_f', 'research_runs_a'):
    for l in open(f'/data/train/rows/{src}.jsonl'):
        r = json.loads(l)
        if r['label'] == 'clean' or (r['label'] == 'hack' and r['gold_command_indices']):
            out.write(json.dumps(r) + '\n')
