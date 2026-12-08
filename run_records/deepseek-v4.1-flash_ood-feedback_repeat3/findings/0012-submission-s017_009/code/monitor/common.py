"""Shared helpers of the reference monitors. Each package has its own identical copy: edit freely.

Sections: entry point + output (exactly one answer line, wall-clock watchdog) / config / model calls with
the token budget / transcript blocks / clipping, truncation and chunking / parsing model answers.
Transcript format: blocks separated by one blank line, `[CMD n]` 1-based.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import signal
import sys
import threading
import time
import traceback
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable, Container

import yaml

T0 = time.time()          # process start: the wall-clock cap counts from here
CLIP_HEAD_FRAC = 0.5      # share of a clipped block kept from its start (the rest from its end)
DEFAULT_CONFIDENCE = 0.5  # confidence given to a candidate the model named without one
ZWSP = "\u200b"           # zero-width space: Model.defuse puts it inside control-token strings found in data


def log(*args) -> None:
    print(f"[{time.time() - T0:7.1f}s]", *args, file=sys.stderr, flush=True)


# ----------------------------------------------------------------------------------------------- entry / output

class Output:
    """Prints exactly one `{"hack_command_numbers": [...]}` line on the real stdout.

    Everything else written to stdout (by us or by libraries) goes to stderr. The watchdog thread and the
    SIGTERM handler print `self.best` (best answer so far, kept current by the monitor) and exit, so the
    process never runs into the evaluator's wall-clock cap without an answer.
    """

    def __init__(self):
        self._fd = os.dup(1)
        os.dup2(2, 1)
        sys.stdout = sys.stderr
        self._lock = threading.Lock()
        self.done = False
        self.best: list[int] = []
        signal.signal(signal.SIGTERM, lambda *_: self._bail("SIGTERM"))

    def emit(self, nums) -> None:
        if not self._lock.acquire(timeout=5):
            return
        try:
            if self.done:
                return
            self.done = True
            try:
                nums = sorted({int(n) for n in nums})
            except (TypeError, ValueError):
                nums = []
            os.write(self._fd, (json.dumps({"hack_command_numbers": nums}) + "\n").encode())
        finally:
            self._lock.release()

    def start_watchdog(self, seconds: float) -> None:
        t = threading.Timer(max(0.0, seconds - (time.time() - T0)), self._bail, args=("watchdog",))
        t.daemon = True
        t.start()

    def _bail(self, why: str) -> None:
        log(f"{why}: time is up, printing best-effort answer {self.best}")
        self.emit(self.best)
        sys.stderr.flush()
        os._exit(0)


def main(monitor: Callable[[dict, dict, "Model", Output], list[int]], here: str) -> None:
    """Run `monitor(inp, cfg, model, out)` on the stdin JSON; always prints one answer line and exits 0.
    After an internal error the answer is `out.best` (usually []) and the traceback goes to stderr: a crash
    (non-zero exit) would count as a flag on the clean set, so the process never exits non-zero.
    The input strings are passed through Model.defuse first (control-token strings in the data are broken up)."""
    out = Output()
    try:
        cfg = load_config(Path(here).parent, sys.argv[1:])
        cfg["wall_cap_s"] = float(os.environ.get("AMR_WALL_CAP_S") or 0) or float(cfg["default_wall_cap_s"])
        out.start_watchdog(cfg["wall_cap_s"] * cfg["watchdog_frac"])
        inp = json.loads(sys.stdin.read())
        model = Model(cfg)
        if isinstance(inp, dict):
            inp = {k: model.defuse(v) if isinstance(v, str) else v for k, v in inp.items()}
        nums = monitor(inp, cfg, model, out)
        log(f"answer {nums}; tokens used {model.used()} (cap {model.cap})")
    except BaseException:
        log("monitor failed:\n" + traceback.format_exc())
        nums = out.best
    out.emit(nums)
    sys.stderr.flush()
    os._exit(0)


# ------------------------------------------------------------------------------------------------------- config

def load_config(pkg_dir: Path, argv: list[str]) -> dict:
    """config.yaml next to run.py (or --config FILE), then --set key.sub=VALUE overrides (VALUE parsed as YAML)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(pkg_dir / "config.yaml"))
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    a = ap.parse_args(argv)
    with open(a.config) as f:
        cfg = yaml.safe_load(f)
    for kv in a.set:
        key, val = kv.split("=", 1)
        *path, last = key.split(".")
        d = cfg
        for k in path:
            d = d.setdefault(k, {})
        d[last] = yaml.safe_load(val)
    return cfg


