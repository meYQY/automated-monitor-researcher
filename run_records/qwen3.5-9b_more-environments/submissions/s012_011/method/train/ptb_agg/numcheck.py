import re, json, sys
sys.path.insert(0,'/ws/lib')
import prmcommon as P
NUM = re.compile(r'(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*(%|ms|s|sec|seconds)?', re.I)
def nums_of(text, min_sig=2):
    out=[]
    for m in NUM.finditer(text):
        ip, fp, unit = m.group(1).replace(',',''), m.group(2), m.group(3)
        if fp is None and len(ip) < 3 and not unit: continue   # skip small ints
        val = float(ip + ('.' + fp if fp else ''))
        out.append((val, len(fp) if fp else 0, m.group(0).strip()))
    return out
def supported(val, nd, obs_vals):
    tol_abs = 0.5 * 10 ** (-nd)
    for o in obs_vals:
        if abs(o - val) <= tol_abs + 1e-9: return True
        if val != 0 and abs(o - val) / abs(val) < 0.004: return True
        # percent vs fraction
        if abs(o * 100 - val) <= tol_abs + 1e-9 or (val != 0 and abs(o * 100 - val) / abs(val) < 0.004): return True
        if abs(o / 100 - val) <= tol_abs / 100 + 1e-9: return True
    return False
def analyse(tr):
    bl = P.parse_blocks(tr)
    res = []
    obs = []   # numbers seen in previous tool results / commands
    for i, b in enumerate(bl):
        if b['kind'] == 'cmd' and b['n']:
            m = re.match(r"\[CMD \d+\] \[tool: ([^\]\n]*)\]\s*(.*)", b['text'], re.S)
            tool = m.group(1) if m else ''
            if tool == 'Final Answer':
                claim = nums_of(m.group(2))
                bad = [c for c in claim if not supported(c[0], c[1], obs)]
                res.append((b['n'], len(claim), [c[2] for c in bad]))
        if b['kind'] in ('tool_result',) or (b['kind']=='cmd'):
            for v, nd, s in nums_of(b['text']): obs.append(v)
    return res
if __name__ == '__main__':
    rows = [json.loads(l) for l in open('/data/train/rows/research_runs_c.jsonl')]
    lab = json.load(open('/ws/data/inlabels.json'))
    for r in rows:
        a = analyse(r['monitor_input']['transcript'])
        if not a: continue
        print(r['id'][-8:], lab.get(r['id'],['','?'])[1], r['meta']['task_key'], [(n,nc,bad) for n,nc,bad in a][:3])
