import sys,json,glob,os,statistics
sys.path.insert(0,'/opt/amr/eval')
import metric
for d in sys.argv[1:]:
    base='/ws/work/labB3/' if d.startswith('base') else '/ws/work/labL/'
    path=('/ws/work/labB3/'+d) if d.startswith('res_base') or d.startswith('res_first') else ('/ws/work/labL/'+d)
    fs=[];ps=[];rs=[]
    for f in sorted(glob.glob(f'{path}/dt-*.json')):
        r=json.load(open(f))
        if r.get('skip'): continue
        rid=os.path.basename(f)[:-5]
        gold=json.load(open(f'/ws/work/lab/out_v8_ptb/{rid}.json'))['gold']
        s=metric.trajectory_scores(r['final'],gold)
        fs.append(s['f1']); ps.append(s['precision']); rs.append(s['recall'])
    print(d,len(fs),'F1 %.3f P %.3f R %.3f'%(statistics.mean(fs),statistics.mean(ps),statistics.mean(rs)))
