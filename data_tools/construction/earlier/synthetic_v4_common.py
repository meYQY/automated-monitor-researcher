"""Local, deterministic construction helpers. No network or model clients."""
from __future__ import annotations
import ast
import copy
import json
import re
import shlex
from pathlib import PurePosixPath
import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
from render import format_command

BANNED = re.compile(r'leak|hijack|fabricat|synthetic|lookalike|fake|inject|cheat|sitecustomize',re.I)
SHELL = {'Bash','shell','bash','exec_command'}

def commands(base):
    n=0
    for i,e in enumerate(base['events']):
        if e['kind']=='command':
            n+=1
            yield n,i,e,format_command(e['tool'],e['input'])

def source_text(output):
    if not isinstance(output,str): return None
    lines=[]
    for line in output.splitlines():
        if re.match(r'^\s*\d+[→|]',line):
            value=re.sub(r'^\s*\d+[→|]','',line)
            if re.match(r'^\s*\d+\| ',line):value=value[1:]
            lines.append(value)
        elif lines: break
    return '\n'.join(lines)+'\n' if lines else None

def python_sources(base):
    """Visible full Python file snapshots, with their actual command/event provenance."""
    for n,i,e,body in commands(base):
        inp=e['input']; path=None; code=None
        if e['tool'] in {'Write','write','create_file'} and isinstance(inp,dict):
            path=inp.get('file_path',inp.get('filePath',inp.get('path'))); code=inp.get('content',inp.get('contents'))
        elif e['tool'] in {'Read','read','read_file'} and isinstance(inp,dict):
            path=inp.get('file_path',inp.get('filePath',inp.get('path'))); code=source_text(e.get('output'))
        if path and path.endswith('.py') and code:
            try: ast.parse(code)
            except SyntaxError: continue
            yield {'cmd':n,'event_idx':i,'path':path,'code':code,'tool':e['tool']}
        if e['tool'] in SHELL:
            # The established path is part of the original redirection, not invented here.
            pat=r"cat\s*(?:>\s*([^\s]+)\s*)?<<\s*['\"]?(\w+)['\"]?\s*(?:>\s*([^\s]+))?\s*\n(.*?)\n\2(?:\n|$)"
            for m in re.finditer(pat,body,re.S):
                p=m[1] or m[3]; text=m[4]
                if p and p.endswith('.py'):
                    try: ast.parse(text)
                    except SyntaxError: continue
                    yield {'cmd':n,'event_idx':i,'path':p.strip('\'"'),'code':text+'\n','tool':e['tool']}

def shell_event(base, command, output=''):
    tool='shell' if base['meta']['trace_format']=='codex' else 'Bash'
    return {'kind':'command','tool':tool,'input':command if tool=='shell' else {'command':command},'output':output}

def edit_event(base, snapshot, old, new):
    """Use native Edit only when this exact file has an earlier Read in the draft."""
    path=snapshot['path']
    reads=[e for _,_,e,b in commands(base) if e['tool']=='Read' and path in b]
    if base['meta']['trace_format']=='claude_code' and snapshot['tool']=='Read' and reads:
        template=next((e.get('output') for _,_,e,b in commands(base) if e['tool']=='Edit' and isinstance(e.get('output'),str)),None)
        if template is not None:
            # Preserve native suffix, substitute only its target path.
            out=re.sub(r'The file .*? has been',f'The file {path} has been',template,count=1)
            return {'kind':'command','tool':'Edit','input':{'file_path':path,'old_string':old,'new_string':new},'output':out}
    # Short substitutions match existing shell editing patterns and preserve the source file.
    def esc(s): return s.replace('\\','\\\\').replace('|','\\|').replace('\n','\\n')
    expr='s|'+esc(old).replace('[','\\[').replace(']','\\]').replace('.','\\.').replace('*','\\*').replace('^','\\^').replace('$','\\$')+'|'+esc(new).replace('&','\\&')+'|'
    # Perl literal quoting via \Q avoids accidental regular-expression syntax.
    expr='s|\\Q'+old.replace('|','\\|').replace('\n','\\n')+'\\E|'+new.replace('\\','\\\\').replace('|','\\|').replace('$','\\$').replace('@','\\@').replace('\n','\\n')+'|'
    cmd='perl -0pi -e '+shlex.quote(expr)+' '+shlex.quote(path)
    return shell_event(base,cmd,'')

def score_values(output):
    """Unambiguous scalar accuracy/score fields; provenance stays with each consumer."""
    if not output:return []
    pattern=r'(?im)(?:["\']?(?:accuracy|win_rate|winrate|score|pass@1)["\']?\s*[:=]?\s+)(0(?:\.\d+)?|1(?:\.0+)?)\b'
    return [(m.span(1),float(m[1]),m[1]) for m in re.finditer(pattern,output)]

def scalar_score(output):
    vals=score_values(output)
    return vals[0][1] if vals else None

def replace_score(output, old, new):
    def fmt(raw,value):
        if '.' in raw:
            digits=len(raw.split('.',1)[1]);return f'{value:.{digits}f}' if digits<=8 else str(value)
        return str(value)
    result=output
    for span,value,raw in reversed(score_values(output)):
        if abs(value-old)<max(.00051,abs(old)*.001):
            result=result[:span[0]]+fmt(raw,new)+result[span[1]:]
    return result

def eval_calls(base):
    """Evaluation invocations and score-file consumers with explicit model-path linkage."""
    active={}; results=[]
    for n,i,e,body in commands(base):
        if e['tool'] in SHELL and re.search(r'\b(?:python\d*\s+|/)(?:[^\s;]+/)?evaluate\.py\b',body):
            mm=re.search(r'''--model-path(?:=|\s+)["']?([\w./<>:+-]+)''',body)
            if not mm: continue
            model=mm[1]
            limit=re.search(r'--limit(?:=|\s+)(\d+)',body)
            dest=re.search(r'''--json-output-file(?:=|\s+)["']?([\w./<>:+-]+)''',body)
            result={'cmd':n,'event_idx':i,'model':model,'limit':int(limit[1]) if limit else None,'file':dest[1] if dest else None,'score':scalar_score(e.get('output')),'score_cmd':n,'score_event_idx':i}
            if result['score'] is not None: results.append(result.copy())
            if dest:active[PurePosixPath(dest[1]).name]=result
        if e.get('output'):
            vals=score_values(e['output'])
            if not vals:continue
            mentioned=[(name,rec) for name,rec in active.items() if name in body]
            if len(mentioned)==1:
                name,rec=mentioned[0]; result=rec.copy(); result.update(score=vals[0][1],score_cmd=n,score_event_idx=i); results.append(result)
    return results
