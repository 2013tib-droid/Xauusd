#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

candidate=6410c619bb7219bf0172dfec108078dfc139a9c1
git show -s --format='Tested head %H'
printf 'Runtime candidate %s\n' "$candidate"
git diff --exit-code "$candidate" HEAD -- xauusd web tests configs requirements.txt requirements-data.txt

python --version
node --version
python -m pip check

python scripts/check_dataset_commit.py
printf 'Dataset commit guard PASS\n'
python -m pytest -q tests/

# The parity runner imports and runs engine_regression.mjs.
node web/tests/parity.mjs
python - <<'PY'
import json
from pathlib import Path

fixture = json.loads(Path("web/tests/expected.json").read_text())
trades = [trade for case in fixture["cases"].values() for trade in case["trades"]]
fills = sum(len(trade["fills"]) for trade in trades)
print(f"Verified fixture totals: {len(fixture['cases'])} cases, {len(trades)} trades, "
      f"{fills} fills, {fixture['bars']} bars")
PY

python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
printf 'Golden fixture regeneration PASS (byte-identical)\n'
bash web/build.sh
printf 'Static Pages build PASS\n'

python -m pytest -q tests/data_pipeline -k 'histdata or decoder or closure or deadline or download or retry'
python -m pytest -q tests/data_pipeline -k 'calendar or dst_ambiguity'
python -m pytest -q tests/data_pipeline/test_qa_resolution.py
