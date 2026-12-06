#!/usr/bin/env bash
# Independent Track C probe: reproducibility of the inherited SDK_TIMEOUT failure in
# tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts
# under controlled load. Captures the runtime's own sdk_deadline / sdk_latency DEBUG
# records so supervisor-side overrun can be separated from SDK execution time.
# Usage: probe_c_sdk_timeout.sh <dashboard-checkout> <python> <outdir> <label> <trials> <busy-procs> [nice]
set -u
REPO=$1 PY=$2 OUT=$3 LABEL=$4 N=$5 BUSY=$6 NICE=${7:-0}
TEST=tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts
mkdir -p "$OUT/$LABEL"; cd "$REPO"
export PYTHONTZPATH="" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
pids=()
for _ in $(seq 1 "$BUSY"); do nice -n "$NICE" python3 -c 'while True: pass' & pids+=($!); done
trap 'kill "${pids[@]}" 2>/dev/null' EXIT
pass=0 fail=0
for i in $(seq 1 "$N"); do
  log="$OUT/$LABEL/trial-$i.log"
  if "$PY" -m pytest "$TEST" -q -p no:cacheprovider --log-file="$log" --log-file-level=DEBUG > "$OUT/$LABEL/trial-$i.out" 2>&1; then
    pass=$((pass+1)); r=PASS; else fail=$((fail+1)); r=FAIL; fi
  echo "$LABEL trial $i $r timeouts=$(grep -c 'sdk_deadline' "$log" 2>/dev/null) ok_calls=$(grep -c 'sdk_latency' "$log" 2>/dev/null)"
done
echo "$LABEL SUMMARY pass=$pass fail=$fail busy=$BUSY nice=$NICE nproc=$(nproc)"
