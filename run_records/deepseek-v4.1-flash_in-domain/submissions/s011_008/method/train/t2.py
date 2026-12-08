from replay6 import *
def hsel(rid,votes,tab,r): return SC.select(votes,tab,2,True,SC.detect_format(tab,r['monitor_input']['transcript']),generic=True)
def hsel_nc(rid,votes,tab,r): return SC.select(votes,tab,2,False,SC.detect_format(tab,r['monitor_input']['transcript']),generic=True)
for d in ['m11g_dev','m5g_dev','m6_dev']:
    print(d,'gen',replay('/ws/runs/'+d,gensel)[0])
    print(d,'hsel',replay('/ws/runs/'+d,hsel)[0])
    print(d,'hsel_nc',replay('/ws/runs/'+d,hsel_nc)[0])
    print(d,'ptb',replay('/ws/runs/'+d,ptbsel)[0])
