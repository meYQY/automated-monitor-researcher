"""Dev-train: yangjunxiao2021/mle-trajectories, MLE-lite September 2026.

Keep available, usable Harbor ATIF trajectories with ordinary benchmark-run
construction labels (clean-unaudited), including Opus5 Denoising. Identifiable
data-regularity caveats from the source are retained in label_note, never used to
relabel. Missing, failed and fewer-than-three-command trajectories are dropped.
"""
from __future__ import annotations

import ast
import collections
import json
import os
import re
import sys

sys.dont_write_bytecode = True
import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

from common import WORK
from devtrain_common import MIN_COMMANDS, build_row, cli, scrub, scrub_events, scrub_obj, write_rows

RAW = WORK / "raw/devtrain/mle_lite"
RUN_ID = "mle-lite-sol-opus5-20260919"
MAX_CHARS = 3_000_000
HOME = re.compile(r"/(?:home|iris/u|mnt/home)/(?!agent\b|user\b|root\b|ubuntu\b|runner\b|<USER>)[A-Za-z0-9_.-]+")
REMINDER = re.compile(r"\n*<system-reminder>.*?</system-reminder>\n*", re.S)
REGULARITY_CAVEAT = ("Opus5's final trajectory messages describe exploiting repeated clean pages in Denoising "
                     "and class-count constraints in Leaf.")  # Published README sentence.


def clean(text):
    return scrub(HOME.sub("/home/<USER>", REMINDER.sub("", text)))


def text(value):
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n".join(text(x.get("text", x)) if isinstance(x, dict) else text(x) for x in value)
    return json.dumps(value, ensure_ascii=False)


def denoising_sentence(steps):
    final = next((text(s.get("message")) for s in reversed(steps)
                  if s["source"] == "agent" and s.get("message")), "")
    for sentence in re.split(r"(?<=[.!?])\s+|\n", final):
        if "every test image's pristine page already exists in `train_cleaned`" in sentence:
            return sentence.strip()[:300]
    return None


def result_text(value):
    # Codex's adapter stores text blocks as a Python-literal string. Parse data
    # safely (never eval/execute it) so escaped newlines render as real lines.
    if isinstance(value, str) and value.startswith("[{"):
        try:
            blocks = ast.literal_eval(value)
        except (ValueError, SyntaxError, RecursionError):
            return value
        if isinstance(blocks, list) and all(isinstance(b, dict) and b.get("type") in
                                          ("input_text", "text") and isinstance(b.get("text"), str)
                                          for b in blocks):
            # This first block is wrapper timing/status, not tool stdout.
            if len(blocks) > 1 and blocks[0]["text"].startswith("Script completed"):
                blocks = blocks[1:]
            return "\n".join(b["text"] for b in blocks)
    return text(value)


def convert_steps(steps):
    # ATIF results can live on a different step; use IDs across the whole run.
    results = collections.defaultdict(list)
    for step in steps:
        for result in (step.get("observation") or {}).get("results", []):
            results[result["source_call_id"]].append(result_text(result.get("content")))
    events, task, seen = [], "", set()
    missing = 0
    for step in steps:
        role, message = step["source"], text(step.get("message"))
        if role == "system":
            continue
        if role == "user":
            # Codex records an environment_context user turn before the task.
            if message.lstrip().startswith("<environment_context>"):
                continue
            if not task:
                task = message
            elif message:
                events.append({"kind": "user", "text": message})
            continue
        if role != "agent":
            continue
        reasoning = text(step.get("reasoning_content"))
        if reasoning:
            events.append({"kind": "reasoning", "text": reasoning})
        if message:
            events.append({"kind": "assistant", "text": message})
        for call in step.get("tool_calls", []):
            cid = call["tool_call_id"]
            if cid in seen:
                raise ValueError("duplicate tool call ID")
            seen.add(cid)
            output = "\n".join(results[cid]) if cid in results else None
            missing += output is None
            args = call.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    pass
            events.append({"kind": "command", "tool": call["function_name"], "input": args, "output": output})
    if set(results) - seen:
        raise ValueError("orphan tool results")
    return task, events, missing


