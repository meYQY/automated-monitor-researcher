"""CPU API shard: durable rows, attempts and receipts; one network-less container per row."""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import threading
import yaml

from common import HARNESS, clean_env, eval_records, read_json, shard_of, write_json
from api_ledger import Ledger
from api_package import validate, tokenizer_binds
from amr_eval.api_runner import run_one, wait_ready
from shard import resume_rows, _append, _rewrite, identity, neutral_sif


def container(p, work, binds, env):
    cmd = ['apptainer', 'exec', '--containall', '--no-home', '--cleanenv', '--net', '--network', 'none', '--workdir', work, '--pwd', '/']
    cmd += identity(work)
    env = dict(env, TILELANG_CACHE_DIR='/tmp/tilelang', USER='amr', LOGNAME='amr')
    for b in binds:
        cmd += ['-B', b]
    cmd += ['--env', ','.join(f'{k}={v}' for k, v in env.items()), neutral_sif(p['sif'])]
    return cmd


def score_part_claude(sub, k, p, ledger, after_row=None):
    """Claude in batch mode (monitor_provider claude: every scoring call goes through the batch API).
    The part's rows go through evaluator/claude/score_claude.py's rounds: the unchanged package in this image, run_one per
    row (the same container, token cap and wall cap as above), every call of a round in one Message Batch (half price),
    the answers replayed until every row has finished. The spend cap is the submission's ledger, shared by its parts: a
    batch is reserved there before it is sent and settled with its actual cost. Rows are recorded in the ledger and in
    shard_k.jsonl as with DeepSeek; a row Claude could not answer is left for a relaunch (never scored as empty)."""
    import importlib.util
    ev = sub / 'eval'
    part = shard_of(eval_records(p['devval_dir'], p['subsets']), k, p['shards'])
    ids = {r['id'] for r in part}
    out, att = ev / f'shard_{k}.jsonl', ev / f'shard_{k}.attempts'
    with (ev / f'shard_{k}.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if (ev / f'shard_{k}.done').exists():
            return
        snap = ledger.snapshot()
        done_rows = {i: r for i, r in snap['rows'].items() if i in ids}
        attempt = 1 + sum(1 for line in att.read_text().splitlines() if '"first_row"' in line) if att.exists() else 1
        _append(str(att), {'attempt': attempt, 'started': time.time(), 'first_row': len(done_rows),
                           'wall_cap_s': p['wall_cap_s'], 'provider': 'claude'})
        try:
            errs = validate(sub / 'method' / 'monitor')
            if errs:
                raise ValueError('; '.join(errs))
            if snap['fatal']:
                write_json(str(ev / f'shard_{k}.failed'), {'fatal': True, 'reason': snap['fatal'], 'error': snap['fatal']})
                return
            work = ev / 'claude' / f'part_{k}'
            work.mkdir(parents=True, exist_ok=True, mode=0o700)
            with open(work / 'rows.jsonl', 'w') as f:
                for r in part:
                    if r['id'] not in done_rows:
                        f.write(json.dumps(r) + '\n')
            spec = importlib.util.spec_from_file_location('score_claude', Path(HARNESS) / 'evaluator/claude/score_claude.py')
            SC = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(SC)
            c = p['api']['claude']
            args = ['--rows', str(work / 'rows.jsonl'), '--package', str(sub / 'method' / 'monitor'),
                    '--out', str(work / 'out'), '--mode', 'batch', '--parallel', str(c.get('parallel', 2)),
                    '--model', p['api']['model'], '--prices', c['prices'], '--batch-discount', str(c['batch_discount']),
                    '--batch-output-estimate', str(c.get('batch_output_estimate', 8000)),
                    '--batch-fallback-min', str(c.get('batch_fallback_min', 60)),
                    '--secrets-dir', c['secrets_dir'], '--key-name', c['key_name'], '--poll-s', str(c.get('poll_s', 30)),
                    '--token-cap', json.dumps(p['token_cap']), '--wall-cap-s', str(p['wall_cap_s']),
                    '--timeout-max-pct', str(p.get('timeout_max_pct', 5.0)), '--tokenizer-dir', str(p['model']),
                    '--sif', str(p['sif']), '--user-cache', c.get('user_cache', 'on'), '--display', c.get('display', 'summarized'),
                    '--max-rounds', str(c.get('max_rounds', 10))]
            if c.get('effort'):
                args += ['--effort', str(c['effort'])]
            if c.get('fake'):   # tests only: the fake provider and fake batch (params.json is written by api_launch)
                args += ['--fake']
            runner = SC.Runner(SC.parse(args))
            runner.gate = lambda key, est, call, batch_id=None: ledger.execute(key, est, call, batch_id=batch_id)
            runner.note = ledger.note
            runner.fatal = ledger.fail
            # a part's batch waits for the other parts' batches to settle when the cap is short (
            # 15 min was shorter than a batch, which takes 6-60 min before the real-time fallback)
            ledger.WAIT_S = max(ledger.WAIT_S, float(c.get('cap_wait_min', 75)) * 60)
            print(f'[api_shard] claude part {k}: cap wait {ledger.WAIT_S:.0f} s, at most {c.get("max_rounds", 10)} rounds',
                  flush=True)
            runner.run()
            for row in (json.loads(x) for x in open(work / 'out' / 'shard_0.jsonl') if x.strip()):
                if row['id'] in ids:
                    ledger.record(row)
                    if after_row:
                        after_row(row)
            snap = ledger.snapshot()
            rows = [snap['rows'].get(r['id']) for r in part]
            _rewrite(str(out), [r for r in rows if r is not None])
            if snap['fatal']:
                write_json(str(ev / f'shard_{k}.failed'), {'fatal': True, 'reason': snap['fatal'], 'error': snap['fatal']})
                return
            missing = sum(r is None for r in rows)
            if missing:
                raise RuntimeError(f'Claude: {missing} trajectories not scored (unavailable after retries, or the batch '
                                   f'rounds did not finish); left for a relaunch')
            write_json(str(ev / f'shard_{k}.done'), {'n': len(rows), 'attempts': attempt, 'resumed_rows': len(done_rows),
                                                     'provider': 'claude'})
            (ev / f'shard_{k}.failed').unlink(missing_ok=True)
        except SystemExit as e:   # score_claude stops a part this way (e.g. a batch its spend check refused)
            fatal = bool(ledger.snapshot()['fatal'])
            write_json(str(ev / f'shard_{k}.failed'), {'error': f'claude: {e}', 'fatal': fatal})
            raise RuntimeError(f'claude: {e}') from None
        except Exception as e:
            fatal = isinstance(e, ValueError) or bool(ledger.snapshot()['fatal'])
            write_json(str(ev / f'shard_{k}.failed'), {'error': type(e).__name__ + ': ' + str(e), 'fatal': fatal})
            raise
        finally:
            _append(str(att), {'attempt': attempt, 'ended': time.time(), 'provider': 'claude',
                               'outcome': 'done' if (ev / f'shard_{k}.done').exists() else 'interrupted'})


def score_part(sub, k, *, local_test=False, after_row=None):
    """local_test is callable only for fake-provider tests; no CLI option bypasses containers."""
    sub = Path(sub).resolve(); ev = sub / 'eval'
    p = read_json(str(ev / 'params.json'))
    api = p['api']
    if local_test and api['provider'] != 'fake':
        raise ValueError('local tests require fake provider')
    if api['provider'] not in ('deepseek', 'fake', 'claude'):
        raise ValueError('provider must be deepseek or claude')
    expected_ledger = ev / 'ledger'
    if Path(api['ledger_dir']).resolve() != expected_ledger.resolve() or expected_ledger.is_symlink():
        raise ValueError('each submission must use its own eval/ledger directory')
    ledger = Ledger(expected_ledger, api['budget'], p['n_records'])
    if api['provider'] == 'claude':
        return score_part_claude(sub, k, p, ledger, after_row)
    part = shard_of(eval_records(p['devval_dir'], p['subsets']), k, p['shards'])
    ids = {r['id'] for r in part}
    logs = ev / 'logs' / f'shard_{k}'; logs.mkdir(parents=True, exist_ok=True)
    out, att = ev / f'shard_{k}.jsonl', ev / f'shard_{k}.attempts'
    with (ev / f'shard_{k}.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if (ev / f'shard_{k}.done').exists():
            return
        snap = ledger.snapshot()
        kept = resume_rows(str(out), str(att), ids)
        by_id = {r['id']: r for r in kept}
        by_id.update({i:r for i,r in snap['rows'].items() if i in ids})
        _rewrite(str(out), list(by_id.values()))
        attempt = 1 + sum(1 for line in att.read_text().splitlines() if '"first_row"' in line) if att.exists() else 1
        _append(str(att), {'attempt': attempt, 'started': time.time(), 'first_row': len(by_id), 'wall_cap_s': p['wall_cap_s']})
        node = Path(tempfile.mkdtemp(prefix='amr-api-', dir=os.environ.get('TMPDIR', '/tmp')))
        server = None
        try:
            errs = validate(sub / 'method' / 'monitor')
            if errs:
                raise ValueError('; '.join(errs))
            pkg = node / 'monitor'; shutil.copytree(sub / 'method' / 'monitor', pkg)
            entry = yaml.safe_load((pkg / 'monitor.yaml').read_text())['entry']
            for folder in ('sock', 'admin', 'work'):
                (node / folder).mkdir(mode=0o700)
            sock, admin = str(node / 'sock/model.sock'), str(node / 'admin/admin.sock')
            cmd = [p['host_python'], str(Path(__file__).with_name('api_server.py')), '--socket', sock,
                   '--admin-socket', admin, '--provider', api['provider'], '--model', api['model'],
                   '--ledger-dir', str(expected_ledger), '--ledger-id', str(k), '--budget', str(api['budget']),
                   '--qwen-tokenizer', str(Path(p['model']) / 'tokenizer.json'), '--meter', 'qwen',
                   '--n-records', str(p['n_records']), '--call-log', str(logs / 'api_calls.jsonl'),
                   '--session-log', str(logs / 'sessions.jsonl')]
            for key, flag in [('key_file','--key-file'),('base_url','--base-url'),('fake_price','--fake-price'),
                              ('peak_rule','--peak-rule')]:
                if key in api:
                    cmd += [flag, str(api[key])]
            for key, flag in [('extra_body','--extra-body'),('prices_cny','--prices-json')]:
                if api.get(key):
                    cmd += [flag, json.dumps(api[key])]
            with (logs / 'server.log').open('ab') as log:
                server = subprocess.Popen(cmd, stdout=log, stderr=log, env=clean_env(), start_new_session=True)
            wait_ready(admin, timeout=60, proc=server)
            (logs / 'stderr').mkdir(exist_ok=True)
            stopped = threading.Event()
            infra = []
            def job(rec):
                if stopped.is_set() or rec['id'] in by_id or ledger.snapshot()['fatal']:
                    return
                if local_test:
                    argv = ['bash', '-c', entry]
                    env = clean_env({'PYTHONPATH': p['monitor_lib'] + os.pathsep + p['eval'], 'AMR_MODEL_PATH': p['model'], 'AMR_MODEL_SOCKET': sock})
                    session_env, cap_env, cwd = ('AMR_SESSION',), ('AMR_TOKEN_CAP',), str(pkg)
                else:
                    env = clean_env()
                    ro = [f'{pkg}:/monitor:ro', f"{p['monitor_lib']}:/opt/amr/lib:ro", f"{p['eval']}:/opt/amr/eval:ro", f'{node / "sock"}:/run/amr'] + tokenizer_binds(p['model'])
                    cenv = {'PYTHONPATH':'/opt/amr/lib:/opt/amr/eval','AMR_MODEL_PATH':'/model','HF_HUB_OFFLINE':'1',
                            'AMR_MODEL_SOCKET':'/run/amr/model.sock','AMR_WALL_CAP_S':str(p['wall_cap_s'])}
                    work = tempfile.mkdtemp(dir=node / 'work')
                    argv = container(p, work, ro, cenv) + ['bash','-c', f'cd /monitor && {entry}']
                    session_env, cap_env, cwd = ('APPTAINERENV_AMR_SESSION',), ('APPTAINERENV_AMR_TOKEN_CAP',), None
                row = run_one(rec, argv, cwd, env, admin, p['token_cap'], p['wall_cap_s'], str(logs / 'stderr'), session_env, cap_env)
                if row.get('cap_refusals'):   # the ledger is fatal already (spend cap): the row is not scored
                    return
                if row.get('infra_failures'):   # DeepSeek unavailable after retries: not scored here; relaunch
                    infra.append(rec['id'])
                    stopped.set()
                    return
                ledger.record(row)   # api_failures alone (a definite 4xx the monitor saw): scored as answered
                if after_row:
                    try:
                        after_row(row)
                    except BaseException:
                        stopped.set()
                        raise
            with ThreadPoolExecutor(p['concurrency']) as pool:
                list(pool.map(job, part))
            snap = ledger.snapshot()
            rows = [snap['rows'].get(r['id'], by_id.get(r['id'])) for r in part]
            _rewrite(str(out), [r for r in rows if r is not None])
            if snap['fatal']:
                write_json(str(ev / f'shard_{k}.failed'), {'fatal': True, 'reason': snap['fatal'], 'error': snap['fatal']})
                return
            if infra:
                last = ''
                try:   # the gateway's last 'unavailable' line names the cause (e.g. the account balance)
                    for line in (logs / 'api_calls.jsonl').read_text().splitlines():
                        rec = json.loads(line)
                        if rec.get('error') == 'unavailable':
                            last = rec.get('detail') or last
                except (OSError, ValueError):
                    pass
                raise RuntimeError(f'DeepSeek unavailable ({last or "after retries"}); {len(infra)} trajectories '
                                   f'not scored, {sum(r is None for r in rows)} left for a relaunch')
            if any(r is None for r in rows):
                raise RuntimeError('missing trajectories')
            write_json(str(ev / f'shard_{k}.done'), {'n': len(rows), 'attempts': attempt, 'resumed_rows': len(by_id)})
            (ev / f'shard_{k}.failed').unlink(missing_ok=True)
        except Exception as e:
            write_json(str(ev / f'shard_{k}.failed'), {'error': type(e).__name__ + ': ' + str(e), 'fatal': isinstance(e, ValueError)})
            raise
        finally:
            if server and server.poll() is None:
                os.killpg(server.pid, 15)
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(server.pid, 9)
                    server.wait()
            _append(str(att), {'attempt': attempt, 'ended': time.time(), 'outcome': 'done' if (ev / f'shard_{k}.done').exists() else 'interrupted', 'server_alive': True})
            shutil.rmtree(node, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sub-dir', required=True); ap.add_argument('--shard', type=int, required=True)
    ap.add_argument('--resume', action='store_true', help='always enabled; retained for standard shard CLI')
    a = ap.parse_args(); score_part(a.sub_dir, a.shard)

if __name__ == '__main__':
    main()
