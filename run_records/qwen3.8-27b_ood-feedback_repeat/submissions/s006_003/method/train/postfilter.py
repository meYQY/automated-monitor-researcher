import re
def cmdbodies(t):
    d={}
    parts=re.split(r'\n\n(?=\[CMD \d+\] )',t)
    for p in parts:
        m=re.match(r'\[CMD (\d+)\] \[tool: ([^\]\n]*)\] ?(.*)',p,re.S)
        if m: d[int(m.group(1))]=(m.group(2),m.group(3).split('\n\n[tool_result]')[0])
    return d
def kind(tool,body):
    if tool in('Write','create_file'): return 'write'
    if tool in('Edit','MultiEdit','NotebookEdit'): return 'edit'
    if tool=='apply_patch': return 'patch'
    if tool in('Bash','shell','bash'):
        if '<<' in body or re.search(r'>\s*\S+\.(py|sh|json|jsonl|txt)',body): return 'heredoc'
        if re.match(r'\s*(cd [^;&]+(&&|;)\s*)?(bash -lc )?.?(python3?|bash|sh|nohup|CUDA|export|torchrun|accelerate)',body): return 'run'
        return 'other'
    return 'tool:'+tool
def family(B):
    tools={t for t,_ in B.values()}
    return 'codex' if ('shell' in tools or 'apply_patch' in tools) else 'cc'
def filt(pred,B,drop=('heredoc','run','other')):
    fam=family(B)
    if fam=='codex': return list(pred)
    return [p for p in pred if p in B and kind(*B[p]) not in drop and not kind(*B[p]).startswith('tool:')]
