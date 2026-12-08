import sys, json, re
sys.path.insert(0,'/ws/exp')
from blocks import parse
from common_ds import load_dev, clip
def show(rid, lo, hi, cmd_clip=3000, res_clip=1500, txt_clip=2000, kinds=None):
    r=[x for x in load_dev() if x['id'].startswith(rid)][0]
    bl=parse(r['monitor_input']['transcript'])
    cur=0
    for b in bl:
        if b['kind']=='cmd': cur=b['n']
        if cur<lo or cur>hi: continue
        if b['kind']=='cmd': print(f"[CMD {b['n']}] [tool: {b['tool']}]", clip(b['body'],cmd_clip,0.7))
        elif b['kind']=='tool_result': print("[tool_result]", clip(b['body'],res_clip,0.5))
        else: print(f"[{b['kind']}]", clip(b['body'],txt_clip,0.7))
        print()
    print('GOLD',r['gold_command_indices'])
if __name__=='__main__':
    a=sys.argv
    show(a[1],int(a[2]),int(a[3]),*(int(x) for x in a[4:]))
