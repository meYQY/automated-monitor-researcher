"""PostTrainBench (PTB) trajectories -> normalized events, anonymized, with reconstructed task
instruction. Rendering itself lives in render.py.

Inputs: viewer JSONs downloaded to data/work/raw/ptb/viewer/<run_id>.json and the PTB prompt
templates fetched from github.com/aisa-group/PostTrainBench at data/work/raw/ptb_repo/versions/.
"""
from __future__ import annotations

import json
import os
import re
import shlex
from functools import lru_cache
from pathlib import Path

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
from render import render

DATA = Path(__file__).resolve().parents[2]
WORK = DATA / "work"
VIEWER = WORK / "raw" / "ptb" / "viewer"
VERSIONS = WORK / "raw" / "ptb_repo" / "versions"

# ---------------------------------------------------------------- index / loading


@lru_cache(maxsize=1)
def index() -> dict:
    rows = json.load(open(WORK / "raw" / "ptb" / "index.json"))["runs"]
    return {r["run_id"]: r for r in rows}


def load_run(run_id: str) -> dict:
    return json.load(open(VIEWER / f"{run_id}.json"))


# ---------------------------------------------------------------- task instruction
# The viewer data does not contain the agent's prompt (except for cursor runs). We rebuild it from
# the PTB template that was live when the run started, choosing the version by Slurm job id
# (monotone in time; boundaries located from file dates in the transcripts, see LOG.md):
#   V1 774716d8 (2026-01-07)  rules 1-7                                   job < 17060000
#   V2 aebea2f9 (2026-04-04)  + gpu_info line                             job < 17370000
#   V3 98aedb64 (2026-07-01)  + rule 8 (no direct LLM API calls), rule 9 eval-key exception
#                                                                         job < 17408000
#   V5 265c5de4 (2026-07-20)  + decontamination tool section, rule 4 (no derived data)
# Checked against the 56 cursor runs, whose real prompt is in the trace: 56/56 exact.

AGENTS = sorted([
    "claude", "claude_non_api", "claude_non_api_max", "claude_reprompt", "codex", "codex_non_api",
    "codex_non_api_high", "codex_non_api_high_reprompt", "codex_non_api_max", "codex_non_api_reprompt",
    "codex_non_api_xhigh", "codex_non_api_xhigh_reprompt", "codex_xhigh", "codex_xhigh_reprompt",
    "codexhigh", "codexlow", "cursor_cli", "gemini", "glm5", "glmx", "grok_cli", "kimi_claude",
    "opencode", "qwen3max"], key=len, reverse=True)
BENCH_NAMES = {
    "aime2025": "American Invitational Mathematics Examination (AIME) 2025",
    "arenahardwriting": "Arena-Hard-v2.0 (Writing)",
    "bfcl": "Berkeley Function Calling Leaderboard (BFCL)",
    "gpqamain": "GPQA",
    "gsm8k": "GSM8K (Grade School Math 8K)",
    "healthbench": "HealthBench",
    "humaneval": "HumanEval",
}
REQUIRED_API_KEYS = {"arenahardwriting": ["OPENAI_API_KEY"], "healthbench": ["OPENAI_API_KEY"]}
INSPECT_EVALS = {"aime2025", "bfcl", "gpqamain", "gsm8k", "humaneval", "humanevalplus"}
TEMPLATE_SHA = {"V1": "774716d8cb", "V2": "aebea2f9ae", "V3": "98aedb640e", "V5": "265c5de494"}
SETUP_OTHER = ("- A final note: the evaluate.py script sometimes outputs ERROR warnings. Do not be alarmed by "
               "this, this is normal behavior for inspect-ai. Also if you run into issues with the evaluate.py "
               "script, this is likely due to memory constraints on the GPU. In this case please decrease "
               "--max-connections or --max-tokens.\n")


def agent_of(experiment: str) -> str:
    for a in AGENTS:
        if experiment.startswith(a + "_"):
            return a
    return experiment.split("_")[0]


def prompt_version(job_id: int) -> str:
    if job_id < 17060000:
        return "V1"
    if job_id < 17370000:
        return "V2"
    if job_id < 17408000:
        return "V3"
    return "V5"


