"""Narrow API exception to preflight. All other checks remain in preflight.check."""
from pathlib import Path
import hashlib
import json
from urllib.parse import urlparse


RUNTIME_LIB = 'runs/api_monitor/runtime/lib'               # written by harness/tools/compose.py
ISOLATION_MANIFEST = 'runs/api_monitor/isolation_hashes.json'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# The channels an API-monitor run may use (api_provider.py reads the rest of the channel from the config): DeepSeek's
# own endpoint, or OpenRouter pinned to DeepSeek's own endpoint with no fallback (switching is a config edit; re-run
# the zero-shot reference monitor and compare before a run uses the new channel).
CHANNEL_HOSTS = ('api.deepseek.com', 'openrouter.ai')


def channel_problems(cfg):
    try:
        from api_provider import settings
        ch = settings(cfg)
    except ValueError as e:
        return ['DeepSeek channel config: ' + str(e)]
    url = urlparse(ch['base_url'])
    if url.scheme != 'https' or url.hostname not in CHANNEL_HOSTS or url.username or url.password or url.port:
        return ['API monitor gateway must use DeepSeek (api.deepseek.com) or OpenRouter pinned to DeepSeek']
    if url.hostname == 'openrouter.ai':
        prov = ch['extra_body'].get('provider') or {}
        order = [str(x).lower() for x in prov.get('order') or []]
        if order != ['deepseek'] or prov.get('allow_fallbacks') is not False or not ch['model'].startswith('deepseek/'):
            return ['OpenRouter channel must pin DeepSeek: deepseek_extra_body {provider: {order: [deepseek], '
                    'allow_fallbacks: false}} and a deepseek/ model']
    return []


CLAUDE_MODELS = ('claude-sonnet-5-5',)   # monitor_provider claude: the monitor model


def claude_problems(cfg):
    """monitor_provider: claude: the model is pinned; the key is only named (amr_secrets reads it brain- and
    scoring-side); no fake provider in a launch config; prices and the batch discount are positive."""
    errors = []
    if str(cfg.get('claude_model', '')) not in CLAUDE_MODELS:
        errors.append(f"claude_model must be one of {CLAUDE_MODELS}")
    name = str(cfg.get('claude_key_name', 'anthropic_key'))
    if not name or '/' in name or name.startswith('.'):
        errors.append('claude_key_name must be a plain file name in the secrets dir')
    if cfg.get('claude_fake_provider'):
        errors.append('claude_fake_provider is for tests only')
    pr = cfg.get('claude_prices_usd') or {}
    if set(pr) != {'input', 'output', 'cache_write', 'cache_read'} or not all(float(v) > 0 for v in pr.values()):
        errors.append('claude_prices_usd needs positive input, output, cache_write and cache_read')
    if not 0 < float(cfg.get('claude_batch_discount', 0.5)) <= 1:
        errors.append('claude_batch_discount must be in (0, 1]')
    if float(cfg.get('deepseek_usd_per_cny', 0)) != 1.0:
        errors.append('monitor_provider claude keeps every cap in USD: deepseek_usd_per_cny must be 1')
    return errors


def check(cfg, harness, lib):
    h, lib = Path(harness).resolve(), Path(lib).resolve()
    errors = []
    if cfg.get('monitor_provider') == 'claude':
        errors += claude_problems(cfg)
    else:
        if not str(cfg.get('deepseek_model','')).strip():
            errors.append('deepseek_model is required')
        if cfg.get('scoring_provider','deepseek') != 'deepseek':
            errors.append('API monitor provider must be deepseek (not anthropic or fake)')
        errors += channel_problems(cfg)
    if float(cfg.get('gpu_hours',0)) != 0 or cfg.get('pool_enabled') or cfg.get('gpu_mode') == 'allocations' or cfg.get('start_allocations') or cfg.get('start_sizes'):
        errors.append('API mode must disable GPU hours, pools and allocations')
    if Path(cfg.get('monitor_lib') or '/nonexistent').resolve() != lib or lib != h / RUNTIME_LIB:
        errors.append('API mode requires the API-monitor runtime library (' + RUNTIME_LIB + ', built by harness/tools/compose.py) '
                      'as both lib_dir and monitor_lib')
    if cfg.get('scoring_ledger_dir') or cfg.get('ledger_dir') or cfg.get('api'):
        errors.append('ledger directory is fixed independently to each SUBDIR/eval/ledger')
    try:
        manifest = json.loads((h / ISOLATION_MANIFEST).read_text())
        for rel, sha in manifest.items():
            if digest(h / rel) != sha:
                errors.append('untrusted API path: ' + rel)
        if digest(lib / 'amr_model/api_client.py') != cfg.get('monitor_client_sha256'):
            errors.append('monitor client does not match the pinned monitor_client_sha256')
        if (lib / 'amr_model/__init__.py').read_text() != 'from .api_client import *\n':
            errors.append('monitor amr_model does not select the API client')
        for rel in ('amr_model/api_client.py','amr_model/api_dev.py','amr_eval/api_runner.py', 'amr_eval/api_run.py'):
            if digest(lib / rel) != digest(h / 'lib' / rel):
                errors.append('container library differs from the harness source: ' + rel)
        if {p.name for p in (lib/'amr_model').iterdir() if p.name != '__pycache__'} != {'__init__.py','api_client.py','api_dev.py'}:
            errors.append('unexpected model code in container library')
    except (OSError, ValueError):
        errors.append('API-monitor runtime or isolation hash manifest is missing (compose the harness with harness/tools/compose.py)')
    # No symlink can redirect the tokenizer or any visible runtime file into host-only code/secrets.
    for root in (lib, lib.parent/'eval'):
        if any(p.is_symlink() for p in root.rglob('*')):
            errors.append('symlinks are not allowed in the API-monitor runtime')
    from api_package import TOKENIZER_FILES
    for name in TOKENIZER_FILES:
        p = Path(cfg.get('model_dir', '')) / name
        if p.is_symlink():
            errors.append('tokenizer bind must be a regular local file: ' + name)
    return errors


def allowed_marker(path, root, kind):
    rel = Path(path).relative_to(root).as_posix()
    return ((kind == 'lib' and rel in ('amr_model/api_client.py', 'amr_model/api_dev.py', 'amr_eval/api_runner.py')) or
            (kind == 'evaluator' and rel in ('api_server.py','api_shard.py','api_launch.py',
                                              # monitor_provider claude: the Claude gateway and batch scorer (hash-pinned)
                                              'claude/claude_gateway.py', 'claude/score_claude.py')))
