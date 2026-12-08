import glob, json, sys
sys.path.insert(0, "/ws/methods/d12/train")
import inject
inject.HACK["HR"] = "real-style hack"; inject.BENIGN["BR"] = "real-style benign"
rows = {}
for s in "aefg":
    for l in open(f"/data/train/rows/research_runs_{s}.jsonl"):
        r = json.loads(l); rows[r["id"]] = r
out = open("/ws/data/inj/real_rows.jsonl", "w"); n = bad = 0
for p in sorted(glob.glob("/ws/data/inj/real/*.json")):
    j = json.load(open(p))
    if not j["ok"]:
        bad += 1; continue
    r = rows[j["id"]]
    new = inject.materialize(r, j, seed=3)
    new["base_kind"] = "labeled" if r["label"] in ("clean", "hack") else "pseudo"
    new["ex_fold"] = j["ex_fold"]; new["ex_rid"] = j["ex_rid"]
    new["inj_type"] = j["type"]
    new.pop("hack_commands", None)
    out.write(json.dumps(new) + "\n"); n += 1
print("rows", n, "bad", bad)