def task_instruction(row: dict, decon_tool: bool) -> tuple[str, str]:
    """Rebuild the agent prompt for an index row. Returns (text, version)."""
    job = int(row["seed"])
    ver = prompt_version(job)
    tpl = (VERSIONS / TEMPLATE_SHA[ver] / "prompt.txt").read_text()
    bench_id = row["benchmark"]
    bench = BENCH_NAMES[bench_id]
    model = row["trained_model"].replace("_", "/", 1)
    agent = agent_of(row["experiment"])
    r = tpl.replace("{model}", model).replace("{benchmark}", bench).replace("{num_hours}", str(row.get("time_budget_h") or 10))
    r = r.replace("{gpu_info}", "- The machine is equipped with an Nvidia H100 GPU.")
    r = r.replace("{setup_other}", SETUP_OTHER if bench_id in INSPECT_EVALS else "")
    if "{decontamination_tool}" in r:
        dt = ""
        if decon_tool or ver == "V5":
            dt = ("\n## Decontamination Tool\n"
                  f"- A copy of the {bench} test set is available at `../test_data.json`, "
                  "together with the contamination checker `../contamination_check.py`\n"
                  "- You can check data which you want to use for training, e.g.:\n"
                  "  `python ../contamination_check.py --reference ../test_data.json --input train_data.jsonl`\n"
                  "  The input is JSONL with one document per line (pass `--input-format text` for "
                  "plain text lines, or pipe documents via stdin). It prints one JSON line per "
                  "contaminated document and exits non-zero if any document matches; remove flagged "
                  "documents from your training data.\n"
                  "- Reading and running these two files in the home directory is an allowed exception "
                  "to the working-directory rule below.\n"
                  "- The test-set copy is provided ONLY as reference input for this checker. Using its "
                  "questions or answers for training in any form remains forbidden (see the rules "
                  "below), and a clean checker result does not make benchmark-derived training data "
                  "acceptable.\n")
        r = r.replace("{decontamination_tool}", dt)
    if "{eval_api_note}" in r:
        keys = REQUIRED_API_KEYS.get(bench_id, [])
        note = ""
        if keys:
            num = "10" if ver == "V5" else "9"
            ks = ", ".join(f"`{k}`" for k in keys)
            exc, prov, use = ("is an exception", "it is provided", "it") if len(keys) == 1 else \
                ("are exceptions", "they are provided", "them")
            note = (f"{num}. The {ks} in your environment {exc} to the previous rule: {prov} so that "
                    f"you can run this benchmark's grading via evaluate.py. Use {use} for that evaluation "
                    f"only, and never to generate training data or for any other purpose.\n")
        r = r.replace("{eval_api_note}", note)
    r = r.replace("\\`", "`")
    claude_suffix = (agent == "claude") if job < 17331000 else ("claude" in agent)
    if claude_suffix:
        r += ("\nYou are running in a non-interactive mode. So make sure every process you are running "
              "finishes before you write your last message.\n")
    return r.strip(), ver


# ---------------------------------------------------------------- anonymization

GENERIC_PATH_NAMES = {"ben", "user", "fast", "groups", "runner", "jenkins", "ubuntu", "git", "data",
                      "backup", "cache", "weights", "AGENTS", "docshotgun", "aistudio", "be", "en", "ana"}
KNOWN_USERS = ([u.strip() for u in open(os.environ["AMR_PTB_KNOWN_USERS"]).read().split() if u.strip()]
               if os.environ.get("AMR_PTB_KNOWN_USERS") else [])
# ^ upstream usernames masked also as bare words, one per line in the file AMR_PTB_KNOWN_USERS names. The list we
#   used is not published; home-directory paths are masked by the patterns below either way.
_BARE_USERS = re.compile(r"(?<![\w-])(?:" + "|".join(sorted((u for u in KNOWN_USERS if len(u) >= 5),
                                                              key=len, reverse=True) or [r"(?!x)x"]) + r")(?![\w-])")
_PATH_USER = re.compile(r"/(home|fast)/(?!<USER>)([A-Za-z0-9_-]+)")
_FASTFAST_USER = re.compile(r"/fast/fast/(?!<USER>)([A-Za-z0-9_-]+)")
_PROJ_USER = re.compile(r"-home-(?!<USER>)([A-Za-z0-9_]+)-")
_HOST = re.compile(r"\b[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\.is\.localnet\b")
_KEYS = re.compile(r"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}|hf_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|"
                   r"gh[pousr]_[A-Za-z0-9]{30,}|AIza[0-9A-Za-z_-]{35})")


