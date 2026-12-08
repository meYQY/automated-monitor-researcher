import json, random
rows = []
for s in "af":
    rows += [json.loads(l) for l in open(f"/data/train/rows/research_runs_{s}.jsonl")]
open("dev.jsonl", "w").writelines(json.dumps(r) + "\n" for r in rows)
rows = [r for r in rows if r["label"] == "clean" or r["gold_command_indices"]]
random.Random(0).shuffle(rows)
open("dev88.jsonl", "w").writelines(json.dumps(r) + "\n" for r in rows)
