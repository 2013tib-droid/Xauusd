#!/usr/bin/env bash
# Second independent QA pass for HDR2 WINPREP R2. Synthetic fixtures and mocked providers only.
# Usage: run_iqa2.sh CANDIDATE_WORKTREE [JFOREX_API_JAR]
#   CANDIDATE_WORKTREE  clean detached checkout of 65ab0920492d1e26d9021d6920da52a74124e404
#   JFOREX_API_JAR      official JForex-API-2.13.99.jar (SHA-256 bad5923e...6ac2). Without it a
#                       QA-written interface stub is compiled; results are then stub-only.
set -euo pipefail
repo=$(cd "$1" && pwd); jar=${2:-}
here=$(cd "$(dirname "$0")" && pwd)
test "$(git -C "$repo" rev-parse HEAD)" = 65ab0920492d1e26d9021d6920da52a74124e404
if [ -n "$jar" ]; then
  echo "bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2  $jar" | sha256sum -c
fi
if [ "$here" != "$repo/scripts/winprep_r2_iqa2" ]; then
  mkdir -p "$repo/scripts/winprep_r2_iqa2"
  cp "$here"/*.py "$here"/*.java "$repo/scripts/winprep_r2_iqa2/"
fi
cd "$repo"
python -m pytest -q -p no:cacheprovider tests scripts --ignore=scripts/winprep_r2_iqa2 --ignore=scripts/winprep_r2_iqa
IQA2_JFOREX_JAR="$jar" python -m pytest -q -p no:cacheprovider -rxs -s scripts/winprep_r2_iqa2 | grep -E "IQA2-|passed|failed|XFAIL"
python scripts/winprep_r2_iqa2/m12_consequence.py
echo "Mutation (slow, needs a disposable worktree): python scripts/winprep_r2_iqa2/mutation_iqa2.py WORKTREE \$(command -v python)"
