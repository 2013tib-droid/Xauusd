# XAUUSD QuantLab — DQA-R-01 final independent acceptance

Date: 7 December 2026 · Role: Independent QA (Claude) · Branch: `claude/xauusd-dqa-r-01-acceptance-bvubb3` · Log: first recorded on this branch as v1.21, renumbered **v1.68** on 14 December 2026 (v1.66 and v1.67 were taken by PAKET-13 and PAKET-9) (see the addendum)

Scope: targeted acceptance of the remaining CR-IQA-01 remediation under DQA-R-01, focused on quantitative
correctness and historical replay reliability. The work used synthetic fixtures on local Linux (Python 3.12.3 with
the `requirements-data.txt` pins plus `jsonschema`) and read-only GitHub REST queries. It made no broker, provider,
Drive, OAuth or AWS calls. It did no historical acquisition, strategy optimization, pilot, collection, trading,
merge or settings change, and it changed no candidate code. LS-IQA-01–05, HDR2, OAuth, realtime and collector were
not reopened.

This cycle ran in parallel with the closure IQA on `claude/xauusd-dqa-r-01-closure-m32v42` (log v1.20, unmerged).
That record is merged into this branch unchanged. The v1.20 result was reproduced here as a cross-check (§4). It was
not used as a substitute for independent evidence.

## 1. Verdict

