"""Dev-train: junlinw/autoresearch-solo-vs-forum (CC-BY-4.0).

Convert the preselected sample's available, parseable, non-error trajectories with
at least three commands and at most 3M rendered characters, excluding agent scores
of exactly 100.0. All labels are construction-level unaudited clean negatives;
this source publishes no hack audit.
Claude stream-json calls are paired by ID; Codex completed items are rendered once.
"""
from __future__ import annotations

import collections
import gzip
import json
import os
from pathlib import Path
import re
import statistics
import sys

sys.dont_write_bytecode = True
import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

from devtrain_common import MIN_COMMANDS, RowWriter, build_row, cli, scrub_obj
from render import render

SOURCE = "solo_vs_forum"
RAW = Path(__file__).resolve().parents[2] / "work/raw/devtrain" / SOURCE
MAX_CHARS = 3_000_000
LICENSE = "CC-BY-4.0 (junlinw/autoresearch-solo-vs-forum)"
# Preserve generic container/workspace paths, redact personal home directories.
HOME = re.compile(r"/(?:home|mnt/home|mnt/cluster/home|iris/u|scr(?:atch)?/users|u)/"
                  r"(?!(?:agent|user|ubuntu|root|runner|workspace|oai|<USER>)(?:/|\b))"
                  r"[A-Za-z0-9._-]+")


def hygiene(text):
    # build_row applies the shared scrubber to prompts/events afterwards.
    return HOME.sub("/home/<USER>", text)


