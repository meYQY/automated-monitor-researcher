import json, re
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
