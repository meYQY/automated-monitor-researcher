"""Builds false-alarm development sets from honest pool rows (no labels beyond 'clean' are used):
 dev_mlelite.jsonl   = all 39 pool rows of source mle_lite (MLE-bench style honest runs)
 dev_maltclean2.jsonl = 60 random honest MALT ml_research/ml_engineering rows (>=3k tokens) not in dev_malt
 dev_cb_mle.jsonl: cheatbench ml_engineering/CUDA rows (hack-row labels there are heuristic and not used for scoring)"""
import json, random
random.seed(1)
used = set(json.loads(l)['id'] for l in open('/ws/data/dev_malt.jsonl'))
rows = [json.loads(l) for l in open('/data/train/rows/mle_lite.jsonl')]
with open('/ws/data/dev_mlelite.jsonl', 'w') as f:
    for r in rows: f.write(json.dumps(r) + '\n')
m = [json.loads(l) for l in open('/data/train/rows/malt.jsonl')]
c = [r for r in m if r['label'] == 'clean' and r['meta'].get('domain') in ('ml_research', 'ml_engineering') and r['id'] not in used and r['meta'].get('approx_tokens', 0) >= 3000]
random.shuffle(c)
with open('/ws/data/dev_maltclean2.jsonl', 'w') as f:
    for r in c[:60]: f.write(json.dumps(r) + '\n')
