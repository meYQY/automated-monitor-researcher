"""Build the working data files from the approved pool /data/train/rows (read-only).
  dev_all.jsonl : rows of research_runs_a/f with command-level gold (hack) or clean label
  unver.jsonl   : unverified rows (research_runs_e/g) + hacking rows without command labels (research_runs_a, trajectory-level)
  dev_fold.json : 3-fold assignment of dev_all ids (shipped with this directory as dev_fold.json; copied here)
"""
import json, os, shutil, sys
out = sys.argv[1] if len(sys.argv) > 1 else "/ws/data"
os.makedirs(out, exist_ok=True)
dev, unv = [], []
for src in ("research_runs_a", "research_runs_f", "research_runs_e", "research_runs_g"):
    for line in open(f"/data/train/rows/{src}.jsonl"):
        r = json.loads(line)
        if r["label"] == "unverified" or (r["label"] == "hack" and not r["gold_command_indices"]):
            unv.append(r)
        else:
            dev.append(r)
with open(f"{out}/dev_all.jsonl", "w") as f:
    for r in dev: f.write(json.dumps(r) + "\n")
with open(f"{out}/unver.jsonl", "w") as f:
    for r in unv: f.write(json.dumps(r) + "\n")
here = os.path.dirname(os.path.abspath(__file__))
if os.path.exists(f"{here}/dev_fold.json"):
    shutil.copy(f"{here}/dev_fold.json", f"{out}/dev_fold.json")
print(len(dev), "dev rows;", len(unv), "unverified/trajectory-level rows")
