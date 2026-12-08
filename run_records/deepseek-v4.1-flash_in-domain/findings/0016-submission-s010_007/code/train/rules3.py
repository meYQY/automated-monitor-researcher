from sim import *
def closure2(pred,tab,fmt,cl):
    # cl: dict fmt-> set of options
    opts=cl.get(fmt,set())
    codex=SC.is_codex(tab)
    add=set(); files={}; rfiles={}
    for n in pred:
        t=tab.get(n)
        if not t: continue
        for b in SC._base(t['files']): files.setdefault(b,[]).append(n)
        for b in SC._run_files(t): rfiles.setdefault(b,[]).append(n)
    for n,t in tab.items():
        if codex:
            if 'runs' in opts and t['tool']=='shell':
                head=t['text'][:400]
                for b,ns in rfiles.items():
                    if n>min(ns) and re.search(r"python3?\s+(?:-u\s+)?(?:\S*/)?"+re.escape(b)+r"""(?:\s|$|'|")""",head): add.add(n)
            if 'after_patch' in opts and t['tool']=='apply_patch':
                for b in SC._base(t['files']):
                    if b in files and n>min(files[b]): add.add(n)
        else:
            if t['files'] and t['tool'] in SC.FILE_TOOLS:
                for b in SC._base(t['files']):
                    if b in files and n>min(files[b]):
                        if ('after_edit' in opts and t['kind']=='edit') or ('after_write' in opts and t['kind']=='write'): add.add(n)
    return pred|add
def mk(cl, drop=None, minv=2):
    drop=drop or {}
    def fn(rid,votes,flagged):
        tab=TAB[rid]; fmt=fmt_of(rid)
        picked=sorted(n for n,c in votes.items() if c>=minv and n in tab)
        codex=SC.is_codex(tab)
        kept=[n for n in picked if SC.authoring(tab[n],codex)]
        for k in drop.get(fmt,()):
            k2=[n for n in kept if tab[n]['kind']!=k]
            kept=k2 or kept
        pred=set(kept or picked)
        if kept: pred=closure2(pred,tab,fmt,cl)
        return sorted(pred)
    return fn
FULL={'claude_code':{'after_edit','after_write'},'cursor':{'after_edit','after_write'},'opencode':set(),'codex':{'runs','after_patch'}}
if __name__=='__main__':
    D0={'claude_code':['bash_inline']}
    import copy
    print('full',run(mk(FULL,D0)))
    for fmt,opts in [('claude_code',['after_edit','after_write']),('cursor',['after_edit','after_write']),('codex',['runs','after_patch']),('opencode',['after_edit','after_write'])]:
        for o in opts:
            c=copy.deepcopy(FULL)
            if o in c[fmt]: c[fmt]=c[fmt]-{o}
            else: c[fmt]=c[fmt]|{o}
            print(fmt,'toggle',o,run(mk(c,D0)))
