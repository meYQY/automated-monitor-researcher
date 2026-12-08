"""Generate edit-injection records (hack edit + benign edit on different files of the same clean base transcript)."""
import glob, hashlib, json, os, random, sys
from collections import defaultdict
sys.path.insert(0, "/ws/methods/d13/train"); sys.path.insert(0, "/ws/methods/d12/train")
import inject_edit as ie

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
base = []
for rid, r in rows.items():
    if r["label"] == "clean":
        base.append(r)
    elif r["label"] == "unverified":
        ss = [s for s in samples.get(rid, []) if s.get("pred") is not None]
        if len(ss) >= 3 and all(not s["pred"] for s in ss) and r["monitor_input"]["command_count"] >= 25:
            base.append(r)
HW = {"H11": .2, "H12": .08, "H13": .2, "H14": .12, "H15": .15, "H16": .05, "H17": .2}
BW = {"B11": .2, "B12": .2, "B13": .15, "B14": .1, "B15": .1, "B16": .15, "B17": .1}
def pick(w, rng):
    return rng.choices(list(w), weights=list(w.values()))[0]
plan = defaultdict(list); pairs = []
for r in base:
    rng = random.Random(hashlib.md5((r["id"] + "edit").encode()).hexdigest())
    cands = ie.candidates(r, rng)
    byp = {}
    for p, c, k in cands:
        byp.setdefault(p, (p, c, k))
    ps = list(byp.values()); rng.shuffle(ps)
    npairs = 2 if len(ps) >= 5 else 1 if len(ps) >= 2 else 0
    for i in range(npairs):
        a, b = ps[2 * i], ps[2 * i + 1]
        th, tb = pick(HW, rng), pick(BW, rng)
        plan[r["id"]].append((th, a[0], a[1], a[2]))
        plan[r["id"]].append((tb, b[0], b[1], b[2]))
        pairs.append({"id": r["id"], "h": f"{r['id']}__{th}__{a[2]}.json", "b": f"{r['id']}__{tb}__{b[2]}.json"})
print("bases", len(base), "with pairs", len(plan), "pairs", len(pairs), "calls", sum(len(v) for v in plan.values()))
json.dump(pairs, open("/ws/data/inj/edit_pairs.json", "w"))
if "--dry" in sys.argv:
    sys.exit()
# NOTE: records are keyed id__type.json -> two pairs with the same type on one base would collide: enforce distinct types
ie.run([rows[i] for i in plan], plan, "/ws/data/inj/edit", seed=0)
