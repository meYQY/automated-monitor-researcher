import sys,shutil,yaml,os,json
# usage: mkvar.py SRC DST 'json overrides (nested dict, merged)'
src,dst,ov=sys.argv[1],sys.argv[2],json.loads(sys.argv[3])
if os.path.exists(dst): shutil.rmtree(dst)
shutil.copytree(src,dst,ignore=shutil.ignore_patterns('__pycache__'))
p=os.path.join(dst,'monitor','config.yaml')
c=yaml.safe_load(open(p))
def merge(a,b):
    for k,v in b.items():
        if isinstance(v,dict) and isinstance(a.get(k),dict): merge(a[k],v)
        else: a[k]=v
merge(c,ov)
yaml.safe_dump(c,open(p,'w'),sort_keys=False)
print('ok',dst)