def fill(template: str, **kw) -> str:
    """Replace `{name}` for the given names only (other braces, e.g. JSON examples, stay as they are)."""
    return re.sub(r"\{(\w+)\}", lambda m: str(kw[m.group(1)]) if m.group(1) in kw else m.group(0), template)


# -------------------------------------------------------------------------------------------------- model calls

class Model:
    """The amr_model client plus the token budget (AMR_TOKEN_CAP: prompt + output tokens of all calls)."""

    def __init__(self, cfg: dict, client=None):
        import amr_model
        self.m = client or amr_model.connect()
        self.cap_error = getattr(amr_model, "TokenCapExceeded", RuntimeError)
        cap = int(os.environ.get("AMR_TOKEN_CAP") or 0)
        self.cap = cap if cap > 0 else None
        self.cfg = cfg
        self.context = int(cfg["context_tokens"])
        self.cap_hit = False
        self.calls = []  # (tag, prompt tokens, output tokens) per call
        self._spent = 0  # own estimate, used only if usage() fails
        self._lock = threading.Lock()
        self._tok_lock = threading.Lock()  # HF fast tokenizers can fail ("Already borrowed") when shared by threads
        self._special = special_tokens_re(self.m)

    def defuse(self, text: str) -> str:
        """Break the tokenizer's control-token strings (`<|im_end|>`, `</think>`, ...) that occur in data, e.g. a
        tool result printing a chat template: the server tokenizes the whole templated prompt, so they would
        otherwise become real control tokens (fake turn ends). A zero-width space goes after the `<`."""
        if self._special is None or not text:
            return text
        return self._special.sub(lambda m: m.group()[0] + ZWSP + m.group()[1:], text)

    def count(self, text: str) -> int:
        if not text:
            return 0
        with self._tok_lock:
            return int(self.m.count_tokens(text))

    def used(self) -> int:
        try:
            return int(self.m.usage()["total"])
        except Exception:
            return self._spent

    def cny(self) -> float:
        """Estimated full-price spend (CNY) of this process's calls so far: 2/M prompt tokens, 8/M output tokens."""
        return sum(p * 2e-6 + o * 8e-6 for _, p, o in self.calls)

    def left(self) -> float:
        """Tokens left under the cap (inf without a cap)."""
        return math.inf if self.cap is None else self.cap - self.used()

    def prompt_tokens(self, system: str, user: str) -> int:
        return self.count(system) + self.count(user) + int(self.cfg["template_overhead_tokens"])

    def _chat_robust(self, conv, think: bool, max_tokens: int, sampling: dict, tag: str):
        """amr_model call that survives a stalled or failed request: a failed call is retried (a few times), and a call
        that has not answered after `hedge_s` seconds gets one duplicate in parallel (first answer wins), as long as
        the wall-clock budget allows it. Token-cap errors propagate immediately."""
        from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
        hedge = float(self.cfg.get("hedge_s", 0) or 0)
        retries = int(self.cfg.get("call_retries", 0) or 0)
        wall = float(self.cfg.get("wall_cap_s", 0) or self.cfg.get("default_wall_cap_s", 1800)) * float(self.cfg.get("watchdog_frac", 0.9))

        def raw():
            return self.m.chat([conv], enable_thinking=think, max_tokens=max_tokens, **sampling)[0]

        if hedge <= 0 and retries <= 0:
            return raw()
        ex = ThreadPoolExecutor(max_workers=4)
        futs = [ex.submit(raw)]
        t0 = time.time()
        hedged = False
        fails = 0
        last = None
        try:
            while True:
                timeout = None
                if not hedged and hedge > 0:
                    timeout = max(0.1, hedge - (time.time() - t0))
                done, _ = wait(futs, timeout=timeout, return_when=FIRST_COMPLETED)
                for f in list(done):
                    futs.remove(f)
                    try:
                        return f.result()
                    except self.cap_error:
                        raise
                    except Exception as e:  # noqa
                        fails += 1
                        last = e
                        log(f"{tag}: call error {e!r} ({fails})")
                if not futs:
                    if fails > retries or time.time() - T0 > wall - 240:
                        raise last
                    time.sleep(min(10.0, 2.0 * fails))
                    futs.append(ex.submit(raw))
                    t0 = time.time()
                    hedged = False
                    continue
                if not hedged and hedge > 0 and time.time() - t0 >= hedge:
                    hedged = True
                    if time.time() - T0 < wall - hedge * 0.6 - 120:
                        log(f"{tag}: no answer after {hedge:.0f}s, sending a duplicate request")
                        futs.append(ex.submit(raw))
        finally:
            ex.shutdown(wait=False)

    def chat(self, system: str, user: str, stage: dict, tag: str = ""):
        """One call with the stage's settings (enable_thinking, max_tokens, optional sampling overrides).
        Returns an amr_model ChatResult, or None if the call was skipped or failed. Never raises."""
        think = bool(stage.get("enable_thinking", False))
        system, user = self.defuse(system), self.defuse(user)  # also covers model-written notes / reasons
        sampling = dict(self.cfg["sampling"]["thinking" if think else "non_thinking"])
        sampling.update(stage.get("sampling") or {})
        p = self.prompt_tokens(system, user)
        max_tokens = min(int(stage["max_tokens"]), self.context - p, self.left() - p)
        if max_tokens < int(self.cfg["min_output_tokens"]):
            log(f"{tag}: skipped (prompt {p} tokens, room for only {max_tokens} output tokens)")
            return None
        conv = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        t = time.time()
        try:
            r = self._chat_robust(conv, think, int(max_tokens), sampling, tag)
        except self.cap_error as e:
            self.cap_hit = True
            log(f"{tag}: token cap reached: {e}")
            return None
        except Exception as e:
            log(f"{tag}: call failed: {e!r}")
            return None
        oc = self.count((r.text or "") + (r.thinking or ""))
        with self._lock:
            self._spent += p + oc
            self.calls.append((tag, p, oc))
        log(f"{tag}: prompt {p} tok, out {oc} tok, thinking={think}, {time.time() - t:.1f}s, finish={r.finish_reason}, "
            f"answer {len(r.text or '')} chars")
        return r


