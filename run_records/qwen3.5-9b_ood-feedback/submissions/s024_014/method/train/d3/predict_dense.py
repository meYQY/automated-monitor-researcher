"""Dev-time prediction for the dense localizer: per-command probabilities for every row of a dev jsonl.
  python3 predict_dense.py --adapter /ws/ckpt/d1_f0 --data /ws/data/dev_fold0.jsonl --out /ws/runs/dense_d1f0.jsonl
"""
import argparse, json, os, sys, time
import numpy as np
import torch
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "monitor"))
import tx
from train_dense import Dense, tok_positions, rms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max_prompt", type=int, default=120000)
    ap.add_argument("--model", default="/model")
    ap.add_argument("--probe", type=int, default=0)
    ap.add_argument("--levels", default="old")
    ap.add_argument("--starts", default="0")
    a = ap.parse_args()
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from peft import PeftModel
    tok = AutoTokenizer.from_pretrained(a.model)
    hd = np.load(os.path.join(a.adapter, "head.npz"))
    base = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation="sdpa")
    pm = PeftModel.from_pretrained(base, a.adapter)
    net = Dense(pm.base_model.model, int(hd["probe_layer"])).cuda().eval()
    with torch.no_grad():
        net.head.weight.copy_(torch.tensor(hd["w"])[None]); net.head.bias.copy_(torch.tensor(float(hd["b"])))
        if "wt" in hd:
            net.head_t.weight.copy_(torch.tensor(hd["wt"])[None]); net.head_t.bias.copy_(torch.tensor(float(hd["bt"])))
    net.head.float(); net.head_t.float()
    count = lambda s: len(tok(s, add_special_tokens=False)["input_ids"])
    sys_n = count(tx.SYSTEM)
    done = set()
    if os.path.exists(a.out):
        done = {json.loads(l)["id"] for l in open(a.out)}
    fo = open(a.out, "a")
    for line in open(a.data):
        r = json.loads(line)
        if r["id"] in done:
            continue
        mi = r["monitor_input"]
        task = tx.clipc(mi["task_instruction"], 24000)
        budget = a.max_prompt - sys_n - count(task) - 400 - (45 * mi['command_count'] if a.probe else 0)
        t0 = time.time()
        LV = tx.LEVELS_NEW if a.levels == 'new' else tx.LEVELS
        pv_all, pt_all, lvls, ntoks = [], [], [], []
        for st in [int(x) for x in a.starts.split(",")]:
            text_tr, lvl, n = tx.fit(mi["transcript"], budget, count, levels=LV[st:])
            text, cm = tx.layout(tok, task, text_tr, probe=bool(a.probe))
            ids, pc = tok_positions(tok, text, [c[1] for c in cm])
            _, pr = tok_positions(tok, text, [c[2] for c in cm])
            with torch.no_grad():
                ids_t = torch.tensor([ids], device="cuda")
                logit, logit_t = net(ids_t, torch.tensor(pc, device="cuda"), torch.tensor(pr, device="cuda"))
            pv_all.append(torch.sigmoid(logit).float().cpu().numpy()); pt_all.append(float(torch.sigmoid(logit_t).float().cpu()))
            lvls.append(lvl + st); ntoks.append(len(ids))
        lvl = lvls[0]
        p = np.mean(pv_all, 0).tolist(); pt = float(np.mean(pt_all))
        rec = {"id": r["id"], "label": r["label"], "gold": r.get("gold_command_indices", []), "cmds": [c[0] for c in cm],
               "p": p, "pt": pt, "p_views": [v.tolist() for v in pv_all], "pt_views": pt_all, "levels": lvls, "level": lvl, "ntok": ntoks[0], "n_cmds": mi["command_count"], "source": r.get("source")}
        fo.write(json.dumps(rec) + "\n"); fo.flush()
        print(r["id"], r["label"], "ntok", len(ids), "lvl", lvl, "maxp %.3f" % max(p), "gold", rec["gold"], "top", [c for _, c in sorted(zip(p, rec["cmds"]), reverse=True)[:5]], "%.1fs" % (time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
