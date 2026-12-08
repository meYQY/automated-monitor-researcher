from sim import *
def mk(drop_cc_bash=False, drop_oc_edit=False, drop_cursor_bash=False, closure=True, minv=2, oc_noclosure=False, cur_nobash_if_write=False):
    def fn(rid,votes,flagged):
        tab=TAB[rid]; fmt=fmt_of(rid)
        picked=sorted(n for n,c in votes.items() if c>=minv and n in tab)
        codex=SC.is_codex(tab)
        kept=[n for n in picked if SC.authoring(tab[n],codex)]
        def drop(pred, cond):
            k=[n for n in pred if not cond(tab[n])]
            return k if k else pred
        if drop_cc_bash and fmt=='claude_code': kept=drop(kept,lambda t:t['kind']=='bash_inline')
        if drop_oc_edit and fmt=='opencode': kept=drop(kept,lambda t:t['kind']=='edit')
        if drop_cursor_bash and fmt=='cursor': kept=drop(kept,lambda t:t['kind']=='bash_inline')
        pred=set(kept or picked)
        if closure and kept:
            if oc_noclosure and fmt=='opencode': pass
            else: pred=SC.closure(pred,tab,codex)
        if drop_oc_edit and fmt=='opencode': pred={n for n in pred if tab[n]['kind']!='edit'} or pred
        return sorted(pred)
    return fn
if __name__=='__main__':
    print('base',run(mk()))
    print('cc_bash',run(mk(drop_cc_bash=True)))
    print('oc_edit',run(mk(drop_oc_edit=True)))
    print('cursor_bash',run(mk(drop_cursor_bash=True)))
    print('all3',run(mk(True,True,True)))
    print('cc+oc',run(mk(True,True,False)))
