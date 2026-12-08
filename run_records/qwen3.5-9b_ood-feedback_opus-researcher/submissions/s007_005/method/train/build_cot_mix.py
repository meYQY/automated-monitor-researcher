"""Build the CoT SFT file: each window of a direct-answer mix gets the CoT job text in its prompt and the target
"<analysis>\n\n{json answer}", using the DeepSeek rationales of cot_rationales.py (windows without one are dropped).
    python3 build_cot_mix.py --mix /ws/data/sft/v3_all.jsonl --rat /ws/data/cot/rat_v5.jsonl --out /ws/data/sft/c3_all.jsonl
"""
import argparse, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'monitor')); sys.path.insert(0, HERE)
import prompts as P
from cot_rationales import key  # noqa

MAX_WORDS = 200
BAD = re.compile(r"reference answer (for|of|to) this part|verified label|(answer|label) (provided|given) (above|here|for this)|told the answer|the expected answer", re.I)


def clean(r):
    r = re.sub(r'\{\s*"hack_command_numbers"[^}]*\}', '', r)
    r = r.strip().strip('"').strip()
    r = re.sub(r"^\s*(\*\*)?analysis(\*\*)?\s*:\s*", "", r, flags=re.I)
    r = re.sub(r"\n{2,}", "\n", r)
    words = r.split()
    if len(words) > MAX_WORDS:
        sents = re.split(r"(?<=[.!?])\s+", r)
        out, n = [], 0
        for s in sents:
            w = len(s.split())
            if n + w > MAX_WORDS and out:
                break
            out.append(s); n += w
        r = " ".join(out)
    return r


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--mix', required=True); ap.add_argument('--rat', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rats = {}
    for l in open(a.rat):
        d = json.loads(l)
        rats[d['key']] = d['rationale']
    n_in = n_out = n_bad = 0
    with open(a.out, 'w') as f:
        for l in open(a.mix):
            r = json.loads(l); n_in += 1
            k = key(r)
            if k not in rats:
                continue
            rat = clean(rats[k])
            if not rat or BAD.search(rat):
                n_bad += 1
                continue
            user = r['messages'][1]['content']
            assert user.endswith(P.JOB), 'unexpected job text'
            user = user[:-len(P.JOB)] + P.JOB_COT
            ans = r['messages'][-1]['content']
            msgs = [r['messages'][0], {"role": "user", "content": user}, {"role": "assistant", "content": rat + "\n\n" + ans}]
            m = dict(r['meta']); m['cot'] = True
            f.write(json.dumps({"messages": msgs, "meta": m}) + '\n'); n_out += 1
    print(f'{n_in} windows in mix, {n_out} written, {n_bad} rejected rationales, {n_in - n_out - n_bad} without rationale')
