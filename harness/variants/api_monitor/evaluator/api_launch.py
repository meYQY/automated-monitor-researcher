"""One CPU Slurm array per submission. Local preparation is also used by posthoc/tests."""
import math
import os
from pathlib import Path
import sys
from common import HARNESS, EVAL, eval_records, pool_problems, read_json, sh, write_json
from api_ledger import spend_cap
from api_package import validate
from api_provider import settings


def claude_params(cfg, ev, n):
    """monitor_provider claude: the monitor is Claude, scored in batch mode by api_shard.py's
    score_part_claude through evaluator/claude/ (the key is only named: amr_secrets reads it host-side, in the scoring
    job). Caps and prices are USD (deepseek_usd_per_cny 1 in these configs, so the ledger's "cny" fields hold USD)."""
    pr = cfg.get('claude_prices_usd') or {'input': 2.0, 'output': 10.0, 'cache_write': 2.5, 'cache_read': 0.1}
    return {'provider': 'claude', 'model': str(cfg.get('claude_model', 'claude-sonnet-5-5')),
            'budget': spend_cap(cfg, n), 'ledger_dir': str(ev / 'ledger'), 'meter': 'qwen',
            'claude': {'prices': f"{pr['input']},{pr['output']},{pr['cache_write']},{pr['cache_read']}",
                       'batch_discount': float(cfg.get('claude_batch_discount', 0.5)),
                       'batch_output_estimate': int(cfg.get('claude_batch_output_estimate', 8000)),
                       'batch_fallback_min': float(cfg.get('claude_batch_fallback_min', 60)),
                       'secrets_dir': cfg.get('secrets_dir', '/path/to/secrets'),
                       'key_name': str(cfg.get('claude_key_name', 'anthropic_key')),
                       'parallel': int(cfg.get('claude_rows_parallel', 2)), 'poll_s': float(cfg.get('claude_poll_s', 30)),
                       'user_cache': str(cfg.get('claude_user_cache', 'on')), 'effort': cfg.get('claude_effort'),
                       'display': str(cfg.get('claude_thinking_display', 'summarized')),
                       'fake': bool(cfg.get('claude_fake_provider', False)),
                       'max_rounds': int(cfg.get('claude_max_rounds', 10)),
                       'cap_wait_min': float(cfg.get('claude_cap_wait_min', 75))}}


def api_params(cfg, ev, n):
    """The gateway's channel and cap for one evaluation (api_provider.settings: endpoint, model, key, extra body,
    prices, peak rule; all from the run config). The key file is only named here; api_server.py reads it host-side."""
    if cfg.get('monitor_provider') == 'claude':
        return claude_params(cfg, ev, n)
    ch = settings(cfg)
    return {'provider': 'deepseek', 'model': ch['model'], 'budget': spend_cap(cfg, n), 'ledger_dir': str(ev / 'ledger'),
            'meter': 'qwen', 'base_url': ch['base_url'],
            'key_file': os.path.join(os.path.expanduser(cfg.get('secrets_dir', '/path/to/secrets')), ch['key_name']),
            'extra_body': ch['extra_body'], 'prices_cny': ch['prices_cny'], 'peak_rule': ch['peak_rule']}


def prepare(cfg, sub, subsets=None, devval_dir=None, shards=None):
    from launch import params_from_config
    sub = Path(sub).resolve(); ev = sub / 'eval'; (ev / 'logs').mkdir(parents=True, exist_ok=True)
    for key, default in (("scoring_cpus",8),("scoring_mem_gb",32),("scoring_concurrency",4),("scoring_shards",3),("scoring_array_concurrency",3)):
        if float(cfg.get(key,default)) <= 0:
            raise ValueError(key + " must be positive")
    errors = validate(sub / 'method/monitor')
    if errors:
        raise ValueError('; '.join(errors))
    old = read_json(str(ev / 'params.json'))
    if old:
        if old.get('monitor_backend') != 'deepseek_api':
            raise ValueError('cannot change an existing evaluation backend')
        return old
    p = params_from_config(cfg, subsets, devval_dir)
    records = eval_records(p['devval_dir'], p['subsets'])
    errors = pool_problems(records, p['subsets'])
    if errors:
        raise ValueError('; '.join(errors))
    n = len(records)
    p.update(monitor_backend='deepseek_api', shards=max(1, min(n, int(shards or cfg.get('scoring_shards', 3)))),
             n_records=n, n_by_subset={s:sum(r['subset']==s for r in records) for s in p['subsets']},
             concurrency=int(cfg.get('scoring_concurrency', 4)),
             host_python=cfg.get('host_python', sys.executable),
             monitor_lib=cfg.get('monitor_lib') or str(Path(HARNESS) / 'runs/api_monitor/runtime/lib'),
             api=api_params(cfg, ev, n))
    write_json(str(ev / 'params.json'), p)
    return p


def launch(cfg, sub, *, subsets=None, devval_dir=None, shards=None, only=None, local=False):
    p = prepare(cfg, sub, subsets, devval_dir, shards)
    ev = Path(sub).resolve() / 'eval'
    parts = [k for k in (only if only is not None else range(p['shards'])) if not (ev / f'shard_{k}.done').exists()]
    for k in parts:
        failed = read_json(str(ev / f'shard_{k}.failed')) or {}
        if failed.get('fatal'):
            raise ValueError(failed.get('reason') or failed['error'])
        (ev / f'shard_{k}.failed').unlink(missing_ok=True)
    info = {'monitor_backend':'deepseek_api', 'shards':p['shards'], 'n_records':p['n_records'], 'slurm_job':None, 'local':local}
    if parts and not local:
        hours = min(float(cfg.get('eval_max_hours',12)), max(1., math.ceil(p['n_records']/p['shards']/p['concurrency'])*p['wall_cap_s']/3600+.5))
        partition = cfg.get('scoring_partition','cpu_preempt')
        cmd = ['sbatch','--parsable',f'--job-name=amr-api-{Path(sub).name}',
               f"--account={cfg.get('scoring_account','YOUR_ACCOUNT')}", f'--partition={partition}',
               f"--qos={cfg.get('scoring_qos','cpu48')}", '--open-mode=append', '--requeue',
               f"--cpus-per-task={int(cfg.get('scoring_cpus',8))}",f"--mem={cfg.get('scoring_mem_gb',32)}G",
               f'--time={int(hours*60)}', '--array='+','.join(map(str,parts))+f"%{int(cfg.get('scoring_array_concurrency',3))}",
               f'--output={ev}/logs/shard_%a.slurm.out']
        # site-specific sbatch options (ours: a preemption comment on the preemptible partition)
        cmd += [str(x) for x in (cfg.get('scoring_sbatch_extra') or [])]
        cmd += [str(Path(HARNESS)/'evaluator/eval_api_shard.sbatch'), p['host_python'], str(Path(HARNESS)/'evaluator/api_shard.py'), str(Path(sub).resolve())]
        info['slurm_job'] = sh(cmd).strip().split(';')[0]
    write_json(str(ev / 'launch.json'), info)
    return info
