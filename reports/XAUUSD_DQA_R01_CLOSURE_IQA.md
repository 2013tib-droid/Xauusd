# XAUUSD QuantLab — DQA-R-01 / CR-IQA-01 targeted independent closure QA

Date: 7 December 2026 · Role: Independent QA (Claude) · Branch: `claude/xauusd-dqa-r-01-closure-m32v42`

Scope: one targeted cycle on the CR-IQA-01 stop-coverage candidates. The work used synthetic fixtures and local
Linux (Python 3.12.3, the pinned `requirements-data.txt`), plus read-only GitHub REST queries for hosted CI. It made
no broker, provider, Drive, OAuth or AWS calls, and it did no acquisition, pilot, collection, trading, merge or
settings change. Nothing in the candidates' code was changed. Closed audits (HDR2, low-storage, OAuth, realtime,
collector) were not repeated. The synthetic-registry provenance delta was not re-audited because it is outside this
request's scope.

## 1. Verdict

| Item | Verdict |
|---|---|
| **CR-IQA-01** (two or more consecutive non-timely opens skip a later complete-bar stop breach) | **RESOLVED** on both candidates. The six original reproductions fail 6/6 on baseline `829528b` (+USD 22.40) and pass 6/6 on `ed4bcbe` and `c9d2540`. |
| 272 systematic stop-coverage cases, S19/S20 mutations | **CONFIRMED.** 278/278 locally and hosted. S19 and S20 were each killed by both suites, locally and in hosted CI. |
| Missing/late/mismatched opens, contiguous evidence, stop precedence, through-stop fill, evidence gaps, recovery, censoring | **PASS** on 400 seeded randomized chains checked against an independent reference model, plus 8 censoring cases |
| Parity between the 03B candle and 03C M1 replay paths | **PASS** on all 400 fuzz chains. **FAIL** after a scheduled market reopen (DQA-CL-01). |
| Exact-SHA hosted CI | **CONFIRMED** for both SHAs through REST `head_sha`. Every claimed job count matches its log. |
| **New finding DQA-CL-01** (MEDIUM, pre-existing) | **OPEN.** After a scheduled closure, 03B candle replay skips a stop breach in the first complete bar after reopen and books a profitable DATA_GAP exit. The result is +USD 22.40 where the required P&L is ≤ −USD 24.00. The M1 path books the stop correctly. |
| **DQA-R-01 disposition** | **NOT CLOSED.** CR-IQA-01 is closed, but DQA-CL-01 is the same defect class (an observed complete-bar stop breach skipped, then a profitable DATA_GAP recovery) on the scheduled-reopen path. Phase 04 remains blocked on this item, as well as on data, calendar and authorization. |

Historical pilot and acquisition remain **NO-GO**. Provider qualification remains **BLOCKED**. Phase 04 and full
acquisition remain **NOT AUTHORIZED**. Diagnostic collection, paper trading and live trading remain **NO-GO**. This QA
does not authorize anything.

## 2. Pinned SHAs

| Role | SHA | Ref at review time |
|---|---|---|
| Research candidate | `ed4bcbe36c27e6f7d57ff1c0f466ed41afa8289f` | `codex/xauusd-cr-iqa-01` head |
| Integration candidate | `c9d25401f1b85ea4282645b421615fd8bd1583bd` | `codex/xauusd-release-integration` head |
| Baseline (pre-fix) | `829528b5afb49cf329c2c74c704bdc330cfb5ad0` | `codex/targeted-final-research` head |
| QA reference for the six probes | `1f04100b13d0946c5969476ad4bcb4a4f45f6009` | `claude/xauusd-qa-release-readiness-3emfij` head |
| Draft PR #15 | `b9d81272ea9702db475bcaa81abe8787bbb28e1e` | `codex/xauusd-release-readiness-docs` |
| Draft PR #16 (v1.18) | `904ec5cf4f52c90cd13b5bd1c65aef2bb8b49687` | `codex/xauusd-ls-iqa-consolidation` |
| Draft PR #17 (v1.19, base of this branch) | `5914c7e9166af72d7d1f57eb8793e6d10108e91c` | `docs/xauusd-canonical-progress-v119` |
| main | `0515bd5d52366452fd3c7a2b7616e387e828df86` | log v1.15 |

Blob identity: `replay.py` has blob `46cbba1` and `phase03c/execution.py` has blob `8541e82` on both candidates. There
is no execution diff between research and integration. The six-probe file on both candidates is blob `205d656`, which
is byte-identical to the QA reference. `test_stop_coverage.py` has blob `8b92287` on both candidates. The two
candidates differ only in `mutate_delta.py` and in files outside the execution scope. The baseline-to-candidate
execution diff is 24 insertions and 7 deletions in the two execution files. See [pins.txt](xauusd_dqa_r01_closure_iqa/evidence/pins.txt).

## 3. Reproductions and candidate suites

**Six original reproductions.** The QA-reference bytes from `1f04100` were run from a separate directory against
each checkout, not from the candidate's own copy. [Evidence](xauusd_dqa_r01_closure_iqa/evidence/six_reproductions.txt).