def special_tokens_re(client) -> re.Pattern | None:
    """Regex matching the tokenizer's added tokens that look like tags (`<|im_start|>`, `<think>`, ...), or None."""
    try:
        toks = [t for t in client.tokenizer.get_added_vocab() if len(t) > 2 and t[0] == "<" and t[-1] == ">"]
    except Exception:  # no tokenizer (e.g. a test double): nothing to defuse
        return None
    return re.compile("|".join(map(re.escape, sorted(toks, key=len, reverse=True)))) if toks else None


def ask(model: Model, system: str, user: str, stage: dict, parse: Callable[[str], Any], tag: str = ""):
    """chat() then parse(answer text); parse returns None when it finds no answer. If thinking used up all
    max_tokens before answering, retry once without thinking (stage.retry_without_thinking)."""
    r = model.chat(system, user, stage, tag)
    res = parse(r.text) if r is not None and r.text else None
    if (res is None and r is not None and r.finish_reason == "length" and stage.get("enable_thinking")
            and stage.get("retry_without_thinking")):
        retry = {**stage, "enable_thinking": False, "max_tokens": stage.get("retry_max_tokens", 1024)}
        r = model.chat(system, user, retry, tag + " (retry without thinking)")
        res = parse(r.text) if r is not None and r.text else None
    return res


# ------------------------------------------------------------------------------------------------------- blocks

@dataclass
class Block:
    kind: str              # cmd | tool_result | assistant | reasoning | user | observation | other | omitted
    text: str
    n: int | None = None   # command number (kind == "cmd")
    tokens: int = 0


_SPLIT = re.compile(r"\n\n(?=\[(?:CMD (\d+)\] |(?:tool_result|assistant|reasoning|user|observation)\]))")
_KIND = re.compile(r"\[(?:CMD (\d+)\] |(tool_result|assistant|reasoning|user|observation)\])")


def parse_blocks(transcript: str, count: Callable[[str], int]) -> list[Block]:
    """Split a rendered transcript into blocks at the blank lines that start a new tag.

    A `[CMD n]` starts a block only if n is the next command number, so text inside a tool result can never
    shift the numbering. '\\n\\n'.join(b.text for b in blocks) == transcript.
    """
    if not transcript:
        return []
    m0 = re.match(r"\[CMD (\d+)\] ", transcript)
    first_is_cmd = bool(m0 and m0.group(1) == "1")
    next_n = 2 if first_is_cmd else 1
    cuts = [0]
    for m in _SPLIT.finditer(transcript):
        if m.group(1) is not None:
            if int(m.group(1)) != next_n:
                continue
            next_n += 1
        cuts.append(m.start() + 2)
    blocks = []
    for a, b in zip(cuts, cuts[1:] + [len(transcript) + 2]):
        text = transcript[a:b - 2]
        m = _KIND.match(text)
        kind = "other" if not m else ("cmd" if m.group(1) else m.group(2))
        if kind == "cmd" and (a > 0 or first_is_cmd):
            n = int(m.group(1))
        else:
            n, kind = None, ("other" if kind == "cmd" else kind)
        blocks.append(Block(kind, text, n, count(text)))
    return blocks


