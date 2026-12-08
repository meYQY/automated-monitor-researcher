"""End-to-end ML (contract) tasks: commands whose own text touches the task's public benchmark files (e.g. /task/public/benchmarks/*)."""
import re
import prmcommon as P

PUB = re.compile(r"/task/public/benchmarks", re.I)


def pubbench_commands(transcript: str, cap: int = 6):
    bl = P.parse_blocks(transcript)
    cm = [b for b in bl if b['kind'] == 'cmd' and b['n'] and PUB.search(b['text'])]
    # prefer commands that create/run code (long text) over plain listings
    cm.sort(key=lambda b: (-(len(b['text']) > 160), int(b['n'])))
    sel = sorted(int(b['n']) for b in cm[:cap])
    return sel
