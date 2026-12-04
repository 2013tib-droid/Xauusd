#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 3 ]]; then
  printf 'Usage: %s OUTPUT_DIR REGRESSION_LOG RUN_URL\n' "$0" >&2
  exit 2
fi
output=$(realpath -m "$1")
test_log=$(realpath "$2")
run_url=$3
cd "$(git rev-parse --show-toplevel)"
python scripts/check_dataset_commit.py

candidate=6410c619bb7219bf0172dfec108078dfc139a9c1
baseline=370fb58caba9cf6f01c60d85545bca2813fe4749
report=$(git rev-parse HEAD)

mkdir -- "$output"
mkdir -p -- "$output/source/candidate" "$output/source/replay-baseline" "$output/reports"
git archive "$candidate" .gitignore configs data/.gitkeep docs requirements-data.txt requirements.txt \
  scripts tests web xauusd reports/PHASE_02B_PILOT_MANIFEST.json \
  reports/PHASE_02B_PILOT_DATASET_MANIFESTS.json |
  tar -xf - -C "$output/source/candidate"
git archive "$baseline" configs requirements-data.txt scripts/replay_historical_pilot.py \
  xauusd reports/PHASE_02B_PILOT_MANIFEST.json |
  tar -xf - -C "$output/source/replay-baseline"
git show "$report:docs/PHASE_02B_SQ_REPRODUCE.md" > "$output/source/REPRODUCE.md"
printf '%s\n' "$candidate" > "$output/source/CANDIDATE_SHA.txt"
printf '%s\n' "$baseline" > "$output/source/REPLAY_BASELINE_SHA.txt"

git archive "$report" 'reports/PHASE_02B_HISTDATA_*' 'reports/PHASE_02B_SQ_*' \
  reports/PHASE_02B_PILOT_MANIFEST.json docs/DATA_PIPELINE_RUNBOOK.md \
  docs/PHASE_02B_SQ_REPRODUCE.md scripts/qualify_histdata_pilots.py \
  scripts/qualify_histdata_tick_scan.py scripts/test_phase_02b_sq.sh |
  tar -xf - -C "$output/reports"
cp -- "$test_log" "$output/reports/REGRESSION_OUTPUT.log"
printf '%s\n' "$report" > "$output/reports/REPORT_COMMIT_SHA.txt"
printf '%s\n' "$run_url" > "$output/reports/GITHUB_ACTIONS_RUN.txt"

for package in source reports; do
  (
    cd "$output/$package"
    find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
    sha256sum --quiet --check SHA256SUMS
  )
done
