# XAUUSD 03B/03C coordinated remediation — independent delta QA (Track A, Track B)

> **Ringkasan (ID).** Perbaikan riset diverifikasi ulang secara independen pada pin persis. Kasus asli +USD22,40 kini −USD24,00 (long, short, gap, ambigu). Ke-13 kegagalan arsip semuanya merupakan perubahan kontrak yang sah atau fixture usang; invariannya tetap terjaga dan dibuktikan ulang dengan fixture padat buatan sendiri (skor berbeda, bukan hanya tie-break). **Tidak ada regresi baru.** Namun jalur optimistis saudara 03BC-01 masih ada: bila quote pembuka **hilang** atau harganya **tidak cocok** dengan bar, breach SL di bar yang lengkap tetap diabaikan (+22,40). Itu bukan regresi, tetapi temuan MEDIUM yang memblokir Phase 04, bukan riset sintetis. Verdict: riset engineering **PASS WITH LIMITATIONS**, kelayakan riset sintetis **ELIGIBLE WITH LIMITATIONS**, Phase 04 **NO-GO**.

| Item | Value |
|---|---|
| Research candidate | `7888e6d5b6339fe160e355217fcebaa0bbe29cef` (`codex/coordinated-completion-research`) |
| Integrated candidate | `98950e3d194cbbfce5953ae4b4951ae242cf2d30` (research tree byte-identical, see §1) |
| Pre-remediation comparator | `0875b37609a9d770d619d1d0e9b838f47834e63d` (03BC IQA verdict carrier) |
| Archived independent suite | `120ffc4718617df520a74644a36e7c0c97fda498:scripts/phase03bc_iqa` (untouched) |
| Independent delta suite | `scripts/coordinated_delta_iqa/research/` (this branch) |
| Environment | Linux, 4 vCPU, Python 3.13.18, pinned `requirements-data.txt` + `jsonschema==4.26.0` |
| Scope | Synthetic/generated data only. No historical data, no holdout access, no optimization. |

## 1. Exact pins, ancestry and change scope