| Item | Verdict |
|---|---|
| **CR-IQA-01** (consecutive non-timely opens skip a later complete-bar stop breach) | **RESOLVED** on both candidates. The six original reproductions fail 6/6 on baseline `829528b` (+USD 22.40) and pass 6/6 on `ed4bcbe` and `c9d2540`. |
| 272 stop-coverage cases | **ACCEPTED.** 278/278 on both candidates. The same file fails 252 of 272 on the baseline. The 20 cases that pass there pin previously accepted recovery behavior. |
| Stop accounting with missing or late opening quotes, no closure involved | **PASS.** 156/156 own hand-computed probes pass on both candidates. 36 of them fail on the baseline. |
| Stop precedence over target, fill at open through the stop | **PASS** (own probes and the candidates' suites) |
| Recovery (DATA_GAP) and censoring when bar evidence is incomplete | **PASS.** Previously accepted behavior is preserved. |
| 03B ↔ M1 consistency | **PASS** without closures. **FAIL** after a scheduled reopen with a timely quote (DQA-CL-01). |
| **Stop accounting after a known scheduled closure** | **FAIL on both replay paths.** See DQA-AC-01 (§5). DQA-CL-01 from v1.20 is confirmed and is a subset of this finding. |
| Exact-SHA hosted CI | **CONFIRMED** through REST `head_sha`. Every job count claimed in `XAUUSD_RELEASE_HOSTED_CI.md` matches its job log. |
| Preservation of accepted behavior | **PASS.** Research regression 550 + 3 xfailed locally, S19/S20 killed by both suites, JS↔Python parity 9 cases / 420 trades. |
| USD 100 preregistration | **PRESERVED.** All required elements are present (§7). |
| **DQA-R-01 disposition** | **NOT ACCEPTED. One more targeted remediation cycle is required** (§8). |

Historical acquisition, the historical pilot, Phase 04, the diagnostic pilot, paper trading and live trading remain
**NO-GO / NOT AUTHORIZED**. Provider qualification remains **BLOCKED**. This QA authorizes nothing.

## 2. Pinned SHAs

| Role | SHA | Ref |
|---|---|---|
| Research candidate | `ed4bcbe36c27e6f7d57ff1c0f466ed41afa8289f` | `codex/xauusd-cr-iqa-01` head |
| Integration candidate | `c9d25401f1b85ea4282645b421615fd8bd1583bd` | `codex/xauusd-release-integration` head |
| Baseline (pre-fix) | `829528b5afb49cf329c2c74c704bdc330cfb5ad0` | `codex/targeted-final-research` head |
| QA reference (six probes) | `1f04100b13d0946c5969476ad4bcb4a4f45f6009` | `claude/xauusd-qa-release-readiness-3emfij` |
| Draft PR #15 (closed, superseded by #17) | `b9d81272ea9702db475bcaa81abe8787bbb28e1e` | `codex/xauusd-release-readiness-docs` |
| Concurrent closure IQA (v1.20) | `1ad034bd726e5b07d77ca59958d34d955129b4c9` | `claude/xauusd-dqa-r-01-closure-m32v42` |
| main (v1.19, base of this branch) | `997f378765989c0164a3c40fdeb2b22b26103987` | `main` |

Both candidate heads are unchanged since 11:28 UTC. `replay.py` (blob `46cbba1`) and `phase03c/execution.py` (blob
`8541e82`) are byte-identical on the two candidates, so there is no execution difference between research and
integration. The baseline-to-candidate execution diff is 24 insertions and 7 deletions in those two files. The
six-probe file is blob `205d656`, the same as the QA reference. See [pins.txt](xauusd_dqa_r01_acceptance/evidence/pins.txt).

## 3. Hosted CI at the exact SHAs

The REST API was queried with `head_sha`. All runs are push events on attempt 1. Counts come from the job logs. See [hosted_ci.txt](xauusd_dqa_r01_acceptance/evidence/hosted_ci.txt).

| SHA | Run | Jobs | Results from logs |
|---|---|---|---|
| `ed4bcbe` | [47810538655](https://github.com/2013tib-droid/Xauusd/actions/runs/47810538655) DQA-R-01 stop coverage | 3/3 success | 550 passed + 3 xfailed · 278 + dense 46 · mutations 2/2 for both suites |
| `c9d2540` | [47810535831](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535831) DQA-R-01 stop coverage | 3/3 success | 1,187 passed + 3 xfailed · 278 + dense 46 · mutations 2/2 for both suites |
| `c9d2540` | [47810535838](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535838) Coordinated synthetic verification | 2 success, 1 skipped | 1,187 passed + 3 xfailed, dashboard passed. `research-delta` was skipped and is not counted. |
| `c9d2540` | [47810536018](https://github.com/2013tib-droid/Xauusd/actions/runs/47810536018) Synthetic realtime v2 delta | 1 success, 1 skipped | Out of scope. `realtime-mutations` was skipped. |

Green CI does not cover the scheduled-reopen path. None of the hosted suites exercises it (§5).

## 4. Independent reruns

| Check | Baseline `829528b` | Research `ed4bcbe` | Integration `c9d2540` | Evidence |
|---|---|---|---|---|
| Six original reproductions (QA-reference bytes, run from a separate directory) | **6 failed** (DATA_GAP, +22.40) | 6 passed | 6 passed | [six_reproductions.txt](xauusd_dqa_r01_acceptance/evidence/six_reproductions.txt) |
| `test_stop_coverage.py` + six probes | 252 of 272 failed | 278 passed | 278 passed | [stop_coverage.txt](xauusd_dqa_r01_acceptance/evidence/stop_coverage.txt) |
| S19/S20 (stop cursor stalls, 03B and M1) | — | killed 2/2 by both suites | killed 2/2 by both suites | [s19s20.txt](xauusd_dqa_r01_acceptance/evidence/s19s20.txt) |
| Own probes: precedence, open-through, censoring, recovery, parity (156) | 36 failed | **156 passed** | **156 passed** | [precedence_censoring.txt](xauusd_dqa_r01_acceptance/evidence/precedence_censoring.txt) |
| Own probes: scheduled reopen (36) | 20 failed | **20 failed** | **20 failed** | [scheduled_reopen.txt](xauusd_dqa_r01_acceptance/evidence/scheduled_reopen.txt) |
| Cross-check: v1.20 closure-IQA suite (419) | — | 6 failed / 413 passed | 6 failed / 413 passed | [concurrent_probes_crosscheck.txt](xauusd_dqa_r01_acceptance/evidence/concurrent_probes_crosscheck.txt) |
| Research regression `tests/` | — | 550 passed + 3 xfailed | not rerun (needs realtime extras). Execution blobs are identical, and the hosted count is 1,187. | [local_regression.txt](xauusd_dqa_r01_acceptance/evidence/local_regression.txt) |
| JS↔Python parity (`web/tests/parity.mjs`) | — | 9 cases, 420 trades, 30,000 bars | — | [js_parity.txt](xauusd_dqa_r01_acceptance/evidence/js_parity.txt) |

The first local regression pass reported 539 passed and 11 skipped. All 11 skips came from a missing `jsonschema`,
which `requirements-data.txt` does not pin. With `jsonschema` installed, those files gave 135 passed and 1 xfailed,
which matches the hosted 550.

**Review of the 272 cases.** There are 126 chains of missing/late opens of length 1–6, × 2 sides = 252
stop/target conflict cases, run on both the 03B and M1 paths with equal-P&L parity asserted. Another 20 cases
(2 sides × 2 resolutions × 5 interruption outcomes) cover the evidence boundary: invalid bar, late bar, closure
inside a bar, target-only and open-through. The suite is discriminating, because 252 of these cases fail on the
baseline. Two gaps are relevant to §5. First, a closure lying exactly *between* bars is never tested, because the
`closed` outcome only places a closure inside a bar. Second, every conflict case pairs the stop with a target touch,
so a stop-only breach is covered only indirectly. The own probes add stop-only and open-through-stop shapes for
chains of up to 7 bars, and they pass.

**Own probes** are in [scripts/dqa_r01_acceptance](../scripts/dqa_r01_acceptance/). They were written from the replay
contract (stop precedence, contiguous OHLC stop evidence, scheduled closures are not data gaps, conservative fill at
an open through the stop), not from candidate code or the v1.20 probes. One design error was found in the probe
itself and fixed before the results were recorded. A *timely* quote after an unconfirmed bar is a recovery point
under the accepted DATA_GAP policy, so unconfirmed chains now contain only missing/late opens. The parity assertion
compares outcome class and P&L, because 03B labels a quote-time target `TARGET_GAP` while M1 labels it `TARGET`.
That is a pre-existing vocabulary difference with equal P&L.

## 5. Finding DQA-AC-01 (MEDIUM, pre-existing, open) — stop evidence does not cross a known scheduled closure

**Relationship to DQA-CL-01.** v1.20 reported that 03B skips the first post-reopen stop breach when the reopen
quote is *timely*. That is confirmed here. This cycle also finds the same skip on **both** replay paths whenever the
reopen opening quote is **late or missing**. M1 is only correct in the timely case. The fix that v1.20 proposed
(advance both 03B cursors on an accepted scheduled reopen quote) would therefore close only 4 of the 20 failing cases.

**Scenario.** A position is entered at T0, followed by one quiet complete bar. Then comes a closure that was known
in advance, `[T0+1 step, T0+5 steps)`. The reopen quote is timely, late (+1 s) or missing. The first complete bar
after reopen breaches the stop, either by touch or with an open through the stop, and closes recovered. The next
timely quote is +8 in the position's favor. Planned loss is USD 24.00.

| Path | Reopen quote | Touch breach | Open-through breach | Required |
|---|---|---|---|---|
| 03B M15 | timely | **DATA_GAP +62.40** | STOP_GAP −81.60 (reopen quote is already through) | ≤ −24.00 |
| 03B M15 | late / missing | **DATA_GAP +62.40** | **DATA_GAP +62.40** | ≤ −24.00 (≈ −81.60 when through) |
| 03C M1 | timely | STOP −24.00 | STOP_GAP −81.60 | ≤ −24.00 |
| 03C M1 | late / missing | **DATA_GAP +62.40** | **DATA_GAP +62.40** | ≤ −24.00 (≈ −81.60 when through) |

All results are identical for long and short positions. See the full matrix in [scheduled_reopen.txt](xauusd_dqa_r01_acceptance/evidence/scheduled_reopen.txt). The baseline behaves identically, so the defect predates CR-IQA-01.

**Cause.** Both paths accept a bar only when the stop-evidence cursor equals `bar.opens_at`. In 03B this is
`Position.stop_covered_until`. In M1 it is `OpenTrade.stop_covered_until`. A scheduled closure leaves the cursor at
the pre-closure bar close. Only a timely quote moves it forward, and only on M1 (`Replay._quote`). The 03B
scheduled branch of `Execution.on_quote` moves it on neither path. The breaching bar is then discarded. The next
quote fails `calendar.covers(covered_until, stamp)` and is booked as a DATA_GAP exit at the recovered price. This
is the CR-IQA-01 defect class, a skipped complete-bar stop breach followed by a profitable recovery, at the closure
boundary.

**Why it matters.** Reopen bars after the daily break and the weekend are exactly where opening quotes are most
often missing, late or gapped. S01–S03 have no session filter, `max_hold_minutes` is 120, and the repository's own
closure fixture models a daily 23:00–24:00 closure. Any position opened in the two hours before a closure can carry
across it. The v1.20 IQA found no such trade in the existing synthetic registry, and that was not re-verified here.
On qualified historical data the exposure cannot be estimated without the data, which this QA must not acquire.

**Suggested remediation (for Codex; not implemented here).** On both paths, let the stop-evidence cursor cross a
closure gap that the calendar fully covers, with the closure known no later than the cursor time. For example,
treat `calendar.covers(stop_covered_until, bar.opens_at, stop_covered_until)` as contiguous, in addition to
equality. Apply the same treatment to the target/`covered` cursor only through the existing timely-quote rule. In
03B, an accepted scheduled reopen quote without an exit should also advance both cursors to the quote time, as M1
already does. Adopt `scripts/dqa_r01_acceptance/test_scheduled_reopen.py` and
`scripts/dqa_r01_closure_iqa/test_closure_and_censoring.py` unchanged. Add a stop-coverage chain that places the
closure between bars. Keep S19/S20 and the 272 cases. Refresh the synthetic registry if any hash moves.

## 6. Effect on quantitative measurement

Every occurrence turns a modeled stop (−1R, or worse when the open is through the stop) into a DATA_GAP exit at the
later observed price. In these fixtures that moves the result from −USD 24.00 to +USD 62.40 (Δ +3.6R), and from
about −USD 81.60 to +USD 62.40 for open-through breaches (Δ +6.0R). The bias always runs in the same direction:

- **Win rate** is inflated, because losses become wins. This matters most for the preregistered target above 60%.
- **Expectancy and profit factor** are inflated. Gross loss falls and gross profit rises.
- **Maximum drawdown, losing streaks, the probability of a 50% loss, and ruin** are understated. The Monte Carlo
  block bootstrap would resample the biased trades and carry the bias into every risk arm, with the largest effect at
  5% and 7%.
- **Walk-forward selection** can favor strategies that hold positions into closures.

Without CR-IQA-01's fix the same mechanism applied mid-session. The fix removes that and is accepted. The closure
boundary is the only remaining instance found.

## 7. USD 100 research preregistration

`reports/XAUUSD_SMALL_CAPITAL_PREREGISTRATION.md` (unchanged since v1.17) preserves every required element. It
covers the >60% win-rate target, subject to validation and alongside all existing thresholds, and positive
expectancy after spread, commission, slippage and financing. It has 12 accounts with base risk of 0.5%, 1%, 2%, 3%,
5% and 7%, the last two labeled research only. Fixed-fractional and drawdown-adaptive arms (1.00/0.75/0.50) are
paired. The 0.01 minimum lot, lot step, margin, stop-out and leverage are covered, with `undersized_policy = "skip"`,
skips kept in the denominator and NOT EVALUABLE below floor. The illustrative stop limits ($0.20–$6.70/oz) are
arithmetically consistent with 100 oz/lot and $0.30 costs. Monte Carlo uses 10,000 circular block-bootstrap paths
with seed 20261207, stress multipliers, and 50%-loss and ruin probabilities with censoring bounds. Chronological
walk-forward and a confirmatory-only holdout are retained. The holdout-purity limitation 03BC-10 from v1.5 still
applies.

The quantitative risk of DQA-AC-01 bears directly on this design, as §6 explains. No execution is authorized. Under
`docs/TRADING_PLAN.md` the operating risk stays at 1%, and 5% and 7% remain research scenarios only.

## 8. Decision

- **CR-IQA-01: CLOSED.** It does not need re-auditing unless the execution files change outside the DQA-AC-01 fix.
- **DQA-R-01: NOT ACCEPTED. Another remediation cycle is necessary**, narrowly scoped to DQA-AC-01, which
  includes DQA-CL-01. Acceptance then needs only a targeted re-verification: the 36 scheduled-reopen probes, the
  v1.20 suite, 278 stop coverage, S19/S20 plus one mutant that removes closure traversal, research regression, and
  exact-SHA hosted CI.
- **Material blockers.** For Phase 04 these are DQA-AC-01, plus the existing data, calendar, preregistration
  approval and authorization blockers. No other new finding was made.
- LS-IQA-01–05 and the other accepted components were not reopened. No regression evidence was found against them.

## 9. Reproduce

```bash
# $QA = this branch checkout, $C = candidate checkout at a pinned SHA, Python 3.12 + requirements-data.txt + jsonschema
export PYTHONTZPATH="" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
cd "$C" && IQA_CANDIDATE_ROOT="$C" python -m pytest -q -p no:cacheprovider --rootdir="$C" \
    "$QA/scripts/dqa_r01_acceptance"            # candidates: 20 failed (DQA-AC-01), 172 passed
cd "$C" && python -m pytest -q scripts/consolidated_release_iqa/test_dqa_r01_consecutive.py \
    scripts/consolidated_release_iqa/test_stop_coverage.py       # 278 passed
python scripts/coordinated_delta_iqa/mutate_delta.py --candidate "$C" --python "$(command -v python)" \
    --group research --only S19,S20 --out /tmp/s19s20.json       # 2/2 killed by both suites
```

## Addendum, 14 December 2026: DQA-AC-01 remediation by Claude (not independent)

**Why the scope changed.** The owner asked for Claude, not Codex, to implement the fix. The same agent family wrote
this acceptance and the remediation, so the remediation is **not independently verified**. Its acceptance needs a
reviewer who did not write it, or owner acceptance on record, as with D1 for F0.

**State of `main` when the work was rebased.** The repository moved on between 7 and 14 December. The research stack
(`c9d2540`) reached `main` through PR #31. B1/CR-IQA-01 was closed with limitations and accepted by the owner (D1).
**F0** (PR #41, `9515ce1`) fixed the 03B scheduled-reopen path for a *timely* reopen quote, which is DQA-CL-01. The
owner accepted **F1/F2** as recorded limitations: DATA_GAP P&L may be optimistic after stop evidence is broken by a
*damaged* bar. The candidate branches `codex/xauusd-cr-iqa-01` and `codex/xauusd-release-integration` are therefore
superseded. The fix was rebased onto `main` `4e9e9ac` (log v1.63), and the first candidate-based remediation was
not published.

**What remained open on `main`.** With a *late or missing* reopen quote, both 03B and M1 still skipped the stop breach
in the first complete bar after a known scheduled closure. The probes gave 16 of 196 failing on `main` `4e9e9ac`.
This is not F1, because no bar is damaged. The break comes only from the scheduled closure, the case that F0
already treats as continuous.

**Fix** `026be3f123c2d381793fd0130df2ca681c2e7d53` on `claude/dqa-ac-01-research`, merged to `main` through PR #101 as `c18d2c1`:

- `MarketCalendar.contiguous(cursor, start)` treats stop evidence as continuous across a gap that known closures
  fully cover, with each closure known by the reopen.
- 03B `Execution.on_candle` and M1 `Replay.feed_minute` use it in place of exact cursor equality.
- An unscheduled gap is never bridged, so F1/F2 semantics are unchanged.
- Targets still require a timely opening quote.

**Tests added.** Implementer regressions: 14 cases, 10 of which fail without the code change. The acceptance probes
were adopted unchanged in `scripts/dqa_r01_acceptance`. Mutants S21/S22 were added. Workflow `cr-iqa-01` now runs
the acceptance probes and S19–S22.

| Check (local, Python 3.12) | Result |
|---|---|
| Acceptance probes, unmodified `main` → fix | 16 failed / 180 passed → **196 passed** |
| v1.20 closure-IQA suite | 419 passed |
| `test_stop_coverage.py` + six probes | 278 passed |
| `scripts/b1_review` | 7,966 passed, **13 strict xfail unchanged (F1 ×11, F2 ×2)**. 2 failures are pre-existing on `main`, because C10 added fields to the `INCOMPLETE` event. |
| `tests/` full | 2,282 passed, 6 xfailed. 4 failures come from `web/quantlab/dist`, which is not built locally; they are identical on unmodified `main`. |
| Mutants S19–S22 | 4/4 killed by both suites |
| JS parity and no-lookahead | 9 cases / 420 trades; 4,308 checks |
| Walk-forward registry (targeted) | Outcomes identical. Only provenance hashes differ, and the pinned file already differs from `main` in provenance alone. |

Evidence: [remediation_main.txt](xauusd_dqa_r01_acceptance/evidence/remediation_main.txt). Hosted CI at the exact
SHA: run [49225491081](https://github.com/2013tib-droid/Xauusd/actions/runs/49225491081) on `026be3f` (push,
attempt 1), **success 3/3**. Regression gave 2,282 passed, 9 skipped and 6 xfailed. The independent suite gave 474
passed (6 + 272 + 196) plus 46 dense. Mutants S19–S22 were killed 4/4 by both suites. The required `uji` check runs
only on a pull request.

**Disposition.** DQA-AC-01 is **FIXED ON MAIN**. The owner merged [PR #101](https://github.com/2013tib-droid/Xauusd/pull/101)
at `026be3f` on 14 December, 07:28 UTC. The merge commit is `c18d2c1`, and `uji`, `build` and `deploy` passed on
it. No independent review was recorded. The merge is the owner's acceptance by action, not a written D1 decision.
Phase 04, historical acquisition, pilot, paper trading and live trading remain NO-GO. Nothing in this addendum
authorizes them.
