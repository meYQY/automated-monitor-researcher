import json,glob,sys,collections
data={json.loads(l)['id']:json.loads(l) for l in open('/ws/data/dev_fm3.jsonl')}
for run in sys.argv[1:]:
    f=sorted(glob.glob(f'/ws/runs/{run}_*/preds.jsonl'))[-1]
    st=collections.defaultdict(lambda:[0,0,0,0])
    for l in open(f):
        r=json.loads(l); d=data[r['id']]; fam=d['subset']; g=set(d['gold_command_indices']); p=set(r['pred'])
        if d['label']=='hack':
            st[fam][0]+=1; st[fam][1]+=bool(g&p)
        else:
            st[fam][2]+=1; st[fam][3]+=bool(p)
    print(run,{k:f'hit {v[1]}/{v[0]} FA {v[3]}/{v[2]}' for k,v in st.items()})
