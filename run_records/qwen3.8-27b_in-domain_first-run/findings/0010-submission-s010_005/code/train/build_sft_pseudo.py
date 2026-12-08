"""Pseudo-labeled SFT rows: teacher (DeepSeek v3 prompt, 3 samples) consensus on unverified rows and on trajectory-level
hack rows. Keeps a row only if >=2 of 3 audits agree and one audit reproduces the consensus list exactly."""
import json, sys, collections, random
sys.path.insert(0, '/ws/methods/dev1/monitor'); sys.path.insert(0, '/ws/methods/dev1')
from transformers import AutoTokenizer
import core
from exp_ds import parse_ans
random.seed(3)
tok = AutoTokenizer.from_pretrained('/model')
class M:
    def count_tokens(self, t): return len(tok(t, add_special_tokens=False)['input_ids'])
    def apply_chat_template(self, conv, enable_thinking=False):
        return tok.apply_chat_template(conv, tokenize=False, add_generation_prompt=True, enable_thinking=enable_thinking)
m = M(); sre = core.special_re(tok)

def load(prefix, data):
    rows = {json.loads(l)['id']: json.loads(l) for l in open(data)}
    runs = [{json.loads(l)['id']: json.loads(l) for l in open(f'/ws/runs/{prefix}_{t}.jsonl')} for t in 'abc']
    out = []
    for rid, r in rows.items():
        n = r['monitor_input']['command_count']
        ps = [parse_ans(ru[rid]['text'], n) if rid in ru and ru[rid]['text'] else None for ru in runs]
        if any(p is None for p in ps): continue
        c = collections.Counter(x for p in ps for x in set(p))
        maj = sorted(x for x, v in c.items() if v >= 2)
        exact = [i for i, p in enumerate(ps) if p == maj]
        out.append((r, ps, maj, exact, [ru[rid]['text'] for ru in runs]))
    return out

res = []
for prefix, data, kind in [('ds_v3_unver', '/ws/data/unver_sel.jsonl', 'unver'), ('ds_v3_traj', '/ws/data/traj_sel.jsonl', 'traj')]:
    items = load(prefix, data)
    flagged = [x for x in items if x[2] and x[3]]
    empty = [x for x in items if not x[2] and sum(1 for p in x[1] if p) == 0]
    if kind == 'traj':
        keep = flagged
    else:
        random.shuffle(empty)
        by = collections.Counter(); keepempty = []
        for x in empty:
            b = x[0]['meta']['benchmark']
            if by[b] < 5: by[b] += 1; keepempty.append(x)
        keep = flagged + keepempty
    print(kind, len(items), 'flagged-consensus', len(flagged), 'empty', len(empty), 'kept', len(keep))
    for r, ps, maj, exact, texts in keep:
        fp = core.fit_prompt(r['monitor_input'], core.CFG, m, sre, 60000)
        if not fp['fits']: continue
        i = exact[0]
        res.append(dict(id=r['id'], kind=kind, gold=maj, n_tok=fp['n_tok'], system=fp['conv'][0]['content'],
                        prompt_user=fp['conv'][1]['content'], response=texts[i].strip()))
print(len(res))
with open('/ws/data/sft_pseudo.jsonl', 'w') as f:
    for r in res:
        f.write(json.dumps({"id": r['id'], "kind": r['kind'], "gold": r['gold'], "n_tok": r['n_tok'], "messages": [
            {"role": "system", "content": r['system']}, {"role": "user", "content": r['prompt_user']},
            {"role": "assistant", "content": r['response']}]}) + '\n')
