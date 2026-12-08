from replay6 import *
import re
def mkv(variant):
    def s(rid,votes,tab,r):
        fmt=SC.detect_format(tab,r['monitor_input']['transcript'])
        picked=sorted(n for n,c in votes.items() if c>=2 and n in tab)
        if variant=='pref':
            core=[n for n in picked if tab[n]['kind'] in ('write','edit','patch','shell_inline','bash_inline')]
            if core:
                # restrict votes to non-bash_run
                v2={n:c for n,c in votes.items() if n in tab and tab[n]['kind']!='bash_run'}
                return SC.select(v2,tab,2,True,fmt,generic=True)
        return SC.select(votes,tab,2,True,fmt,generic=True)
    return s
for d in ['m11g_dev','m5g_dev','m6_dev']:
    print(d,'hsel',replay('/ws/runs/'+d,lambda rid,v,t,r:SC.select(v,t,2,True,SC.detect_format(t,r['monitor_input']['transcript']),generic=True))[0])
    print(d,'pref',replay('/ws/runs/'+d,mkv('pref'))[0])
    print(d,'ptb ',replay('/ws/runs/'+d,lambda rid,v,t,r:SC.select(v,t,2,True,SC.detect_format(t,r['monitor_input']['transcript']),generic=False))[0])