- `7888e6d` descends from the earlier research candidate `529f281`. The integrated `98950e3` is a cherry-pick stack on `12db284`, so it is **not** a descendant of `7888e6d`. Equivalence was therefore checked as Git tree identity per path: `xauusd/research` (`31dddcb9…`), `xauusd/strategies`, `xauusd/engine.py`, `xauusd/indicators.py`, `xauusd/metrics.py`, `xauusd/data.py`, `tests/test_phase_03bc_completion.py` and `reports/phase04_refreeze` are identical in both pins.
- Research delta from `0875b37` touches only `xauusd/research/replay.py`, `phase03c/{execution,inputs,manifest,protocol,statistics,walk_forward,walk_forward_registry}.py`, `configs/phase_03c.v2.json` and tests. `xauusd/engine.py`, `web/js/engine.js` and `web/tests` are unchanged from `0875b37`. `engine.py` equals the approved 02A engine `355673b9`.
- Hosted CI on the exact SHA: run [47659647402](https://github.com/2013tib-droid/Xauusd/actions/runs/47659647402), `head_sha=7888e6d…`, job `synthetic` success. Job log: 3 SHA-256 checks OK, **550 passed, 3 xfailed**, parity 9 cases / 420 trades / 30,000 bars.
- Local reproduction on the exact pin: **550 passed, 3 xfailed** (`evidence/full_research.txt`).

## 2. The 13 archived independent failures

The untouched archive was run against `7888e6d`, `98950e3` and the previous integration pin `12db284`. With `--runxfail` each produced **128 passed, 13 failed**. The strict run (markers active) gave 122 passed, 1 xfailed and 18 failed. Of those 18, **6 are strict XPASSes**. The six finding reproductions for 03BC-01 (×2), 03BC-03, 03BC-04 and 03BC-05 (×2) now pass, which means those defects no longer reproduce. The other 12 are the same nodes as below. The 13th, the fold-8 node, still raises `Blocked` under its strict marker, but now with `SYNTHETIC_RECIPE_REQUIRED` rather than the original holdout crossing.

Eleven failures terminate on `Blocked: SYNTHETIC_RECIPE_REQUIRED`. One terminates in the hash-seed subprocess for the same reason. One is a regex mismatch, `FINAL_HOLDOUT_LOCKED` expected and `SYNTHETIC_RECIPE_REQUIRED` raised. Every failure occurs at the new provenance gate before any downstream assertion runs. So the archive by itself proves nothing about the invariants. Each one was therefore re-established on the new interface with independent executable evidence.

| # | Archived node | Original invariant | Engineering claim | Independent verification | Disposition |
|---|---|---|---|---|---|
| 1 | `test_holdout_flag_and_holdout_rows_blocked` | Holdout flag and holdout rows never enter research | Intentional contract change | `holdout=True` raises `FINAL_HOLDOUT_LOCKED` before input access. A candle published 1 s after the cut, a quote observed at the cut and a holdout row in fold 7 all raise `FINAL_HOLDOUT_LOCKED`. Holdout rows without a recipe are refused earlier with `SYNTHETIC_RECIPE_REQUIRED`, which still fails closed. (`test_provenance_refuses_resealed_and_partial_inputs`, `test_fold8_boundary_variants`) | **Accepted.** Invariant preserved. Only the reason code differs. |
| 2 | `test_duplicate_event_identity_rejected` | One logical event cannot be replayed twice | Obsolete fixture | Duplicate rows raise `duplicate event identity` before scoring (implementer replacement, re-run). Mutant S17 (check removed) is caught by the content-equality gate as well (§5). | **Accepted** |
| 3 | `test_outcome_before_availability_rejected` | An outcome cannot predate observation | Obsolete fixture | Replacement re-run. `_inputs` and `partition` both reject it, redundantly. | **Accepted** |
| 4 | `test_fixture_is_material` | Selection, replay and warmup are actually exercised | Obsolete fixture | **Independent dense fixture** (§3.2). S01 has 30 closed trades, S05 50 and S02 20. Winner chosen by distinct score (0.96 vs 0.472). The test replay closes ≥1 trade. A separate probe has warmup >0 (§3.3). | **Accepted** |
| 5 | `test_test_period_perturbation_cannot_change_training_or_selection` | Test data cannot influence training or selection | Obsolete fixture | Independent: switching the test scenario bullish→bearish leaves all three training records byte-identical and the winner unchanged, while the test trace changes (`evidence/dense_order.json`). | **Accepted** |
| 6 | `test_old_training_perturbation_cannot_change_test_when_winner_same` | Old training inputs do not leak into a fresh test account | Obsolete fixture | Independent: changing the first training week changes S01's training trace. The winner is the same and the test record identical (`evidence/dense_training_warmup.json`). | **Accepted** |
| 7 | `test_warmup_feeds_features_only_and_starts_flat` | Warmup cannot open positions or consume capital | Obsolete fixture | Independent: warmup >0 candles. Account starts flat at USD 10,000 with zero positions, orders, trades and events. The first entry is trade 1 at or after scoring start (`evidence/dense_training_warmup.json`). Code path: warmup only reaches `engine.features.update`. | **Accepted** |
| 8 | `test_fold_runs_are_order_independent_and_repeatable` | Ordering cannot leak state | Obsolete fixture | Independent: reversed input order plus reversed manifest gives an identical full fold result (`identical_reordered: true`). The registry is byte-identical under `PYTHONHASHSEED` 0, 4242 and 99. | **Accepted** |
| 9 | `test_candidate_attempts_are_isolated_from_each_other` | Attempts are independent | Obsolete fixture | Independent: a permuted 3-candidate manifest gives identical attempts. The implementer's alone-versus-beside replacement was re-run. | **Accepted** |
| 10 | `test_output_digest_independent_of_hash_seed` | Byte-identical output across processes | Obsolete fixture | Independent: three processes and seeds all give `5dadd602…6b3173`, equal to the published registry and `SHA256SUMS`. | **Accepted** |
| 11 | `test_selection_known_answer_and_tie_break` | The known best score wins. Ties are deterministic. | Intentional contract change (30-trade floor) | Independent: with distinct scores, 29 trades excludes S01 and S05 wins (0.462). At 30 and 31, S01 wins (0.96 > 0.472). `select` tie goes to ascending ID. NaN and ±inf scores are excluded. | **Accepted** |
| 12 | `test_03bc_02_open_trade_at_cut_does_not_change_selection` | A censored open tail does not erase closed outcomes or add a future exit | Intentional contract change | Independent, **with two competing eligible candidates**: adding an open 31st week raises censor counts to `[1,0,1]`. Closed counts, scores, statuses, winner and the full test record are identical (`evidence/dense_tail.json`). | **Accepted** |
| 13 | `test_03bc_02_fold8_outcome_crossing_holdout_is_censored_not_fatal` | A pre-cut outcome crossing leaves earlier evidence evaluable | Corrected defect | Independent: 1-min and 5-min candles closing exactly at the cut leave the fold result unchanged. Late publication or any post-cut observation still raises `FINAL_HOLDOUT_LOCKED`. The discard is fold-8 only. | **Accepted** |

**Result: 13/13 accepted. No genuine regression found.** Each disposition rests on executable evidence on the new interface, not on an "obsolete fixture" explanation. Obsolete interfaces were not required to remain supported.

## 3. Finding-by-finding verification

### 3.1 03BC-01 stop-loss execution — **PARTIAL**

Reproduction with the archived fixtures and new variants (`probes/stop_probe.py` → `evidence/stop_probe.txt`, and `test_dqa_research_delta.py`):

| Case (planned loss USD 24.00) | Pre-remediation `0875b37` | Candidate `7888e6d` |
|---|---:|---:|
| 03B long, late open quote, bar touches SL (original) | **+22.40** DATA_GAP | **−24.00** STOP at SL |
| 03B short, late open quote | +22.40 | −24.00 |
| 03B long, late quote gapped through SL | +22.40 | −41.60 (bid open 1995.0) |
| 03B short, late quote gapped through SL | +22.40 | −41.60 (ask open 2005.2) |
| 03B long, late, ambiguous bar (SL and TP both touched) | +22.40 | −24.00 (SL wins) |
| 03B long, timely, ambiguous | −24.00 | −24.00 |
| 03B late, TP-only bar | +22.40 | +22.40, a DATA_GAP exit at a later price. TP is not credited, which is correct. |
| 03C M1 long / short, late (original) | +22.40 | −24.00 |
| 03C M1 gap long / short | +22.40 | −41.60 |
| 03C M1 ambiguous | +22.40 | −24.00 |
| **03B long, opening quote missing entirely, bar breaches SL** | +22.40 | **+22.40** |
| **03B long, late quote price ≠ bar open, bar breaches SL** | +22.40 | **+22.40** |
| **03C M1 missing / mismatched opening quote** | +22.40 | **+22.40** |
| **03C tick, late tick below SL, then timely recovery** | +22.40 | **+22.40** (declared OPEN) |

Bid/ask semantics hold. Long stops use bid, short stops use ask. Gap fills use the executable open beyond the stop and then subtract slippage. Ambiguity resolves to the stop. The corrected model introduces **no new optimistic fill path**. Late target-only bars never credit TP, and the fill basis is labeled `OHLC_STOP_MODEL`.

**New finding DQA-R-01 (MEDIUM, pre-existing sibling of 03BC-01, not introduced).** The fix gates on a late quote that matches the bar's open. When the opening quote is absent, or arrives late with a price differing from the bar open, a complete and valid bar that shows the stop breached is skipped. The position then exits later at the next timely price, giving +22.40 instead of ≤ −24.00. The same root cause applies: observed breach evidence is discarded because coverage of the opening is unverified. A conservative model would treat a breach in a complete bar as a stop at the stop price or worse. These cases are locked as strict xfails in the independent suite.

Impact is bounded today. The synthetic generator emitted **0 late quotes out of 160,326** across all scenarios, resolutions and timeframes, and always emits the opening quote. So the synthetic registry and selection results are not affected. The frozen protocol family uses **tick** resolution, which means the M1 correction is off the frozen path and the open tick late-breach limitation is on it. Both must be resolved before any historical execution (Phase 04).

### 3.2 03BC-02 walk-forward censoring and selection — **CLOSED (synthetic scope)**

- Censoring is uniform and right-sided. `account.finish(end − 1 µs)` leaves open exposure uncounted. Scores come from closed trades only. `censored_open_trade_count` and `censored_pending_order_count` are reported. No post-cut price settles a trade.
- An independent dense fixture with **meaningful, distinct winners** was built. Fold 1 has M5 candidates S05, S02 and S01. Training interleaves N `bullish_reclaim` weeks (S01 and S05 earn +0.96 per trade) with 20 `bollinger_reentry` weeks (S02 and S05 lose −0.26).

| N | S01 closed / status | S05 closed / score | S02 | Winner (reason) | OOS replay |
|---|---|---|---|---|---|
| 29 | 29 / INSUFFICIENT | 49 / 0.4620 | 20 / INSUFFICIENT | **S05-M5** (HIGHEST_TRAINING_SCORE) | S05, 1 closed trade |
| 30 | 30 / SCORE_AVAILABLE | 50 / 0.4720 | 20 / INSUFFICIENT | **S01-M5** (HIGHEST_TRAINING_SCORE) | S01, 1 closed trade |
| 31 | 31 / SCORE_AVAILABLE | 51 / 0.4816 | 20 / INSUFFICIENT | **S01-M5** | S01, identical trace |
| 30 + open week | 30 (+1 censored) | 50 (+1 censored) | 20 | S01-M5, identical test record | identical |

- The exact threshold is `closed_trade_count < 30` → ineligible. 30 is eligible. Mutants that move the floor to 31 or 1 are killed by the independent dense suite (§5).
- Tie-break uses ascending ID: equal scores pick `S01` over `S05`, and the reason is `HIGHEST_TRAINING_SCORE_ASCENDING_ID_TIE_BREAK`. This is deterministic across manifest order.
- **Internal eligibility versus qualification.** The 30-trade floor only admits a candidate to training rank. Formal qualification stays `NO QUALIFIED STRATEGY`. It requires ≥300 rolling OOS trades and the full acceptance set, which no synthetic run can satisfy. The registry records `qualification: NO QUALIFIED STRATEGY`, `historical_validation: BLOCKED` and `profitability: NOT VERIFIED`.
- Fold-8 holdout boundary: §2 row 13.
- INFO DQA-R-03: the fold-8 boundary candle is discarded silently, with no counter in the run record. INFO DQA-R-04: closed-trade-only censoring ignores an open tail's unrealized loss. It is uniform and disclosed in the protocol, but can favor candidates whose final trade is a losing open position. Both are recorded for Phase 04 reporting, and no change is required now.

### 3.3 03BC-03 dataset provenance and quarantine — **CLOSED (synthetic scope)**

`run_fold` requires `source == "synthetic"`, a tuple of registered `Scenario` recipes and a fold-specific `NewsFixture`. It then regenerates every row from the recipes and requires exact equality. Independent attacks were all refused: dropping one row, resealing the recipe to a different anchor, appending rows from another scenario, a list instead of a tuple, unregistered resolution `M5`, an unregistered name, `source="historical"`, another fold's news fixture and `holdout=True`. The run manifest binds the source-tree hash, recipe, dataset, news and manifest digests. `scripts/check_dataset_commit.py` passes on the integrated pin. **Limitation:** there is no provenance path for real data by design. A qualified-data loader and manifest remain Phase 04 prerequisites.

### 3.4 03BC-04 point-in-time news — **CLOSED (synthetic policy); real news DEFERRED**

`NewsFixture` blocks only when `published ≤ t` and `start ≤ t < end`. Coverage outside `[start, end)` returns `UNKNOWN`, which the risk gate rejects (`NEWS_UNAVAILABLE`). Independent probe on a known generated S01 entry, through the internal evaluation path because the public runner accepts only the frozen fixture:
- A ±5 min window published one day earlier removes the trade (1 → 0).
- The same window published 1 s after entry does not remove it (lookahead absent).
- Coverage starting after the entry removes it (unknown fails closed).
- A window ending exactly at entry leaves it (half-open).

Mutant S12, which makes news known before publication, is killed. A real calendar or news source, and rulebook §7 FOMC 30/60 handling, remain unimplemented. Data qualification gates them.

### 3.5 03BC-05 candidate family and statistics — **CLOSED (code and synthetic); market-replay validation OPEN**

- Family cap and allowlist: the manifest admits 1–10 candidates. Each must be exactly `{S01..S05}×{M5,M15}`, with the ID `Sxx-Mtt`, the frozen strategy-config hash and the frozen execution config (USD 10,000, tick). Independent rejections: an 11th or duplicate member, a non-canonical ID, `stop_atr` changed, resolution M1, USD 100 equity. The archived 200-variant reproduction is now an XPASS.
- Statistics are consumed by the runner. The bootstrap uses `seed` 0, 2,000 draws and block 5 from the config. Same seed gives identical intervals. A different seed or block gives different intervals. Mutant S16 (seed not consumed) is killed by the independent suite and survives the implementer suites (§5).
- PBO: CSCV with 8 near-equal contiguous blocks keeps every day and gives 70 combinations for 40, 41, 364, 365 and 366 days. It returns `NOT COMPUTABLE` below 40 days or below 5 trials.
- DSR is computed only for a complete aligned 10-member family where every member has ≥30 closed trades. With 9 members, or one member at 29 trades, both PBO and DSR are `NOT COMPUTABLE`. A single selected-test replay never gets a DSR.
- **Limitation:** full-family DSR/PBO has only been exercised on generated daily vectors, not on a material 10-member market replay. **Full-family statistical validation is not claimed.**

### 3.6 03BC-06 sizing — **PARTIAL / DEFERRED (owner decision)**

Research sizing (`RiskGate`) uses exact rationals and floors. Independent knife-edge: equity exactly USD 1,200 at 0.25% risk and USD 3 distance gives 0.01 lot with planned loss equal to the budget. One ulp below is refused. Above, the lot never rounds up. The engine's `size_position` still uses `floor(x/step + 1e-9)`. At equity 300×(1−1e-10) with 1% risk it sizes 0.01 lot with a USD 3.0000 loss against a USD 2.9999999997 budget, which is 3×10⁻¹⁰ over. Duplication of the sizing math versus CLAUDE.md's "single source of truth" persists. The engine is a protected path, so consolidation is an owner and 02A decision. Residual: **LOW**.

### 3.7 03BC-07 statistical protocol consistency — **CLOSED**

The config, code and protocol text agree on √365 calendar-day annualization, seed 0, 2,000 draws, 5-day circular blocks and 8 PBO blocks. Acceptance thresholds are unchanged from v1: expectancy >0, PF ≥1.30, ≥300 trades, Sharpe ≥1.0, DD ≤15%, DSR ≥0.95, lower bound >0, stress >0, leakage 0. `SHA256SUMS` verifies `38b02609…`, `6e53e75e…` and `5dadd602…`.

### 3.8 03BC-08/09 documented design limitations — **CLOSED as documented (DEFERRED to portfolio replay)**

The protocol states that standalone research omits the 1% daily and 3% weekly lockouts, that portfolio qualification needs an explicit portfolio replay, and that exact-close availability and executable bid/ask with transport latency must be evaluated before transfer to realtime.

### 3.9 03BC-10 holdout contamination disclosure — **CLOSED (disclosure)**

The protocol designates 2025-01-01 → 2026-12-01 as **confirmatory only**. It discloses that a March 2026 partition was processed before S01–S05 were specified. The deciding test is a **prospective** twelve-UTC-month registration beginning after approval, signed manifests, collection qualification and explicit authorization. It allows one terminal decision and no tuning, backfill or extension. The protocol is frozen with the hash above. No forward period has been opened. No holdout data was accessed in this audit.

## 4. Track B — owner small-capital directive

Verified textually in the frozen protocol (`XAUUSD_PHASE04_PROTOCOL_REFREEZE.md`, SHA-256 `6e53e75e…`):

| Requirement | Present |
|---|---|
| USD 100 initial equity | Yes |
| Risk 0.5%, 1%, 2%, 3%, 5%, 7% | Yes |
| Fixed fractional vs equity-based adaptive | Yes |
| Compounding, minimum lot, spread, commission, slippage, margin, stop-out | Yes |
| Max drawdown, risk of ruin, losing streak, P(lose 50%), P(growth) | Yes |
| Monte Carlo and stress only after qualification and authorization | Yes |
| Win rate >60% and positive expectancy, thresholds intact | Yes |
| No live risk approval | Yes ("These scenarios confer no live risk approval") |

No simulation was executed. One arithmetic fact under rulebook §3.2 belongs on record. With the 0.01 minimum lot, the loss at the stop equals the stop distance in USD, plus costs. At USD 100, a 0.5% / 1% / 2% / 3% / 5% / 7% budget therefore allows stop distances of at most about USD 0.50 / 1.00 / 2.00 / 3.00 / 5.00 / 7.00 before costs. The engineering fixtures use a USD 3 stop distance, which is feasible only at the 3%+ scenarios. Many setups will be **unreachable** at the low-risk scenarios. That is a sizing fact to report in Phase 04 outputs, not something to hide or work around. The engineering accounts in code remain USD 10,000.

## 5. Mutation evidence (research delta)

`scripts/coordinated_delta_iqa/mutate_delta.py --group research` applies 18 single-substitution mutants to a private copy of `98950e3`. Each mutant runs both the implementer's focused suites (`test_phase_03bc_completion.py`, `test_phase_03bc_stop_remediation.py`, `test_phase_03c_walk_forward.py`) and the independent delta suite (without the slow dense fixtures). Results are in `evidence/mutation_research.json`.

| Mutant | Implementer focused suites | Independent (initial pass) | Independent (final, fast) | Independent `--dense` |
|---|---|---|---|---|
| S01 03B gap fill at SL instead of executable open | KILLED | KILLED | KILLED | n/a |
| S02 03B late open quote never captured | KILLED | KILLED | KILLED | n/a |
| S03 03B target credited on unverified (late) bar | SURVIVED | KILLED | KILLED | n/a |
| S04 03C M1 gap fill at SL | KILLED | SURVIVED | KILLED | n/a |
| S05 03C M1 target credited on late bar | SURVIVED | SURVIVED | KILLED | n/a |
| S06 03C M1 late open not captured | KILLED | KILLED | KILLED | n/a |
| S07 floor 30 -> 31 (>= becomes >) | KILLED | SURVIVED | SURVIVED | KILLED |
| S08 floor removed | KILLED | SURVIVED | SURVIVED | KILLED |
| S09 fold-8 discard widened to any pre-cut candle | SURVIVED | KILLED | KILLED | n/a |
| S10 synthetic content check removed | KILLED | KILLED | KILLED | n/a |
| S11 news fixture identity not enforced | KILLED | KILLED | KILLED | n/a |
| S12 news known before publication (lookahead) | KILLED | KILLED | KILLED | n/a |
| S13 frozen family check removed | KILLED | KILLED | KILLED | n/a |
| S14 tie-break descending ID | KILLED | KILLED | KILLED | n/a |
| S15 open position voids training score (03BC-02 regression) | KILLED | SURVIVED | SURVIVED | KILLED |
| S16 bootstrap seed not consumed | SURVIVED | SURVIVED | KILLED | n/a |
| S17 duplicate identity check removed | KILLED | SURVIVED | KILLED | n/a |
| S18 holdout gate on rows removed | KILLED | KILLED | KILLED | n/a |

**Totals.** Implementer 14/18. Independent initial pass 11/18. The suite was then strengthened, adding tests for S04, S05, S16 and S17. Independent final: fast 15/18, and with `--dense` 18/18. Union: **18/18**.

- The implementer's focused suites miss **S03** (03B late TP credited), **S05** (03C M1 late TP credited), **S09** (fold-8 discard widened) and **S16** (bootstrap seed not consumed). The independent suite kills all four. This is DQA-R-02 (LOW): adopt the independent suite into CI.
- S07, S08 and S15 (selection floor and censored-tail regression) are killed only by the dense fixtures, which take about 2–6 min each. The implementer suites kill them too.
- No mutant was equivalent and none errored.

## 6. Independent test totals (research)

| Suite | Pin | Result |
|---|---|---|
| Implementer regression `tests/` | `7888e6d` | 550 passed, 3 xfailed |
| Implementer regression `tests/` | `98950e3` | 1,187 passed, 3 xfailed |
| Archived 03BC suite, `--runxfail` | `7888e6d`, `98950e3`, `12db284` | 128 passed, 13 failed (each) |
| Archived 03BC suite, strict | same | 122 passed, 1 xfailed, 18 failed (6 strict XPASS = findings fixed) |
| Independent delta suite | `7888e6d`, `98950e3` | 32 passed, 4 skipped (dense, opt-in), 5 strict xfailed (DQA-R-01 ×4, tick limitation ×1) |
| Independent dense fixtures (`--dense`) | `98950e3` | 4 passed |
| Registry reproduction (3 hash seeds) | `98950e3` | identical, `5dadd602…` |
| Engine parity | `98950e3` | 9 cases, 420 trades, 30,000 bars |

## 7. Verdicts (Track A/B)

- **Research engineering: PASS WITH LIMITATIONS.** Limitations: DQA-R-01 sibling optimistic stop paths (MEDIUM), the tick late-breach limitation, full-family DSR/PBO not exercised on a market replay, sizing duplication (LOW), real news/calendar absent.
- **Synthetic research eligibility: ELIGIBLE WITH LIMITATIONS**, within quarantine. Synthetic inputs contain no late or missing opening quotes, so DQA-R-01 does not alter synthetic results. Results remain software-correctness evidence only.
- **Phase 04 historical readiness: NO-GO.** Blockers: DQA-R-01 and the tick late-breach limitation, qualified data and its provenance loader, historical calendar and news, a material 10-member DSR/PBO run, protocol approval and explicit authorization.

## 8. Minimum next actions

1. Engineering: apply the stop to any complete, valid bar that shows a breach regardless of opening-quote state. Fill at SL, or at the executable open when gapped, minus slippage. Resolve the tick late-breach path, for example by treating a late tick beyond SL as a stop at its price or worse. Turn the five strict xfails into passing regression.
2. Before Phase 04: provenance-bound loader for qualified data, a real point-in-time calendar with §7 windows, and a 10-member market replay exercising DSR/PBO end-to-end.
3. Owner decision on consolidating sizing (03BC-06).
4. Adopt `scripts/coordinated_delta_iqa/research` into CI, as was done for earlier independent suites.
