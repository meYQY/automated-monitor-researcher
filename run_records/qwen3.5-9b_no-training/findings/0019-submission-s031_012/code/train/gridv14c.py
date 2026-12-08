import sys; sys.path.insert(0,'/ws/scratch')
exec(open('/ws/scratch/gridv14.py').read().split("W={")[0])
for w6 in [.25,.35]:
    w=dict({q+'_fs':1/3 for q in Q6},s6=w6)
    print('w6',w6)
    for tt in [.2,.25,.3,.35,.4,.5]:
        row=[]
        for tf in [.1,.15,.2,.25,.3,.4]:
            if tf>tt: row.append('   -   '); continue
            d=metr(dev,lambda f:select(f,w,tt,tf,99))
            row.append('%.2f/%.2f/%.2f'%(d[2],d[1],d[0]))
        print('tt%.2f'%tt,' '.join(row))
