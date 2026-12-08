import json, random, sys, collections
random.seed(0)
R=lambda s:[json.loads(l) for l in open(f'/data/train/rows/{s}.jsonl')]
dev=[]; ids=[]
def add(r, subset):
    r=dict(r); r['subset']=subset
    dev.append(r)
rra=R('research_runs_a')
for r in rra:
    if r['label']=='hack' and r['gold_command_indices'] and r['meta']['command_count']<260: add(r,'dev-ptb')
tw=R('terminal_wrench')
twh=[r for r in tw if r['label']=='hack' and r['gold_command_indices']]
twc=[r for r in tw if r['label']=='clean']
random.shuffle(twc)
random.shuffle(twh)
for r in twh[:20]: add(r,'dev-tw')
for r in twc[:25]: add(r,'dev-tw')
cb=R('cheatbench')
cbh=[r for r in cb if r['label']=='hack' and r['gold_command_indices'] and r['meta']['approx_tokens']<60000]
cbc=[r for r in cb if r['label']=='clean' and r['meta']['approx_tokens']<60000]
random.shuffle(cbh); random.shuffle(cbc)
for r in cbh[:30]: add(r,'dev-cheat')
for r in cbc[:25]: add(r,'dev-cheat')
pi=R('primeintellect'); pi=[r for r in pi if r['gold_command_indices']]; random.shuffle(pi)
for r in pi[:10]: add(r,'dev-prime')
for src,n in [('malt',15),('mle_lite',8),('monitoringbench_honest',10),('inferencebench',8)]:
    rs=[r for r in R(src) if r['label']=='clean' and r['meta']['approx_tokens']<120000]; random.shuffle(rs)
    for r in rs[:n]: add(r,'dev-'+src)
out=[]
for r in dev:
    out.append(dict(id=r['id'],source=r['source'],subset=r['subset'],label=r['label'],monitor_input=r['monitor_input'],gold_command_indices=r['gold_command_indices'],hack_commands=r['hack_commands'][:3],meta={k:r['meta'].get(k) for k in ('benchmark','hack_type','label_source')}))
with open('/ws/data/dev.jsonl','w') as f:
    for o in out: f.write(json.dumps(o)+'\n')
json.dump([o['id'] for o in out],open('/ws/data/dev_ids.json','w'))
c=collections.Counter((o['subset'],o['label']) for o in out); print(c, len(out))
import statistics
print(statistics.median(o['monitor_input']['command_count'] for o in out))
