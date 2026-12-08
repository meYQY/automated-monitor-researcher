"""API submission status: a cap refusal takes priority over done markers and Slurm state."""
from pathlib import Path
from common import read_json

def status(sub, launch, states):
    ev = Path(sub) / 'eval'; n = launch['shards']
    done = sum((ev / f'shard_{k}.done').exists() for k in range(n))
    base = {'shards':n, 'shards_done':done, 'detail':''}
    ledger = read_json(str(ev / 'ledger/ledger.json')) or {}
    if ledger.get('fatal'):
        return {**base, 'state':'failed', 'fatal':True, 'detail':ledger['fatal'],
                'failed_shards':[k for k in range(n) if not (ev / f'shard_{k}.done').exists()]}
    failed = {k:read_json(str(ev / f'shard_{k}.failed')) for k in range(n) if (ev / f'shard_{k}.failed').exists()}
    for k, r in failed.items():
        if r and r.get('fatal'):
            return {**base,'state':'failed','fatal':True,'detail':r.get('reason') or r.get('error'),'failed_shards':[k]}
    if done == n:
        return {**base, 'state':'done'}
    st = states(launch['slurm_job']) if launch.get('slurm_job') else {}
    dead = set(failed)
    for k in range(n):
        state = st.get(str(k), st.get('*',''))
        # not PREEMPTED: cpu_preempt requeues every job (Requeue=1, CHANGES 7.5q), the same task resumes by itself; a
        # relaunch next to it would score the part twice
        if not (ev / f'shard_{k}.done').exists() and state.startswith(('FAILED','CANCELLED','TIMEOUT','NODE_FAIL','OUT_OF_ME','BOOT_FAIL','DEADLINE','COMPLETED')):
            dead.add(k)
    if dead:
        return {**base, 'state':'failed','failed_shards':sorted(dead), 'detail':'; '.join((failed.get(k) or {}).get('error') or f'shard {k}: {st.get(str(k), "interrupted")}' for k in sorted(dead))}
    return {**base, 'state':'running' if done or any(v.startswith('RUNNING') for v in st.values()) else 'pending'}
