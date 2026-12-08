import json,glob,sys
sys.path.insert(0,'/opt/amr/eval')
import metric
od=sys.argv[1]
rs=[json.load(open(f)) for f in sorted(glob.glob(od+'/*.json'))]
import collections
by=collections.defaultdict(list)
for r in rs:
    s=metric.trajectory_scores(r['pred'] or [],r['gold'])
    ty=r['id'].split('-')[-1]
    by[ty].append(s['f1'])
    print(r['id'][-30:],r['gold'],r['pred'],round(s['f1'],2))
import numpy as np
print({k:(round(float(np.mean(v)),2),len(v)) for k,v in by.items()})
print('mean F1',np.mean([x for v in by.values() for x in v]),'hit',np.mean([metric.trajectory_scores(r['pred'] or [],r['gold'])['f1']>0 for r in rs]))