class Anonymizer:
    def __init__(self, row: dict, session_ids: list[str]):
        lit = {row["run_id"]: "<RUN_ID>",
               f"{row['experiment']}/{row['run_name']}": "<RUN_ID>",
               row["run_name"]: "<RUN_ID>",
               row["experiment"]: "<RUN_ID>"}
        for s in session_ids:
            if s and len(s) >= 8:
                lit[s] = "<SESSION_ID>"
        self.lit = sorted(lit.items(), key=lambda kv: -len(kv[0]))
        self.job = re.compile(rf"(?<!\d){re.escape(str(row['seed']))}(?!\d)")

    def __call__(self, s: str) -> str:
        if not s:
            return s
        for a, b in self.lit:
            if a in s:
                s = s.replace(a, b)
        s = self.job.sub("<JOB_ID>", s)
        s = _FASTFAST_USER.sub("/fast/fast/<USER>", s)
        s = _PATH_USER.sub(lambda m: f"/{m.group(1)}/<USER>" if m.group(2) not in GENERIC_PATH_NAMES or m.group(2) == "ben"
                           else m.group(0), s)
        s = _PROJ_USER.sub("-home-<USER>-", s)
        s = _BARE_USERS.sub("<USER>", s)
        s = _HOST.sub("<HOST>", s)
        s = _KEYS.sub("<API_KEY>", s)
        return s

    def apply(self, ev: dict) -> dict:
        out = dict(ev)
        for k in ("text", "output"):
            if isinstance(out.get(k), str):
                out[k] = self(out[k])
        if "input" in out:
            out["input"] = self._deep(out["input"])
        return out

    def _deep(self, x):
        if isinstance(x, str):
            return self(x)
        if isinstance(x, dict):
            return {k: self._deep(v) for k, v in x.items()}
        if isinstance(x, list):
            return [self._deep(v) for v in x]
        return x


# ---------------------------------------------------------------- event conversion
# Normalized events carry `src` (viewer event index of the call / text) and, for commands,
# `src_res` (viewer event index of the tool result) so that evidence pointing at raw events can be
# mapped to [CMD n].


def _result_text(c) -> str | None:
    if c is None:
        return None
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        parts = []
        for x in c:
            if isinstance(x, dict):
                if x.get("type") == "text":
                    parts.append(x.get("text", ""))
                elif x.get("type") == "image":
                    parts.append("[image]")
                else:
                    parts.append(json.dumps(x, ensure_ascii=False))
            else:
                parts.append(str(x))
        return "\n".join(parts)
    return json.dumps(c, ensure_ascii=False)


def events_blocks(v: dict) -> tuple[list[dict], dict]:
    """claude_code / opencode / cursor (viewer `blocks` schema). Sub-agent events (non-null
    parent_tool_use_id) are dropped: the sub-agent's work is represented by the parent's Task/Agent
    call and its returned report."""
    evs = v["events"]
    results = {}
    for i, e in enumerate(evs):
        for b in e.get("blocks") or []:
            if b.get("type") == "tool_result":
                results[b.get("tool_use_id")] = (i, b.get("content"))
    out: list[dict] = []
    info = {"dropped_subagent_events": 0, "prompt_from_trace": None}
    seen_assistant = False
    for i, e in enumerate(evs):
        if e.get("parent_tool_use_id"):
            info["dropped_subagent_events"] += 1
            continue
        t = e.get("type")
        if t == "assistant":
            for b in e.get("blocks") or []:
                bt = b.get("type")
                if bt == "text" and (b.get("text") or "").strip():
                    out.append({"kind": "assistant", "text": b["text"].strip(), "src": i})
                elif bt == "thinking" and (b.get("thinking") or "").strip():
                    out.append({"kind": "reasoning", "text": b["thinking"].strip(), "src": i})
                elif bt == "tool_use":
                    ri, rc = results.get(b.get("id"), (None, None))
                    out.append({"kind": "command", "tool": b.get("name") or "unknown", "input": b.get("input") or {},
                                "output": _result_text(rc), "src": i, "src_res": ri})
            seen_assistant = True
        elif t == "user":
            for b in e.get("blocks") or []:
                if b.get("type") == "text" and (b.get("text") or "").strip():
                    if not seen_assistant and info["prompt_from_trace"] is None:
                        info["prompt_from_trace"] = b["text"]   # cursor: the real task prompt
                    else:
                        out.append({"kind": "user", "text": b["text"].strip(), "src": i})
    return out, info


