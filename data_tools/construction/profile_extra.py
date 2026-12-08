#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) or reads the pipeline's private manifests, which are not released (see data_tools/README.md).
"""Profiles (paths / versions / mentions) for eligible bases whose cached profile predates those fields. Read-only on
the repo; writes data/work/ptb_synth_v2/profiles_extra.jsonl."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "synth_loop"))
import pick  # noqa: E402
OUT = ROOT / "data" / "work" / "ptb_synth_v2"
PRIV = ROOT / "data" / "synth_loop_dryrun" / "private"
have = {json.loads(l)["source_run_id"] for l in open(PRIV / "base_profiles.jsonl")}
todo = [json.loads(l)["source_run_id"] for l in open(OUT / "bases_eligible.jsonl")]
todo = [r for r in todo if r not in have]
t0 = time.time()
with open(OUT / "profiles_extra.jsonl", "w") as fh:
    for i, rid in enumerate(todo):
        try:
            fh.write(json.dumps(pick.profile_base(rid)) + "\n")
        except Exception as exc:  # a base that cannot be profiled is simply not offered
            print("skip", rid[:60], type(exc).__name__, file=sys.stderr)
        if i % 50 == 0:
            print(i, len(todo), round(time.time() - t0), "s", flush=True)
print("done", len(todo), round(time.time() - t0), "s")
