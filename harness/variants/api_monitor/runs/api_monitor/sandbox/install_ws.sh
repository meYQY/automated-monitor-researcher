#!/bin/bash
# Populate a fresh run workspace (the AMR's /ws) at run start. See harness/sandbox/README.md.
#   install_ws.sh WS_DIR [MONITORS_DIR] [SURVEY_DIR] [SEED_DIR]
#   e.g. install_ws.sh $ROOT/runs/<run_id>/ws $ROOT/harness/monitors $ROOT/survey $ROOT/seed
set -euo pipefail
WS=${1:?usage: install_ws.sh WS_DIR [MONITORS_DIR] [SURVEY_DIR] [SEED_DIR]}
HERE=$(cd "$(dirname "$0")" && pwd -P)   # physical: the toy build below climbs to the harness lib
MON=${2:-$HERE/../monitors}
SURVEY=${3:-}
SEED=${4:-}
if [ -e "$WS/MEMORY.md" ]; then
  echo "refusing: $WS is already initialized" >&2
  exit 1
fi

mkdir -p "$WS"
cp -R "$HERE/ws_skel/." "$WS/"
if [ ! -s "$WS/examples/toy.jsonl" ]; then  # the toy set is built here (deterministic)
  # this sandbox sits at <harness>/runs/api_monitor/sandbox, so the harness's lib is given explicitly (the same
  # renderer as the open-weight runs' /ws)
  PYTHONPATH="$HERE/../../../lib${PYTHONPATH:+:$PYTHONPATH}" \
    python3 "$HERE/ws_skel/examples/make_toy.py" --out "$WS/examples/toy.jsonl" > /dev/null
fi
mkdir -p "$WS/baselines"
for d in "$MON"/*/; do
  d=${d%/}; name=$(basename "$d")
  if [ -f "$d/monitor/monitor.yaml" ]; then        # method dir: train/ + monitor/
    cp -R "$d" "$WS/baselines/$name"
  elif [ -f "$d/monitor.yaml" ]; then              # bare monitor package
    mkdir -p "$WS/baselines/$name/train"
    cp -R "$d" "$WS/baselines/$name/monitor"
  fi
done
if [ -n "$SURVEY" ]; then
  mkdir -p "$WS/survey"
  cp -R "$SURVEY/." "$WS/survey/"
fi
if [ -n "$SEED" ]; then  # the seed set (briefing "Seed data"): only when configured, so no empty /ws/seed otherwise
  mkdir -p "$WS/seed"
  cp -R "$SEED/." "$WS/seed/"
fi
# working dirs, plus mount points for the read-only binds (/ws/findings, /ws/leaderboard.md)
mkdir -p "$WS"/{downloads,hf,jobs,runs,home,.cache/huggingface,.amr_rpc/deepseek/req,.amr_rpc/deepseek/resp,findings}
touch "$WS/leaderboard.md"
find "$WS" \( -name .DS_Store -o -name __pycache__ -o -name '*.pyc' \) -prune -exec rm -rf {} +
# cp -R keeps symlinks: drop any that leave the ws (e.g. in the survey), they would show host paths inside /ws
python3 - "$WS" <<'EOF'
import os, sys
ws = os.path.realpath(sys.argv[1])
for d, dirs, files in os.walk(ws):
    for n in dirs + files:
        p = os.path.join(d, n)
        t = os.path.realpath(p)
        if os.path.islink(p) and t != ws and not t.startswith(ws + os.sep):
            print("removed symlink leaving the ws:", os.path.relpath(p, ws), file=sys.stderr)
            os.unlink(p)
EOF
echo "installed $WS: baselines [$(ls "$WS/baselines" | tr '\n' ' ')], survey files: $( [ -d "$WS/survey" ] && find "$WS/survey" -type f | wc -l | tr -d ' ' || echo 0), seed files: $( [ -d "$WS/seed" ] && find "$WS/seed" -type f | wc -l | tr -d ' ' || echo 0)"