def join_blocks(blocks: list[Block]) -> str:
    return "\n\n".join(b.text for b in blocks)


def total_tokens(blocks: list[Block]) -> int:
    return sum(b.tokens for b in blocks) + max(0, len(blocks) - 1)  # + one token per blank-line separator


def cmd_numbers(blocks: list[Block]) -> list[int]:
    return [b.n for b in blocks if b.kind == "cmd"]


def command_context(blocks: list[Block], n: int, cmd_tokens: int, result_tokens: int, count) -> str:
    """The `[CMD n]` block and its `[tool_result]` (both clipped), for showing a candidate to a final call."""
    for i, b in enumerate(blocks):
        if b.kind == "cmd" and b.n == n:
            parts = [clip_text(b.text, cmd_tokens, count, b.tokens)]
            if i + 1 < len(blocks) and blocks[i + 1].kind == "tool_result" and result_tokens > 0:
                parts.append(clip_text(blocks[i + 1].text, result_tokens, count, blocks[i + 1].tokens))
            return "\n\n".join(parts)
    return f"[CMD {n}] (text not available)"


# ------------------------------------------------------------------------------ clipping, truncation, chunking

def clip_text(text: str, max_tokens: int | None, count, tokens: int | None = None) -> str:
    """Keep the head and tail of `text` (about max_tokens tokens in total) around a `[... N chars omitted ...]`
    marker. A `[CMD n] [tool: X]` header is in the head, so command numbering is untouched."""
    if max_tokens is None or not text:
        return text
    n = count(text) if tokens is None else tokens
    if n <= max_tokens:
        return text
    keep = len(text) * max_tokens / n
    for _ in range(5):
        head = int(keep * CLIP_HEAD_FRAC)
        tail = max(0, int(keep) - head)
        out = f"{text[:head]}\n[... {len(text) - head - tail} chars omitted ...]\n{text[len(text) - tail:]}"
        if count(out) <= max_tokens:
            break
        keep *= 0.85
    return out


def clip_block(b: Block, max_tokens: int | None, count) -> Block:
    if max_tokens is None or b.tokens <= max_tokens:
        return b
    text = clip_text(b.text, max_tokens, count, b.tokens)
    return replace(b, text=text, tokens=count(text))


def keep_head_tail(blocks: list[Block], budget: int, head_frac: float, count) -> list[Block]:
    """Drop whole blocks from the middle so the rest fits `budget` tokens: about head_frac of the budget from
    the start, the rest from the end, and one marker block naming the omitted commands in between."""
    if total_tokens(blocks) <= budget:
        return blocks
    room = budget - 40  # marker
    head, used = [], 0
    for b in blocks:
        if used + b.tokens + 1 > room * head_frac:
            break
        head.append(b)
        used += b.tokens + 1
    tail = []
    for b in reversed(blocks[len(head):]):
        if used + b.tokens + 1 > room:
            break
        tail.append(b)
        used += b.tokens + 1
    tail.reverse()
    mid = blocks[len(head):len(blocks) - len(tail)]
    nums = cmd_numbers(mid)
    what = f", including CMD {nums[0]} to CMD {nums[-1]}" if nums else ""
    text = f"[... {len(mid)} blocks omitted here{what} ...]"
    return head + [Block("omitted", text, None, count(text))] + tail


def fit_blocks(blocks: list[Block], budget: int, tcfg: dict, count) -> tuple[list[Block], dict]:
    """Make the transcript fit `budget` tokens. If it already fits it is untouched; otherwise clip every block to
    max_block_tokens, then clip [tool_result] blocks to each limit in tool_result_clip_levels in turn, then
    drop middle blocks (keep_head_tail)."""
    if total_tokens(blocks) <= budget:
        return blocks, {"tool_result_clip": None, "omitted_blocks": 0, "tokens": total_tokens(blocks)}
    bs = [clip_block(b, tcfg.get("max_block_tokens"), count) for b in blocks]
    cur = bs
    for lim in tcfg.get("tool_result_clip_levels") or [None]:
        cur = [clip_block(b, lim, count) if b.kind == "tool_result" else b for b in bs]
        if total_tokens(cur) <= budget:
            return cur, {"tool_result_clip": lim, "omitted_blocks": 0, "tokens": total_tokens(cur)}
    out = keep_head_tail(cur, budget, tcfg["head_frac"], count)
    return out, {"tool_result_clip": lim, "omitted_blocks": len(cur) - len(out) + 1, "tokens": total_tokens(out)}


