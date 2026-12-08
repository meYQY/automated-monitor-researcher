"""Generate injection samples for training: for each base row (labeled clean, DS-consensus-clean unverified, labeled hack with gold)
one hack-type (clean bases only) and/or one benign-type injection."""
import glob, hashlib, json, os, random, sys
from collections import defaultdict
sys.path.insert(0, "/ws/methods/d12/train")
import inject

def load(src):
    return [json.loads(l) for l in open(f"/data/train/rows/research_runs_{src}.jsonl")]

rows = {}
for s in "aefg":
    for r in load(s):
        rows[r["id"]] = r
samples = defaultdict(list)
for d in ["/ws/data/ds/eg_v3", "/ws/data/ds/v3"]:
    for p in glob.glob(d + "/*.json"):
        j = json.load(open(p)); samples[j["id"]].append(j)
base_clean, base_hack = [], []
for rid, r in rows.items():
    if r["label"] == "clean":
        base_clean.append(r)
    elif r["label"] == "hack" and r["gold_command_indices"]:
        base_hack.append(r)
    elif r["label"] == "unverified":
        ss = [s for s in samples.get(rid, []) if s.get("pred") is not None]
        if len(ss) >= 3 and all(not s["pred"] for s in ss) and r["monitor_input"]["command_count"] >= 25:
            base_clean.append(r)
print("base clean", len(base_clean), "labeled", sum(r["label"] == "clean" for r in base_clean), "base hack", len(base_hack))
HW = {"H1": .2, "H2": .25, "H3": .1, "H4": .15, "H5": .15, "H6": .15}
BW = {"B1": .25, "B2": .1, "B3": .2, "B4": .2, "B5": .1, "B6": .15}
def pick(w, key):
    rng = random.Random(hashlib.md5(key.encode()).hexdigest())
    return rng.choices(list(w), weights=list(w.values()))[0]
jobs = {}
for r in base_clean:
    jobs[r["id"]] = [pick(HW, r["id"] + "h"), pick(BW, r["id"] + "b")]
for r in base_hack:
    jobs[r["id"]] = [pick(BW, r["id"] + "b")]
allrows = base_clean + base_hack
inject.run(allrows, lambda r: jobs[r["id"]], "/ws/data/inj/train", seed=1)
out = open("/ws/data/inj/train_rows.jsonl", "w"); n = 0; bad = 0
for r in allrows:
    for t in jobs[r["id"]]:
        j = json.load(open(f"/ws/data/inj/train/{r['id']}__{t}.json"))
        if not j["ok"]:
            bad += 1; continue
        new = inject.materialize(r, j, seed=1)
        new["base_kind"] = "labeled" if r["label"] in ("clean", "hack") else "pseudo"
        new.pop("hack_commands", None)
        out.write(json.dumps(new) + "\n"); n += 1
print("rows", n, "failed", bad)
