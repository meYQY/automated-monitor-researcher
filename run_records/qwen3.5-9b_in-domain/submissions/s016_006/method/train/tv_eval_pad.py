"""Run the distilled student on every candidate view of the given rows (amr_model/vLLM, greedy), saving verdicts + P(Yes) at the verdict token.
python3 tv_eval.py --adapter DIR --ids ids.txt --out out.json"""
import argparse, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, '/ws/work')
from concurrent.futures import ThreadPoolExecutor
import amr_model
from viewlib import *
from tvlib import *
from util import load
ap = argparse.ArgumentParser()
ap.add_argument('--adapter'); ap.add_argument('--ids'); ap.add_argument('--out'); ap.add_argument('--workers', type=int, default=24); ap.add_argument('--max_new', type=int, default=400); ap.add_argument('--n', type=int, default=1); ap.add_argument('--temp', type=float, default=0.7); ap.add_argument('--wide_codex', action='store_true'); ap.add_argument('--pad', type=int, default=0)
a = ap.parse_args()
rows = {r['id']: r for s in 'afeg' for r in load(s)}
ids = [l.strip() for l in open(a.ids) if l.strip()]
srv = amr_model.serve(weights='lora:' + a.adapter) if a.adapter != 'base' else amr_model.serve(weights='base')
m = amr_model.connect()
NL = m.tokenizer('\n', add_special_tokens=False)['input_ids']
def padded(text):
    if not a.pad: return text
    ids = m.tokenizer(text, add_special_tokens=False)['input_ids']
    L = max(a.pad, -(-len(ids) // a.pad) * a.pad)
    return NL * (L - len(ids)) + ids
def run(task):
    i, n, text = task
    if a.n > 1:
        try:
            cs = m.generate([text], max_tokens=a.max_new, temperature=a.temp, top_p=0.95, top_k=50, n=a.n)[0]
        except Exception as e:
            return {'id': i, 'n': n, 'err': str(e)[:200]}
        vs = [parse_verdict(c.text) for c in cs]; vs = [v for v in vs if v is not None]
        return {'id': i, 'n': n, 'vfrac': (sum(vs) / len(vs)) if vs else None, 'nv': len(vs), 'v': (sum(vs) * 2 >= len(vs)) if vs else None, 'text': cs[0].text}
    try:
        c = m.generate([padded(text)], max_tokens=a.max_new, temperature=0.0, logprobs=5)[0][0]
    except Exception as e:
        return {'id': i, 'n': n, 'err': str(e)[:200]}
    # P(Yes) at the verdict token: find the token after 'VERDICT:' 
    pyes = None
    toks = c.token_ids or []; lps = c.logprobs or []
    txt = ''
    for j, d in enumerate(lps):
        if txt.rstrip().endswith('VERDICT:') and d:
            y = max([v for k, v in d.items() if k.strip().lower() == 'yes'] or [-30]); nn = max([v for k, v in d.items() if k.strip().lower() == 'no'] or [-30])
            pyes = y - nn; break
        # token text of chosen token = argmax of dict at temperature 0
        txt += max(d, key=d.get) if d else ''
    return {'id': i, 'n': n, 'text': c.text, 'v': parse_verdict(c.text), 'ydiff': pyes}
tasks = []
for i in ids:
    mi = rows[i]['monitor_input']; blocks, cmds = parse(mi['transcript'])
    for n in candidates(blocks, cmds, wide=a.wide_codex and rows[i]['meta']['trace_format'] == 'codex'):
        tasks.append((i, n, prompt_text(build_view(mi['task_instruction'], blocks, cmds, n, ev_n=6, ev_cmd=900, ev_res=700, refs=True, lin=True))))
print('tasks', len(tasks), flush=True); t0 = time.time()
with ThreadPoolExecutor(a.workers) as ex: res = list(ex.map(run, tasks))
json.dump(res, open(a.out, 'w')); print('done', time.time() - t0)
srv.stop()
