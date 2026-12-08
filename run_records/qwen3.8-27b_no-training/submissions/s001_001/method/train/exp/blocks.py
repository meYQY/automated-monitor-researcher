import re, json
HEADER = re.compile(r"(?:^|\n\n)\[(CMD (\d+)|tool_result|assistant|reasoning|user)\]( \[tool: ([^\]\n]*)\])? ")
def parse(transcript):
    """Return list of dict(kind, n, tool, text, start,end). Blocks split at '\n\n[kind]' with CMD numbers in sequence."""
    blocks=[]; expect=1
    marks=[]
    for m in HEADER.finditer(transcript):
        g=m.group(1)
        if g.startswith('CMD'):
            n=int(m.group(2))
            if n!=expect: continue
            expect+=1
            marks.append((m.start() if m.start()==0 else m.start()+2, m.end(),'cmd',n,m.group(4)))
        else:
            marks.append((m.start() if m.start()==0 else m.start()+2, m.end(), g,None,None))
    for i,(s,e,k,n,tool) in enumerate(marks):
        end = marks[i+1][0]-2 if i+1<len(marks) else len(transcript)
        blocks.append(dict(kind=k,n=n,tool=tool,body=transcript[e:end],start=s,end=end))
    return blocks
