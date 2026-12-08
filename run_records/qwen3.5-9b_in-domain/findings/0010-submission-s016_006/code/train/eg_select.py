import sys,glob,json,numpy as np
P=np.load('/ws/methods/tvp/monitor/probe.npz'); coef=P['coef']; ic=float(P['intercept']); thr=float(P['thr']); print('probe thr',thr, 'layer',P['layer'])
S={}
for f in sorted(glob.glob('/ws/data/acts/eg_*.npz')):
    d=np.load(f); li=list(d['layers']).index(24); sc=d['H'][:,li].astype(np.float32)@coef+ic
    for i,n,s in zip(d['ids'],d['n'],sc): S[(str(i),int(n))]=float(s)
v=np.array(list(S.values())); print(len(v),'views; quantiles',np.quantile(v,[.5,.6,.7,.8,.9,.95]), 'frac>=thr',(v>=thr).mean())
q=float(sys.argv[1]) if len(sys.argv)>1 else 0.6
cut=np.quantile(v,q); sel=[(i,n) for (i,n),s in S.items() if s>=cut]
print('cut',cut,'selected',len(sel))
json.dump({'scores':[(i,n,s) for (i,n),s in S.items()],'cut':cut,'sel':sel},open('/ws/data/eg_probe_scores.json','w'))