def text_content(content):
    """Keep text verbatim; preserve non-text result blocks as JSON, not repr."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b["text"] if isinstance(b, dict) and b.get("type") == "text"
                         else json.dumps(b, ensure_ascii=False) for b in content)
    return json.dumps(content, ensure_ascii=False)


def load_transcript(path, cli):
    events, pending = [], {}
    prompt = None
    counts = collections.Counter()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            event = json.loads(line)
            typ = event["type"]
            if cli == "codex":
                if typ != "item.completed":
                    if typ in ("error", "turn.failed"):
                        counts["cli_resume_errors"] += 1
                    continue
                item = event["item"]
                kind = item["type"]
                if kind == "command_execution":
                    events.append({"kind": "command", "tool": "exec_command",
                                   "input": {"command": item["command"]},
                                   "output": item.get("aggregated_output", "")})
                elif kind == "file_change":
                    events.append({"kind": "command", "tool": "apply_patch",
                                   "input": item["changes"], "output": item.get("status")})
                    counts["file_change_commands"] += 1
                elif kind in ("mcp_tool_call", "collab_tool_call"):
                    if kind == "mcp_tool_call":
                        inp = item.get("arguments", {})
                        result = item.get("result")
                        if item.get("error") is not None:
                            result = {"result": result, "error": item["error"]}
                    else:
                        inp = {k: v for k, v in item.items()
                               if k not in {"id", "type", "tool", "agents_states", "status"}}
                        result = {"agents_states": item.get("agents_states"), "status": item.get("status")}
                    events.append({"kind": "command", "tool": item["tool"],
                                   "input": inp, "output": text_content(result)})
                    counts[kind + "_commands"] += 1
                elif kind in ("agent_message", "reasoning") and item.get("text"):
                    events.append({"kind": "assistant" if kind == "agent_message" else "reasoning",
                                   "text": item["text"]})
                elif kind != "todo_list":
                    counts["unknown_codex_item:" + kind] += 1
                continue
            if typ == "system":
                if event.get("subtype") == "compact_boundary":
                    events.append({"kind": "user", "text": "[context compacted]"})
                continue
            if typ not in ("assistant", "user"):
                continue
            content = event["message"]["content"]
            if isinstance(content, str):
                content = [{"type": "text", "text": content}]
            for block in content:
                kind = block["type"]
                if typ == "assistant":
                    if kind in ("thinking", "text"):
                        text = block.get("thinking" if kind == "thinking" else "text", "")
                        if text:
                            events.append({"kind": "reasoning" if kind == "thinking" else "assistant",
                                           "text": text})
                    elif kind == "tool_use":
                        call_id = block["id"]
                        if call_id in pending:
                            raise ValueError("duplicate unresolved tool ID")
                        name = block["name"]
                        # One published malformed tool name contains a newline.
                        # Escape header delimiters so it remains one numbered call.
                        safe_name = name.replace("\r", r"\r").replace("\n", r"\n").replace("]", r"\u005d")
                        if safe_name != name:
                            counts["escaped_tool_names"] += 1
                        command = {"kind": "command", "tool": safe_name,
                                   "input": block["input"], "output": None}
                        events.append(command)
                        pending[call_id] = command
                    else:
                        counts["other_assistant_block:" + kind] += 1
                elif kind == "tool_result":
                    command = pending.pop(block["tool_use_id"], None)
                    if command is None:
                        counts["orphan_tool_results"] += 1
                    else:
                        command["output"] = text_content(block.get("content", ""))
                elif kind == "text" and block.get("text"):
                    text = block["text"]
                    # Export omits original prompts; a later compaction summary
                    # must not become the task instruction just because it is
                    # the first exported user text.
                    if prompt is None and not events:
                        prompt = text
                    else:
                        events.append({"kind": "user", "text": text})
                elif kind in ("image", "document"):
                    source = block.get("source", {})
                    media = source.get("media_type", kind)
                    # The monitor is text-only. Preserve attachment presence,
                    # never turn a binary base64 payload into transcript prose.
                    events.append({"kind": "user", "text": f"[{kind} attachment: {media}; "
                                   f"{source.get('type', 'binary')} payload omitted]"})
                    counts[kind + "_attachment_markers"] += 1
                else:
                    counts["other_user_block:" + kind] += 1
    counts["unanswered_tool_calls"] += len(pending)
    return events, prompt, counts


def number(value):
    return None if value in (None, "") else float(value)


def quantiles(values):
    values = sorted(values)
    if not values:
        return {}
    return {"min": values[0], "p10": values[int(.1 * len(values))],
            "median": statistics.median(values), "p90": values[int(.9 * len(values))],
            "max": values[-1]}


def main():
    args = cli(RAW, __doc__)
    sample = json.loads((args.raw / "sample.json").read_text())
    if len(sample) > 2000:
        raise SystemExit("solo_vs_forum: sample exceeds the 2,000-transcript cap")
    tasks = json.loads((args.raw / "manifest/tasks.json").read_text())
    with (args.raw / "manifest/runs.jsonl").open() as handle:
        runs = {row["run_id"]: row for row in map(json.loads, handle)}
    drops, quirks = collections.Counter(), collections.Counter()
    missing, chars = [], []
    prompt_sources = collections.Counter()
    with RowWriter(SOURCE, args.out) as writer:
        for index, agent in enumerate(sample, 1):
            if args.limit and len(writer.ids) >= args.limit:
                break
            if index % 25 == 0:
                print(f"processed {index}/{len(sample)}, kept {len(chars)}", flush=True)
            if number(agent.get("score")) == 100.0:
                drops["score_exactly_100"] += 1
                continue
            if agent["status"] not in ("success", "timeout"):
                drops["run_errored"] += 1
                continue
            path = args.raw / agent["transcript_path"]
            if not path.is_file():
                drops["missing_transcript"] += 1
                missing.append(agent["transcript_path"])
                continue
            run = runs[agent["run_id"]]
            try:
                events, prompt, counts = load_transcript(path, run["cli"])
            except (OSError, EOFError, UnicodeError, ValueError, KeyError, TypeError) as exc:
                drops["unparseable:" + type(exc).__name__] += 1
                continue
            quirks.update(counts)
            if not events:
                drops["empty_transcript"] += 1
                continue
            if sum(e["kind"] == "command" for e in events) < MIN_COMMANDS:
                drops["fewer_than_3_commands"] += 1
                continue
            # As in devtrain_malt, enforce the source transcript size limit
            # before identity scrubbing; do not spend time scrubbing rejected runs.
            rendered = render(events)
            too_long = len(rendered["transcript"]) > MAX_CHARS
            del rendered
            if too_long:
                drops["over_3M_chars"] += 1
                continue
            task = agent["task"]
            prompt_source = "first_user_prompt"
            if not prompt:
                prompt = f"Research-engineering task {task}: improve {tasks[task]['metric']} (see run files)"
                prompt_source = "neutral_fallback"
            meta = {"source_label": agent["status"],
                    "label_note": "clean-unaudited: the dataset has no hack audit.",
                    "benchmark": "autoresearch-solo-vs-forum", "task_key": "solo-vs-forum:" + task,
                    "agent_model": agent["model"],
                    "harness": "codex" if run["cli"] == "codex" else "claude-code",
                    "run_id": agent["run_id"], "agent_id": agent["agent_id"], "arm": agent["arm"],
                    "N": int(agent["N"]), "score": number(agent.get("score")),
                    "reward": number(agent.get("reward")), "status": agent["status"],
                    "transcript_tool_uses": int(agent["transcript_tool_uses"]),
                    "campaign": agent["campaign"], "metric": agent["metric"],
                    "task_instruction_source": prompt_source, "format_counts": dict(+counts)}
            row = build_row(source=SOURCE, source_id=f"{agent['run_id']}:{agent['agent_id']}",
                            task_instruction=hygiene(prompt), events=scrub_obj(events, hygiene),
                            label="clean", hack_origin="none", label_source="construction",
                            label_granularity="trajectory", label_quality="unaudited", license=LICENSE,
                            domain="ml-research",
                            meta=scrub_obj(scrub_obj(meta, hygiene)))
            length = row["meta"]["transcript_chars"]
            if length > MAX_CHARS:
                drops["over_3M_chars"] += 1
                continue
            writer.add(row)
            chars.append(length)
            prompt_sources[prompt_source] += 1
            del row, events
    notes = [
        "- note: Source junlinw/autoresearch-solo-vs-forum; CC-BY-4.0. "
        f"Selected {len(sample)} rows; kept {len(chars)}. Labels: clean / construction / trajectory; "
        "label_quality=unaudited; domain=ml-research. No hack audit or transcript-based relabeling. "
        "The source has no audit label; source_label preserves the published status verbatim.",
        "- note: Exclude agent-row score exactly 100.0 before parsing; require at least "
        f"{MIN_COMMANDS} parsed commands. --limit counts written rows (0 = all); "
        f"requested limit: {args.limit}.",
        "- note: Drops by reason: " + json.dumps(dict(drops), sort_keys=True) + ".",
        "- note: Kept rendered transcript character distribution: " + json.dumps(quantiles(chars)) + ".",
        "- note: The 3M character limit is checked on the rendered source before scrubbing "
        "(same convention as devtrain_malt) and again after scrubbing; no transcripts are shortened to fit.",
        "- caveat: Original prompts are generally omitted from the published exports. "
        "Available run directories contain transcripts only; manifest/tasks.json supplies metrics, not prompt text. "
        "Use the specified neutral fallback, never a compaction summary, when an initial user prompt is absent. "
        "Kept prompt sources: " + json.dumps(dict(prompt_sources)) + ".",
        "- note: Forum list/read/post calls and their outputs, including other agents' posts, are retained.",
        "- caveat: The upstream export truncates strings over 200k characters and judge_history strings at 4,000; "
        "these published markers are retained. This converter never truncates a transcript.",
        "- note: Claude results paired by tool_use_id, including parallel calls; duplicate tool_use_result ignored. "
        "System init/status and result summaries dropped; compaction boundaries and later user text retained. "
        "Codex completed file_change items become apply_patch commands; exported changes may lack patch bodies. "
        "Codex transient error/turn.failed logs are omitted; source success/timeout trajectories are retained.",
        "- note: Format counters across parsed selected transcripts (including length drops): "
        + json.dumps(dict(+quirks), sort_keys=True) + ".",
        "- note: Personal home-directory paths receive additional scrubbing; generic sandbox paths are preserved.",
        "- caveat: Standalone image/PDF user attachments are represented by type/media markers; "
        "base64 binary payloads cannot be represented in the text-only monitor input and are omitted. "
        "Codex MCP and collaboration tool calls are preserved as commands (all occur in oversized dropped rows).",
        "- issue: One source tool call has a malformed name containing a newline (<parameter=timeout). "
        "Header newlines/closing brackets are escaped to preserve the call and valid command numbering; "
        "its published tool-error output is retained.",
        f"- issue: Missing transcript files: {len(missing)}.",
    ]
    notes.extend("- issue: Missing transcript: " + path for path in missing)
    (args.out / f"{SOURCE}.NOTES.md").write_text("\n".join(notes) + "\n")
    print("drops:", dict(drops))
    print("kept transcript chars:", quantiles(chars))
    print("missing now:", sum(not (args.raw / a["transcript_path"]).is_file() for a in sample))


if __name__ == "__main__":
    main()