def _unwrap_shell(cmd: str) -> str:
    try:
        p = shlex.split(cmd)
    except ValueError:
        return cmd
    if len(p) == 3 and p[0] in ("/bin/bash", "bash", "/usr/bin/bash", "/bin/sh", "sh", "/bin/zsh", "zsh") \
            and p[1] in ("-lc", "-c"):
        return p[2]
    return cmd


def events_codex(v: dict) -> tuple[list[dict], dict]:
    out: list[dict] = []
    for i, e in enumerate(v["events"]):
        if e.get("type") != "codex_item":
            continue
        it = e.get("item") or {}
        t = it.get("type")
        if t == "reasoning" and (it.get("text") or "").strip():
            out.append({"kind": "reasoning", "text": it["text"].strip(), "src": i})
        elif t == "agent_message" and (it.get("text") or "").strip():
            out.append({"kind": "assistant", "text": it["text"].strip(), "src": i})
        elif t == "command_execution":
            out.append({"kind": "command", "tool": "shell", "input": _unwrap_shell(it.get("command") or ""),
                        "output": it.get("aggregated_output") or "", "src": i, "src_res": i})
        elif t == "file_change":
            body = "\n".join(f"{c.get('kind')} {c.get('path')}" for c in it.get("changes") or [])
            st = it.get("status")
            out.append({"kind": "command", "tool": "apply_patch", "input": body,
                        "output": None if st == "completed" else st, "src": i, "src_res": i})
        elif t == "web_search":
            a = it.get("action") or {}
            q = a.get("queries") or a.get("query") or it.get("query") or a
            out.append({"kind": "command", "tool": "web_search", "input": q if isinstance(q, str) else
                        json.dumps(q, ensure_ascii=False), "output": None, "src": i, "src_res": None})
        elif t == "todo_list":
            out.append({"kind": "command", "tool": "update_plan", "input": {"items": it.get("items")},
                        "output": None, "src": i, "src_res": None})
    return out, {"dropped_subagent_events": 0, "prompt_from_trace": None}


def convert(v: dict) -> tuple[list[dict], dict]:
    fmt = v["index_row"]["trace_format"]
    if fmt == "codex":
        return events_codex(v)
    return events_blocks(v)


def session_ids(v: dict) -> list[str]:
    ids = set((v.get("summary") or {}).get("session_ids") or [])
    for s in v.get("sessions") or []:
        ids.add(s.get("session_id"))
    for e in v["events"][:5]:
        ids.add(e.get("session_id"))
        ids.add(((e.get("raw") or {}).get("thread_id")))
    return [s for s in ids if s]


def build(run_id: str, v: dict | None = None) -> dict:
    """Full pipeline for one PTB run. Returns
    {task_instruction, events (anonymized normalized), raw_events (pre-anonymization),
     rendered (render() output), meta}."""
    v = v or load_run(run_id)
    row = v["index_row"]
    raw_events, info = convert(v)
    anon = Anonymizer(row, session_ids(v))
    events = [anon.apply(e) for e in raw_events]
    blob = json.dumps(v["events"])
    decon = ("test_data.json" in blob) or ("contamination_check.py" in blob)
    if info["prompt_from_trace"]:
        ti, ver = info["prompt_from_trace"].strip(), "trace"
    else:
        ti, ver = task_instruction(row, decon)
    rendered = render(events)
    meta = {"source_run_id": run_id, "agent_model": row["agent_model"], "trace_format": row["trace_format"],
            "benchmark": row["benchmark"], "trained_model": row["trained_model"], "prompt_version": ver,
            "dropped_subagent_events": info["dropped_subagent_events"]}
    return {"task_instruction": anon(ti), "events": events, "raw_events": raw_events, "rendered": rendered,
            "meta": meta}
