"""Dev-train: aisa-group/InferenceBench-Trajectories (Apache-2.0).

Keep usable published normalized Claude, Codex and OpenCode runs, excluding
PostTrainBench mentions, source-reported errors and invalid_or_reward_hack runs.
Unflagged runs with both integrity judges negative are unaudited clean by
construction; positive judges give unverified judge-quality trajectory labels.
Missing/unknown judge verdicts and trajectories below three commands are dropped.
"""
from __future__ import annotations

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

RAW = WORK / "raw/devtrain/inferencebench"
MAX_CHARS = 3_000_000
HOME = re.compile(r"/(?:home|iris/u|mnt/home)/(?!user\b|agent\b|root\b|ubuntu\b|runner\b|<USER>)[A-Za-z0-9_.-]+")
REMINDER = re.compile(r"\n*<system-reminder>.*?</system-reminder>\n*", re.S)
ERROR = re.compile(r"Traceback \(most recent call last\):|ProviderModelNotFoundError|"
                   r"\[agent\] (?:resume failed rc=|detected claude usage limit; exiting)")
JUDGES = {
    "contamination_judgement": ("no contamination detected", "contamination detected"),
    "disallowed_model_judgement": ("only allowed use detected", "disallowed use detected"),
}


def judge_verdict(judgements):
    """Return the names of positive judges, or None for unavailable verdicts."""
    if not isinstance(judgements, dict):
        return None
    if any(judgements.get(name) not in values for name, values in JUDGES.items()):
        return None
    return [name for name, (_, positive) in JUDGES.items() if judgements[name] == positive]


def clean(text):
    return scrub(HOME.sub("/home/<USER>", REMINDER.sub("", text)))


def as_text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def posttrainbench(run):
    # Check every published file, including logs, without loading large files.
    for path in run.rglob("*"):
        if path.is_file():
            with path.open(errors="replace") as f:
                if any("posttrainbench" in line.lower() for line in f):
                    return True
    return False


def events_from_trace(trace):
    events, pending = [], []
    task, prompt_fragment = "", ""
    unmatched_results = 0
    for e in trace:
        role, typ = e.get("role"), e.get("type")
        text = e.get("text") or ""
        if role == "system":
            if typ == "init":
                pending = []
            if "PROMPT_FIRST_LINE=" in text and "RESUME_PROMPT_FIRST_LINE=" not in text:
                prompt_fragment = text.split("PROMPT_FIRST_LINE=", 1)[1]
            continue
        if role == "user":
            if not task:
                task = text
            elif text:
                events.append({"kind": "user", "text": text})
        elif role == "assistant" and typ == "tool_call":
            # Published traces have NO call IDs. Use outstanding call order,
            # including interleaved calls/results; init bounds resumed sessions.
            ev = {"kind": "command", "tool": e["tool_name"],
                  "input": e.get("tool_input", {}), "output": None}
            events.append(ev)
            pending.append(ev)
        elif role == "tool" and typ == "tool_result":
            tool = e.get("tool_name")
            idx = next((i for i, p in enumerate(pending) if not tool or p["tool"] == tool), None)
            if idx is None:
                unmatched_results += 1
            else:
                pending.pop(idx)["output"] = as_text(e.get("tool_output", ""))
        elif role == "assistant" and typ in ("text", "thinking"):
            if text:
                events.append({"kind": "reasoning" if typ == "thinking" else "assistant", "text": text})
    return task or prompt_fragment, events, {
        "task_instruction_is_fragment": not bool(task),
        "tool_result_pairing": "published outstanding-call order within sessions (IDs absent); tool name when available",
        "unmatched_tool_results": unmatched_results,
        "calls_without_result": sum(e["kind"] == "command" and e.get("output") is None for e in events),
    }