| Checkout | 03B (4 cases) | M1 (2 cases) | Signature |
|---|---|---|---|
| Baseline `829528b` | 4 failed | 2 failed | `DATA_GAP` at 2003.0, P&L +22.40 |
| Research `ed4bcbe` | 4 passed | 2 passed | — |
| Integration `c9d2540` | 4 passed | 2 passed | — |

**Systematic cases.** `test_stop_coverage.py` holds 126 missing/late chains of lengths 1–6 × 2 sides = 252 conflict
cases, plus 2 sides × 2 resolutions × 5 interruption outcomes = 20 cases. That is 272 cases, and 278 with the six
probes. The local result was 278 passed on both candidates. The dense coordinated research suite passed 46/46 on
both candidates locally (683 s and 711 s).

**Mutations.** Using the candidate runner on both candidates, S19 (03B cursor stalls) and S20 (M1 cursor stalls) were each killed by
both the implementer and independent suites: `{"implementer": 2, "independent": 2, "either": 2, "total": 2}`. Run
against the six QA-reference probes alone, S19 fails exactly the four 03B cases and S20 fails exactly the two M1
cases, as the regression evidence states. [mutations.txt](xauusd_dqa_r01_closure_iqa/evidence/mutations.txt).

## 4. Independent probes

The probes are in [scripts/dqa_r01_closure_iqa](../scripts/dqa_r01_closure_iqa/): 419 tests, collected only when
`IQA_CANDIDATE_ROOT` points to a checkout.

- **Reference model** (`oracle.py`). It was written from the CR-IQA-01 handoff and the existing DATA_GAP policy, not
  from candidate code.
- **Fuzz** (`test_oracle_fuzz.py`, 400 seeds plus 1 coverage check). Each step draws an opening quote that is timely,
  missing, late (+1 s) or *timestamp-correct but price-mismatched*, and a bar that is ok, absent, incomplete or delayed
  beyond tolerance. The bar shape is quiet, stop, target, stop+target or open-through-stop, on either side, with
  chains of 1–8 bars and a recovery quote. The test asserts exit reason, price and (03B) observation time against the
  model, a loss of at least the planned loss on every modeled stop, at most one exit, and identical reason and P&L
  between the 03B and M1 paths. The 400 seeds cover 107 modeled stops, 267 DATA_GAP recoveries, 12 targets, 11
  STOP_GAP and 3 censored positions. 390/400 chains contain at least one non-timely open.
- **Censoring** (8 cases). Input ends after an unconfirmed chain. There is no fabricated exit, and M1 records
  `INCOMPLETE/INPUT_ENDED_OPEN`. A breach in the last bar is still booked as a STOP at −planned loss.
- **Scheduled reopen** (8 cases plus 2 parity cases). See §5.

| Checkout | Result |
|---|---|
| Baseline `829528b` | 32 failed, 387 passed: 22 fuzz seeds, 4 censoring-with-breach, 4 reopen and 2 reopen parity |
| Research `ed4bcbe` | **6 failed, 413 passed**: only the 4 reopen (03B) and 2 reopen-parity cases |
| Integration `c9d2540` | **6 failed, 413 passed**: same six |

**Own mutants Q1–Q10.** This IQA's suite was run against each mutant, excluding the reopen tests. Nine of ten mutants
were killed on both candidates: through-stop open ignored (03B and M1), target allowed on an unconfirmed open, target
beats stop (03B and M1), delayed bar admitted (03B and M1), and stop cursor not checked (03B and M1). Q5 survived
(M1 `timely` without `p.covered == bar.opens_at`). It is equivalent: in M1, an accepted quote at `opens_at` either
exits the position or sets `covered = opens_at`, so the guard cannot change the outcome. It is retained as a
defensive check. See [research](xauusd_dqa_r01_closure_iqa/evidence/own_mutants_research.json) and [integration](xauusd_dqa_r01_closure_iqa/evidence/own_mutants_integration.json).

## 5. Finding DQA-CL-01 (MEDIUM, pre-existing, open)

**Path.** A position is carried across a known scheduled closure. The timely reopen quote passes the `scheduled`
test, so it causes no DATA_GAP. The first complete bar after reopen breaches the stop and recovers. The next quote is
favorable.

**Cause.** In 03B (`xauusd/research/replay.py`, `Execution.on_quote`), the scheduled-reopen branch accepts the quote
but advances neither `covered_until` nor `stop_covered_until`. `on_candle` then rejects the reopen bar because
`stop_covered_until != bar.opens_at`. The next quote fails `calendar.covers(covered_until, stamp)` and exits as
DATA_GAP at the observed, profitable price. The M1 path (`Replay._quote`) sets `covered` and `stop_covered_until` to
the reopen time and books the stop.

| Path | Side | Breach | Exit | Price | P&L | Required |
|---|---|---|---|---|---|---|
| M1 | long / short | touch | STOP | 1997.20 / 2003.00 | −24.00 | ≤ −24.00 |
| M1 | long / short | through | STOP at open | 1995.20 / 2005.00 | −40.00 | ≤ −24.00 |
| **03B M15** | long / short | touch or through | **DATA_GAP** | 2003.00 / 1997.20 | **+22.40** | ≤ −24.00 |

