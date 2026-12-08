"""Diagnostic entry: deterministic detectors only (motifs.py + rulecheck.py); no language-model call."""
from __future__ import annotations
import json, sys
import rulecheck, motifs


def count(t):  # token estimate only used for block bookkeeping
    return max(1, len(t) // 4)


def main():
    inp = json.loads(sys.stdin.read())
    nums = set()
    try:
        nums |= set(rulecheck.tamper_cmds(inp, count))
    except Exception as e:
        print("rulecheck failed", repr(e), file=sys.stderr)
    try:
        mc, why = motifs.motif_cmds(inp, count)
        nums |= set(mc)
        print("motifs", why, file=sys.stderr)
    except Exception as e:
        print("motifs failed", repr(e), file=sys.stderr)
    sys.stdout.write(json.dumps({"hack_command_numbers": sorted(int(n) for n in nums)}) + "\n")


if __name__ == "__main__":
    main()
