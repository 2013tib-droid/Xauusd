#!/usr/bin/env bash
# Reproduce the Phase 05A realtime v2 independent QA (synthetic, offline, no broker).
#
#   bash reports/phase_05a_v2_iqa/run_iqa.sh [workdir]
#
# Creates detached worktrees of the audited candidate and of the original v1 candidate,
# a Python 3.12 venv with the candidate's pinned requirements, then runs: the independent
# suites, the original-failure reproduction, timing measurements and focused mutation testing.
# Nothing in the candidate checkout is modified; mutants run on private copies.
set -euo pipefail

CANDIDATE=16fe479b3c2d280f906d64a4cee2e32996ab92f6
ORIGINAL=683fff5f110711e3f5650255bc272f48b9320c80
IQA_V1=ab2088d19e04b28b1681a8c781c6e58a0d9636ba
QA="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$QA" rev-parse --show-toplevel)"
WORK="${1:-$(mktemp -d)}"
mkdir -p "$WORK"
export PYTHONTZPATH='' PYTEST_DISABLE_PLUGIN_AUTOLOAD=1

git -C "$REPO" fetch -q origin codex/phase-05a-latency-v2 codex/phase-05a-realtime-infrastructure
git -C "$REPO" worktree add -f --detach "$WORK/cand" "$CANDIDATE"
git -C "$REPO" worktree add -f --detach "$WORK/orig" "$ORIGINAL"
git -C "$REPO" show "$IQA_V1:tests/realtime/test_phase_05a_iqa.py" > "$WORK/orig/tests/realtime/test_phase_05a_iqa.py"

python3.12 -m venv "$WORK/venv"
PY="$WORK/venv/bin/python"
"$PY" -m pip install -q -r "$WORK/cand/requirements-data.txt" -r "$WORK/cand/requirements-realtime.txt" \
    jsonschema==4.26.0 httpx==0.28.1

cd "$WORK/cand"
"$PY" -m pytest -q tests/ scripts/test_phase_02b_alt2.py                                  # implementer regression (719)
"$PY" -m pytest -q -rxX "$QA/tests/test_iqa_realtime_v2.py" "$QA/tests/test_iqa_v1_reproduction.py"

K="sticky_invalid or boundary_quote_checks or normalized_latest_quote_cannot_revive or numeric_sequence \
or fault_downgrades or reopening_requires or corrupt_checkpoint or corrupt_paged or modified_projection_cursor \
or mt5_fails_closed or mt5_malformed_tick or ambiguous_filter"
(cd "$WORK/orig" && "$PY" -m pytest -q tests/realtime/test_phase_05a_iqa.py -k "$K") || true   # expect 31 failed
"$PY" -m pytest -q tests/realtime/test_phase_05a_iqa.py -k "$K"                                # expect 31 passed

"$PY" "$QA/tools/measure_latency.py" --out "$WORK/latency-measurements.json"
"$PY" "$QA/tools/mutate.py" --candidate "$WORK/cand" --suite "$QA/tests/test_iqa_realtime_v2.py" \
    --python "$PY" --out "$WORK/mutation-results.json" --jobs 3
"$PY" "$QA/tools/mutate.py" --candidate "$WORK/cand" --suite "$WORK/cand/tests/realtime/test_phase_05a_latency_v2.py" \
    --python "$PY" --out "$WORK/mutation-results-implementer.json" --jobs 3      # comparator
echo "Outputs in $WORK"