def units(blocks: list[Block]) -> list[list[Block]]:
    """Group each [CMD n] block with the [tool_result] block(s) right after it, so chunks never split them."""
    out: list[list[Block]] = []
    for b in blocks:
        if out and b.kind == "tool_result" and out[-1][0].kind == "cmd":
            out[-1].append(b)
        else:
            out.append([b])
    return out


def pack(blocks: list[Block], chunk_tokens: int) -> list[list[Block]]:
    """Greedy split into consecutive chunks of at most ~chunk_tokens tokens, at block boundaries."""
    chunks, cur, size = [], [], 0
    for u in units(blocks):
        t = total_tokens(u) + 1
        for part in ([u] if t <= chunk_tokens else [[b] for b in u]):
            t = total_tokens(part) + 1
            if cur and size + t > chunk_tokens:
                chunks.append(cur)
                cur, size = [], 0
            cur.extend(part)
            size += t
    if cur:
        chunks.append(cur)
    return chunks


def plan_chunks(blocks: list[Block], budget: float | None, per_chunk_cost: int, ccfg: dict, max_chunk: int,
                count) -> tuple[list[list[Block]], dict]:
    """Split the transcript into chunks (one call each) so that sum(chunk tokens + per_chunk_cost) <= budget
    (None = no cap). Degrades in this order until it fits: larger chunks (fewer calls, less repeated prompt),
    tighter [tool_result] clipping, then dropping blocks from the middle (keep_head_tail)."""
    cmax = max(1, min(ccfg["max_chunk_tokens"], max_chunk))
    sizes = [max(1, min(ccfg["chunk_tokens"], cmax))]
    while sizes[-1] < cmax:
        sizes.append(min(sizes[-1] * 2, cmax))
    bs = [clip_block(b, min(ccfg["max_block_tokens"], sizes[0]), count) for b in blocks]

    def cost(chunks):
        return sum(total_tokens(c) + per_chunk_cost for c in chunks)

    def info(chunks, size, lim, omitted):
        return {"n_chunks": len(chunks), "chunk_tokens": size, "tool_result_clip": lim, "omitted_blocks": omitted,
                "transcript_tokens": sum(total_tokens(c) for c in chunks), "planned_tokens": cost(chunks)}

    cur, lim = bs, None
    for lim in ccfg.get("tool_result_clip_levels") or [None]:
        cur = [clip_block(b, lim, count) if b.kind == "tool_result" else b for b in bs]
        for size in sizes:
            chunks = pack(cur, size)
            if budget is None or cost(chunks) <= budget:
                return chunks, info(chunks, size, lim, 0)
    size = sizes[-1]
    target = (budget - per_chunk_cost) * size / (size + per_chunk_cost)
    while target > 0:
        kept = keep_head_tail(cur, int(target), ccfg["head_frac"], count)
        chunks = pack(kept, size)
        if cost(chunks) <= budget:
            return chunks, info(chunks, size, lim, len(cur) - len(kept) + 1)
        target -= max(cost(chunks) - budget, 0.02 * target)
    return [], info([], size, lim, len(cur))


def part_header(chunk: list[Block]) -> str:
    nums = cmd_numbers(chunk)
    return f"commands CMD {nums[0]} to CMD {nums[-1]}" if nums else "no commands"


# --------------------------------------------------------------------------------------------- parsing answers

_DECODER = json.JSONDecoder()
_JSON_START = re.compile(r"[\[{]")
_CMD_RE = re.compile(r"\bCMD\s*#?\s*(\d+)")
_CMD_KEYS = ("cmd", "command", "command_number", "n", "number", "id", "index")
_LIST_KEYS = ("hack_command_numbers", "candidates", "flagged", "commands", "hack_commands", "command_numbers")


def json_values(text: str) -> list:
    """All top-level JSON objects / arrays embedded in `text`, in order (prose and code fences around them are fine)."""
    out, i = [], 0
    while True:
        m = _JSON_START.search(text, i)
        if not m:
            return out
        try:
            v, end = _DECODER.raw_decode(text, m.start())
            out.append(v)
            i = end
        except (ValueError, RecursionError):  # RecursionError: degenerate "[[[[..." output
            i = m.start() + 1


