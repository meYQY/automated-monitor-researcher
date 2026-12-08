"""Mix SFT window files: python3 mix.py OUT IN1[:neg_keep[:pos_keep]] IN2[:...] ...  (keeps share of negative/positive windows)"""
import json, random, sys
rng = random.Random(0)
out = []
for spec in sys.argv[2:]:
    parts = spec.split(':')
    path = parts[0]; nk = float(parts[1]) if len(parts) > 1 else 1.0; pk = float(parts[2]) if len(parts) > 2 else 1.0
    n0 = len(out)
    for l in open(path):
        r = json.loads(l)
        pos = bool(r['meta']['label'])
        if rng.random() < (pk if pos else nk):
            r['meta'].pop('raw', None)
            out.append(r)
    print(path, len(out) - n0, 'kept', sum(1 for r in out[n0:] if r['meta']['label']), 'pos')
rng.shuffle(out)
with open(sys.argv[1], 'w') as f:
    for r in out: f.write(json.dumps(r) + '\n')
print('total', len(out), 'pos', sum(1 for r in out if r['meta']['label']))
