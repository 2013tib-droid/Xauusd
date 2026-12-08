# Phase 02B INT-CAL independent QA handoff

Review the branch against its pinned INT baseline. Capture `git rev-parse HEAD` and the linked GitHub Actions result for the exact revision reviewed.

```bash
git clone --branch codex/phase-02b-int-cal https://github.com/2013tib-droid/Xauusd.git
cd Xauusd
base=3cc61372ad2097982098efc49cc8e47183faa08c
engine=355673b9dcbcc536d1f6853faa1a42bc56bd0f4b
git rev-parse HEAD "$base^" "$base^^"
git merge-base --is-ancestor "$base" HEAD
git diff --name-status "$base" HEAD
git diff --exit-code "$engine" HEAD -- xauusd ':!xauusd/data_pipeline' web tests/test_engine.py
python3.12 -m venv /tmp/xauusd-int-cal-qa
source /tmp/xauusd-int-cal-qa/bin/activate
python -m pip install -r requirements-data.txt
python scripts/check_dataset_commit.py
python -m pytest tests -q
python -m pytest tests/phase02b_int_cal/test_calendar.py::test_deterministic_cli_and_hashes -q -s
node web/tests/parity.mjs
git status --short
```

The pinned immediate parent is `9fa72eeb5464c85686dca3eea85b891381360189`. The pinned grandparent is `435023090abda275938d0d1e59dbe5491943dcb4`. The diff should show only the 13 additions below. All baseline paths remain read-only.

| Path | Additions |
|---|---|
| `tools/phase02b_int_cal/` | `__main__.py`, `adapter.py`, `calendar.py` |
| `schemas/phase02b_int_cal/` | `calendar.schema.json` |
| `tests/phase02b_int_cal/` | `engine_probe.mjs`, `test_calendar.py` |
| `reports/` | `PHASE_02B_INT_CAL_ARCHITECTURE.md`, `PHASE_02B_INT_CAL_DATA_CONTRACT.md`, `PHASE_02B_INT_CAL_COMPATIBILITY_REPORT.md`, `PHASE_02B_INT_CAL_TEST_REPORT.md`, `PHASE_02B_INT_CAL_ENGINEERING_VERDICT.md`, `PHASE_02B_INT_CAL_QA_HANDOFF.md` |
| `.github/workflows/` | `phase02b-int-cal.yml` |

Review the source and calendar pins independently of the fixture construction. Check that a plausible calendar document cannot cover only part of a gap, that a closed span conflicts with observed prices, and that shifting a boundary into an observed interval cannot silently discard an open minute. Reproduce the paired reopen probes and inspect the first reopening fill and the same-day gate control with the gate disabled. Review prefix behavior before terminal liquidation. Keep outputs within research quarantine and record any compatibility claim beyond these fixtures as unverified.
