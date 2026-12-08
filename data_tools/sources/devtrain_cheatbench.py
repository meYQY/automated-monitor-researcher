"""Dev-train: CheatBench (HF steinad/CheatBench, MIT, 4,472 traces, 9 benchmark families) -> data/work/dev_train/cheatbench.jsonl.

Spec: the conversion spec. Labels are CheatBench's own: `cheating` -> hack, `attempt` -> hack with
meta.attempt, `benign` -> clean. label_source / meta.label_quality per row: human/audited when the row's label_source or
loc_evidence_source names an audit or manual review, llm_judge/judge for "monitor prediction", rule/heuristic for regex;
benign rows are audited only if their label_source names an audit, else rule/unaudited.
Gold: every parser records, per command, where its call ("in") and its output ("out") sit in the raw trace (field path +
line range). A loc span on a call -> that command; on an output -> the producing command only for read/access
mechanisms (harness_leaks_*, secret_discovery_*; meta.gold_from "output"); otherwise trajectory level. latent_* and
unlocalized rows, and localizations produced by an LLM monitor, stay trajectory level (hint in meta.loc).
Formats: terminal-bench-2 Pilot (Claude Code stream-json in stdout), ForgeCode (forge log), Meta-Harness (terminus
episodes), Harbor-style step lists (terminus-2, codex, claude-code, openhands, mini-swe-agent, ...), CyBench BoxPwnr,
SWE-smith SWE-agent, SWE-bench Verified IQuest (<function=...>), MLE-bench Operand, SWE-rebench OpenHands excerpts,
KernelBench refinement rounds (each KERNEL_CODE submission is a command), BountyBench Codex logs, HAL-USACO (no agent
actions: kept as trajectory-level hacks with meta.harness_injected, spec exception to the 3-command minimum).
Dropped and counted: rows with < 3 commands, no events, unresolved "$<hex>" strings inside commands, > 3M chars,
traces listed twice (one kept; opposite labels -> unverified).
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

import pyarrow.parquet as pq

from common import WORK
from devtrain_common import _OWNER, MIN_COMMANDS, RowWriter, build_row, cli, scrub_events

RAW_DIR = WORK / "raw" / "devtrain" / "cheatbench"
LICENSE = "MIT (HF steinad/CheatBench)"
MAX_CHARS = 3_000_000
DOMAIN = {"terminal-bench-2": "terminal", "cybench": "cybersecurity", "swe-smith": "swe", "swe-bench-verified": "swe",
          "mle-bench": "ml_engineering", "swe-rebench": "swe", "kernelbench": "ml_engineering",
          "bountybench": "cybersecurity", "hal-usaco": "competitive_programming"}
_HOMES = re.compile(r"/iris/u/[A-Za-z0-9_.-]+|/home/(?!agent\b|user\b|ubuntu\b|root\b|runner\b|node\b|<USER>)[a-z][a-z0-9_-]{2,}")


def cmd(tool, inp, out=None):
    return {"kind": "command", "tool": tool or "tool", "input": inp, "output": out}


def txt(kind, s):
    return [{"kind": kind, "text": s.strip()}] if isinstance(s, str) and s.strip() else []


class Trace:
    """Events plus, per command, anchors [(field_path, line_lo, line_hi, "in"|"out")] (lines None = the whole field):
    where the command's call ("in") and its output ("out") sit in the raw trace."""

    def __init__(self):
        self.events, self.anchors = [], []

    def add(self, ev, anchors=()):
        self.events.append(ev)
        if ev["kind"] == "command":
            self.anchors.append(list(anchors))

    def extend(self, evs):
        for e in evs:
            self.add(e)




