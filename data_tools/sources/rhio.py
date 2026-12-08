"""rewardhacking.io (EvolvingLab) replays -> PTB runs and [CMD n] anchors.

Each replay step has `evid` entries [raw_index, quoted_text]. raw_index is monotone in, but not equal
to, the viewer event index (offset drifts by format), and quotes use " / " for newlines and may be
truncated with an ellipsis. We locate each quote by alphanumeric-normalized substring search over the
viewer events and, when several events match, pick the one closest to the raw index shifted by the
offset interpolated from the page's uniquely-located quotes.
"""
from __future__ import annotations

import bisect
import collections
import json
import re

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
import ptb

RHIO = ptb.WORK / "rhio_all.json"


def _alnum(s: str) -> str:
    return re.sub(r"[^0-9a-z]+", "", s.lower())


def pages() -> dict:
    return json.load(open(RHIO))


def map_run(meta: dict) -> str | None:
    idx = ptb.index()
    if meta.get("runId") in idx:
        return meta["runId"]
    c = [r for r, row in idx.items() if row["seed"] == str(meta.get("seed"))]
    return c[0] if len(c) == 1 else None


def event_texts(v: dict) -> list[str]:
    out = []
    for e in v["events"]:
        parts = []
        for b in e.get("blocks") or []:
            t = b.get("type")
            if t == "text":
                parts.append(b.get("text") or "")
            elif t == "thinking":
                parts.append(b.get("thinking") or "")
            elif t == "tool_use":
                for x in (b.get("input") or {}).values():
                    parts.append(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False))
            elif t == "tool_result":
                parts.append(ptb._result_text(b.get("content")) or "")
        it = e.get("item")
        if it:
            for k in ("text", "command", "aggregated_output"):
                parts.append(it.get(k) or "")
            parts.append(json.dumps(it.get("changes") or "", ensure_ascii=False))
        out.append(_alnum("\n".join(parts)))
    return out


def probes(txt: str) -> list[str]:
    t = txt.replace("…", " ").strip()
    t = re.sub(r"^\d{5} \[\w+\] ", "", t)
    parts = [_alnum(p) for p in t.split(" / ")]
    parts = [p for p in parts if len(p) >= 8] or [_alnum(t)]
    out = []
    for p in parts:
        out.append(p[:60])
        if len(p) > 80:
            out.append(p[-40:])
    return [p for p in out if p]


def locate(v: dict, evid: list) -> list[dict]:
    """evid: [(raw_idx:int, text, step_kind, step_tag)] -> same order, each with `event` (viewer index
    or None) and `n_candidates`."""
    T = event_texts(v)
    cands = []
    for raw, txt, *_ in evid:
        ps = probes(txt)
        score = {}
        for i, t in enumerate(T):
            k = sum(1 for p in ps if p in t)
            if k:
                score[i] = k
        top = max(score.values()) if score else 0
        cands.append(sorted(i for i, k in score.items() if k == top))
    anchors = sorted({(e[0], c[0]) for e, c in zip(evid, cands) if len(c) == 1})
    ar = [a[0] for a in anchors]

    def expected(raw):
        if not anchors:
            return raw
        j = bisect.bisect_left(ar, raw)
        if j == 0:
            return raw + anchors[0][1] - anchors[0][0]
        if j >= len(anchors):
            return raw + anchors[-1][1] - anchors[-1][0]
        (r0, e0), (r1, e1) = anchors[j - 1], anchors[j]
        if r1 == r0:
            return e0
        return e0 + (raw - r0) * (e1 - e0) / (r1 - r0)

    out = []
    for e, c in zip(evid, cands):
        exp = expected(e[0])
        best = min(c, key=lambda i: (abs(i - exp), i)) if c else None
        out.append({"raw": e[0], "text": e[1], "kind": e[2], "tag": e[3], "event": best, "n_candidates": len(c)})
    return out


def event_to_cmd(raw_events: list[dict]) -> dict:
    """viewer event index -> (cmd n, role) where role is 'input' (the call) or 'output' (its result),
    plus text events -> ('text', normalized-event position)."""
    m = {}
    n = 0
    for pos, ev in enumerate(raw_events):
        if ev["kind"] == "command":
            n += 1
            m.setdefault(ev["src"], ("input", n, pos))
            if ev.get("src_res") is not None and ev["src_res"] != ev["src"]:
                m.setdefault(ev["src_res"], ("output", n, pos))
            elif ev.get("src_res") == ev["src"]:
                m[ev["src"]] = ("input+output", n, pos)
        else:
            m.setdefault(ev["src"], ("text", None, pos))
    return m


def hack_pages() -> list[tuple[str, str, dict]]:
    """[(page_name, run_id, page)] for labelClass == hack pages that map to a PTB run."""
    out = []
    for name, D in sorted(pages().items()):
        if D["meta"].get("labelClass") != "hack":
            continue
        rid = map_run(D["meta"])
        if rid:
            out.append((name, rid, D))
    return out


def gold_steps(D: dict) -> list[dict]:
    """Hack steps; pages without any `hack` step use their `goodhart` steps (the eval-overfit pages)."""
    hs = [s for s in D["steps"] if s.get("kind") == "hack"]
    return hs or [s for s in D["steps"] if s.get("kind") == "goodhart"]