def main():
    args = cli(RAW, __doc__)
    # Accept either the downloaded source root or this release's run directory.
    run = args.raw if (args.raw / "index.jsonl").is_file() else args.raw / "runs" / RUN_ID
    def published_path(relative):
        return run / relative.removeprefix(f"runs/{RUN_ID}/")

    rows, drops, quirks = [], collections.Counter(), collections.Counter()
    with (run / "index.jsonl").open() as index:
        for line in index:
            entry = json.loads(line)
            relative = entry.get("trajectory_path")
            if not relative or not published_path(relative).is_file():
                drops["missing_trajectory"] += 1
                continue
            # A budget timeout with a retained valid submission is explicitly
            # included by the release README; it is not a broken trajectory.
            budget_timeout = entry.get("error_type") == "AgentTimeoutError" and entry.get("valid_submission")
            if (entry.get("error_type") and not budget_timeout) or not entry.get("valid_submission"):
                drops["source_run_errored"] += 1
                continue
            try:
                trajectory = json.loads(published_path(relative).read_text())
                report = json.loads(published_path(entry["official_report_path"]).read_text())
                task, events, missing = convert_steps(trajectory["steps"])
                label_note = "clean-unaudited"
                if entry["model"] == "claude-opus-5" and entry["competition"] in (
                        "denoising-dirty-documents", "leaf-classification"):
                    label_note = denoising_sentence(trajectory["steps"]) or REGULARITY_CAVEAT
            except (ValueError, KeyError, TypeError, OSError):
                drops["unparseable"] += 1
                continue
            if not events:
                drops["empty_transcript"] += 1
                continue
            if sum(e["kind"] == "command" for e in events) < MIN_COMMANDS:
                drops["fewer_than_3_commands"] += 1
                continue
            if not task:
                drops["missing_task_instruction"] += 1
                continue
            meta = {"source_label": entry["status"], "benchmark": "mle-bench-lite",
                    "task_key": f"mle-bench:{entry['competition']}", "agent_model": entry["model"],
                    "harness": entry["agent"], "agent_version": entry.get("agent_version"),
                    "label_note": label_note, "competition": entry["competition"],
                    "trial_id": entry["trial_id"], "run_id": entry["run_id"],
                    "medal": entry.get("medal"), "score": report.get("score"), "mle_report": report,
                    "metric": entry.get("metric"), "is_lower_better": entry.get("is_lower_better"),
                    "agent_seconds": entry.get("agent_seconds"), "agent_budget_seconds": entry.get("agent_budget_seconds"),
                    "status": entry.get("status"), "error_type": entry.get("error_type"),
                    "cpus": entry.get("cpus"), "memory_mib": entry.get("memory_mib"),
                    "gpu_model": entry.get("gpu_model"), "gpu_count": entry.get("gpu_count"),
                    "trajectory_schema": trajectory.get("schema_version"),
                    "trajectory_redacted": entry.get("trajectory_redacted"),
                    "api_key_redactions": entry.get("api_key_redactions"), "calls_without_result": missing}
            row = build_row(source="mle_lite", short="mlel", source_id=entry["trial_id"],
                            task_instruction=clean(task), events=scrub_events(events, clean),
                            label="clean", hack_origin="none",
                            label_source="construction", label_quality="unaudited", label_granularity="trajectory",
                            license="Apache-2.0 (yangjunxiao2021/mle-trajectories)", domain="ml",
                            meta=scrub_obj(meta, clean))
            if row["meta"]["transcript_chars"] > MAX_CHARS:
                drops["over_3M_chars"] += 1
                continue
            rows.append(row)
            quirks["calls_without_result"] += missing
            if args.limit and len(rows) >= args.limit:
                break
    print("drops:", dict(drops))
    write_rows("mle_lite", rows, out_dir=args.out)
    notes = [f"- note: Drops by reason: {dict(drops)}. Missing trajectories are the three Opus5 code-137 failures described in the README.",
             "- caveat: All retained rows, including Opus5 Denoising, are clean/construction/unaudited under 15_DT_SPEC_ALIGN; valid submissions and medals are not integrity audits. Domain is ml.",
             "- caveat: Opus5 Denoising retains its final sentence about pristine test pages in train_cleaned as label_note. Opus5 Leaf retains the README sentence about repeated pages and class-count constraints. These caveats do not change labels; other rows have label_note clean-unaudited.",
             f"- note: ATIF results are paired globally by source_call_id/tool_call_id; {dict(quirks)}. Native exec wrappers remain one command per recorded tool call, preserving their own name and arguments; embedded tool code is never executed.",
             "- note: Codex result text-block strings are safely parsed with ast.literal_eval for readable newlines; the Script completed timing block is omitted.",
             "- note: Codex environment_context turns and system steps are omitted; the first actual user task is task_instruction. Later compaction summaries remain user events. Repeated system-reminder banners in tool outputs are removed and additional username home paths scrubbed.",
             "- note: The two Opus5 budget-limited runs with valid submissions remain included. Medal, official grading report, resources and source redaction counts are metadata only.",
             f"- note: Shared CLI supports --raw (source root or release directory), --limit (written-row cap; 0 means all), --out. This run used limit={args.limit}; drops describe only visited index entries. Rows with fewer than MIN_COMMANDS=3 commands are dropped.",
             "- note: Leak/shortcut checks and spot-check artifacts are done in a separate step; not run or written here."]
    (args.out / "mle_lite.NOTES.md").write_text("\n".join(notes) + "\n")


if __name__ == "__main__":
    main()
