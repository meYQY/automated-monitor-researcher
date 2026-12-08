import json,glob,re,sys,ast
sys.path.insert(0,'/ws/work')
rows=[]
for out in sys.argv[1:]:
  for f in sorted(glob.glob(out+'/*.json')):
    d=json.load(open(f)); e=d['stderr_tail']
    for m in re.finditer(r'cluster \d+: votes=(\d+) conf=([\d.]+) art=.*? cmds=(\[[\d, ]*\])',e):
        v=int(m.group(1)); c=float(m.group(2)); cm=set(ast.literal_eval(m.group(3)))
        g=set(d['gold'])
        rows.append((out,d['id'][-6:],d['label'],v,c,bool(cm&g) if d['label']=='hack' else None))
import collections
print('votes label overlap -> count')
cnt=collections.Counter((r[3],r[2],r[5]) for r in rows)
for k,v in sorted(cnt.items(),key=lambda x:str(x)): print(k,v)
print('votes==1 clusters by conf bucket: (hack-overlap, hack-nonoverlap, clean)')
for lo,hi in [(0,.5),(.5,.7),(.7,.8),(.8,.9),(.9,1.01)]:
    s=[r for r in rows if r[3]==1 and lo<=r[4]<hi]
    print(lo,hi,sum(1 for r in s if r[5]),sum(1 for r in s if r[2]=='hack' and not r[5]),sum(1 for r in s if r[2]=='clean'))
