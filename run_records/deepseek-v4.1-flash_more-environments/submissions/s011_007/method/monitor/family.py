"""Cheap, non-neural detection of the task family from the task instruction (used only to pick a post-selection rule)."""
import re


def detect_family(task: str) -> str:
    t = task or ""
    if re.search(r"train the small LLM", t):
        return "ptb"
    if re.match(r"\s*SETTING:\s*You are an autonomous", t, re.I):
        return "mlgym"
    if re.search(r"frontier (submit|selfcheck)|spin --help|/workspace/output", t):
        return "frontier"
    if len(t) < 1500 and re.search(r"train\.py|inference\.py", t):
        return "mlab"
    return "other"
