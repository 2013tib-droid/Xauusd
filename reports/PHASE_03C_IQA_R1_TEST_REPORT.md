# Phase 03C-IQA-R1 — Test report

Engineering candidate `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120`. Local verification used Python 3.12.14, Node 24.22.3, pinned workflow dependencies, the packaged timezone database and disabled pytest plugin autoload.

| Check | Result |
|---|---|
| Engineering baseline blocker probe | Both reproduced. Unregistered winner `external`, shared account test balance 9,900 then 9,800 USD. |
| Existing suite | 391 passed. Legacy callback tests and contracts retained. |
| Targeted integration suite | 15 passed. |
| Full regression at engineering candidate | 406 passed, 127 existing pandas deprecation warnings. |
| Legacy Python/JavaScript parity | 9 cases, 420 trades, 30,000 bars. 48 manual execution, 14 invalid config, 2 annualization and 4 precision boundary cases passed. Regenerated golden files matched. Static build passed. |
| Protected paths | Approved Phase 02B/03B guard and additional comparison against the engineering baseline passed. Execution, portfolio, legacy registry, metrics and statistics are unchanged. |
| Raw dataset commit guard | PASS. |
| Legacy registry | Two byte-identical generations, 210 experiments. Prior evidence agrees across all non-SHA-bound fields. |
| Integrated registry | Two byte-identical generations. Eight folds, 80 training attempts (46 scored, 34 undefined), eight scored tests. Targeted tests also verify unsuccessful attempt recording. |
| Exact diff | Applying the binary/full-index diff to the evidence baseline index produces the candidate's Git tree. |
| GitHub Actions | PASS. [Exact candidate run 47018705876](https://github.com/2013tib-droid/Xauusd/actions/runs/47018705876). |

The downloaded CI ZIP matched the GitHub digest
`1cbea27d1cf791064985e12791e726b75928d1aef8650de779ebd37e2afbff4a`.
All internal checksums passed. Both registries matched the local outputs byte
for byte and the candidate SHA matched HEAD. The 210 legacy experiment IDs
and the 88 integrated attempt identities were independently reconciled.
[GitHub Actions artifact](https://github.com/2013tib-droid/Xauusd/actions/runs/47018705876/artifacts/15678506351)

| Registry | SHA-256 |
|---|---|
| Legacy synthetic experiments | `b8dc01fa74b5016bbb0b8ab6004d74c2c82f80e3a7408d33ad9079b9461ee07a` |
| Integrated walk-forward | `6baa1d4c625f772cb4781e7c55be385f46e6dd38e34712a2e2fdd2b210b2ce8d` |

## Adversarial coverage

| Area | Runtime assertions |
|---|---|
| Account isolation | Repeat calls, reversed events and fold order, and a preceding run with different initial equity all preserve per-fold results. A preceding failed candidate leaves a position open in its own replay. The selected test starts flat with 10,000 USD, no order or valuation, and trade ID 1. |
| Warmup | The same synthetic warmup stream trades in a control replay. The integrated runner consumes only its causal candles and executes zero warmup trades. |
| Registry | External and duplicate IDs, strategy and execution config mutation, hash mismatch and inconsistent starting equity are rejected. Canonical ordering and JSON Schema are checked. |
| Selection | Equal training scores choose the lowest ID. Removing the test suffix changes the test result without changing training rows, ranking or winner. Unsuccessful and undefined-score rows remain in the attempt count. |
| Boundary enforcement | Training outcome at purge cutoff and test outcome at exclusive end are excluded. Embargo and eight default folds are exercised. The historical and explicit holdout gates receive an input object that fails if accessed. Holdout-dated availability and outcome ends are rejected. |
| Qualification | Synthetic numerical threshold PASS leaves formal qualification closed. |
| Execution paths | Owned accounts are exercised on both tick and M1 fixtures. |

## Reproduce

Run against the engineering candidate with workflow dependencies. The baseline probe script must import from a worktree checked out at `529cbda3bad1b8c01f9c6e1821684097de294d2c`.

```bash
export PYTHONTZPATH='' PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q tests/test_phase_03c_walk_forward.py
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
python scripts/check_dataset_commit.py
sha=$(git rev-parse HEAD)
python -m xauusd.research.phase03c.registry --source-sha "$sha" --output /tmp/r1-legacy.json
python -m xauusd.research.phase03c.walk_forward_registry --source-sha "$sha" --output /tmp/r1-walk-forward.json
```

[Baseline probe](phase_03c_iqa_r1/reproduce_baseline.py) · [Evidence checksums](phase_03c_iqa_r1/SHA256SUMS)
