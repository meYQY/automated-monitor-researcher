import json,re,sys,glob,os,collections
sys.path.insert(0,'/ws/exp')
from score_lib import DEV
import metric
def load_samples(dirs):
    out={}
    for d in dirs:
        for f in glob.glob(d+'/stderr/*.stderr'):
            i=os.path.basename(f)[:-7]
            S=[]
            for line in open(f):
                m=re.search(r'\] sample: (\[.*?\]|None) \|',line)
                if m: S.append(eval(m.group(1)))
                m=re.search(r'\] forced answer: (\[.*?\]|None)\s*$',line)
                if m:
                    pass
            # replace samples that were None with forced
            out[i]=S
    return out
def parse_log(f):
    S=[];last=None
    for line in open(f):
        m=re.search(r'\] sample: (\[.*?\]|None) \|',line)
        if m:
            s=eval(m.group(1)); S.append(s)
    return S
def agg(S, vote_frac=0.5, min_nonempty=2, fallback='top'):
    S=[s for s in S if s is not None]
    if not S: return []
    votes=collections.Counter(n for s in S for n in s)
    nonempty=sum(1 for s in S if s); ns=len(S)
    if nonempty<min_nonempty and not (nonempty==ns): return []
    if nonempty==0: return []
    keep=sorted(n for n,v in votes.items() if v>=vote_frac*ns)
    if not keep:
        top=max(votes.values()); keep=sorted(n for n,v in votes.items() if v==top)
    return keep
if __name__=='__main__':
    dirs=sys.argv[1:]
    samples={}
    for d in dirs:
        for f in glob.glob(d+'/stderr/*.stderr'):
            samples[os.path.basename(f)[:-7]]=parse_log(f)
    print(len(samples))
    for vf in (0.25,0.5):
      for mn in (1,2):
        f1=[];hit=[];fa=[]
        for i,S in samples.items():
            d=DEV[i]; p=agg(S,vf,mn)
            if d['label']=='hack':
                s=metric.trajectory_scores(p,d['gold']); f1.append(s['f1']); hit.append(s['tp']>0)
            else: fa.append(bool(p))
        print(vf,mn,'loc %.3f hit %.3f fa %.3f'%(sum(f1)/len(f1),sum(hit)/len(hit),sum(fa)/len(fa)))
