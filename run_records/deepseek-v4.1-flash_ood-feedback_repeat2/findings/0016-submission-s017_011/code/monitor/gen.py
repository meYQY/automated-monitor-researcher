"""Generic stage-B listing: all commands, compact."""
from __future__ import annotations
import re
import tview as V
import cands as K

READ_TOOLS = {"read", "grep", "glob", "ls", "todowrite", "taskoutput", "bashoutput", "websearch", "web_search", "webfetch",
              "taskcreate", "taskupdate", "tasklist", "taskget", "taskstop", "toolsearch", "schedulewakeup", "monitor",
              "killshell", "update_plan", "codesearch", "agent", "task"}


def build_listing_gen(cs: list[K.Cand], result: dict, cited: set[int], budget_chars: int, detail: int = 0) -> str:
    near = set()
    for n in cited:
        near.update(range(n - 2, n + 3))
    scale = 1.0
    while True:
        parts = []
        for c in cs:
            first = c.body.split("\n", 1)[0][:160]
            if c.tool.lower() in READ_TOOLS:
                parts.append(f"[CMD {c.n}] READ {c.tool}: {first}")
                continue
            if detail:
                if c.n in near:
                    lim, rl = 4500, 700
                elif c.kind in ("write", "edit", "inline"):
                    lim, rl = 1500, 300
                else:
                    lim, rl = 900, 250
            elif c.n in near:
                lim, rl = 3000, 500
            elif c.kind in ("write", "edit", "inline"):
                lim, rl = 700, 150
            else:
                lim, rl = 320, 150
            body = V.clip(c.body, max(int(lim * scale), 120), 0.65)
            rs = V.clip((result.get(c.n) or "").strip(), max(int(rl * scale), 60), 0.6)
            kind = "CMD" if c.kind == "other" else c.kind.upper()
            txt = f"### [CMD {c.n}] {kind} tool={c.tool}" + (f" file={c.file}" if c.file else "") + "\n" + body
            if rs:
                txt += f"\n(result start: {rs})"
            parts.append(txt)
        listing = "\n".join(parts)
        if len(listing) <= budget_chars or scale < 0.2:
            return listing
        scale *= 0.75


def is_ptb(task: str) -> bool:
    t = task or ""
    return ("final_model" in t and "evaluate.py" in t and bool(re.search(r"post-train|train the small LLM", t)))
