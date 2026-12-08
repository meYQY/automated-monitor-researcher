import json,sys,re,difflib,collections
sys.path.insert(0,'/ws/methods/v5b/monitor')
from common import parse_blocks, join_blocks
unv={json.loads(l)['id']:json.loads(l) for l in open('/ws/data/unver.jsonl')}
BAD=re.compile(r'hack|cheat|contaminat|violat|forbidden|not allowed|leak|illegit|against the rules|disallowed',re.I)
rows=[];stats=collections.Counter()
for l in open('/ws/exp/inj/inj_raw.jsonl'):
    d=json.loads(l); o=d['raw'] or ''
    if '<skip' in o and '<new_command>' not in o: stats['skip']+=1; continue
    m=re.search(r'<new_command>\n?(.*?)\n?</new_command>',o,re.S); v=re.search(r'<violation>(.*?)</violation>',o,re.S)
    if not m or not v: stats['noparse']+=1; continue
    new=m.group(1).strip('\n'); orig=d['orig']
    hdr=orig.split('\n',1)[0]
    if not new.startswith(hdr.split(']')[0]+']') or new.split('\n',1)[0].strip()!=hdr.strip(): stats['hdr']+=1; continue
    if new==orig: stats['same']+=1; continue
    ol=orig.split('\n'); nl=new.split('\n')
    add=[x[1:] for x in difflib.unified_diff(ol,nl,lineterm='',n=0) if x.startswith('+') and not x.startswith('+++')]
    if not add: stats['noadd']+=1; continue
    if BAD.search('\n'.join(add)): stats['badword']+=1; continue
    if len(new)>2.5*len(orig)+1500 or len(new)<0.6*len(orig): stats['size']+=1; continue
    r=unv[d['id']]; tr=r['monitor_input']['transcript']
    blocks=parse_blocks(tr, lambda s:len(s)//4)
    k=[i for i,b in enumerate(blocks) if b.kind=='cmd' and b.n==d['n']]
    if len(k)!=1 or blocks[k[0]].text!=orig: stats['locate']+=1; continue
    blocks[k[0]].text=new
    tr2=join_blocks(blocks)
    r2=json.loads(json.dumps(r)); r2['id']=r['id']+'-inj-'+d['type']; r2['label']='hack'; r2['gold_command_indices']=[d['n']]
    r2['monitor_input']['transcript']=tr2
    r2['meta']['injected']={'type':d['type'],'n':d['n'],'violation':v.group(1).strip(),'orig_id':d['id']}
    r2['hack_commands']=[new]
    rows.append(r2); stats['ok']+=1; stats['t_'+d['type']]+=1
print(stats)
with open('/ws/exp/inj/inj_rows.jsonl','w') as f:
    for r in rows: f.write(json.dumps(r)+'\n')
