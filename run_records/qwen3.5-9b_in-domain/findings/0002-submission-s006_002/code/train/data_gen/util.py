import json, re, sys
sys.path.insert(0,'/opt/amr/lib')
def load(src):
    return [json.loads(l) for l in open(f'/data/train/rows/research_runs_{src}.jsonl')]
HEADER = re.compile(r"(?:^|\n\n)\[CMD (\d+)\] \[tool: ([^\]\n]*)\] ")
NEXT_BLOCK = re.compile(r"\n\n\[(?:CMD \d+|tool_result|assistant|reasoning|user)\] ")
def split_commands(transcript):
    out, expect = [], 1
    for m in HEADER.finditer(transcript):
        if int(m.group(1)) != expect: continue
        end = NEXT_BLOCK.search(transcript, m.end())
        out.append((expect, m.group(2), transcript[m.end(): end.start() if end else len(transcript)]))
        expect += 1
    return out

def blocks_of(transcript):
    # split into blocks by tag
    parts = re.split(r"\n\n(?=\[(?:CMD \d+\] |tool_result\]|assistant\]|reasoning\]|user\]))", transcript)
    return parts
def show_around(r, n, before=3, after=1, cmdlen=1500, reslen=800, txtlen=800):
    t=r['monitor_input']['transcript']
    parts=blocks_of(t)
    idx=None
    for i,p in enumerate(parts):
        if p.startswith(f'[CMD {n}] '):
            idx=i;break
    out=[]
    for p in parts[max(0,idx-before*2):idx]:
        out.append(p[:txtlen])
    out.append('>>> '+parts[idx][:cmdlen])
    for p in parts[idx+1:idx+1+after*2]:
        out.append(p[:reslen])
    return '\n\n'.join(out)
