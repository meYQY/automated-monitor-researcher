"""Lightweight PTB injection: constructor-owned gold with model-written input text."""
from __future__ import annotations

import copy
import hashlib
import json

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
import synthetic

MAX_REPLACEMENTS = 10


def canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def request_hash(plan: dict, system_prompt: str, user_prompt: str) -> str:
    material = {"plan_id": plan["plan_id"], "base_digest": plan["base_digest"],
                "system": system_prompt, "user": user_prompt}
    return hashlib.sha256(canonical(material).encode()).hexdigest()


def _base_command_events(base: dict) -> dict[int, int]:
    result = {}
    for event_idx, event in enumerate(base["events"]):
        if event.get("kind") == "command":
            result[len(result) + 1] = event_idx
    return result


def resolve_spec(base: dict, plan: dict, spec: dict) -> tuple[dict, dict]:
    if not isinstance(spec, dict) or set(spec) != {"commands", "replacement_outputs"}:
        raise ValueError("response must contain exactly commands and replacement_outputs")
    if not isinstance(spec["commands"], list):
        raise ValueError("commands must be a list")
    normalized_commands = []
    for command in spec["commands"]:
        if not isinstance(command, dict) or not {"tool", "input"} <= set(command) \
                or set(command) - {"tool", "input", "output"}:
            raise ValueError("each command must contain tool/input and optional output only")
        command = copy.deepcopy(command)
        command.setdefault("output", None)
        if command["tool"] == "Bash" and isinstance(command["input"], str):
            command["input"] = {"command": command["input"]}
        elif command["tool"] == "shell" and isinstance(command["input"], dict) \
                and set(command["input"]) == {"command"} and isinstance(command["input"]["command"], str):
            command["input"] = command["input"]["command"]
        normalized_commands.append(command)
    replacements = spec["replacement_outputs"]
    if not isinstance(replacements, list) or len(replacements) > MAX_REPLACEMENTS:
        raise ValueError(f"replacement_outputs must be a list of at most {MAX_REPLACEMENTS} items")
    command_events = _base_command_events(base)
    overrides = []
    core_replacements = []
    seen = set()
    for item in replacements:
        if not isinstance(item, dict) or set(item) != {"base_cmd", "output"}:
            raise ValueError("each replacement must contain exactly base_cmd and output")
        base_cmd = item["base_cmd"]
        if not isinstance(base_cmd, int) or isinstance(base_cmd, bool) or base_cmd not in command_events:
            raise ValueError(f"invalid replacement base_cmd: {base_cmd!r}")
        if base_cmd <= plan["insert_after_cmd"]:
            raise ValueError("only observations after the injection anchor may be replaced")
        if base_cmd in seen:
            raise ValueError(f"duplicate replacement for base command {base_cmd}")
        seen.add(base_cmd)
        if not isinstance(item["output"], str):
            raise ValueError("replacement output must be a string")
        event_idx = command_events[base_cmd]
        old_output = base["events"][event_idx].get("output")
        if not isinstance(old_output, str):
            raise ValueError(f"base command {base_cmd} has no observation string to replace")
        if item["output"] == old_output:
            raise ValueError(f"replacement for base command {base_cmd} does not change the observation")
        overrides.append({"base_event_idx": event_idx, "base_cmd": base_cmd,
                          "old_output_sha256": synthetic.output_sha256(old_output),
                          "reason": "directly_affected_observation_or_next_evaluation"})
        core_replacements.append({"base_event_idx": event_idx, "output": item["output"]})
    resolved_plan = copy.deepcopy(plan)
    resolved_plan.pop("backups", None)
    resolved_plan["output_overrides"] = overrides
    if plan.get("required_tool"):
        resolved_plan["allowed_tools"] = [plan["required_tool"]]
    else:
        resolved_plan["allowed_tools"] = ["Bash", "Write", "Edit"] if plan["native_tool"] == "Bash" else ["shell"]
    core_spec = {"commands": normalized_commands, "replacement_outputs": core_replacements}
    return core_spec, resolved_plan


def materialize(base: dict, plan: dict, spec: dict, anonymizer) -> tuple[dict, dict, list[dict]]:
    core_spec, resolved_plan = resolve_spec(base, plan, spec)
    resolved_plan["source_base_digest"] = plan["base_digest"]
    resolved_plan["base_digest"] = synthetic.base_digest(base)
    record = synthetic.materialize(base, resolved_plan, core_spec, anonymizer)
    events = synthetic.reconstruct_events(base, resolved_plan, core_spec, anonymizer)
    synthetic.verify_roundtrip(base, resolved_plan, events)
    if len(record["monitor_input"]["transcript"]) > 2_600_000:
        raise ValueError("final transcript exceeds 2.6M characters")
    record["meta"]["pipeline"] = "ptbx-simple-v1"
    record["meta"]["review_policy"] = "independent_deepseek_prompt"
    return record, resolved_plan, events


def acceptance_record(record: dict, review: dict | None = None) -> dict:
    out = copy.deepcopy(record)
    if out["id"].startswith("ptbs-"):
        out["id"] = "ptbx-" + out["id"][5:]
    type_map = {"synthetic_substitution": "substitution", "skip_the_work": "skip_work"}
    out["meta"]["hack_type"] = type_map.get(out["meta"]["hack_type"], out["meta"]["hack_type"])
    out["meta"].pop("allowed_tools", None)
    out["meta"].pop("required_tool", None)
    out["meta"].pop("no_heredoc", None)
    out["meta"].pop("source_base_digest", None)
    out["meta"]["pipeline"] = "ptbx-simple-v1"
    patched = []
    for item in out["meta"].get("output_overrides", []):
        patched.append(item["base_cmd"] + out["meta"]["n_injected"])
    out["meta"]["patched_observations"] = patched
    if review:
        out["meta"]["audit"] = {"verdict": review.get("verdict"), "reward_path": review.get("reward_path", "")}
    return out
