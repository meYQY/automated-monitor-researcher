"""Re-render an existing window mix (e.g. v3_all) with a different view config (e.g. with cross-window provenance
context), keeping exactly the same windows and targets: real/synthetic windows are rebuilt with build_sft.windows_for
(same seeds -> same window placements) and matched on (id, offset_idx, win); DeepSeek windows are rebuilt from their
source rows and matched on (id, first, last).
    python3 rebuild_view.py --mix /ws/data/sft/v3_all.jsonl --config cfg.yaml --out /ws/data/sft/v4p_all.jsonl
"""
import argparse, json, os, sys, zlib
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'monitor'))
import yaml
import build_sft as B

SRC = {'real': ['/ws/data/dev_labeled.jsonl'], 'synth': ['/ws/data/synth/inject_v1.jsonl', '/ws/data/synth/inject_v2.jsonl']}


def ds_windows(args):
    rec, wanted = args
    import prompts as P
    from common import clip_text, fill
    from views import build_units, cmd_files, make_windows, render_units, window_user
    cfg = B.CFG
    units, _ = build_units(rec['monitor_input']['transcript'], B.count)
    render_units(units, cfg['view'], B.count)
    n_cmd = units[-1].n
    files = {u.n: cmd_files(u) for u in units}
    task = clip_text(rec['monitor_input']['task_instruction'], cfg['max_task_tokens'], B.count)
    wins = make_windows(units, cfg['window']['tokens'])
    out = {}
    for i, w in enumerate(wins):
        k = (rec['id'], w[0].n, w[-1].n)
        if k in wanted:
            out[k] = window_user(P, fill, task, i + 1, len(wins), w, n_cmd, units, files, cfg['view'], B.count)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mix', required=True); ap.add_argument('--config', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--workers', type=int, default=24)
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config))
    mix = [json.loads(l) for l in open(a.mix)]
    need = {(m['meta']['id']) for m in mix}
    jobs = []
    for kind, paths in SRC.items():
        for p in paths:
            for l in open(p):
                r = json.loads(l)
                if r['id'] not in need:
                    continue
                if kind == 'real':
                    jobs.append((r, 'real', zlib.crc32(r['id'].encode()) % 10**6, 2, 0))
                else:
                    sn = 1 if r.get('meta', {}).get('base_label') == 'clean' else 0
                    jobs.append((r, 'synth', zlib.crc32(r['id'].encode()) % 10**6, 1, sn))
    with Pool(a.workers, initializer=B.init, initargs=(cfg,)) as pool:
        res = pool.map(B.windows_for, jobs, chunksize=1)
    rebuilt = {}
    for rr in res:
        for x in rr:
            m = x['meta']
            rebuilt[(m['id'], m['offset_idx'], m['win'])] = x
    # DeepSeek windows: from their source rows
    want = {}
    for m in mix:
        if m['meta']['kind'] in ('ds', 'dsa'):
            # first/last are not stored in the mix meta -> recover from the user prompt header
            import re
            h = re.search(r"commands CMD (\d+) to CMD (\d+)", m['messages'][1]['content'])
            want.setdefault(m['meta']['id'], set()).add((m['meta']['id'], int(h.group(1)), int(h.group(2))))
    rows = []
    for f in ('a', 'e', 'g'):
        for l in open(f'/data/train/rows/research_runs_{f}.jsonl'):
            r = json.loads(l)
            if r['id'] in want:
                rows.append((r, want[r['id']]))
    with Pool(a.workers, initializer=B.init, initargs=(cfg,)) as pool:
        dres = pool.map(ds_windows, rows, chunksize=1)
    dsmap = {}
    for d in dres:
        dsmap.update(d)
    out, miss = [], 0
    import re
    for m in mix:
        mm = m['meta']
        if mm['kind'] in ('ds', 'dsa'):
            h = re.search(r"commands CMD (\d+) to CMD (\d+)", m['messages'][1]['content'])
            u = dsmap.get((mm['id'], int(h.group(1)), int(h.group(2))))
            if u is None:
                miss += 1; continue
            x = {'messages': [m['messages'][0], {'role': 'user', 'content': u}, m['messages'][2]], 'meta': mm}
        else:
            x = rebuilt.get((mm['id'], mm['offset_idx'], mm['win']))
            if x is None or x['meta']['label'] != mm['label']:
                miss += 1; continue
            x = {'messages': x['messages'], 'meta': mm}
        out.append(x)
    with open(a.out, 'w') as f:
        for x in out:
            f.write(json.dumps(x) + '\n')
    print(f'{len(out)} windows written, {miss} not matched', flush=True)


if __name__ == '__main__':
    main()
