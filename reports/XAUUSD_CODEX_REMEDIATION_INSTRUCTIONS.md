# Prioritized remediation instructions for Codex (from consolidated IQA, 7 December 2026)

Scope is deliberately narrow. Do not add features, re-architect, or touch paths outside each item. Keep every
existing fail-closed behaviour, the frozen USD 100 owner directive, the 150 ms collector deadline and the
conservative rule that a stop wins when both barriers are touched. Publish exact SHAs and hosted runs. Do not merge
into main.

## C1 — CR-IQA-01 stop breach after consecutive non-timely opens (MEDIUM, blocks Phase 04)

**Files:** `xauusd/research/replay.py` (`Execution.on_candle`, `on_quote`) and
`xauusd/research/phase03c/execution.py` (`Replay.feed_minute`). No other source files.

**Defect.** After a valid, complete, calendar-admissible bar whose opening quote is missing or mismatched and whose
range does not reach the stop, coverage is not advanced. A following bar that also lacks a timely open is then
skipped, even if its range breaches the stop. The position is later closed by `DATA_GAP` at a recovered price.

**Required behaviour.**
- Track stop-evidence coverage separately from target/ordinary coverage, for example `stop_covered_until` alongside
  `covered_until`.
- A valid, complete, calendar-admissible, timely-available bar that is contiguous with stop coverage must always be
  evaluated for a stop breach, whatever the state of its opening quote.
- If it does not breach, advance only stop coverage.
- Target credit and ordinary coverage still require a matching timely open, unchanged.
- Model the stop exit exactly as now: SL, or the worse side open if the bar opened through SL, plus slippage, and
  record it at bar availability.
- If stop coverage itself breaks (an invalid, incomplete or late bar, or a calendar overlap), keep the existing
  `DATA_GAP` and censoring behaviour.

**Acceptance.**
- Copy `scripts/consolidated_release_iqa/test_dqa_r01_consecutive.py` into the promoted research suite without
  editing its assertions. All 6 cases must pass, booking ≥ planned loss.
- Add the symmetric short-side case.
- Add a three-bar chain: none / none / breach.
- Add a case where the gap bar is invalid or late. It must still produce `DATA_GAP` and must not be evaluated.
- All existing research tests must still pass: 550 / 3 inherited xfails, plus the independent suite and dense tests.
- Add a mutant that removes the stop-coverage advance. It must be killed.
- Regenerate the synthetic registry only if outputs change. If so, publish the hash delta and the reason.
- Carry the identical blobs into a refreshed integrated candidate with hosted exact-SHA CI.

## C2 — GOV-IQA-01 divergent master log on implementation branches (MEDIUM, merge blocker)

On `codex/phase-02b-low-storage-remediation` and `codex/phase-02b-google-drive-oauth`:
1. Restore `XAUUSD_MASTER_PROJECT_LOG.md` byte-for-byte to the canonical main version.
2. Put the log back on the workflow's protected-path list, compared against the canonical main SHA rather than
   `00f5b01`.

Implementation branches must not carry log edits. Log updates go only through owner/QA documentation commits.

## C3 — Adopt independent suites (LOW, recommended before native use)

- **OAuth workflow:** run `scripts/consolidated_release_iqa/test_oauth_iqa.py` and `mutate_oauth.py` in a Linux
  job. Union kills must stay ≥ 22/24.
- **Low-storage workflow:** run `scripts/low_storage_reverify` (non-sweep in core; sweeps as separate jobs).
- **Realtime workflow:** add `scripts/consolidated_release_iqa/test_rt_dqa01_provider.py`.
- Optionally, OA-IQA-02: a distinct `TOKEN_ENDPOINT_UNAVAILABLE_RETRY` message for transport failures during
  refresh. This must not change the saved state.

## C4 — RQ-01 preregistration for USD 100 research (protocol text only; no execution)

Amend the Phase 04 small-capital research plan:
1. `undersized_policy = "skip"` for every scenario. Forbid `min`.
2. Per scenario (0.5, 1, 2, 3, 5, 7%; fixed vs adaptive), report: signals, executed trades, **skip rate**, realized
   risk percentages (median and maximum), and stop-out events.
3. A scenario with too few executed trades to meet the existing minimum-trade floor is reported as
   **NOT EVALUABLE**, not as a loss or a win.
4. Monte Carlo, risk of ruin, longest losing streak and P(equity ≤ 50%) are computed only on executed-trade
   sequences from qualified out-of-sample data. Preregister method, seed and path count now.
5. State explicitly that 5–7% are research scenarios only.

Do not run anything until Phase 04 is authorized.

## C5 — Calendar/news qualification input (needed for Phase 04)

Propose one historical high-impact calendar source with licence terms, UTC handling and FOMC 30/60 windows
(TRADING_PLAN §7), plus a validation plan against a sample of known release times. Documentation only until the
owner approves the source.

## C6 — Optional: LS-IQA-01 engineering follow-up

Only if the owner wants engineering help with backup:
- a verifier-held signing key (asymmetric preferred);
- account identity in one canonical namespace;
- a destination allowlist;
- a `restore_run_id` expiry.

Otherwise leave it as native gate N6.

## Not requested

- No OAuth redesign.
- No new collector cycle without native evidence.
- No new HDR2 cycle.
- No changes to the engine, sizing or the TRADING_PLAN.
