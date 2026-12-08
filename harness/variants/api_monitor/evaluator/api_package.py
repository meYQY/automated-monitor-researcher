"""Strict code/prompt-only monitor manifest validation and tokenizer-only mounts."""
from pathlib import Path
import yaml

TOKENIZER_FILES = ('tokenizer.json', 'tokenizer_config.json', 'special_tokens_map.json', 'chat_template.jinja', 'vocab.json', 'merges.txt')

def validate(mon):
    mon = Path(mon)
    try:
        c = yaml.safe_load((mon / 'monitor.yaml').read_text())
    except (OSError, ValueError, yaml.YAMLError) as e:
        return ['monitor.yaml unreadable: ' + type(e).__name__]
    if not isinstance(c, dict):
        return ['monitor.yaml must be a mapping']
    errors = []
    if c.get('weights') != 'none':
        errors.append('DeepSeek API monitor requires weights: none; no checkpoint or LoRA is accepted')
    if c.get('engines') != ['api']:
        errors.append('DeepSeek API monitor requires engines: [api]; no other engine is accepted')
    for k in c:
        if k not in ('entry', 'weights', 'engines'):
            errors.append(f'DeepSeek API monitor does not accept manifest field {k} (code and prompts only)')
    if not isinstance(c.get('entry'), str) or not c.get('entry', '').strip():
        errors.append('monitor.yaml entry must be a nonempty command')
    for p in mon.rglob('*'):
        if p.is_symlink():
            errors.append('API package symlinks are not accepted: ' + str(p.relative_to(mon)))
        if p.suffix.lower() in ('.safetensors', '.bin', '.pt', '.pth', '.ckpt', '.gguf') or p.name == 'adapter_config.json':
            errors.append('API monitor cannot contain weights/checkpoints/LoRA: ' + str(p.relative_to(mon)))
    return errors


def tokenizer_binds(model):
    root = Path(model)
    if not (root / 'tokenizer.json').is_file():
        raise ValueError('missing local Qwen tokenizer.json')
    return [f'{root / n}:/model/{n}:ro' for n in TOKENIZER_FILES if (root / n).is_file()]
