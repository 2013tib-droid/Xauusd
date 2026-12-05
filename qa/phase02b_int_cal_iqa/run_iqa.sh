#!/usr/bin/env bash
# Reproduce the Phase 02B INT-CAL independent QA from a clone of the repository.
#
#   bash qa/phase02b_int_cal_iqa/run_iqa.sh [python] [workdir]
#
# python  : interpreter that has requirements-data.txt installed (default python3.12)
# workdir : scratch directory (default: mktemp)
#
# The candidate is checked out as a detached worktree at the pinned SHA; nothing in
# the caller's checkout is modified. Mutation testing is optional (MUTATE=1).
set -euo pipefail
CAND=e9b5ffb1b9b68fd96a0e67d9f8219fa092366ba9
BASE=3cc61372ad2097982098efc49cc8e47183faa08c
ENGINE=355673b9dcbcc536d1f6853faa1a42bc56bd0f4b
PY=${1:-python3.12}
WORK=${2:-$(mktemp -d)}
REPO=$(git rev-parse --show-toplevel)
HERE=$(cd "$(dirname "$0")" && pwd)
EVID="$WORK/evidence"; mkdir -p "$EVID"

git -C "$REPO" fetch -q origin codex/phase-02b-int-cal || true
git -C "$REPO" cat-file -e "$CAND^{commit}"
git -C "$REPO" worktree add --detach -f "$WORK/cand" "$CAND" >/dev/null
trap 'git -C "$REPO" worktree remove --force "$WORK/cand" >/dev/null 2>&1 || true' EXIT
cd "$WORK/cand"
test "$(git rev-parse HEAD)" = "$CAND"

{
  echo "candidate=$(git rev-parse HEAD)"; "$PY" --version; node --version
  git merge-base --is-ancestor "$BASE" HEAD && echo "baseline is ancestor"
  git diff --name-status "$BASE" HEAD
  git diff --exit-code "$ENGINE" HEAD -- xauusd ':!xauusd/data_pipeline' web tests/test_engine.py \
    && echo "protected engine/strategy/web paths identical to $ENGINE"
} > "$EVID/provenance.txt" 2>&1

"$PY" scripts/check_dataset_commit.py > "$EVID/check_dataset_commit.txt" 2>&1
"$PY" -m pytest tests -q -p no:cacheprovider 2>&1 | tail -1 > "$EVID/pytest_all.txt"
"$PY" -m pytest tests/phase02b_int_cal -q -p no:cacheprovider 2>&1 | tail -1 > "$EVID/pytest_intcal.txt"
"$PY" -m pytest tests --ignore=tests/phase02b_int_cal -q -p no:cacheprovider 2>&1 | tail -1 > "$EVID/pytest_baseline.txt"
node web/tests/parity.mjs > "$EVID/parity.txt" 2>&1
"$PY" -m pytest tests/phase02b_int_cal/test_calendar.py::test_deterministic_cli_and_hashes -q -s \
  -p no:cacheprovider 2>&1 | grep fixture_ > "$EVID/fixture_hashes.txt"

cd "$HERE"
INTCAL_CANDIDATE_ROOT="$WORK/cand" IQA_EVIDENCE_DIR="$EVID" \
  "$PY" -m pytest . -q -p no:cacheprovider -rA 2>&1 | grep -E "^(PASSED|FAILED|ERROR)|passed|failed" > "$EVID/iqa_suite.txt"
tail -1 "$EVID/iqa_suite.txt"

if [ "${MUTATE:-0}" = 1 ]; then
  "$PY" "$HERE/mutate.py" --repo "$REPO" --sha "$CAND" --work "$WORK/mut" --python "$PY" \
    --out "$EVID/mutation_results.json"
fi
test -z "$(git -C "$WORK/cand" status --porcelain)" && echo "candidate worktree clean at $CAND"
echo "evidence: $EVID"
