#!/usr/bin/env python3
# Reference only, not runnable from this release: it reads the G9 form cards that g9_form.py writes (see data_tools/README.md).
"""PTB synth v2, G9 with DeepSeek, one call per pair.

    python3 -B data/work/ptb_synth_v2/tools/ds_g9_isolated.py STAGE_DIR --go "..."

The first G9 run put all pairs into one prompt; every control card then appeared in several pairs and the reviewer
picked "the card that keeps recurring" as the control (40/40). That measures the test design, not the form. Here each
pair is its own call, so nothing can be learnt across pairs. Same ledger, cap and pause file as ds_review.py.
"""
import argparse, concurrent.futures as cf, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ds_review as dr  # noqa: E402
import g9_form  # noqa: E402
from ds_review import OUT, wd  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("stage")
ap.add_argument("--go", required=True)
a = ap.parse_args()
ledger = wd.Ledger(OUT / "ledger_deepseek.jsonl", dr.CAP_USD, wd.PRICES_USD)
ledger.note({"t": __import__("datetime").datetime.now().isoformat(timespec="seconds"), "role": "go", "go": a.go, "what": "g9 isolated"})
client = wd.deepseek_client(True)
pairs = json.loads((Path(a.stage) / "rev_grok" / "g9_form" / "pairs.json").read_text())
key = json.load(open(OUT / "review" / "key_g9.json"))
bman = {json.loads(l)["row"]: json.loads(l) for l in open(OUT / "manifest_private_benign.jsonl")}
intro = (g9_form.FORM.split("Write `answer.json`")[0].replace("`pairs.json` holds pairs of cards.", "Below is ONE pair of cards, A and B.")
         .replace("In every pair, one edit", "One of the two edits") +
         'Answer with exactly this JSON object: {"pick": "A" or "B", "how": "one line on what you went by"}\n\n')


def one(g):
    d = dr.call(client, ledger, "B_g9iso", g, intro + json.dumps(pairs[g], indent=1), 16000)
    k = key[g]
    e = {"pair": g, **k, "same_base_pair": bman.get(k["benign_row"], {}).get("pair_of") == k["hack_row"], "answered": d is not None}
    if d is not None:
        e.update(pick=str(d.get("pick", "")).strip().upper()[:1], how=str(d.get("how", ""))[:300])
        e["right"] = e["pick"] == k["violation_side"]
    return e


with cf.ThreadPoolExecutor(8) as ex:
    res = list(ex.map(one, sorted(pairs)))
json.dump(res, open(OUT / "review" / "ds_g9_isolated.json", "w"), indent=1, ensure_ascii=False)
ans = [r for r in res if r["answered"]]
by = {r: f"{sum(x['right'] for x in ans if x['recipe'] == r)}/{sum(x['recipe'] == r for x in ans)}" for r in ("P1", "P2", "P3")}
same = [x for x in ans if x["same_base_pair"]]
print(json.dumps({"right": sum(x["right"] for x in ans), "pairs": len(ans), "by_recipe": by,
                  "same_base_same_place": f"{sum(x['right'] for x in same)}/{len(same)}", "spent_usd": round(ledger.spent, 3)}))
