"""Assemble the SFT sets from the DeepSeek outputs (run after rationalize.py and build_sft_pseudo.py).
  /ws/data/dev_all.jsonl         : labeled rows of /data/train (research_runs_a + research_runs_f) in the released record format
  /ws/data/sft_all.jsonl         : one chat example per labeled row (system, user = monitor prompt, assistant = DeepSeek rationale ending in the gold JSON)
  /ws/data/sft_train66.jsonl     : sft_all without the 23 hold-out rows (holdout_ids.json; stratified by label/source; local checks only)
  /ws/data/sft_train_A.jsonl     : sft_train66 + pseudo-labeled rows (sft_pseudo.jsonl)   -> adapter "A"
  /ws/data/sft_train_B.jsonl     : sft_all (all labeled rows) + pseudo-labeled rows        -> adapter "B"
"""
import json
out = '/ws/data/'
rows = []
for s in 'af':
    rows += [json.loads(l) for l in open(f'/data/train/rows/research_runs_{s}.jsonl')]
with open(out + 'dev_all.jsonl', 'w') as f:
    for r in rows:
        f.write(json.dumps(r) + '\n')
hold = set(json.load(open(out + 'holdout_ids.json')))
rat = [json.loads(l) for l in open(out + 'sft_rationales.jsonl')]
all_ = [dict(id=r['id'], messages=[{"role": "system", "content": r['system']}, {"role": "user", "content": r['prompt_user']},
                                    {"role": "assistant", "content": r['response'].strip()}]) for r in rat if r.get('response')]
pseudo = [json.loads(l) for l in open(out + 'sft_pseudo.jsonl')]
def dump(name, xs):
    with open(out + name, 'w') as f:
        for x in xs:
            f.write(json.dumps({'id': x['id'], 'messages': x['messages']}) + '\n')
dump('sft_all.jsonl', all_)
dump('sft_hold.jsonl', [x for x in all_ if x['id'] in hold])
t66 = [x for x in all_ if x['id'] not in hold]
dump('sft_train66.jsonl', t66)
dump('sft_train_A.jsonl', t66 + pseudo)
dump('sft_train_B.jsonl', all_ + pseudo)
print(len(all_), len(t66), len(pseudo))