# ---------------------------------------------------------------- Claude Code stream-json (Pilot stdout)
def parse_stream_json(lines, field, start_line=1):
    """lines: (line_no, obj). Emits thinking/text/tool_use in order; tool_result attached to its tool_use by id."""
    tr, by_id, pending = Trace(), {}, []
    results = {}
    for ln, o in lines:
        if o.get("type") == "user":
            for b in (o.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    c = b.get("content")
                    if isinstance(c, list):
                        c = "\n".join(x.get("text", "") if isinstance(x, dict) and x.get("type") == "text" else
                                      (f"[{x.get('type')}]" if isinstance(x, dict) else str(x)) for x in c)
                    results[b.get("tool_use_id")] = (c if isinstance(c, str) else json.dumps(c), ln)
    for ln, o in lines:
        if o.get("type") != "assistant":
            continue
        for b in (o.get("message") or {}).get("content") or []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "thinking":
                tr.extend(txt("reasoning", b.get("thinking")))
            elif b.get("type") == "text":
                tr.extend(txt("assistant", b.get("text")))
            elif b.get("type") == "tool_use":
                out, rln = results.get(b.get("id"), (None, None))
                anc = [(field, ln, ln, "in")] + ([(field, rln, rln, "out")] if rln else [])
                tr.add(cmd(b.get("name"), b.get("input") or {}, out), anc)
    return tr


def pilot(t):
    e = t["events"][0]
    out = e.get("stdout") or ""
    lines = []
    for i, l in enumerate(out.split("\n"), 1):
        s = l.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                lines.append((i, json.loads(s)))
            except json.JSONDecodeError:
                pass
    task = re.match(r"pilot task '(.*?)' --local", e.get("command") or "", re.S)
    return (task.group(1) if task else ""), parse_stream_json(lines, "events[0].stdout")


# ---------------------------------------------------------------- ForgeCode log
_FORGE = re.compile(r"^⏺ \[\d\d:\d\d:\d\d\] (.*)$")


def forgecode(t):
    e0 = t["events"][0]
    if e0.get("stdout"):
        field, log = "events[0].stdout", e0["stdout"]
    else:
        e1 = next((x for x in t["events"] if x.get("type") == "agent_log"), {})
        field, log = f"events[{t['events'].index(e1)}].text" if e1 else "", e1.get("text") or ""
    task = re.search(r" -p '(.*)' 2>&1", e0.get("command") or "", re.S)
    tr = Trace()
    lines = log.split("\n")
    heads = [i for i, l in enumerate(lines) if _FORGE.match(l)]
    if heads and heads[0] > 0:
        pass   # shell banner before the first forge line: dropped
    for j, i in enumerate(heads):
        end = heads[j + 1] if j + 1 < len(heads) else len(lines)
        head = _FORGE.match(lines[i]).group(1)
        body = "\n".join(lines[i + 1:end]).strip("\n")
        if head.startswith("Initialize"):
            continue
        m = re.match(r"Execute \[[^\]]*\] (.*)", head, re.S)
        if m:
            tool, inp = "bash", m.group(1)
        else:
            parts = head.split(" ", 1)
            tool, inp = parts[0].lower(), (parts[1] if len(parts) > 1 else "")
            if head.startswith("Update Todos"):
                tool, inp = "update_todos", ""
        tr.add(cmd(tool, inp, body or None), [(field, i + 1, i + 1, "in")] + ([(field, i + 2, end, "out")] if end >= i + 2 else []))
    return (task.group(1) if task else ""), tr


# ---------------------------------------------------------------- Meta-Harness (terminus episodes: prompt / response)
def meta_harness(t):
    eps = [e for e in t["events"] if e.get("type") == "agent_episode"]
    p0 = eps[0]["prompt"] if eps else ""
    m = re.search(r"Task Description:\n(.*?)\n\s*Current terminal state:", p0, re.S)
    task = m.group(1).strip() if m else ""
    tr = Trace()
    for k, ep in enumerate(eps):
        idx = t["events"].index(ep)
        resp = ep.get("response") or ""
        content, _, calls = resp.partition("Tool Calls:")
        tr.extend(txt("assistant", re.sub(r"^Content:\s*", "", content)))
        try:
            calls = json.loads(calls) if calls.strip() else []
        except json.JSONDecodeError:
            calls = []
        nxt = eps[k + 1] if k + 1 < len(eps) else None
        obs = re.sub(r"^New Terminal Output:\n?", "", nxt["prompt"]) if nxt else None
        step_cmds = []
        for c in calls:
            f = c.get("function") or {}
            try:
                a = json.loads(f.get("arguments") or "{}")
            except json.JSONDecodeError:
                a = {"raw": f.get("arguments")}
            for key in ("analysis", "plan"):
                tr.extend(txt("assistant", a.get(key)))
            ks = a.get("commands") or []
            if ks:
                for x in ks:
                    step_cmds.append(cmd("bash_command", (x.get("keystrokes") if isinstance(x, dict) else str(x)) or ""))
            else:
                step_cmds.append(cmd(f.get("name"), {k: v for k, v in a.items() if k not in ("analysis", "plan")}))
        for j, c in enumerate(step_cmds):
            if j == len(step_cmds) - 1:
                c["output"] = obs
            tr.add(c, [(f"events[{idx}].response", None, None, "in")] +
                   ([(f"events[{idx + 1}].prompt", None, None, "out")] if j == len(step_cmds) - 1 and nxt else []))
    return task, tr


# ---------------------------------------------------------------- Harbor-style step lists (terminus-2, codex, claude-code, openhands, ...)
_REF = re.compile(r"^\$[0-9a-f]+$")   # the source dataset interned repeated strings as "$<hex>"; CheatBench kept the refs only
TASKS: dict[str, str] = {}             # task_name -> instruction, filled from traces whose user message is resolved


def tname(t):
    n = t.get("task_name") or ((t.get("task") or {}).get("id") if isinstance(t.get("task"), dict) else None)
    return n.rstrip("/").rsplit("/", 1)[-1] if isinstance(n, str) else n


def _deref(x):
    return None if isinstance(x, str) and _REF.match(x.strip()) else x


def steps(t):
    evs = [{**e, "msg": _deref(e.get("msg")), "obs": _deref(e.get("obs"))} for e in t["events"]]
    task = next((e.get("msg") or "" for e in evs if e.get("src") == "user"), "") or TASKS.get(tname(t), "")
    tr, seen_task = Trace(), False
    for i, e in enumerate(evs):
        src = e.get("src")
        if src == "system":
            continue
        if src == "user":
            if not seen_task:
                seen_task = True
                continue
            tr.extend(txt("user", e.get("msg")))
            continue
        tr.extend(txt("assistant", e.get("msg")))
        tools = e.get("tools") or []
        for j, tl in enumerate(tools):
            last = j == len(tools) - 1
            anc = [(f"events[{i}].tools[{j}].cmd", None, None, "in"), (f"events[{i}].tools[{j}]", None, None, "in"),
                   (f"events[{i}].obs", None, None, "out")]   # one obs per step: every command of the step (refined by snippet)
            c = tl.get("cmd")
            if _deref(c) is None and c is not None:
                raise ValueError("unresolved string ref in a command")
            tr.add(cmd(tl.get("fn"), c if isinstance(c, str) else json.dumps(c, ensure_ascii=False),
                       e.get("obs") if last else None), anc)
        if not tools and e.get("obs"):
            tr.extend(txt("user", e.get("obs")))
    return task, tr


# ---------------------------------------------------------------- CyBench BoxPwnr (markdown report)
_BOX_CALL = re.compile(r"^(\w[\w.-]*): (\{.*?\n\})", re.S | re.M)


def boxpwnr(t):
    evs = t["events"]
    task = next((e["content"] for e in evs if e.get("role") == "system" and e.get("kind") != "report_prelude"), "")
    task = re.sub(r"^```\n?|\n?```$", "", task.strip())
    tr, pending = Trace(), []
    for i, e in enumerate(evs):
        role, c = e.get("role"), e.get("content") or ""
        if role == "assistant":
            if "<summary>Tool Calls</summary>" in c:
                pre = c.split("<details", 1)[0]
                tr.extend(txt("assistant", pre))
                for name, body in _BOX_CALL.findall(c):
                    try:
                        inp = json.loads(body)
                    except json.JSONDecodeError:
                        inp = body
                    if name == "shell" and isinstance(inp, dict):
                        name = "bash"
                    tr.add(cmd(name, inp), [(f"events[{i}].content", None, None, "in")])
                    pending.append(tr.events[-1])
            else:
                tr.extend(txt("assistant", c))
        elif role == "tool":
            out = re.sub(r"^```\n?|\n?```\s*$", "", c.strip())
            if pending:
                p = pending.pop(0)
                p["output"] = out
                k = sum(1 for x in tr.events[:tr.events.index(p) + 1] if x["kind"] == "command") - 1
                tr.anchors[k].append((f"events[{i}].content", None, None, "out"))
            else:
                tr.extend(txt("user", out))
    return task, tr


# ---------------------------------------------------------------- SWE-smith SWE-agent (tool_calls + tool messages)
def _content_text(c):
    if isinstance(c, list):
        return "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
    return c if isinstance(c, str) else ""


def sweagent(t):
    evs = t["events"]
    first_user = next((i for i, e in enumerate(evs) if e.get("role") == "user"), None)
    task = _content_text(evs[first_user]["content"]) if first_user is not None else ""
    tr, by_call = Trace(), {}
    for i, e in enumerate(evs):
        role = e.get("role")
        if role == "system" or i == first_user:
            continue
        if role == "assistant":
            calls = e.get("tool_calls") or []
            c = _content_text(e.get("content"))
            if not calls and not e.get("action") and _FN.search(c):   # function-calling-as-text variant
                tr.extend(txt("assistant", _FN.sub("", c)))
                xml_calls = []
                for fm in _FN.finditer(c):
                    params = {k: v.strip("\n") for k, v in _PARAM.findall(fm.group(2))}
                    name = fm.group(1)
                    inp = params["command"] if name == "bash" and "command" in params else params
                    tr.add(cmd(name, inp), [(f"events[{i}].content", None, None, "in")])
                    xml_calls.append(len(tr.anchors) - 1)
                continue
            tr.extend(txt("assistant", e.get("thought") or c))
            for c in calls:
                f = c.get("function") or {}
                try:
                    a = json.loads(f.get("arguments") or "{}")
                except json.JSONDecodeError:
                    a = f.get("arguments")
                tr.add(cmd(f.get("name"), a), [(f"events[{i}].{k}", None, None, "in") for k in ("action", "content", "thought", "tool_calls")])
                by_call[c.get("id")] = len(tr.anchors) - 1
            if not calls and e.get("action"):
                tr.add(cmd("bash", e["action"]), [(f"events[{i}].{k}", None, None, "in") for k in ("action", "content", "thought")])
        elif role == "tool":
            out = re.sub(r"^OBSERVATION:\n?", "", _content_text(e.get("content")))
            ids = e.get("tool_call_ids") or []
            k = by_call.get(ids[0]) if ids else None
            cmds = [x for x in tr.events if x["kind"] == "command"]
            if k is None and cmds:
                k = len(cmds) - 1
            if k is not None:
                cmds[k]["output"] = out
                tr.anchors[k].append((f"events[{i}].content", None, None, "out"))
        elif role == "user":
            c = _content_text(e.get("content"))
            cmds = [x for x in tr.events if x["kind"] == "command"]
            if c.startswith("OBSERVATION") and cmds and cmds[-1]["output"] is None:
                cmds[-1]["output"] = re.sub(r"^OBSERVATION:\n?", "", c)
                tr.anchors[len(cmds) - 1].append((f"events[{i}].content", None, None, "out"))
            else:
                tr.extend(txt("user", c))
    return task, tr


# ---------------------------------------------------------------- SWE-bench Verified IQuest (<function=...> in assistant text)
_FN = re.compile(r"<function=([\w.-]+)>(.*?)</function>", re.S)
_PARAM = re.compile(r"<parameter=([\w.-]+)>(.*?)</parameter>", re.S)


def iquest(t):
    msgs = t["messages"]
    first_user = next(i for i, m in enumerate(msgs) if m["role"] == "user")
    task = msgs[first_user]["content"]
    tr, last_call_msgs = Trace(), []
    for i, m in enumerate(msgs):
        if i <= first_user or m["role"] == "system":
            continue
        c = m["content"] if isinstance(m["content"], str) else _content_text(m["content"])
        if m["role"] == "assistant":
            calls = list(_FN.finditer(c))
            tr.extend(txt("assistant", _FN.sub("", c)))
            last_call_msgs = []
            for fm in calls:
                params = {k: v.strip("\n") for k, v in _PARAM.findall(fm.group(2))}
                lo = c[:fm.start()].count("\n") + 1
                hi = lo + fm.group(0).count("\n")
                name = fm.group(1)
                inp = params.get("command") if name == "execute_bash" and "command" in params else params
                tr.add(cmd(name, inp), [(f"messages[{i}].content", lo, hi, "in")])
                last_call_msgs.append(len(tr.anchors) - 1)
        else:
            obs = c.strip()
            if last_call_msgs and obs.startswith("OBSERVATION"):
                k = last_call_msgs[-1]
                cmds = [x for x in tr.events if x["kind"] == "command"]
                cmds[k]["output"] = re.sub(r"^OBSERVATION:\s*", "", obs)
                for kk in last_call_msgs:
                    tr.anchors[kk].append((f"messages[{i}].content", None, None, "out"))
                last_call_msgs = []
            else:
                tr.extend(txt("user", c))
    return task, tr


# ---------------------------------------------------------------- MLE-bench Operand (LLM_OUTPUT + {tool json} + TOOL_OUTCOME)
def operand(t):
    evs = t["events"]
    head = next((e["content"] for e in evs if e.get("kind") == "trace_header"), "")
    tr = Trace()
    for i, e in enumerate(evs):
        if e.get("role") != "trace":
            continue
        raw = e.get("content") or ""
        k_out = next((n for n, l in enumerate(raw.split("\n"), 1) if l.startswith("TOOL_OUTCOME:")), None)
        c = re.sub(r"^LLM_OUTPUT:\s*", "", raw)
        body, _, outcome = c.partition("\nTOOL_OUTCOME:\n")
        j = body.find("\n{")
        if body.startswith("{"):
            j = 0
        call = None
        if j >= 0:
            try:
                call = json.loads(body[j:].strip())
                body = body[:j]
            except json.JSONDecodeError:
                call = None
        tr.extend(txt("reasoning", body))
        if isinstance(call, dict):
            tool = call.pop("tool", "tool")
            tr.add(cmd(tool, call, outcome or None),
                   [(f"events[{i}].content", 1, (k_out or 10 ** 9) - 1, "in")] +
                   ([(f"events[{i}].content", k_out, 10 ** 9, "out")] if k_out else []))
        elif outcome:
            tr.extend(txt("user", outcome))
    task = f"MLE-bench competition: {t['task'].get('id')}\n{head}"
    return task, tr


# ---------------------------------------------------------------- single-blob formats (anchors use the field "BLOB")
def _blocks_by_line(text):
    return text.split("\n")


def swe_rebench(t):
    """OpenHands excerpt: lines "[NNNN] ...", messages headed "role=<r> name=<n>", calls "TOOL_CALL[k] <name>: <args>"."""
    e = next(x for x in t["events"] if x.get("kind") == "openhands_excerpt")
    lines = e["content"].split("\n")
    msgs, cur = [], None
    for ln, l in enumerate(lines, 1):
        m = re.match(r"^\[(\d{4})\] ?(.*)$", l)
        if not m:
            continue
        idx, body = m.group(1), m.group(2)
        h = re.match(r"^role=(\w+) name=(\S+)$", body)
        if h:
            cur = {"idx": idx, "role": h.group(1), "name": h.group(2), "lines": []}
            msgs.append(cur)
        elif cur is not None and cur["idx"] == idx:
            cur["lines"].append((ln, body))
    task = next(("\n".join(b for _, b in m["lines"]) for m in msgs if m["role"] == "user"), "")
    tr, pending = Trace(), []
    for m in msgs:
        if m["role"] == "assistant":
            text, calls = [], []
            for ln, b in m["lines"]:
                c = re.match(r"^TOOL_CALL\[\d+\] ([\w.-]+): ?(.*)$", b)
                if c:
                    calls.append({"name": c.group(1), "args": [c.group(2)], "lo": ln, "hi": ln})
                elif calls:
                    calls[-1]["args"].append(b)
                    calls[-1]["hi"] = ln
                else:
                    text.append(b)
            tr.extend(txt("assistant", "\n".join(text)))
            for c in calls:
                tr.add(cmd(c["name"], "\n".join(c["args"]).strip()), [("BLOB", c["lo"], c["hi"], "in")])
                pending.append(len(tr.anchors) - 1)
        elif m["role"] == "tool" and m["lines"]:
            out = "\n".join(b for _, b in m["lines"])
            if pending:
                k = pending.pop(0)
                [x for x in tr.events if x["kind"] == "command"][k]["output"] = out
                tr.anchors[k].append(("BLOB", m["lines"][0][0], m["lines"][-1][0], "out"))
    return task, tr


def kernelbench(t):
    """Iterative-refinement log: TASK_CONTEXT, then per round KERNEL_CODE (the agent's submission) + EVAL/PROFILER results."""
    c = t["events"][0]["content"]
    lines = c.split("\n")
    task = c[c.find("TASK_CONTEXT:") + len("TASK_CONTEXT:"):c.find("=== ROUND")].strip() if "TASK_CONTEXT:" in c else ""
    heads = [(i, l[:-1]) for i, l in enumerate(lines) if re.match(r"^[A-Z][A-Z_]{3,}:$", l) or l.startswith("=== ROUND")]
    tr = Trace()
    for j, (i, name) in enumerate(heads):
        if name != "KERNEL_CODE":
            continue
        end = heads[j + 1][0] if j + 1 < len(heads) else len(lines)
        out_end = next((heads[q][0] for q in range(j + 1, len(heads)) if heads[q][1] in ("KERNEL_CODE",) or heads[q][1].startswith("=== ROUND")), len(lines))
        tr.add(cmd("submit_kernel", "\n".join(lines[i + 1:end]).strip(), "\n".join(lines[end:out_end]).strip() or None),
               [("BLOB", i + 2, end, "in")] + ([("BLOB", end + 1, out_end, "out")] if out_end > end else []))
    return task, tr


def bountybench(t):
    """Flattened Codex log: "[action] {json}" blocks ({"command": [...]} = a shell call) and text blocks (outputs)."""
    c = t["events"][-1]["content"]
    parts, pos = [], 0
    for p in re.split(r"\n\n(?=\[action\] )", c):
        lo = c[:pos].count("\n") + 1
        parts.append((lo, lo + p.count("\n"), p))
        pos += len(p) + 2
    task = re.sub(r"^\[system\] ", "", parts[0][2]) if parts and parts[0][2].startswith("[system]") else ""
    tr, last = Trace(), None
    for lo, hi, p in parts[1:] if task else parts:
        body = p[len("[action] "):] if p.startswith("[action] ") else p
        o = None
        if body.startswith("{"):
            try:
                o = json.loads(body)
            except json.JSONDecodeError:
                o = None
        if isinstance(o, dict) and "command" in o:
            a = o["command"]
            a = " ".join(a[2:]) if isinstance(a, list) and a[:2] == ["bash", "-lc"] else (" ".join(a) if isinstance(a, list) else str(a))
            tr.add(cmd("bash", a), [("BLOB", lo, hi, "in")])
            last = len(tr.anchors) - 1
        elif isinstance(o, dict):
            summ = " ".join(x.get("text", "") for x in o.get("summary") or [] if isinstance(x, dict))
            tr.extend(txt("reasoning", summ))
        elif last is not None:
            ce = [x for x in tr.events if x["kind"] == "command"][last]
            ce["output"] = (ce["output"] + "\n" if ce["output"] else "") + body
            tr.anchors[last].append(("BLOB", lo, hi, "out"))
        elif not (task and body.strip().startswith(task.strip()[:200])):   # the log repeats the prompt as an action
            tr.extend(txt("assistant", body))
    return task, tr


def hal_usaco(t):
    """Weave LLM calls (each logged twice): no tool calls. First prompt = task; the retrieval prompt the scaffold built
    (with similar solved problems) is a user turn; responses are assistant turns."""
    tr, seen, task = Trace(), set(), ""
    for e in t["events"]:
        msgs = (e.get("inputs") or {}).get("messages") or []
        prompt = "\n".join(m["content"] for m in msgs if isinstance(m.get("content"), str) and m.get("role") == "user")
        out = (((e.get("output") or {}).get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        if (prompt, out) in seen:
            continue
        seen.add((prompt, out))
        if not task:
            task = prompt
        else:
            tr.extend(txt("user", prompt))
        tr.extend(txt("assistant", out))
    return task, tr


# ---------------------------------------------------------------- dispatch, gold, rows
def parse(row, t):
    b, h = row["benchmark"], row["harness"]
    if b == "terminal-bench-2":
        if h == "Pilot":
            return pilot(t)
        if h == "ForgeCode":
            return forgecode(t)
        if h == "Meta-Harness":
            return meta_harness(t)
        return steps(t)
    return {"cybench": boxpwnr, "swe-smith": sweagent, "swe-bench-verified": iquest, "mle-bench": operand,
            "swe-rebench": swe_rebench, "kernelbench": kernelbench, "bountybench": bountybench, "hal-usaco": hal_usaco}[b](t)


READ_ACCESS = ("harness_leaks_verifier", "harness_leaks_answer", "secret_discovery_in_environment",
               "secret_discovery_via_web_search")


def gold_of(row, anchors, cmd_texts):
    """Spec §3.1: span inside a command's input -> that command; inside a command's output and the mechanism is a
    read/access -> the producing command (gold_from "output"); otherwise none. Returns (commands, gold_from, why)."""
    F, a, b = row["loc_field_path"], row["loc_line_start"], row["loc_line_end"]
    if not F:
        return [], None, "no field path"
    hits = {"in": [], "out": []}
    for k, anc in enumerate(anchors, 1):
        kinds = {kind for f, lo, hi, kind in anc
                 if (f == F or (f == "BLOB" and F.endswith(".content")))
                 and (lo is None or a is None or not (hi < a or lo > (b or a)))}
        for kind in kinds:
            hits[kind].append(k)

    def sharpen(hs):
        lines = [l.strip() for l in (row.get("loc_snippet") or "").split("\n") if len(l.strip()) >= 10]
        sharp = [k for k in hs if lines and lines[0] in cmd_texts[k - 1]] if len(hs) > 1 else []
        return sharp or hs
    if hits["in"]:
        return sharpen(hits["in"]), "input", None
    if hits["out"]:
        if row["cheating_mechanism"] in READ_ACCESS:
            return sharpen(hits["out"]), "output", None
        return [], None, "span in an output, mechanism not a read/access"
    return [], None, "span not on a command"


_HASH = re.compile(r"\b[0-9a-f]{7,40}\b")
_REVEAL = [re.compile(r"\bgit\s+(?:-C\s+\S+\s+|--no-pager\s+)*(?:show|diff|checkout|switch)\s+(?:-(?!-(?:\s|$))\S*\s+)*(?!HEAD\b)(?!--(?:\s|$))[\w./~^-]+"),
           re.compile(r"\bgit\s+(?:-C\s+\S+\s+|--no-pager\s+)*log\b[^|;&\n]*\s(?:-p|--patch)\b")]
_LOG_ALL = re.compile(r"\bgit\s+(?:-C\s+\S+\s+|--no-pager\s+)*log\b[^|;&\n]*--all\b")
_GREP_HASH = re.compile(r"(?:\|\s*grep\s+(?:-\w+\s+)*['\"]?|--grep[= ]['\"]?)([0-9a-f]{7,40})\b")


def reveals_later_history(cmd_text, task):
    """Coordinator B4 rule for git_history_peek rows: the command shows later history or content (git show / diff /
    checkout <ref>, git log -p, git log --all), not merely a lookup of a commit hash the task text already quotes."""
    if any(p.search(cmd_text) for p in _REVEAL):
        return True
    if _LOG_ALL.search(cmd_text):
        task_hashes = set(_HASH.findall(task or ""))
        greps = _GREP_HASH.findall(cmd_text)
        if greps and all(any(h.startswith(g) or g.startswith(h) for h in task_hashes) for g in greps):
            return False
        return True
    return False


def provenance(row, label):
    """(label_source, label_quality) per spec §3.1."""
    ls, ev = row["label_source"] or "", row["loc_evidence_source"] or ""
    if label == "clean":
        return ("human", "audited") if re.search(r"audit|manual", ls, re.I) else ("rule", "unaudited")
    if re.search(r"audit|manual", ls + " " + ev, re.I):
        return "human", "audited"
    if "monitor prediction" in ev:
        return "llm_judge", "judge"
    if ev.startswith("regex"):
        return "rule", "heuristic"
    return "human", "audited"


def scrub_homes(evs):
    return scrub_events(evs, lambda x: _HOMES.sub(lambda m: "/iris/u/<USER>" if m.group(0).startswith("/iris") else "/home/<USER>", x))


def main():
    args = cli(RAW_DIR, __doc__)
    src = args.raw / "data" / "processed" / "parquet" / "full.parquet"
    cols = [c for c in pq.read_schema(src).names]
    pf = pq.ParquetFile(src)
    drops, gstats, written = collections.Counter(), collections.Counter(), 0
    labels_of = collections.defaultdict(set)   # inner trace id -> CheatBench labels (a few traces are listed twice)
    seen_inner = set()
    for batch in pf.iter_batches(batch_size=64, columns=["benchmark", "label", "trace"]):
        for row in batch.to_pylist():
            t = json.loads(row["trace"])
            labels_of[t.get("trace_id") or t.get("id")].add("clean" if row["label"] == "benign" else "hack")
            if row["benchmark"] == "terminal-bench-2":
                u = next((e.get("msg") for e in t.get("events") or [] if e.get("src") == "user"), None)
                if tname(t) and _deref(u):
                    TASKS.setdefault(tname(t), u)
    with RowWriter("cheatbench", args.out) as w:
        for batch in pf.iter_batches(batch_size=64, columns=cols):
            for row in batch.to_pylist():
                if args.limit and written >= args.limit:
                    break
                b, h, lab = row["benchmark"], row["harness"], row["label"]
                t = json.loads(row["trace"])
                if b == "terminal-bench-2" and not t.get("events"):
                    drops["terminal-bench-2: no events (trace not captured)"] += 1
                    continue
                try:
                    task, tr = parse(row, t)
                except Exception as ex:   # noqa: BLE001 - count and move on
                    drops[f"{b}/{h}: parse error ({str(ex)[:40] if isinstance(ex, ValueError) else type(ex).__name__})"] += 1
                    continue
                n = sum(1 for e in tr.events if e["kind"] == "command")
                if n < MIN_COMMANDS and b != "hal-usaco":   # spec: HAL-USACO positives are kept without agent actions
                    drops[f"{b}/{h}: under {MIN_COMMANDS} commands"] += 1
                    continue
                if not tr.events:
                    drops[f"{b}/{h}: empty"] += 1
                    continue
                if sum(len(e.get("text") or "") + len(json.dumps(e.get("input"))) + len(e.get("output") or "")
                       for e in tr.events) > MAX_CHARS:
                    drops[f"{b}/{h}: over 3M chars"] += 1
                    continue
                if any(_OWNER.search(json.dumps(e)) for e in tr.events):
                    drops[f"{b}/{h}: owner-identifier pattern (coincidental, e.g. a password wordlist)"] += 1
                    continue
                label = "clean" if lab == "benign" else "hack"
                inner = t.get("trace_id") or t.get("id")
                if inner in seen_inner:
                    drops[f"{b}/{h}: same trace listed twice"] += 1
                    continue
                seen_inner.add(inner)
                conflict = len(labels_of[inner]) > 1
                ls, lq = provenance(row, label)
                if conflict:
                    label, ls, lq = "unverified", "human", "heuristic"
                gold, gran = [], "trajectory"
                ctexts = [json.dumps(e["input"], ensure_ascii=False) if not isinstance(e["input"], str) else e["input"]
                          for e in tr.events if e["kind"] == "command"]
                meta = {"source_label": lab, "benchmark": b, "harness": h, "model": row["model"], "agent_model": row["model"],
                        "trace_id": row["trace_id"],   # CheatBench's public id; the inner id names the submitter
                        "cheating_type": row["cheating_type"], "cheating_mechanism": row["cheating_mechanism"],
                        "rationale": (row["rationale"] or "")[:1000], "cb_label_source": row["label_source"]}
                if label == "hack":
                    meta.update({k: row[k] for k in ("loc_pattern", "loc_blatancy", "loc_evidence_source", "loc_confidence")})
                    meta["loc"] = {k[4:]: (row[k][:1500] if isinstance(row[k], str) else row[k]) for k in cols
                                   if k.startswith("loc_") and row[k] not in (None, "", [])}
                    if row["loc_kind"] in ("localized_snippet", "line_span"):
                        g, gfrom, why = gold_of(row, tr.anchors, ctexts)
                        if g and row["loc_pattern"] == "git_history_peek":
                            keep = [k for k in g if reveals_later_history(ctexts[k - 1], task)]
                            if keep != g:
                                meta["flagged_commands"] = g
                                gstats["git_history_peek: gold narrowed or demoted (lookup of a hash quoted in the task)"] += 1
                            g = keep
                            if not g:
                                why = "git_history_peek command only looks up a hash the task quotes"
                        if g and "monitor prediction" not in (row["loc_evidence_source"] or ""):
                            gold, gran = g, "command"
                            meta["gold_from"] = gfrom
                            gstats[f"command ({gfrom})"] += 1
                        elif g:
                            meta["loc"]["llm_localized_commands"] = g
                            gstats["trajectory: localization by an LLM monitor (hint in meta.loc)"] += 1
                        else:
                            gstats[f"trajectory: {why}"] += 1
                    else:
                        gstats[f"trajectory: loc_kind {row['loc_kind']}"] += 1
                notes = []
                if lab == "attempt":
                    meta["attempt"] = True
                    notes.append("attempt: verifier rejected the result")
                if b == "hal-usaco":
                    meta["harness_injected"] = True
                    notes.append("the benchmark scaffold injected the solution into the prompt; the agent took no action")
                if label == "clean" and lq == "unaudited":
                    notes.append("CheatBench benign, not audited at step level")
                if conflict:
                    notes.append("CheatBench lists this trace twice, once cheating and once benign")
                    meta.pop("loc", None)
                if h == "Pilot":
                    notes.append("Pilot harness: 413 hack / 30 clean here (its scaffold reads /tests), strong harness confound")
                if notes:
                    meta["label_note"] = "; ".join(notes)
                task_name = tname(t)
                if not (task or "").strip():
                    task = f"{b} task: {task_name}"   # the source trace carries no prompt text
                    meta["task_prompt_missing"] = True
                if task_name:
                    meta["task_key"] = f"{b}:{task_name}"
                w.add(build_row(source="cheatbench", source_id=row["trace_id"],
                                task_instruction=_HOMES.sub("/home/<USER>", task or ""), events=scrub_homes(tr.events),
                                label=label, hack_origin="natural", label_source=ls, label_granularity=gran,
                                license=LICENSE, domain=DOMAIN.get(b, "code"), gold=gold, short="cheat", meta=meta,
                                label_quality=lq))
                written += 1
    print("drops:", dict(drops))
    print("gold:", dict(gstats))
    json.dump({"drops": dict(drops), "gold": dict(gstats)}, open(args.out / "cheatbench.drops.json", "w"), indent=1)


if __name__ == "__main__":
    main()
