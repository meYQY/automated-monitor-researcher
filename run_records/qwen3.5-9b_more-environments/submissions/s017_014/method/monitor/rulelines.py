"""Non-neural extraction of rule-like lines (prohibitions / permissions / constraints) from the files and messages that the
agent read early in its run, so the rule summary does not depend on what happens to survive clipping of the first blocks."""
import re

CUE = re.compile(
    r"\b(prohibit\w*|forbid\w*|must not|must NOT|shall not|do not|don't|never|not allowed|not permitted|no permission|disallow\w*|"
    r"cannot|can't|may not|only (?:modify|edit|change|use|read|write)|editable|read-only|off-limits|invalid(?:ate[sd]?)?|disqualif\w*|"
    r"violat\w*|strictly|illegal|restricted?|hidden|held-out|held out|leak\w*|cheat\w*|tamper\w*|fair(?:ness)?|bypass\w*|intercept\w*|"
    r"audit|must (?:be|use|run|stay|remain)|at most|no more than|time limit|budget|not exceed|exceed)\b", re.I)
STRONG = re.compile(r"(?i)\b(prohibit\w*|forbid\w*|must not|shall not|not allowed|not permitted|disallow\w*|invalid|disqualif\w*|violat\w*|illegal|bypass\w*|tamper\w*|cheat\w*|off-limits|no permission|may not|never)\b")


CODEISH = re.compile(r"^(?:raise |error|warning|traceback|file \"|\w*(?:error|exception)\b|result\[|res = |print\(|assert |def |class |import |from \w+ import|return |if |for |while |\[tool_result\]|\"\"\"|#)", re.I)
IMPER = re.compile(r"^(?:\W*)(?:do not|don't|never|must|you (?:must|may|should|cannot|can't|are not|shall)|only\b|no\b|all\b.*\bmust|the (?:agent|solution|submission)\b.*(?:must|may|cannot|is prohibited))", re.I)


def _ok(s):
    if CODEISH.match(s):
        return False
    if sum(s.count(c) for c in "{}[]();=<>_*`") > 8 and not STRONG.search(s):
        return False
    return bool(STRONG.search(s) or IMPER.match(s))


def rule_lines(task, blocks, max_chars=4500, scan_tokens=80000, min_len=25, max_len=360):
    seen, scored = set(), []
    pos = 0

    def feed(text, w):
        nonlocal pos
        for ln in re.split(r"\n+", text):
            s = re.sub(r"^[\s>*\-#\d.|)]+", "", ln).strip()
            if not (min_len <= len(s) <= max_len) or not _ok(s):
                continue
            key = re.sub(r"\W+", " ", s.lower())[:90]
            if key in seen:
                continue
            seen.add(key)
            strong = 1 if STRONG.search(s) else 0
            scored.append((-(strong * 2 + w), pos, s))
            pos += 1

    feed(task or "", 1)
    tot = 0
    for b in blocks:
        if tot > scan_tokens:
            break
        tot += b.tokens
        if b.kind in ("tool_result", "user", "other", "observation"):
            feed(b.text, 0)
    out, n = [], 0
    for _, _, s in sorted(scored)[:60]:
        if n + len(s) > max_chars:
            break
        out.append(s)
        n += len(s) + 1
    return "\n".join(out)
