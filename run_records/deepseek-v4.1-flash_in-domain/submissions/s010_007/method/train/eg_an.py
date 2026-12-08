import sys,re,json,glob,os,collections
sys.path.insert(0,'/ws/work')
from load import load
rows={r['id']:r for r in load(['e','g'])}
def parse(path):
    txt=open(path).read()
    ans=[]
    for m in re.finditer(r'ANSWER\[(\d+)\]: (.*)\n',txt):
        ans.append(m.group(2))
    return ans,txt
out=[]
for p in sorted(glob.glob('/ws/runs/m6d_eg/*.json')):
    rid=os.path.basename(p)[:-5]; r=json.load(open(p)); row=rows[rid]
    ans,txt=parse(p[:-5]+'.stderr')
    out.append((rid,row['meta']['benchmark'],row['meta']['trace_format'],r['pred'],ans,r['transcript_tokens'],r['seconds']))
print(len(out))
c=collections.Counter((o[1],bool(o[3])) for o in out)
for b in sorted({o[1] for o in out}): print(b,'flagged',c[(b,True)],'empty',c[(b,False)])
import pickle; pickle.dump(out,open('/ws/work/eg_out.pkl','wb'))