**Reachability.** S01–S03 have no session filter, and `max_hold_minutes` is 120. The repository's own closure fixture
models a daily 23:00–24:00 closure, so an entry within the two hours before a closure can carry across it. In the
synthetic closure registry, no trade happened to span a closure (checked on `ed4bcbe` M15 for all experiments). The
defect is therefore reachable by construction, not observed in an existing registry run. Baseline `829528b` behaves
the same way, so the defect predates CR-IQA-01. The candidates' hosted suites do not exercise this path, so their
green CI cannot detect it.

**Suggested remediation (for Codex; not implemented here).** When the 03B scheduled branch accepts a timely reopen
quote without an exit, set `covered_until` and `stop_covered_until` to the quote time, matching M1. Adopt
`test_closure_and_censoring.py` unchanged, refresh the synthetic registry if any hash moves, and keep the parity checks
and S19/S20. A targeted re-verification of DQA-CL-01 is then sufficient. CR-IQA-01 does not need re-auditing unless
the execution files change elsewhere.

## 6. Hosted CI at the exact SHAs

The GitHub REST API was queried with `head_sha`. All runs were push events, attempt 1. See [hosted_ci.txt](xauusd_dqa_r01_closure_iqa/evidence/hosted_ci.txt).

| SHA | Run | Jobs | Results from job logs |
|---|---|---|---|
| `ed4bcbe` | [47810538655](https://github.com/2013tib-droid/Xauusd/actions/runs/47810538655) DQA-R-01 stop coverage | 3/3 success | regression 550 passed + 3 xfailed · independent 278 + dense 46 · mutations 2/2 both suites |
| `c9d2540` | [47810535831](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535831) DQA-R-01 stop coverage | 3/3 success | regression 1,187 passed + 3 xfailed · independent 278 + dense 46 · mutations 2/2 both suites |
| `c9d2540` | [47810535838](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535838) Coordinated synthetic verification | 2 success, 1 skipped | synthetic 1,187 passed + 3 xfailed; dashboard success; `research-delta` skipped (not counted as a pass) |
| `c9d2540` | [47810536018](https://github.com/2013tib-droid/Xauusd/actions/runs/47810536018) Synthetic realtime v2 delta | 1 success, 1 skipped | not re-audited (realtime is out of scope) |

These match `reports/XAUUSD_RELEASE_HOSTED_CI.md` on PR #15. The mutation artifact zip could not be downloaded
because the artifact blob host is not reachable from this environment. The JSON summary printed in the job log was
used instead.

## 7. Local regression

| Checkout | Suite | Result |
|---|---|---|
| Research `ed4bcbe` | `tests/` full research regression | 550 passed, 3 xfailed (inherited) |
| Research `ed4bcbe` | six + `test_stop_coverage.py` / dense research / S19–S20 | 278 / 46 / 2 of 2 killed by both suites |
| Integration `c9d2540` | six + `test_stop_coverage.py` / dense research / S19–S20 | 278 / 46 / 2 of 2 killed by both suites |
| Integration `c9d2540` | `tests/` 1,187 | Not re-run locally because it needs the realtime extras. It is accepted from the exact-SHA hosted logs (§6). Execution blobs equal the research candidate's. |

[local_regression.txt](xauusd_dqa_r01_closure_iqa/evidence/local_regression.txt)

## 8. Residuals and boundaries

- DQA-CL-01 is open. DQA-R-01 stays open until it is fixed and re-verified.
- The fuzz covers chains of up to 8 bars and synthetic prices only. Real-data behavior (DST shifts, holiday calendars,
  broker-specific opens) is unverified until qualified data and a qualified calendar exist (blockers B2 and B3).
- The tick resolution path was not part of CR-IQA-01 and was not re-audited.
- The USD 100 research directive is unchanged, including scenarios at 0.5%, 1%, 2%, 3%, 5% and 7% risk. Those
  scenarios remain research-only, and their execution stays blocked by the gates above.

## 9. Reproduce

```bash
# QA branch checkout = $QA; candidate checkout at the pinned SHA = $C
export PYTHONTZPATH="" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
cd "$C" && IQA_CANDIDATE_ROOT="$C" python -m pytest -q -p no:cacheprovider --import-mode=importlib \
    --rootdir="$QA" "$QA/scripts/dqa_r01_closure_iqa"            # expect 6 failed (DQA-CL-01), 413 passed
cd "$C" && python -m pytest -q scripts/consolidated_release_iqa/test_dqa_r01_consecutive.py \
    scripts/consolidated_release_iqa/test_stop_coverage.py        # expect 278 passed
IQA_CANDIDATE_ROOT="$C" python "$QA/scripts/dqa_r01_closure_iqa/own_mutants.py" /tmp/own.json   # 9/10 killed, Q5 equivalent
python scripts/coordinated_delta_iqa/mutate_delta.py --candidate "$C" --python "$(command -v python)" \
    --group research --only S19,S20 --out /tmp/s19s20.json        # 2/2 killed by both suites
```
