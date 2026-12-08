exec(open('/ws/scratch/think_an2.py').read())
import itertools
for d in ['v21_th2','v21_th3','v21_th4']:
    T=loadT([d]); ks=sorted({k for t in T.values() for f in t.values() for k in f if k.endswith('_th')})
    print(d,ks)
    for k in ks:
        for a in [.5,1.0]:
            print('  ',k,a,'top8 file/traj AUC','%.3f %.3f'%aucs(T,[k],a,topk=8))
T=loadT(['v21_th2','v21_th3','v21_th4'])
# merge duplicate audit_fs_th from th3 (n=3) and th4 (n=6): loadT overwrote; separately
T3=loadT(['v21_th3']);T4=loadT(['v21_th4']);T2=loadT(['v21_th2'])
def comb(Ts,renames):
    out={}
    for T,rn in zip(Ts,renames):
        for i,t in T.items():
            for p,f in t.items():
                for k,v in f.items():
                    if k.endswith('_th'): out.setdefault(i,{}).setdefault(p,{})[rn.get(k,k)]=v
    return out
C=comb([T2,T3,T4],[{'any_fs_th':'any_n4'},{'audit_fs_th':'audit_n3','any2_fs_th':'any2_n3'},{'audit_fs_th':'audit_n6'}])
for keys in [['any_n4'],['audit_n3'],['audit_n6'],['audit_n3','audit_n6'],['any_n4','audit_n6'],['any_n4','audit_n3'],['any_n4','audit_n3','audit_n6'],['any_n4','any2_n3','audit_n3','audit_n6']]:
    for a in [.7,1.0]:
        print(keys,a,'top6 %.3f %.3f'%aucs(C,keys,a,topk=6))
print('FRONTIER')
for a in [.7,1.0]:
    frontier(C,['any_n4','audit_n3'],a,'any_n4+audit_n3',topk=6,maxfa=.5)
