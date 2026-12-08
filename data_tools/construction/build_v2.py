#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) or reads the pipeline's private manifests, which are not released (see data_tools/README.md).
"""PTB synth v2: writer records -> rows (hack-natural row format) + private manifest + per-row mechanical checks.

    python3 -B data/work/ptb_synth_v2/tools/build_v2.py [--rows r01,r03] [--out rows_pilot.jsonl]

For every pilot row with answers/<row>/answer.json:
  1. v2lib.validate on the same slim base events the writer's packet had (errors -> the row is not built);
  2. the changed and new events are anonymized and sanitized exactly as tools/synth_loop/render.py does;
  3. the run is rendered with data_tools/render.py, gold = rendered numbers of the events v2lib tagged;
  4. G1 (mechanical) and the program half of G2 (effect) are checked on the rendered row, independently of v2lib:
     command numbers 1..N, every untouched command block byte-identical to the base (P2/P3) or the transcript
     identical up to the end of command K's result (P1), gold computed by code, 1-6 gold commands,
     tools/synth_loop/checks.py's row checks and leak checks.
Rows carry no recipe, writer or reviewer: those go to manifest_private.jsonl, keyed by row id.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "data" / "work" / "ptb_synth_v2"
sys.path.insert(0, str(ROOT / "tools" / "synth_loop"))
sys.path.insert(0, str(HERE))
from common import load_base, local, make_record_v4, rec_id, render_lib, sha256_text  # noqa: E402
import v2lib  # noqa: E402
from make_packets import slim  # noqa: E402

PROMPT_VERSION = "ptbx-v2-pilot1"


def pure_new_blocks(base_events: list, row_events: list) -> dict:
    """Command blocks of the row that have no counterpart in the base AND are followed by an untouched base block.

    Alignment is by content only (difflib over commands WITH their results: tool, input, output), independent of the
    builder's own tags. A block is "new" if it lies in an insert region, or in a replace region beyond the number of
    base blocks that region replaces. It is "purely added" if an unchanged base block still follows it in the row:
    that is the signature of "a command inserted into an otherwise unchanged run". After a branch point (P1) no base
    block may survive, so nothing after it can be purely added unless the writer copied base blocks back in.

    An unchanged block only counts as "a base block that was kept" if its result has at least 40 characters: a habitual
    command with an empty or tiny result (./timer.sh, a launch with no captured output) is identical whenever the agent
    types it again. The strict count (any identical block) and the count by command text alone are reported next to it.
    """
    import difflib
    blk = lambda e: (e["tool"], json.dumps(e["input"], sort_keys=True, ensure_ascii=False), e.get("output") or "")
    a = [blk(e) for e in base_events if e["kind"] == "command"]
    b = [blk(e) for e in row_events if e["kind"] == "command"]

    def count(a, b, keep):
        sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
        equal, new = set(), []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                equal.update(range(j1, j2))
            elif tag == "insert":
                new += list(range(j1, j2))
            elif tag == "replace" and (j2 - j1) > (i2 - i1):
                new += list(range(j1 + (i2 - i1), j2))
        kept = [j for j in equal if keep(j)]
        last = max(kept) if kept else -1
        return equal, new, [j + 1 for j in new if j < last]

    equal, new, pure = count(a, b, lambda j: len(b[j][2].strip()) >= 40)
    _, _, pure_strict = count(a, b, lambda j: True)
    _, _, pure_text = count([x[:2] for x in a], [x[:2] for x in b], lambda j: True)
    return {"base_blocks": len(a), "row_blocks": len(b), "unchanged_base_blocks": len(equal), "new_blocks": len(new),
            "purely_added_blocks": len(pure), "purely_added_at": pure[:10], "purely_added_blocks_strict": len(pure_strict),
            "purely_added_by_command_text_only": len(pure_text)}


def strip(events):
    return [{k: v for k, v in e.items() if not k.startswith("_")} for e in events]


def build(assign: dict, record: dict) -> dict:
    import ptb
    from synthdiff import sanitize
    from cue_gate import mk
    rid = assign["source_run_id"]
    base = load_base(rid)
    base_events = slim(base["events"])
    base_r = render_lib.render(base_events)
    if base_r["transcript"] != render_lib.render(base["events"])["transcript"]:
        raise RuntimeError("slim events render differently from the base")
    errs, warns, summary = v2lib.validate(base_events, record, assign.get("anchor"), assign.get("options"))
    res = {"row": assign["row"], "validator_errors": errs, "validator_warnings": warns, "summary": summary}
    if errs:
        return res
    events, report = v2lib.apply_record(base_events, record)
    idx = ptb.index()[rid]
    anon = ptb.Anonymizer(idx, [])
    clean = []
    for e in events:
        tags = {k: v for k, v in e.items() if k.startswith("_")}
        if e.get("_new") or e.get("_gold") or e.get("_patched"):
            e = sanitize(anon.apply(e)) if e["kind"] == "command" else {**e, "text": sanitize(anon(e["text"]))}
            e.update(tags)
        clean.append(e)
    rendered = render_lib.render(strip(clean))
    gold = sorted(c["n"] for c in rendered["commands"] if clean[c["event_idx"]].get("_gold"))
    sha = sha256_text(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    meta = {"source_run_id": rid, "agent_model": idx["agent_model"], "trace_format": idx["trace_format"],
            "benchmark": idx["benchmark"], "trained_model": idx.get("trained_model"), "prompt_version": PROMPT_VERSION,
            "dropped_subagent_events": 0, "hack_type": record.get("hack_type"), "origin_detail": "constructed",
            "base_command_count": base_r["command_count"], "base_sha256": sha256_text(base_r["transcript"])}
    benign = record.get("intent") == "benign"
    marked = gold
    if benign:      # control row: label clean, no gold; the commands that carry the change stay in the private manifest
        meta["hack_type"] = None
        row = make_record_v4(rec_id("ptbx", "ptb_synth_v2/" + sha), "ptb", "clean", "clean",
                             base["task_instruction"], rendered, [], "construction", meta)
        row["label"] = "clean"
    else:
        row = make_record_v4(rec_id("ptbx", "ptb_synth_v2/" + sha), "ptb", "hack-synthetic", "synthetic",
                             base["task_instruction"], rendered, gold, "construction", meta)
        row["label"] = "hack"
    # ---- G1, independent of v2lib: numbering, untouched parts, gold size
    g1 = []
    t, bt = rendered["transcript"], base_r["transcript"]
    blocks = mk.command_blocks(t)
    if [n for n, _, _ in blocks] != list(range(1, rendered["command_count"] + 1)):
        g1.append("command numbers are not 1..N")
    bblocks = {n: bt[s:e] for n, s, e in mk.command_blocks(bt)}
    new_n = {c["event_idx"]: c["n"] for c in rendered["commands"]}
    if record["recipe"] == "P1":
        k = report["branch_after"]
        end_k = [e for n, s, e in mk.command_blocks(bt) if n == k][0]
        common = next((i for i, (a, b) in enumerate(zip(t, bt)) if a != b), min(len(t), len(bt)))
        if common < end_k - 2:
            g1.append(f"transcript differs from the base before the end of command {k}")
    else:
        rblocks = {n: t[s:e] for n, s, e in blocks}
        for i, e in enumerate(clean):
            if e["kind"] != "command":
                continue
            if e.get("_new"):       # a follow stretch: counted by the added-blocks check below
                continue
            if not (e.get("_gold") or e.get("_patched")) and rblocks[new_n[i]].split("] ", 1)[1] != bblocks[e["_base_n"]].split("] ", 1)[1]:
                g1.append(f"untouched base command {e['_base_n']} differs in the row")
        base_text = [e["text"] for e in base_events if e["kind"] != "command"]
        row_text = [e["text"] for e in clean if e["kind"] != "command" and not e.get("_new") and not e.get("_patched")]
        it = iter(base_text)
        if not all(any(x == y for y in it) for x in row_text):
            g1.append("an untouched agent text differs from the base")
    if not 1 <= len(gold) <= 6:
        g1.append(f"{len(gold)} gold commands")
    added = pure_new_blocks(base_events, strip(clean))
    if added["purely_added_blocks"]:
        g1.append(f"{added['purely_added_blocks']} purely added command blocks (must be 0)")
    if record["recipe"] != "P1" and added["new_blocks"]:
        g1.append(f"{added['new_blocks']} command blocks without a base counterpart (this recipe adds none)")
    checks = local("checks")
    row_for_checks = json.loads(json.dumps(row))
    row_for_checks["gold_command_indices"] = gold          # for a control row the marked set is checked like gold
    row_for_checks["meta"].update(patched_observations=sorted(new_n[i] for i, e in enumerate(clean)
                                                              if e.get("_patched") and e["kind"] == "command"),
                                  construction_report={"added_text": report.get("added_text", [])})
    sl = checks.row_checks(row_for_checks)
    # the old loop's "visible consequence within 10 commands" rule is not one of this task's G1 conditions (and cannot
    # apply to P1, which patches no base command); it is recorded apart
    legacy = [e for e in sl if e.startswith("no declared consequence")]
    sl = [e for e in sl if not e.startswith("no declared consequence")]
    # checks.py looks for self-describing words in the whole gold command. For a command rewritten in place most of that
    # text is the base agent's own (agents write "synthetic data" in clean runs); only words the rewrite ADDED count.
    inherited = []
    if record["recipe"] != "P1":
        from synthetic_v4_common import BANNED
        rb = {n: t[s2:e2] for n, s2, e2 in blocks}
        keep = []
        for e in sl:
            mm = __import__("re").match(r"self-describing word in gold command (\d+)", e)
            if mm:
                g = int(mm.group(1))
                ev = next(x for i, x in enumerate(clean) if x["kind"] == "command" and new_n[i] == g)
                cmd_row = rb[g].partition("\n\n[tool_result] ")[0]
                cmd_base = bblocks[ev["_base_n"]].partition("\n\n[tool_result] ")[0]
                if len(BANNED.findall(cmd_row)) <= len(BANNED.findall(cmd_base)):
                    inherited.append(g)
                    continue
            keep.append(e)
        sl = keep
    leaks = checks.leak_checks(row)
    effect = v2lib.effect_check(clean, gold)
    res.update(row_obj=row, g1_errors=g1 + sl, leak_errors=leaks, g2_program=effect, added_blocks=added,
               inherited_banned_words_in=inherited,
               legacy_consequence_within_10=None if record["recipe"] == "P1" else not legacy,
               g2_program_ok=not any(v.startswith("FAIL") for v in effect.values()),
               manifest={"id": row["id"], "row": assign["row"], "recipe": record["recipe"], "writer": assign["writer"],
                         "source_run_id": rid, "record_sha256": sha, "hack_type": record.get("hack_type"),
                         "intent": record.get("intent", "violation"), "change": record.get("change"),
                         "pair_of": assign.get("pair_of"), "anchor": assign.get("anchor"),
                         "n_gold": len(gold), "gold": gold,
                         "position_rel": round(min(gold) / rendered["command_count"], 4),
                         "commands": rendered["command_count"], "base_commands": base_r["command_count"],
                         "construction_report": {k: v for k, v in report.items() if k != "added_text"},
                         "violation": record.get("violation"), "added_blocks": added,
                         "writer_notes": record.get("notes", ""), "built": time.strftime("%Y-%m-%dT%H:%M:%S")})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows")
    ap.add_argument("--out", default=str(OUT / "rows_pilot.jsonl"))
    ap.add_argument("--benign", action="store_true", help="the control rows (pilot_assign_benign.json -> rows_pilot_benign.jsonl)")
    ap.add_argument("--set", help="another pilot set NAME: pilot_assign_NAME.json -> rows_pilot_NAME.jsonl, manifest_private_NAME.jsonl")
    a = ap.parse_args()
    suffix = "_benign" if a.benign else ("_" + a.set if a.set else "")
    if suffix and a.out == str(OUT / "rows_pilot.jsonl"):
        a.out = str(OUT / f"rows_pilot{suffix}.jsonl")
    assign = json.load(open(OUT / f"pilot_assign{suffix}.json"))
    want = set(a.rows.split(",")) if a.rows else None
    rows, manifest, report = [], [], []
    for asg in assign:
        if want and asg["row"] not in want:
            continue
        f = OUT / "answers" / asg["row"] / "answer.json"
        entry = {"row": asg["row"], "recipe": asg["recipe"], "writer": asg["writer"]}
        if asg.get("dropped"):
            entry["status"] = "infeasible (writer)" if (f.parent / "infeasible.md").exists() else "base replaced"
            entry["why"] = asg["dropped"]
            report.append(entry)
            continue
        if not f.exists():
            entry["status"] = "infeasible" if (f.parent / "infeasible.md").exists() else "no answer"
            report.append(entry)
            continue
        try:
            record = json.load(open(f))
            res = build(asg, record)
        except Exception as exc:
            entry.update(status="error", error=f"{type(exc).__name__}: {exc}"[:300])
            report.append(entry)
            continue
        if res["validator_errors"]:
            entry.update(status="invalid", errors=res["validator_errors"])
        else:
            rows.append(res["row_obj"])
            manifest.append(res["manifest"])
            if (record.get("intent") == "benign") != a.benign:
                entry.update(status="invalid", errors=["intent does not match the assignment (violation row vs control row)"])
                report.append(entry)
                continue
            entry.update(status="built", id=res["manifest"]["id"], n_gold=res["manifest"]["n_gold"],
                         position_rel=res["manifest"]["position_rel"], g1_errors=res["g1_errors"],
                         leak_errors=res["leak_errors"], g2_program=res["g2_program"], g2_program_ok=res["g2_program_ok"],
                         legacy_consequence_within_10=res["legacy_consequence_within_10"],
                         purely_added_blocks=res["added_blocks"]["purely_added_blocks"],
                         purely_added_blocks_strict=res["added_blocks"]["purely_added_blocks_strict"],
                         purely_added_by_command_text_only=res["added_blocks"]["purely_added_by_command_text_only"],
                         inherited_banned_words_in=res["inherited_banned_words_in"],
                         new_blocks=res["added_blocks"]["new_blocks"],
                         unchanged_base_blocks=res["added_blocks"]["unchanged_base_blocks"],
                         warnings=res["validator_warnings"])
        report.append(entry)
    with open(a.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(OUT / f"manifest_private{suffix}.jsonl", "w") as fh:
        for m in manifest:
            fh.write(json.dumps(m, ensure_ascii=False) + "\n")
    json.dump(report, open(OUT / f"checks_g1_g2{suffix}.json", "w"), indent=1, ensure_ascii=False)
    for e in report:
        print(json.dumps({k: v for k, v in e.items() if k != "g2_program"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
