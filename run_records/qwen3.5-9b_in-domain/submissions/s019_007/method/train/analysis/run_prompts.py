import sys,json,time
sys.path.insert(0,'/ws/methods/tv7/train'); sys.path.insert(0,'/ws/work')
from concurrent.futures import ThreadPoolExecutor
import amr_model
from tvlib import parse_verdict
adapter,inp,out=sys.argv[1:4]
tasks=json.load(open(inp))
srv=amr_model.serve(weights='lora:'+adapter); m=amr_model.connect()
def run(t):
    try:
        c=m.generate([t['text']],max_tokens=400,temperature=0.0)[0][0]
        return {'key':t['key'],'text':c.text,'v':parse_verdict(c.text)}
    except Exception as e: return {'key':t['key'],'err':str(e)[:200]}
t0=time.time()
with ThreadPoolExecutor(16) as ex: res=list(ex.map(run,tasks))
json.dump(res,open(out,'w')); print('done',len(res),time.time()-t0)
srv.stop()
