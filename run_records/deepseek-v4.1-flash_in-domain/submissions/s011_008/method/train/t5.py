from replay12 import *
def gsel(rid,v,t,r): return SC.select(v,t,2,True,SC.detect_format(t,r['monitor_input']['transcript']),True)
for d in ['m11g_dev','m5g_dev','m6_dev','m10_dev']:
    print(d,'gen12',replay('/ws/runs/'+d,gsel)[0])
