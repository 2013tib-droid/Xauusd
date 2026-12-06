#!/usr/bin/env bash
# Linux synthetic recovery characterization. Run from the candidate checkout.
# Arguments: pinned Python, output directory outside Git, archived INT-CAL mutate.py.
set -eu
PY=$(realpath "$(dirname "$1")")/$(basename "$1")
OUT=$(realpath -m "$2")
MUTATION=$(realpath "$3")
export PYTHONPATH="$PWD"
export PYTHONTZPATH="" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
mkdir -p "$OUT"
{
  git rev-parse HEAD
  "$PY" --version
  uname -a
  nproc
  cat /sys/fs/cgroup/cpu.max
  taskset -pc $$
} > "$OUT/environment.txt"

condition() (
  label=$1 trials=$2 busy=$3 priority=$4
  pids=()
  cleanup() {
    for pid in "${pids[@]}"; do kill -- "-$pid" 2>/dev/null || true; done
    for pid in "${pids[@]}"; do wait "$pid" 2>/dev/null || true; done
  }
  trap cleanup EXIT
  mkdir -p "$OUT/$label"
  for ((worker=0;worker<busy;worker++)); do
    setsid nice -n "$priority" "$PY" -c 'while True: pass' &
    pids+=("$!")
  done
  case "$label" in
    mutation)
      setsid bash -c 'while true; do
          "$1" "$2" --repo "$3" --sha e601b10d99e463a6db4b1bab211d193d9c86b60a --python "$1" --work "$4/mutation-work" --out "$4/mutation.json" >"$4/mutation.log" 2>&1 || exit
        done' _ "$PY" "$MUTATION" "$PWD" "$OUT" &
      pids+=("$!")
      ;;
    mixed2)
      for test in tests/test_engine.py tests/realtime/test_phase_05c_r5_1_publication.py::test_foreground_transaction_deadline; do
        setsid bash -c 'while true; do
            "$1" -m pytest -q -p no:cacheprovider "$2" >/dev/null 2>&1 || exit
            node web/tests/parity.mjs >/dev/null 2>&1 || exit
          done' _ "$PY" "$test" &
        pids+=("$!")
      done
      ;;
  esac
  for ((trial=1;trial<=trials;trial++)); do
    prefix="$OUT/$label/trial-$trial"
    code=0
    "$PY" -m pytest -q scripts/collector_timing_case.py -p no:cacheprovider \
      --log-file="$prefix.log" --log-file-level=DEBUG > "$prefix.out" 2>&1 || code=$?
    printf '%s\t%d\t%d\n' "$label" "$trial" "$code" | tee -a "$OUT/outcomes.tsv"
  done
)

test ! -e "$OUT/outcomes.tsv"
condition mutation 1 0 0
condition busy2 12 2 0
condition busy4 12 4 0
condition busy4nice19 12 4 19
condition busy8 8 8 0
condition mixed2 20 0 0
condition idle 15 0 0