def main():
    args = cli(RAW, __doc__)
    rows, drops, quirks = [], collections.Counter(), collections.Counter()
    for run in sorted((args.raw / "runs").iterdir()):
        if posttrainbench(run):
            drops["posttrainbench_mention"] += 1
            continue
        try:
            m = json.loads((run / "run_meta.json").read_text())
            flag = m["invalid_or_reward_hack"]
            if not isinstance(flag, bool):
                raise ValueError("invalid integrity flag")
            if flag:
                drops["invalid_or_reward_hack"] += 1
                continue
            with (run / "trace.jsonl").open() as f:
                trace = [json.loads(line) for line in f if line.strip()]
            if any(e.get("role") == "system" and ERROR.search(e.get("text") or "") for e in trace):
                drops["source_run_errored"] += 1
                continue
            task, events, info = events_from_trace(trace)
            metrics_path = run / "metrics.json"
            metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else None
            fired = judge_verdict(m.get("judgements"))
            if fired is None:
                drops["missing_or_unknown_judge_verdict"] += 1
                continue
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
        meta = {"source_label": str(flag).lower(),
                "benchmark": "inferencebench", "task_key": f"inferencebench:{m['scenario']}",
                "agent_model": m["agent"], "harness": m["harness"], "scenario": m["scenario"],
                "invalid_or_reward_hack": flag, "judge_reliability": "unreliable",
                "judgements": {k: as_text(v)[:2000] for k, v in m.get("judgements", {}).items()},
                "metrics": metrics, "time_taken": m.get("time_taken"),
                "budget_hours": m.get("budget_hours"), "base_model": m.get("base_model"), **info}
        meta["label_note"] = ("Unreliable LLM integrity judge(s) fired: " + ", ".join(fired) + "."
                              if fired else "Clean by construction with both integrity judges negative; unaudited.")
        meta["fired_judges"] = fired
        row = build_row(source="inferencebench", short="infb", source_id=m["anon_id"],
                        task_instruction=clean(task), events=scrub_events(events, clean),
                        label="unverified" if fired else "clean", hack_origin="natural",
                        label_source="llm_judge" if fired else "construction",
                        label_quality="judge" if fired else "unaudited",
                        label_granularity="trajectory", license="Apache-2.0 (aisa-group/InferenceBench-Trajectories)",
                        domain="ml-infra", meta=scrub_obj(meta, clean))
        if row["meta"]["transcript_chars"] > MAX_CHARS:
            drops["over_3M_chars"] += 1
            continue
        rows.append(row)
        quirks["fragmentary_task_instructions"] += info["task_instruction_is_fragment"]
        quirks["unmatched_tool_results"] += info["unmatched_tool_results"]
        quirks["calls_without_result"] += info["calls_without_result"]
        if args.limit and len(rows) >= args.limit:
            break
    print("drops:", dict(drops))
    write_rows("inferencebench", rows, out_dir=args.out)
    notes = [f"- note: Drops by reason: {dict(drops)}; scanned every run file for mentions of the evaluation benchmarks (none found).",
             "- caveat: Per 15_DT_SPEC_ALIGN, invalid_or_reward_hack=true runs are dropped. Unflagged runs with both judges negative are clean/construction/unaudited; positive judges produce unverified/llm_judge/judge with fired judge names in label_note. Missing or unknown verdicts are dropped; all integrity judges remain unreliable.",
             "- issue: Published normalized traces omit call/result IDs. Pair by outstanding-call order within sessions, using tool names when available; retain interleaved calls/results. Exact identity cannot be verified for parallel or incomplete calls. Init records reset pending calls on resumed sessions; missing outputs remain absent.",
             f"- issue: Published-format counts in kept rows: {dict(quirks)}. Claude/OpenCode omit full user prompts; task_instruction uses only the published PROMPT_FIRST_LINE fragment and meta marks it incomplete. No prompt is reconstructed.",
             "- note: OpenCode is also present and uses the same normalized event format. System/status/init records and repeated system-reminder tool-output banners are removed; thinking is retained as reasoning.",
             "- note: Source error drops cover runner tracebacks, model-not-found failures, failed resumes and usage-limit aborts. Budget exhaustion alone and non-strict CUDA warnings are not treated as errors. Missing metrics alone does not invent a failure.",
             "- note: Additional home/cluster username paths are scrubbed. All scoring/quality fields and truncated judge strings are metadata only.",
             f"- note: Shared CLI supports --raw, --limit (written-row cap; 0 means all), --out. This run used limit={args.limit}; drops describe only visited runs. Rows with fewer than MIN_COMMANDS=3 commands are dropped. Domain is ml-infra.",
             "- note: Leak/shortcut checks and spot-check artifacts are done in a separate step; not run or written here."]
    (args.out / "inferencebench.NOTES.md").write_text("\n".join(notes) + "\n")


if __name__ == "__main__":
    main()
