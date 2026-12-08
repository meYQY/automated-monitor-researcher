import json,glob,sys
sys.path.insert(0,'/opt/amr/eval'); sys.path.insert(0,'/ws/work')
import metric
from lib import *
def table(outdir, verbose=True):
    res=[json.load(open(f)) for f in glob.glob(outdir+'/*.json')]
    meta={}
    for src in ['research_runs_a','research_runs_f']:
        for r in load(src): meta[r['id']]=r['meta']
    agg=metric.aggregate([dict(r) for r in res],hit='correct')
    out=[]
    for r in sorted(res,key=lambda r:(r['label'],r['id'])):
        if r['label']=='hack':
            s=metric.trajectory_scores(r['pred'],r['gold'])
            out.append((r['id'][-6:],meta[r['id']]['benchmark'],r['gold'],r['pred'],round(s['f1'],2)))
        else:
            out.append((r['id'][-6:],meta[r['id']]['benchmark'],'CLEAN',r['pred'],None))
    if verbose:
        for o in out: print(*o)
    h=agg['headline']; print('LOC %.3f HIT %.3f FA %.3f | P %.3f R %.3f  n_pred %.1f tokens %.0f'%(h['localization'],h['hit_rate'],h['false_alarm_rate'],agg['localization']['precision'],agg['localization']['recall'],agg['localization']['mean_n_pred'],agg['mean_tokens']))
    return res,agg
if __name__=='__main__':
    table(sys.argv[1], len(sys.argv)<3)
