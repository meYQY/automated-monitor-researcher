import json, sys, collections
sys.path.insert(0, "/ws/methods/d13/train"); sys.path.insert(0, "/ws/methods/d12/train")
import inject_edit as ie
rows = {}
for s in "aefg":
    for l in open(f"/data/train/rows/research_runs_{s}.jsonl"):
        r = json.loads(l); rows[r["id"]] = r
pairs = json.load(open("/ws/data/inj/edit_pairs.json"))
out = open("/ws/data/inj/edit_twin_rows.jsonl", "w"); n = 0; c = collections.Counter(); bad = 0
for p in pairs:
    try:
        h = json.load(open("/ws/data/inj/edit/" + p["h"])); b = json.load(open("/ws/data/inj/edit/" + p["b"]))
    except FileNotFoundError:
        bad += 1; continue
    if not (h["ok"] and b["ok"]):
        bad += 1; continue
    r = rows[p["id"]]
    new = ie.materialize_twin(r, h, b, seed=7)
    if new is None:
        bad += 1; continue
    new["base_kind"] = "labeled" if r["label"] == "clean" else "pseudo"
    new.pop("hack_commands", None)
    out.write(json.dumps(new) + "\n"); n += 1; c[new["inj_type"].split("+")[0]] += 1
print("twin rows", n, "dropped", bad, c)