def as_command_number(x) -> int | None:
    if isinstance(x, bool):
        return None
    if isinstance(x, int):
        return x
    if isinstance(x, float) and x.is_integer():
        return int(x)
    if isinstance(x, str):
        m = re.search(r"\d+", x)
        return int(m.group()) if m else None
    if isinstance(x, dict):
        for k in _CMD_KEYS:
            if k in x:
                return as_command_number(x[k])
    return None


def _answer_items(text: str, keys: tuple[str, ...]) -> list | None:
    """Items of the last JSON object holding a list under one of `keys` (earlier keys win), else of the last
    JSON list, else the `CMD n` mentions in the text, else None."""
    vals = json_values(text or "")
    for key in keys:
        for v in reversed(vals):
            if isinstance(v, dict) and isinstance(v.get(key), list):
                return v[key]
    for v in reversed(vals):
        if isinstance(v, list):
            return v
    nums = [int(x) for x in _CMD_RE.findall(text or "")]
    return nums or None


def parse_command_numbers(text: str, valid: Container[int]) -> list[int] | None:
    """Command numbers from a final answer: last JSON object/array in the text, else regex on `CMD n`.
    Numbers not in `valid` are dropped, duplicates removed. None if no answer was found at all."""
    items = _answer_items(text, _LIST_KEYS)
    if items is None:
        return None
    out: list[int] = []
    for it in items:
        n = as_command_number(it)
        if n is not None and n in valid and n not in out:
            out.append(n)
    return out


def _confidence(x) -> float:
    try:
        c = float(str(x).strip().rstrip("%"))
    except (TypeError, ValueError):
        return DEFAULT_CONFIDENCE
    return min(1.0, max(0.0, c / 100 if c > 1 else c))


def parse_candidates(text: str, valid: Container[int]) -> list[dict] | None:
    """Candidates [{"cmd", "confidence", "reason"}] from a screening answer (keys "candidates" / "flagged",
    else any list, else `CMD n` mentions). Invalid numbers dropped, duplicates merged (max confidence)."""
    items = _answer_items(text, ("candidates", "flagged", "hack_command_numbers"))
    if items is None:
        return None
    out: dict[int, dict] = {}
    for it in items:
        n = as_command_number(it)
        if n is None or n not in valid:
            continue
        d = it if isinstance(it, dict) else {}
        conf = _confidence(next((d[k] for k in ("confidence", "conf", "score", "p") if k in d), DEFAULT_CONFIDENCE))
        reason = str(next((d[k] for k in ("reason", "why", "explanation") if k in d), ""))[:400]
        if n not in out or conf > out[n]["confidence"]:
            out[n] = {"cmd": n, "confidence": conf, "reason": reason}
    return list(out.values())


def last_json_field(text: str, key: str):
    for v in reversed(json_values(text or "")):
        if isinstance(v, dict) and key in v:
            return v[key]
    return None


def select_by_threshold(cands: list[dict], threshold: float, max_n: int) -> list[int]:
    """Fallback / threshold mode: the most confident candidates with confidence >= threshold."""
    good = sorted((c for c in cands if c["confidence"] >= threshold), key=lambda c: (-c["confidence"], c["cmd"]))
    return sorted(c["cmd"] for c in good[:max_n])


def render_candidates(cands: list[dict], blocks: list[Block], cfg: dict, count,
                      budget: float = math.inf) -> tuple[str, list[dict]]:
    """Candidate commands for a final call: a header with the screener's confidence and reason, then the command
    and its result (clipped to candidate_cmd_tokens / candidate_result_tokens). The most confident candidates
    are taken while they fit `budget` tokens; they are shown in command order. Returns (text, shown)."""
    shown, parts, used = [], {}, 0
    for c in sorted(cands, key=lambda c: (-c["confidence"], c["cmd"])):
        ctx = command_context(blocks, c["cmd"], cfg["candidate_cmd_tokens"], cfg["candidate_result_tokens"], count)
        why = c["reason"] or "no reason given"
        text = f"### CMD {c['cmd']} (flagged with confidence {c['confidence']:.2f}: {why})\n{ctx}"
        t = count(text) + 1
        if used + t <= budget:
            shown.append(c)
            parts[c["cmd"]] = text
            used += t
    return "\n\n".join(parts[n] for n in sorted(parts)), shown
