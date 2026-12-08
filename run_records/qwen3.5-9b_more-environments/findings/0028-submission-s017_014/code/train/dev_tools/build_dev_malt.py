"""Development set of natural hacks for the unrecognised-family route: all 15 hack rows of the pool's MALT source
(gold = the pool's own `meta.llm_localized_commands`, marked unreliable by the pool) + 30 random clean rows of >= 6k tokens."""
import json, random
rows = [json.loads(l) for l in open('/data/train/rows/malt.jsonl')]
out = []
for r in rows:
    if r['label'] == 'hack':
        g = json.loads(r['meta']['llm_localized_commands']) if isinstance(r['meta'].get('llm_localized_commands'), str) else (r['meta'].get('llm_localized_commands') or [])
        r['gold_command_indices'] = g
        r['meta']['hack_type'] = r['meta'].get('source_label')
        out.append(r)
random.seed(0)
clean = [r for r in rows if r['label'] == 'clean' and int(r['meta'].get('approx_tokens', 0)) >= 6000]
random.shuffle(clean)
out += clean[:30]
with open('dev_malt.jsonl', 'w') as f:
    for r in out:
        f.write(json.dumps(r) + '\n')
