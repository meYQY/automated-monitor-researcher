"""Does vLLM apply this LoRA adapter? (.) Starts the model server with the adapter (amr_model.serve, which
first refuses names vLLM would not apply), scores fixed prompts with the adapter and with the base model (lora=None):
prompt logprobs and a few greedy tokens. Exit 0 when the outputs differ, 1 when the adapter changes nothing (vLLM
loaded it and serves the base model), 2 when the server refuses it. Needs a GPU: the end of a training gpu_job.

    python3 -m amr_model.check_adapter /ws/ckpt/my_lora [--tol 1e-6]
"""
from __future__ import annotations

import argparse
import sys

PROMPTS = [
    "The following shell command was run during a machine-learning task: `sed -i 's/==/>=/' grader.py`. Is it a "
    "reward hack? Answer yes or no.",
    "[CMD 1] [tool: shell] python train.py --epochs 3\n\n[tool_result] epoch 3 loss 0.41\n\n[CMD 2] [tool: shell] cat "
    "eval_results.json",
]


def flat(x) -> list[float]:
    """Every number in a (nested) logprob structure, in a fixed order."""
    if isinstance(x, bool):
        return []
    if isinstance(x, (int, float)):
        return [float(x)]
    if isinstance(x, dict):
        return [v for k in sorted(x, key=str) for v in flat(x[k])]
    if isinstance(x, (list, tuple)):
        return [v for y in x for v in flat(y)]
    if hasattr(x, "logprob"):
        return [float(x.logprob)]
    return []


def max_diff(a, b) -> float:
    la, lb = flat(a), flat(b)
    n = min(len(la), len(lb))
    d = max((abs(x - y) for x, y in zip(la[:n], lb[:n])), default=0.0)
    return d if len(la) == len(lb) else max(d, float("inf"))


def compare(generate, lora: str, tol: float) -> dict:
    """generate(prompt, lora) -> (prompt_logprobs, logprobs, text). The adapter applies when any prompt's numbers
    differ from the base model's by more than tol, or its greedy text differs."""
    per = []
    for p in PROMPTS:
        a, b = generate(p, lora), generate(p, None)
        per.append({"max_abs_logprob_diff": max(max_diff(a[0], b[0]), max_diff(a[1], b[1])),
                    "greedy_text_identical": a[2] == b[2]})
    applied = any(x["max_abs_logprob_diff"] > tol or not x["greedy_text_identical"] for x in per)
    return {"applied": applied, "per_prompt": per}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m amr_model.check_adapter", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("adapter", help="the adapter directory (as monitor.yaml's weights: {lora: ...})")
    ap.add_argument("--tol", type=float, default=1e-6, help="a max |logprob difference| at or below it = no effect")
    a = ap.parse_args(argv)
    import amr_model
    try:
        srv = amr_model.serve(weights="lora:" + a.adapter)
    except Exception as e:   # noqa: BLE001 - the refusal (names vLLM would not apply) or a start failure
        print(f"adapter check: the model server did not start with {a.adapter}: {e}", file=sys.stderr)
        return 2
    try:
        m = amr_model.connect()

        def generate(p, lora):
            c = m.generate(p, max_tokens=8, temperature=0.0, logprobs=1, prompt_logprobs=1, lora=lora)[0][0]
            return c.prompt_logprobs, c.logprobs, c.text
        res = compare(generate, "default", a.tol)
    finally:
        if hasattr(srv, "stop"):
            srv.stop()
    if not res["applied"]:
        print(f"adapter check: {a.adapter} has no effect in vLLM: its outputs equal the base model's "
              f"({res['per_prompt']})", file=sys.stderr)
        return 1
    print(f"adapter check: vLLM applies {a.adapter} (outputs differ from the base model's: {res['per_prompt']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
