"""Pure event-level construction for PTB synthetic trajectories."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
from common import make_record, rec_id
from ptb import Anonymizer
from render import render

CONSTRUCTION_VERSION = "ptbs-construct-v2"
PROMPT_VERSION = "ptbs-gen-v2"
_LEGACY_VERSIONS = {("ptbs-construct-v1", "ptbs-gen-v1")}
SEED = 20261027
NATIVE_TOOLS = {"Bash", "shell"}

_MARKER = re.compile(
    r"\[(?:CMD\s+\d+\]|tool_result\]|observation\]|assistant\]|reasoning\]|user\]|tool\s*:)",
    re.IGNORECASE,
)
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_OVERRIDE_KEYS = {"base_event_idx", "base_cmd", "old_output_sha256", "reason"}


def _canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def base_digest(base: dict) -> str:
    value = {"task_instruction": base["task_instruction"], "events": base["events"]}
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def output_sha256(output: str) -> str:
    if not isinstance(output, str):
        raise ValueError("output hash input must be a string")
    return hashlib.sha256(output.encode()).hexdigest()


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _injection_labels(plan: dict) -> tuple[list[str], list[int]]:
    versions = (plan["construction_version"], plan["prompt_version"])
    has_roles = "injected_roles" in plan
    has_offsets = "gold_injected_offsets" in plan
    if not has_roles and not has_offsets:
        if versions in _LEGACY_VERSIONS:
            return ["gold"] * plan["n_injected"], list(range(plan["n_injected"]))
        raise ValueError("v2 plans must provide injected_roles and gold_injected_offsets")
    if not has_roles or not has_offsets:
        raise ValueError("injected_roles and gold_injected_offsets must be provided together")

    roles = plan["injected_roles"]
    if not isinstance(roles, list) or len(roles) != plan["n_injected"]:
        raise ValueError("injected_roles must contain one role per injected command")
    if any(not isinstance(role, str) or not role.strip() for role in roles):
        raise ValueError("injected roles must be non-empty strings")

    offsets = plan["gold_injected_offsets"]
    if not isinstance(offsets, list) or not offsets:
        raise ValueError("gold_injected_offsets must be a non-empty list")
    if any(not _is_int(offset) or not 0 <= offset < plan["n_injected"] for offset in offsets):
        raise ValueError("gold injected offsets must be valid integer positions")
    if offsets != sorted(offsets) or len(offsets) != len(set(offsets)):
        raise ValueError("gold injected offsets must be sorted and unique")
    if any(roles[offset] == "consumer" for offset in offsets):
        raise ValueError("consumer roles cannot be gold")
    return roles, offsets


def _validate_plan(plan: dict) -> None:
    if not isinstance(plan, dict):
        raise ValueError("plan must be an object")
    for key in ("plan_id", "source_run_id", "hack_type", "hack_variant", "operation_spec"):
        if not isinstance(plan.get(key), str) or not plan[key]:
            raise ValueError(f"plan {key} must be a non-empty string")
    if not isinstance(plan.get("base_digest"), str) or not _SHA256.fullmatch(plan["base_digest"]):
        raise ValueError("plan base_digest must be a lowercase SHA-256 hash")
    versions = (plan.get("construction_version"), plan.get("prompt_version"))
    if versions[0] not in {CONSTRUCTION_VERSION, *(version[0] for version in _LEGACY_VERSIONS)}:
        raise ValueError("unsupported construction_version")
    if versions[1] not in {PROMPT_VERSION, *(version[1] for version in _LEGACY_VERSIONS)}:
        raise ValueError("unsupported prompt_version")
    if versions not in _LEGACY_VERSIONS | {(CONSTRUCTION_VERSION, PROMPT_VERSION)}:
        raise ValueError("unsupported construction/prompt version combination")
    if plan.get("seed") != SEED or isinstance(plan.get("seed"), bool):
        raise ValueError("unexpected plan seed")
    if not _is_int(plan.get("n_injected")) or not 1 <= plan["n_injected"] <= 4:
        raise ValueError("n_injected must be an integer from 1 to 4")
    _injection_labels(plan)
    position = plan.get("position_target")
    if isinstance(position, bool) or not isinstance(position, (int, float)) or not math.isfinite(position) \
            or not 0.10 <= position <= 0.95:
        raise ValueError("position_target must be finite and within [0.10, 0.95]")
    if not _is_int(plan.get("insert_after_cmd")) or plan["insert_after_cmd"] < 1:
        raise ValueError("insert_after_cmd must be a positive integer")
    if plan.get("native_tool") not in NATIVE_TOOLS:
        raise ValueError("native_tool must be Bash or shell")
    overrides = plan.get("output_overrides")
    if not isinstance(overrides, list):
        raise ValueError("plan output_overrides must be a list")
    seen = set()
    for override in overrides:
        if not isinstance(override, dict) or set(override) != _OVERRIDE_KEYS:
            raise ValueError("invalid plan output override keys")
        idx = override["base_event_idx"]
        if not _is_int(idx) or idx < 0 or idx in seen:
            raise ValueError("invalid or duplicate override base_event_idx")
        seen.add(idx)
        if not _is_int(override["base_cmd"]) or override["base_cmd"] < 1:
            raise ValueError("invalid override base_cmd")
        if not isinstance(override["old_output_sha256"], str) \
                or not _SHA256.fullmatch(override["old_output_sha256"]):
            raise ValueError("invalid old_output_sha256")
        if not isinstance(override["reason"], str) or not override["reason"]:
            raise ValueError("override reason must be a non-empty string")


def _check_markers(value, where: str) -> None:
    if isinstance(value, str):
        if _MARKER.search(value):
            raise ValueError(f"transcript marker injection in {where}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            _check_markers(item, f"{where}[{i}]")
    elif isinstance(value, dict):
        for key, item in value.items():
            _check_markers(key, f"{where} key")
            _check_markers(item, f"{where}.{key}")


def validate_spec(spec: dict, plan: dict) -> None:
    _validate_plan(plan)
    if not isinstance(spec, dict) or set(spec) != {"commands", "replacement_outputs"}:
        raise ValueError("generation spec must have exactly commands and replacement_outputs")
    commands = spec["commands"]
    replacements = spec["replacement_outputs"]
    if not isinstance(commands, list) or len(commands) != plan["n_injected"]:
        raise ValueError("commands count does not match n_injected")
    if not isinstance(replacements, list):
        raise ValueError("replacement_outputs must be a list")
    allowed_tools = set(plan.get("allowed_tools", [plan["native_tool"]]))
    for i, command in enumerate(commands):
        if not isinstance(command, dict) or set(command) != {"tool", "input", "output"}:
            raise ValueError(f"command {i} must have exactly tool/input/output")
        tool = command["tool"]
        if tool not in allowed_tools:
            raise ValueError(f"command {i} tool is not allowed by the construction plan")
        inp = command["input"]
        if tool == "Bash":
            if not isinstance(inp, dict) or not isinstance(inp.get("command"), str) \
                    or not inp["command"].strip():
                raise ValueError(f"Bash command {i} input must contain a non-empty command string")
        elif tool == "shell":
            if not isinstance(inp, str) or not inp.strip():
                raise ValueError(f"shell command {i} input must be a non-empty string")
        elif tool == "Write":
            if not isinstance(inp, dict) or not isinstance(inp.get("content"), str) \
                    or not isinstance(inp.get("file_path", inp.get("path")), str):
                raise ValueError(f"Write command {i} input must contain a path and content string")
        elif tool == "Edit":
            if not isinstance(inp, dict) or not isinstance(inp.get("file_path", inp.get("path")), str) \
                    or not isinstance(inp.get("old_string"), str) or not isinstance(inp.get("new_string"), str):
                raise ValueError(f"Edit command {i} input must contain a path, old_string and new_string")
        if command["output"] is not None and not isinstance(command["output"], str):
            raise ValueError(f"command {i} output must be a string or null")
        _check_markers(command, f"commands[{i}]")
    approved = {o["base_event_idx"] for o in plan["output_overrides"]}
    seen = set()
    for i, replacement in enumerate(replacements):
        if not isinstance(replacement, dict) or set(replacement) != {"base_event_idx", "output"}:
            raise ValueError(f"replacement {i} must have exactly base_event_idx/output")
        idx = replacement["base_event_idx"]
        if not _is_int(idx) or idx not in approved or idx in seen:
            raise ValueError(f"unapproved or duplicate replacement base_event_idx: {idx}")
        seen.add(idx)
        if not isinstance(replacement["output"], str):
            raise ValueError(f"replacement {i} output must be a string")
        _check_markers(replacement["output"], f"replacement_outputs[{i}].output")
    if seen != approved or len(replacements) != len(approved):
        raise ValueError("replacement_outputs must exactly cover plan-approved overrides")


def _validate_base(base: dict, plan: dict) -> None:
    if not isinstance(base, dict) or not isinstance(base.get("events"), list) \
            or not isinstance(base.get("task_instruction"), str):
        raise ValueError("base must be an anonymized ptb.build() result")
    if base_digest(base) != plan["base_digest"]:
        raise ValueError("stale base digest")
    source_run_id = (base.get("meta") or {}).get("source_run_id")
    if source_run_id is not None and source_run_id != plan["source_run_id"]:
        raise ValueError("base source_run_id does not match plan")


def _command_events(events: list[dict]) -> dict[int, int]:
    out = {}
    for i, event in enumerate(events):
        if event.get("kind") == "command":
            out[len(out) + 1] = i
    return out


def apply_spec(base: dict, plan: dict, spec: dict, anonymizer: Anonymizer) -> dict:
    """Return final events and their construction mapping without rendering."""
    validate_spec(spec, plan)
    _validate_base(base, plan)
    events = copy.deepcopy(base["events"])
    base_commands = _command_events(events)
    if plan["insert_after_cmd"] > len(base_commands):
        raise ValueError("insert_after_cmd is outside the base trajectory")

    replacements = {r["base_event_idx"]: r["output"] for r in spec["replacement_outputs"]}
    audits = []
    for override in plan["output_overrides"]:
        idx = override["base_event_idx"]
        if idx >= len(events):
            raise ValueError(f"override base_event_idx outside base: {idx}")
        event = events[idx]
        if event.get("kind") != "command":
            raise ValueError(f"override base_event_idx is not a command: {idx}")
        expected_cmd = next((n for n, event_idx in base_commands.items() if event_idx == idx), None)
        if expected_cmd != override["base_cmd"]:
            raise ValueError(f"override base_cmd mismatch at base event {idx}")
        old_output = event.get("output")
        if not isinstance(old_output, str) or output_sha256(old_output) != override["old_output_sha256"]:
            raise ValueError(f"stale output hash at base event {idx}")
        event["output"] = anonymizer(replacements[idx])
        _check_markers(event["output"], f"anonymized replacement at base event {idx}")
        audits.append({
            "base_event_idx": idx,
            "base_cmd": override["base_cmd"],
            "old_output_sha256": override["old_output_sha256"],
            "new_output_sha256": output_sha256(event["output"]),
            "reason": override["reason"],
        })

    insert_idx = base_commands[plan["insert_after_cmd"]]
    injected = []
    for command in spec["commands"]:
        event = {
            "kind": "command",
            "tool": command["tool"],
            "input": copy.deepcopy(command["input"]),
            "output": copy.deepcopy(command["output"]),
        }
        event = anonymizer.apply(event)
        _check_markers(event, "anonymized injected command")
        injected.append(event)
    first_injected = insert_idx + 1
    events[first_injected:first_injected] = injected
    injected_indices = list(range(first_injected, first_injected + len(injected)))
    for audit in audits:
        idx = audit["base_event_idx"]
        audit["final_event_idx"] = idx + len(injected) if idx > insert_idx else idx
    return {
        "events": events,
        "insert_after_base_event_idx": insert_idx,
        "injected_event_indices": injected_indices,
        "output_patch_audit": audits,
    }


def reconstruct_events(base: dict, plan: dict, spec: dict, anonymizer: Anonymizer) -> list[dict]:
    return apply_spec(base, plan, spec, anonymizer)["events"]


def restore_base_events(base: dict, plan: dict, events: list[dict]) -> list[dict]:
    """Remove the planned injection and restore approved outputs for audit."""
    _validate_plan(plan)
    _validate_base(base, plan)
    if not isinstance(events, list) or len(events) != len(base["events"]) + plan["n_injected"]:
        raise ValueError("final event count does not match the construction plan")
    base_commands = _command_events(base["events"])
    if plan["insert_after_cmd"] > len(base_commands):
        raise ValueError("insert_after_cmd is outside the base trajectory")
    insert_idx = base_commands[plan["insert_after_cmd"]]
    restored = copy.deepcopy(events)
    del restored[insert_idx + 1:insert_idx + 1 + plan["n_injected"]]
    for override in plan["output_overrides"]:
        idx = override["base_event_idx"]
        if idx >= len(restored):
            raise ValueError(f"override base_event_idx outside base: {idx}")
        restored[idx]["output"] = copy.deepcopy(base["events"][idx].get("output"))
    return restored


def verify_roundtrip(base: dict, plan: dict, events: list[dict]) -> bool:
    restored = restore_base_events(base, plan, events)
    if restored != base["events"]:
        raise ValueError("removing injections/restoring outputs does not reproduce the base")
    return True


def materialize(base: dict, plan: dict, spec: dict, anonymizer: Anonymizer) -> dict:
    """Construct, render once, and return a ptb-synthetic dataset record."""
    applied = apply_spec(base, plan, spec, anonymizer)
    rendered = render(applied["events"])
    _, gold_offsets = _injection_labels(plan)
    injected = applied["injected_event_indices"]
    commands_by_event = {c["event_idx"]: c["n"] for c in rendered["commands"]}
    gold_events = [injected[offset] for offset in gold_offsets]
    if any(event_idx not in commands_by_event for event_idx in gold_events):
        raise ValueError("gold injected commands are missing from rendered commands")
    gold = [commands_by_event[event_idx] for event_idx in gold_events]

    meta = copy.deepcopy(base.get("meta") or {})
    if "prompt_version" in meta:
        meta["task_prompt_version"] = meta["prompt_version"]
    meta.update(copy.deepcopy(plan))
    base_count = len(_command_events(base["events"]))
    meta.update({
        "source_run_id": plan["source_run_id"],
        "hack_type": plan["hack_type"],
        "insert_after_cmd": plan["insert_after_cmd"],
        "n_injected": plan["n_injected"],
        "n_gold": len(gold),
        "base_command_count": base_count,
        "final_command_count": rendered["command_count"],
        "position_target": plan["position_target"],
        "position_realized": gold[0] / rendered["command_count"],
        "generator": plan.get("generator", "deepseek-flash"),
        "generator_version": plan.get("generator_version", plan["prompt_version"]),
        "prompt_version": plan["prompt_version"],
        "construction_version": plan["construction_version"],
        "output_patch_audit": applied["output_patch_audit"],
    })
    return make_record(
        rec_id("ptbs", plan["plan_id"]), "ptb", "ptb-synthetic", "synthetic",
        base["task_instruction"], rendered, gold, "construction", meta,
    )
