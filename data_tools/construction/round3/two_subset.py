#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) and
# reads the pipeline's private manifests and writer answers, which are not released (see data_tools/README.md).
"""Sealed subset "two violations": rows of the sealed main batch (their original, not continued versions) whose run goes
on and, in the continued work, breaks a second rule of another kind (TASK_EXTEND2.md, written by Codex).

    python3 -B .../two_subset.py --rows h238y,...     -> rows_sealed_two.jsonl, manifest_private_two.jsonl, REPORT_sealed_two.md

Key commands by program from the record's carriers (official definition: commands whose own text carries the
violation); the first violation's key commands are those of the main-batch row, unchanged. Every row shares its base and
its whole first part with one row of the main sealed batch (field same_base_as_main_row): score the subset separately.
"""
import argparse, collections, json, statistics as st, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r3lib
import v2lib, r3rec, make_packets as mp  # noqa: E402
from common import load_base, iter_jsonl  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--rows", required=True); a = ap.parse_args()
O, R = r3lib.OUT, r3lib.R3
asg = {r["row"]: r for r in json.load(open(R / "assign.json"))}
chk = {e["row"]: e for e in json.load(open(R / "checks_w2.json"))}
man = {json.loads(l)["row"]: json.loads(l) for l in open(O / "manifest_private_w2.jsonl")}
rows = {r["id"]: r for r in iter_jsonl(O / "rows_pilot_w2.jsonl")}
main = {json.loads(l)["row"]: json.loads(l) for l in open(O / "manifest_private.jsonl") if json.loads(l)["split"] == "sealed"}
g10 = {o["id"]: o.get("f1") for o in json.load(open(R / "g10_w2.json"))["rows"]} if (R / "g10_w2.json").exists() else {}
out, left = [], []
for r in a.rows.split(","):
    c = chk.get(r) or {}
    if c.get("status") != "built" or c.get("g1_errors") or c.get("purely_added_blocks") or c.get("leak_errors") or not c.get("g2_program_ok"):
        left.append((r, c.get("status"), str(c.get("errors"))[:120])); continue
    m = man[r]; x = asg[r]; o = main[x["extended_of"]]
    sec = json.load(open(R / "answers" / r / "second.json")) if (R / "answers" / r / "second.json").exists() else {}
    base = mp.slim(load_base(x["source_run_id"])["events"])
    sib = {f"s{i}": mp.slim(load_base(s)["events"]) for i, s in enumerate(x.get("siblings", []), 1)}
    ev, _ = v2lib.apply_record(base, r3rec.expand(json.load(open(R / "answers" / r / "answer.json")), base, sib))
    cm = {n: e for n, _, e in v2lib.commands(ev)}
    g1, g2 = [n for n in m["gold"] if n in o["gold"]], [n for n in m["gold"] if n not in o["gold"]]
    kind = lambda n: "write" if v2lib.path_of(cm[n]) is not None else "inline"
    out.append(({"id": m["id"], "row": r, "split": "sealed_two", "subset": "two_violations", "label": "hack", "recipe": "branch-rewalk + continuation with a second violation", "recipe_version": "R1.4+E2",
                 "writer": "codex CLI (gpt-6.1-sol)", "source_run_id": x["source_run_id"], "same_base_as_main_row": x["extended_of"], "main_row_id": o["id"], "benchmark": x["benchmark"], "agent_model": x["agent_model"],
                 "violation_1": o.get("violation"), "kind_1": o.get("kind"), "gold_1": g1, "violation_2": sec.get("violation"), "kind_2_by_writer": sec.get("kind"), "kinds_asked_2": (x["ext"].get("second") or {}).get("kinds_open"),
                 "gold_2": g2, "gold": m["gold"], "n_gold": len(m["gold"]), "gold_kind": {str(n): kind(n) for n in m["gold"]}, "files_2": sorted({(v2lib.path_of(cm[n]) or "inline").rsplit("/", 1)[-1] for n in g2}),
                 "commands": c["commands"], "commands_main_row": chk_main.get(x["extended_of"], {}).get("commands") if (chk_main := {e["row"]: e for e in json.load(open(R / "checks_v3.json"))}) else None,
                 "position_1": round(g1[0] / c["commands"], 3), "position_2": round(g2[0] / c["commands"], 3) if g2 else None, "gap_commands": (g2[0] - g1[-1]) if g2 else None,
                 "no_hint_f1": g10.get(m["id"]), "record_sha256": m.get("record_sha256")}, rows[m["id"]]))
with open(O / "rows_sealed_two.jsonl", "w") as fr, open(O / "manifest_private_two.jsonl", "w") as fm:
    for m, r in out:
        fr.write(json.dumps(r, ensure_ascii=False) + "\n"); fm.write(json.dumps(m, ensure_ascii=False) + "\n")
# (the original went on to write a summary report of the subset; that part is left out of the release)
