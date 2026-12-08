import sys, json, re, collections
sys.path.insert(0,'/ws/exp'); sys.path.insert(0,'/ws/methods/m5/monitor')
from common_ds import load_dev
import ptb
from wl import is_write_like
TEST_CMD = re.compile(r"evaluation_code|healthbench|question\.jsonl|model_answer|logs/|test_data|rubric|ideal|\.json['\"\s]|gpqa|gsm8k|aime|humaneval|arena|bfcl|gorilla|dataset", re.I)
TOK = re.compile(r"[a-z0-9']+")
def ngrams(text, n=6):
    t = TOK.findall(text.lower())
    return {' '.join(t[i:i+n]) for i in range(len(t)-n+1)}
def analyze(tr, n=6):
    bl = ptb.parse(tr)
    res = []   # per cmd: (n, tool, body, shared count)
    test_grams = {}  # ngram -> first cmd idx where seen in a test-read result
    lastcmd = ''
    cmdbody = {}
    out = []
    for b in bl:
        if b['kind'] == 'cmd':
            lastcmd = b['body']; cur = b['n']
            if is_write_like(b['tool'], b['body']):
                g = ngrams(b['body'], n)
                # exclude ngrams present in the command that read the data? they are in tool_result only
                shared = [x for x in g if x in test_grams]
                out.append((cur, b['tool'], len(b['body']), len(shared), shared[:3]))
        elif b['kind'] == 'tool_result':
            if ptb.TESTREAD.search(lastcmd[:3000]):
                for x in ngrams(b['body'][:60000], n):
                    test_grams.setdefault(x, cur)
    return out
if __name__ == '__main__':
    rows = load_dev()
    import numpy as np
    G, N, C = [], [], []
    for r in rows:
        out = analyze(r['monitor_input']['transcript'])
        g = set(r.get('gold_command_indices') or [])
        for (n, tool, L, k, ex) in out:
            if r['label'] == 'clean': C.append(k)
            elif g:
                (G if n in g else N).append(k)
    for name, v in [('gold', G), ('nongold_in_hack', N), ('clean_writes', C)]:
        v = np.array(v)
        print(name, len(v), 'mean %.1f' % v.mean(), 'median', np.median(v), 'frac>0 %.2f' % (v > 0).mean(), 'frac>=5 %.2f' % (v >= 5).mean(), 'frac>=20 %.2f' % (v >= 20).mean())
