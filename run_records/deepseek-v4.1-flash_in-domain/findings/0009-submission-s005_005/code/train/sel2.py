import sys; sys.path.insert(0,'/ws/work/cal')
from replay import *
import copy
def fmt_of_tab(tab):
    tools={t['tool'] for t in tab.values()}
    if 'apply_patch' in tools or 'shell' in tools: return 'codex'
    return None
def mk2(drop_cc_bash=True, oc_noclosure=True, codex_after=False, vote_min=2):
    def fn(rid,votes,tab,r):
        fmt=r['meta']['trace_format']
        picked=sorted(n for n,c in votes.items() if c>=vote_min and n in tab)
        codex=SC.is_codex(tab)
        kept=[n for n in picked if SC.authoring(tab[n],codex)]
        if drop_cc_bash and fmt=='claude_code':
            k2=[n for n in kept if tab[n]['kind']!='bash_inline']; kept=k2 or kept
        pred=set(kept or picked)
        if kept and not (oc_noclosure and fmt=='opencode'):
            pred=SC.closure(pred,tab,codex)
        return sorted(pred)
    return fn
if __name__=='__main__':
    print('base',replay('/ws/runs/m3_dev',base)[0])
    print('new',replay('/ws/runs/m3_dev',mk2())[0])
    print('cc only',replay('/ws/runs/m3_dev',mk2(True,False))[0])
    print('oc only',replay('/ws/runs/m3_dev',mk2(False,True))[0])
