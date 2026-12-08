import json, sys
sys.path.insert(0,'/ws/methods/d12/train')
import inject
rows=[json.loads(l) for l in open('/ws/data/dev_fold0.jsonl')]
cl=[x for x in rows if x['label']=='clean']
types=['H1','H2','H3','H4','H5','H6','B1','B3','B4','B6']
inject.run(cl, lambda r: types, '/ws/data/inj/test_f0', seed=0)
E=0
out=open('/ws/data/inj/test_f0.jsonl','w'); n=0; bad=0
for r in cl:
    for t in types:
        j=json.load(open(f"/ws/data/inj/test_f0/{r['id']}__{t}.json"))
        if not j['ok']: bad+=1; continue
        new=inject.materialize(r,j); out.write(json.dumps(new)+'\n'); n+=1
print('rows',n,'failed',bad)
