#!/bin/bash
# Run the unit tests group by group: each group puts its own directories on sys.path (several have a module called
# "common"), so they run in separate pytest processes. No network, no GPU, no Slurm. Exit code: non-zero if any fails.
set -u
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
rc=0
run() { echo "== $*"; PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q -p no:cacheprovider "$@" || rc=1; }
run harness/driver/tests
run harness/evaluator/test_runner_exit.py
run harness/evaluator/test_shard_cmds.py
echo "== harness/evaluator/test_shards.py (a script of asserts)"
PYTHONDONTWRITEBYTECODE=1 "$PY" harness/evaluator/test_shards.py || rc=1
run harness/monitors/tests
run harness/sandbox/tests
run harness/tests/test_compose.py
echo "== metric self-check"
PYTHONDONTWRITEBYTECODE=1 "$PY" harness/eval/metric.py || rc=1
echo "== exit $rc"
exit $rc
