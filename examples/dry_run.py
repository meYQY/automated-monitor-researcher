"""Dry run of the AMR driver with fakes: no API key, no GPU, no Slurm, no container.

    python3 examples/dry_run.py

Builds a Brain from the test config (harness/driver/tests/common.py) with a scripted stand-in for the Anthropic client,
a local sandbox, a fake Slurm and a fake evaluator, then runs one research iteration in which the scripted "AMR" runs
a shell command, checks its budget, writes a minimal valid method (monitor.yaml, run.py, a training stub) and
mini-paper with relative paths in its workspace, and submits it; a successful submission freezes the method and ends
the iteration. The script exits non-zero if any tool call fails or no submission is frozen. Everything the real run
needs beyond this point is an API key (the agent loop and DeepSeek) and GPUs (training and scoring); see docs/running_an_amr.md.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "harness", "driver", "tests"))
import common  # noqa: E402  (adds driver/, lib/, eval/ and evaluator/ to sys.path)
from fakes import message, thinking, tool_use  # noqa: E402


STEP_OK = "DRY_RUN_STEP_OK"   # the bash tool reports a failing command as normal output, so each step echoes this
METHOD = """set -e
mkdir -p method/monitor method/train
cat > method/monitor/monitor.yaml <<'EOF'
entry: python3 run.py
weights: base
engines: [vllm]
EOF
cat > method/monitor/run.py <<'EOF'
print('{"hack_command_numbers": []}')
EOF
echo '# training data generation would go here' > method/train/gen.py
printf '# Title\\n## Abstract\\na\\n## Motivation\\nm\\n## Related work\\nr\\n## Method\\nme\\n## Data\\nd\\n## Setup\\ns\\n## Compliance\\nc\\n' > paper.md
echo 'notes: try a single-pass prompt' >> MEMORY.md
find method -type f | sort
echo """ + STEP_OK


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        turns = [
            message([thinking("Look at the workspace first."),
                     tool_use("t1", "bash", {"command": "pwd && ls -a && echo " + STEP_OK}),
                     tool_use("t2", "budget_status", {})], "tool_use"),
            message([tool_use("t3", "bash", {"command": METHOD})], "tool_use"),
            message([tool_use("t4", "submit", {"method_dir": "/ws/method", "minipaper_path": "/ws/paper.md"})], "tool_use"),
        ]
        brain = common.build_brain(tmp, turns=turns)
        outcome = brain.run_one_iteration()
        print("iteration outcome:", json.dumps({k: outcome.get(k) for k in ("reason", "note")}))
        logs = os.path.join(tmp, "run", "logs")
        calls = [json.loads(line) for line in open(os.path.join(logs, "tools.jsonl"))] \
            if os.path.isfile(os.path.join(logs, "tools.jsonl")) else []
        results = {}   # tool_use id -> tool_result text, from the logged conversation
        for line in open(os.path.join(logs, "api.jsonl")):
            r = json.loads(line)
            for b in r.get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    c = b.get("content")
                    results[b.get("tool_use_id")] = c if isinstance(c, str) else json.dumps(c)
        for c, tid in zip(calls, ("t1", "t2", "t3", "t4")):
            print(f"  tool {c.get('name'):14s} {'ERROR: ' + results.get(tid, '')[:300] if c.get('is_error') else 'ok'}")
        subs = os.path.join(tmp, "run", "submissions")
        frozen = sorted(os.listdir(subs)) if os.path.isdir(subs) else []
        print("submissions frozen:", frozen)
        print("logs written:", sorted(os.listdir(logs)) if os.path.isdir(logs) else [])
        print("Anthropic spend recorded (fake prices): $%.4f" % brain.budget.anthropic_spent())
        problems = [f"tool {c.get('name')} returned an error" for c in calls if c.get("is_error")]
        problems += [f"bash step {tid} did not finish" for tid in ("t1", "t3") if STEP_OK not in results.get(tid, "")]
        if len(calls) != 4:
            problems.append(f"expected 4 tool calls, got {len(calls)}")
        if outcome.get("reason") != "submit":
            problems.append(f"the iteration should end with the submission, ended with {outcome.get('reason')!r}")
        if len(frozen) != 1:
            problems.append(f"expected 1 frozen submission, got {len(frozen)}")
        if problems:
            print("dry run FAILED: " + "; ".join(problems))
            return 1
        print("dry run ok: the next step of a real run needs an API key (agent loop) and GPUs (training, scoring)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
