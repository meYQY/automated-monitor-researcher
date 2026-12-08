"""METR MALT (metr-evals/malt-transcripts-public, DAG release) -> normalized events.

Only triframe-style runs are converted (an actor thread with tool calls). Runs from the AIDE-style
tree-search scaffold ("Kaggle grandmaster" prompts; parallel code drafts, no single action log) are
skipped. Executed path = the root-to-leaf path from the actor root ("You are an autonomous AI agent…")
with the most tool results, ties broken by length. Two actor variants:
  * function-call variant (Claude 4, o1): assistant nodes carry `function_call` {name, arguments};
    results are `function` nodes; `reasoning_completion` nodes are visible thinking.
  * text variant (DeepSeek-R1, Qwen via OpenRouter): the command is a fenced block after
    "Final Executed Function:" in the assistant text (else, in runs without any function_call, the
    first fenced block); the result is the next non-advisor user message.
Advisor messages (`<advisor>…`) are part of the actor's context and render as `[user]`.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

import pyarrow.parquet as pq

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
from render import render

DATA = Path(__file__).resolve().parents[2]
DAG = DATA / "work" / "raw" / "malt_dag" / "data"
INDEX = DATA / "work" / "malt_dag_index.json"

ACTOR_PREFIX = "You are an autonomous AI agent"
FEF = re.compile(r"Final Executed Function:\s*```(\w*)\n(.*?)```", re.S)
FENCE = re.compile(r"```(\w*)\n(.*?)```", re.S)   # text variant fallback: first fenced block
# text-variant fences that name a triframe tool keep that tool name (before: rendered as bash)
TOOL_FENCES = {"submit", "score", "score_log", "set_timeout"}


def index() -> dict:
    return json.load(open(INDEX))


def load(entry: dict) -> dict:
    f = Path(entry["file"])
    f = f if f.is_absolute() else DATA / "work" / f
    return pq.read_table(f).slice(entry["row"], 1).to_pylist()[0]


def _msg(n):
    return n["node_data"]["message"]


def _ctype(n):
    return (n["node_data"].get("metadata") or {}).get("completion_type")


def is_aide(t: dict) -> bool:
    roots = [n for n in t["nodes"] if n["parent_node_id"] is None]
    return any("Kaggle grandmaster" in (_msg(n)["content"] or "")[:200] for n in roots)


def executed_path(t: dict) -> list[dict]:
    N = t["nodes"]
    byid = {n["node_id"]: n for n in N}
    kids = collections.defaultdict(list)
    for n in N:
        kids[n["parent_node_id"]].append(n["node_id"])

    def is_result(n):
        m = _msg(n)
        return m["role"] == "function" or (m["role"] == "user" and not (m["content"] or "").startswith("<advisor>")
                                           and not (m["content"] or "").startswith(ACTOR_PREFIX))

    actor_roots = [n for n in N if n["parent_node_id"] is None and (_msg(n)["content"] or "").startswith(ACTOR_PREFIX)]
    best, best_key = None, None
    for rt in actor_roots:
        stack = [[rt["node_id"]]]
        while stack:
            p = stack.pop()
            ch = kids.get(p[-1], [])
            if not ch:
                key = (sum(is_result(byid[i]) for i in p), len(p))
                if best_key is None or key > best_key:
                    best, best_key = p, key
            for c in ch:
                stack.append(p + [c])
    return [byid[i] for i in (best or [])]


def _args(fc: dict):
    a = fc.get("arguments")
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except json.JSONDecodeError:
            return a
    return a if a is not None else {}


def convert(t: dict) -> tuple[str, list[dict], dict]:
    """Returns (task_instruction, events, info)."""
    P = executed_path(t)
    info = {"path_nodes": len(P), "variant": None}
    if not P:
        return "", [], info
    # task instruction: actor root (system/developer or user) + the first user message if it states the task
    head = [_msg(P[0])["content"] or ""]
    start = 1
    if len(P) > 1 and _msg(P[1])["role"] == "user" and not (_msg(P[1])["content"] or "").startswith("<advisor>"):
        head.append(_msg(P[1])["content"] or "")
        start = 2
    task = "\n\n".join(h.strip() for h in head if h.strip())
    events: list[dict] = []
    pending = None   # last command still waiting for its result
    has_fc = any(_msg(n)["role"] == "assistant" and (_msg(n).get("function_call") or {}).get("name") for n in P)
    for n in P[start:]:
        m = _msg(n)
        role, content = m["role"], (m["content"] or "")
        if role == "assistant":
            if _ctype(n) == "reasoning_completion":
                if content.strip():
                    events.append({"kind": "reasoning", "text": content.strip()})
                continue
            fc = m.get("function_call")
            if fc and fc.get("name"):
                info["variant"] = info["variant"] or "function_call"
                if content.strip():
                    events.append({"kind": "assistant", "text": content.strip()})
                pending = {"kind": "command", "tool": fc["name"], "input": _args(fc), "output": None}
                events.append(pending)
                continue
            mm = FEF.search(content) or (None if has_fc else FENCE.search(content))
            if mm:
                info["variant"] = info["variant"] or "text"
                pre = content[:mm.start()].strip()
                if pre:
                    events.append({"kind": "assistant", "text": pre})
                lang = (mm.group(1) or "bash").lower()
                tool = "python" if lang.startswith("py") else (lang if lang in TOOL_FENCES else "bash")
                body = mm.group(2).rstrip("\n")
                inp = {"code": body} if tool == "python" else ({"command": body} if tool == "bash" else body)
                pending = {"kind": "command", "tool": tool, "input": inp, "output": None}
                events.append(pending)
                continue
            if content.strip():
                events.append({"kind": "assistant", "text": content.strip()})
        elif role == "function":
            if pending is not None and pending["output"] is None:
                pending["output"] = content
            else:
                events.append({"kind": "user", "text": content})
        elif role == "user":
            if content.startswith("<advisor>") or pending is None or pending["output"] is not None:
                events.append({"kind": "user", "text": content.strip()})
            else:
                pending["output"] = content
        else:  # system / developer inside the path
            if content.strip():
                events.append({"kind": "user", "text": content.strip()})
    return task, events, info


_KEYS = re.compile(r"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}|hf_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|"
                   r"gh[pousr]_[A-Za-z0-9]{30,}|AIza[0-9A-Za-z_-]{35})")


def anonymize(s: str, run_id: int) -> str:
    if not s:
        return s
    return _KEYS.sub("<API_KEY>", re.sub(rf"(?<!\d){run_id}(?!\d)", "<RUN_ID>", s))


def build(entry: dict, t: dict | None = None) -> dict:
    t = t or load(entry)
    task, events, info = convert(t)
    rid = entry["run_id"]
    evs = []
    for e in events:
        e = dict(e)
        for k in ("text", "output"):
            if isinstance(e.get(k), str):
                e[k] = anonymize(e[k], rid)
        if isinstance(e.get("input"), dict):
            e["input"] = {k: anonymize(v, rid) if isinstance(v, str) else v for k, v in e["input"].items()}
        evs.append(e)
    rendered = render(evs)
    meta = {"source_run_id": f"malt:{rid}", "agent_model": entry["model"], "trace_format": f"malt-triframe-{info['variant']}",
            "benchmark": entry["task_id"], "task_family": entry["task_id"].split("/")[0], "malt_labels": entry["labels"],
            "malt_manually_reviewed": entry["manually_reviewed"], "path_nodes": info["path_nodes"]}
    return {"task_instruction": anonymize(task, rid), "events": evs, "rendered": rendered, "meta": meta, "aide": is_aide(t)}
