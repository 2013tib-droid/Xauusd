#!/usr/bin/env bash
# Reproduce the 03B/03C independent QA evidence from pinned SHAs only.
# Usage: bash scripts/phase03bc_iqa/run_iqa.sh <workdir>   (run from the repository root)
set -euo pipefail
W=${1:?workdir}; mkdir -p "$W"
HERE=$(cd "$(dirname "$0")" && pwd)
declare -A PIN=([03b]=e30c5b858e33864d0147e0abd68bfdbbdf36a53d [03c]=dfd230c56f276f0e1d335758caa75c49feedd6f5 [rc]=d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe)
git fetch -q origin codex/phase-03b-iqa codex/phase-03c-iqa codex/xauusd-integration-rc || true
for k in 03b 03c rc; do
  [ -d "$W/$k" ] || git worktree add -q --detach "$W/$k" "${PIN[$k]}"
  test "$(git -C "$W/$k" rev-parse HEAD)" = "${PIN[$k]}"
  echo "== independent suite @ $k ${PIN[$k]}"
  (cd "$HERE" && IQA_CANDIDATE_ROOT="$W/$k" python3 -m pytest -q -p no:cacheprovider -rxs . | tail -12)
done
echo "== frozen registry @ rc"
(cd "$W/rc" && python3 -m xauusd.research.phase03c.walk_forward_registry --source-sha 4d0b52b1ef15fcc23638f6d2339f77d75a3d2120 --output "$W/wf.json" \
  && sha256sum "$W/wf.json" && cmp "$W/wf.json" reports/phase_03c_iqa_r1/walk-forward-registry.json && echo IDENTICAL)
echo "== parity @ rc"; (cd "$W/rc" && node web/tests/parity.mjs | tail -1)
echo "== mutation @ rc (slow: ~30-45 min)"
python3 "$HERE/mutate.py" --repo . --sha "${PIN[rc]}" --out "$W/mutation.json"
