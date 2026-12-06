# Integration dependencies and interface assessment

## Historical interfaces

- HDR2 captures and preserves provenance for later source adjudication. Validation must reconcile raw inventory, licensing, record counts, UTC and completeness before exposing an eligible dataset to any runner.
- INT binds the dataset identity and trusted digests in research quarantine and rejects gaps at the existing bridge. INT-CAL is a standalone scheduled-closure adapter. F03 and F05 must resolve closure plausibility and evidence timing before real adoption. F07 means a standalone CSV consumer can lose quarantine metadata.
- Phase 02A consumes execution candles and 03B consumes timed feature and execution inputs. Phase 03C requires explicit availability, outcome end, quote ordering and frozen strategy/execution hashes. It accepts generated data only. No approved end-to-end historical loader connects these contracts. Integrate only after demonstrating identity and quarantine propagation, calendar/availability preservation, and equivalent engine behavior in both runtimes.
- 03B portfolio risk and 03C standalone account isolation solve different problems. Validate a later portfolio adapter with shared exposures, loss limits and restart state before aggregating standalone strategies into a portfolio.

## Realtime interfaces

- 05A strict-v1 and latency-aware-v2 differ in publication timing, quote eligibility and API shape. Pin v2 explicitly for the synthetic 05B dashboard. Preserve v1 default behavior and test version/manifest mismatch and expired state.
- 05C sampled display and batch diagnostics are both present. They use different journals and coverage semantics. Treat them as separate interface contracts and avoid duplicating adapters or routing raw batch rows into execution. Batch output and replay hold diagnostic qualification flags. A future feed adapter and authority gate are absent at this pin.
- 05C R5.1 and 05B UAT-R1 diverge after `fc9645aec861b0593cba9b635df312f817e4d5a9`; both modify `web/quantlab/src/dashboard.ts`. A future integration must preserve 05C diagnostic display and UAT-01 cached-timezone behavior. Test both against synthetic journals, including stale/503, quarantine and eligibility boundaries.
- Operational configuration must bind terminal identity, exact source/symbol, UTC policy, journal location and retention. Keep browser timezone presentation separate from engine UTC and broker calendar. The inherited Windows runbook opens with an older checkout and sampled flow. The consolidated Windows procedure specifies the R5.1 batch pin and scope.

## Git and dependencies

Read-only `git rev-list --left-right --count main...candidate` and branch-side path intersections found zero shared changed paths from the applicable common ancestor between current main and each of INT-CAL, HDR2 readiness, 03B, 03C, 05A, 05B and 05C. This is path-level evidence. Contract regressions and topology checks still apply. Main is five commits ahead and INT-CAL one ahead relative to INT. The 03–05 branches share ancestor `41931c4adb58baa4f4113821d7865f4b6c14b573` with main. Their stack incorporates prior implementations. Integrate only the intended incremental lineage to avoid reintroducing overlapping history. 03C evidence head adds reports/evidence after its engineering pin, while 05A descends from the engineering pin.

`requirements-data.txt` is byte-identical across main and the checked data/research/realtime candidates where present. `requirements-realtime.txt` is byte-identical across 05A, 05B and 05C. There is no observed conflict in those pin files. JS lockfiles, Node 22 target, browser versions and optional Windows SDK/JForex combinations still need validation on the future integration and owner hosts. Keep MT5 isolated as an optional Windows dependency.

Missing integration coverage includes full-period calendar proof and scalable INT handoff, qualified data through an authorized runner, portfolio risk in combined replay, and combined dashboard UAT plus collector quarantine/diagnostic behavior. See [blockers](XAUUSD_REMAINING_BLOCKERS.md).
