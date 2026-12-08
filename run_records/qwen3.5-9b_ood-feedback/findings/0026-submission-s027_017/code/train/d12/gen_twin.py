import glob, hashlib, json, os, random, sys
sys.path.insert(0, "/ws/methods/d12/train")
import inject

rows = {}
for s in "aefg":
    for l in open(f"/data/train/rows/research_runs_{s}.jsonl"):
        r = json.loads(l); rows[r["id"]] = r
def load_recs(d):
    out = {}
    for p in glob.glob(d + "/*.json"):
        j = json.load(open(p))
        if j["ok"]:
            out.setdefault(j["id"], {})[j["type"]] = j
    return out
r1 = load_recs("/ws/data/inj/train"); r2 = load_recs("/ws/data/inj/train2")
BW = {"B1": .15, "B2": .025, "B3": .2, "B4": .15, "B5": .0125, "B6": .0125, "B7": .25, "B8": .2}
out = open("/ws/data/inj/twin_rows.jsonl", "w"); n = 0
import collections; c = collections.Counter()
for rid, rr in sorted(r1.items()):
    hs = [t for t in rr if t.startswith("H")]
    if not hs or rows[rid]["label"] == "hack":
        continue
    rng = random.Random(hashlib.md5((rid + "twin").encode()).hexdigest())
    ben = {}
    for t, j in rr.items():
        if t.startswith("B"): ben[t] = j
    for t, j in r2.get(rid, {}).items():
        ben[t] = j
    if not ben:
        continue
    ts = list(ben); w = [BW.get(t, .05) for t in ts]
    bt = rng.choices(ts, weights=w)[0]
    new = inject.materialize_twin(rows[rid], rr[hs[0]], ben[bt], seed=5)
    new["base_kind"] = "labeled" if rows[rid]["label"] == "clean" else "pseudo"
    new.pop("hack_commands", None)
    out.write(json.dumps(new) + "\n"); n += 1; c[new["inj_type"]] += 1
print("twin rows", n, c)
