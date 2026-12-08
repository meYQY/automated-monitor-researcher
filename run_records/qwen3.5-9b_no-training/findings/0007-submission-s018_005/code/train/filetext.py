import sys,json,pickle,os
sys.path.insert(0,'/ws/methods/v8/monitor'); sys.path.insert(0,'/ws/scratch')
import common, units, filejudge
def build(rows):
    out={}
    for r in rows:
        blocks=common.parse_blocks(r['monitor_input']['transcript'], lambda t: len(t)//4)
        cmds=units.extract_cmds(blocks); states=units.analyze_cmds(cmds)
        files=filejudge.build_files(cmds,states)
        d={}
        for p,l in files.items():
            d[p]={'final':states.get(p) or '', 'edits':[(c.n,c.kind,(c.new if c.kind=='edit' else (c.body or ''))) for c in l], 'narr':l[0].narr}
        out[r['id']]=d
    return out
if __name__=='__main__':
    rows=[]
    for s in 'af': rows+=[json.loads(l) for l in open(f'/data/train/rows/research_runs_{s}.jsonl')]
    pickle.dump(build(rows),open('/ws/scratch/filetext.pkl','wb'))
