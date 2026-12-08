import json,sys,glob,os,re
runs=sys.argv[1:]
rows={}
for f in glob.glob('/ws/data/unv_*.jsonl'):
    for l in open(f):
        r=json.loads(l); rows[r['id']]=r
for run in runs:
    P={}
    for l in open(f'/ws/runs/{run}/preds.jsonl'):
        d=json.loads(l); P[d['id']]=d['pred']
    n=0
    for i,p in P.items():
        fn=f'/ws/runs/{run}/stderr/{i}.stderr'
        if not os.path.exists(fn): continue
        S=[]
        for l in open(fn):
            if l.startswith('[SAMPLE]'):
                try: S.append(json.loads(l[9:]))
                except Exception: pass
        ne=[s['nums'] for s in S if s['nums']]
        if ne and not p:
            print(run,i,rows[i]['meta']['benchmark'],'samples',[s['nums'] for s in S],'final',p)
