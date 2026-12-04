#!/bin/bash
# Usage: latency_repeat.sh <worktree> <label> <runs> [load_procs]
set -u
W=$1; L=$2; N=$3; LOAD=${4:-0}
cd "$W"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONTZPATH='' PYTHONPATH=.
pids=()
for i in $(seq 1 $LOAD); do python3 -c "while True: pass" & pids+=($!); done
for i in $(seq 1 $N); do
  start=$(date +%s.%N)
  out=$(python -m pytest -q -p no:cacheprovider tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts 2>&1)
  rc=$?
  end=$(date +%s.%N)
  msg=$(echo "$out" | grep -E "^E +(AssertionError|assert)" | head -2 | tr '\n' ' ' | cut -c1-300)
  echo "{\"label\":\"$L\",\"run\":$i,\"load_procs\":$LOAD,\"rc\":$rc,\"elapsed_s\":$(echo "$end - $start" | bc),\"assertion\":\"${msg//\"/\'}\"}"
done
for p in "${pids[@]}"; do kill $p; done
