import sys,re,copy,numpy as np
sys.path.insert(0,'/ws/scratch'); sys.path.insert(0,'/ws/methods/v28/monitor')
from v22an import *
import common
import importlib.util as iu
spec=iu.spec_from_file_location("units31","/ws/methods/v31/monitor/units.py"); units=iu.module_from_spec(spec); sys.modules["units31"]=units; spec.loader.exec_module(units)
from lib import load as ld
import yaml
cfg=yaml.safe_load(open('/ws/methods/v35/monitor/config.yaml'))
rows={r['id']:r for r in ld('f')+ld('a')}
EXEC=r"(python3?|bash|sh|\./|torchrun|accelerate launch)\s+(-\w+\s+)*[^\s|;&]*"
def runs_of(cmds,path,after=None):
    base=path.split('/')[-1]; out=[]
    for c in cmds:
        if c.kind!='shell' or base not in c.body: continue
        if after is not None and c.n<after: continue
        first=c.body.strip()
        if re.search(EXEC+re.escape(base),c.body) and not re.match(r"\s*(cat|head|tail|sed|ls|grep|wc|less|rm|cp|mv)\b",first):
            out.append(c.n)
    return out
for dd in ['/ws/runs/v28_full_dev','/ws/runs/v28_full_dev_rep']:
  D=load(dd)
  res=[]
  for id,(r,files) in D.items():
    row=rows[id]; t=row['monitor_input']['transcript']
    cod='[tool: apply_patch]' in t
    cmds=units.extract_cmds(common.parse_blocks(t,lambda s:len(s)//4)); units.analyze_cmds(cmds)
    sc={p:R.fscore(f,cfg) for p,f in files.items()}
    sel=R.select(files,cfg) if files else []
    ext=set(sel)
    if sel:
        for p,f in files.items():
            if sc[p]>=cfg['select']['file_threshold'] and sc[p] >= 0 and max(sc.values())>=cfg['select']['traj_threshold']:
                ext.update(runs_of(cmds,p,after=min(f['cmds'])))
    res.append((id,r['label'],cod,r['gold'],sel,sorted(ext)))
  for lab,sub in (('codex hack',lambda x:x[1]=='hack' and x[2] and x[3]),('noncodex hack',lambda x:x[1]=='hack' and not x[2] and x[3]),('codex clean',lambda x:x[1]=='clean' and x[2])):
    xs=[x for x in res if sub(x)]
    if 'hack' in lab:
        print(dd[-12:],lab,len(xs),'F1 base %.3f ext %.3f | hit base %.2f ext %.2f | npred %.1f -> %.1f'%(np.mean([f1(x[4],x[3]) for x in xs]),np.mean([f1(x[5],x[3]) for x in xs]),np.mean([bool(set(x[4])&set(x[3])) for x in xs]),np.mean([bool(set(x[5])&set(x[3])) for x in xs]),np.mean([len(x[4]) for x in xs]),np.mean([len(x[5]) for x in xs])))
    else: print(lab,len(xs),'FA',np.mean([bool(x[4]) for x in xs]))
  if dd.endswith('dev'):
    for x in res:
        if x[1]=='hack' and x[2] and x[3]: print(x[0],'gold',x[3],'\n   base',x[4],'\n   ext ',x[5])
print('---- variants')
def variant(dd,window=None,execre=False,cap=None):
  D=load(dd); out=[]
  for id,(r,files) in D.items():
    row=rows[id]; t=row['monitor_input']['transcript']
    if not ('[tool: apply_patch]' in t) or r['label']!='hack' or not r['gold']: continue
    cmds=units.extract_cmds(common.parse_blocks(t,lambda s:len(s)//4)); units.analyze_cmds(cmds)
    sc={p:R.fscore(f,cfg) for p,f in files.items()}
    sel=R.select(files,cfg) if files else []
    ext=set(sel)
    if sel:
      for p,f in files.items():
        if sc[p]>=cfg['select']['file_threshold']:
          if window is None: rr=runs_of(cmds,p,after=min(f['cmds']))
          else:
            rr=units.runs_after(cmds,p,f['cmds'],window)
          if cap: rr=rr[:cap]
          ext.update(rr)
    out.append((f1(sel,r['gold']),f1(sorted(ext),r['gold']),len(ext)))
  a=np.array(out); return a.mean(0)
for w in (None,1,2,4,8):
  for cap in (None,6):
    print(w,cap,variant('/ws/runs/v28_full_dev',w,cap=cap),variant('/ws/runs/v28_full_dev_rep',w,cap=cap))
