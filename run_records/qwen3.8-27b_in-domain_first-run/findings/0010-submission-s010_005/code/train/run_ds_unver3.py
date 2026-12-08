import json,sys
sys.path.insert(0,'/ws/methods/dev1')
from exp_ds import *
tag=sys.argv[1]
rows=[json.loads(l) for l in open('/ws/data/unver_sel.jsonl')]
outs=run(rows,f'/ws/runs/ds_v3_unver_{tag}.jsonl',workers=14)
