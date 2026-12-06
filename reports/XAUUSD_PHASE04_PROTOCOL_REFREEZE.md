# Phase 04 protocol v2.0.0

Status: frozen synthetic engineering candidate for independent review. Phase 04 execution awaits data qualification, protocol approval and specific authorization.

## Selection and window boundaries

Use the original eight UTC folds with twelve months of training, three months of rolling test, one day of embargo on each side and seven days of feature-only test warmup. Start each attempt flat. Score trades closed strictly before the exclusive scoring-window end. Record pending and open exposure at the cut as right censored. Retain earlier closed outcomes and leave the open trade outside expectancy. Consume no post-cut price to settle it. A pre-holdout candle published at the fold 8 boundary is excluded. Execution of the historical holdout remains blocked.

The trial family has ten members, S01 through S05 independently at M5 and M15 with the frozen strategy configuration and tick execution parameters. Synthetic account equity is USD 10,000 for compatibility with engineering fixtures. Ranking requires at least 30 closed training trades per candidate and uses mean net USD per closed trade with ascending ID as the tie-break. Thirty is a prespecified stability screen against single-trade ranking and aligns with the minimum count in the DSR implementation. Dependence and unequal trading opportunities can still make rankings unstable. Report every attempt and censor count.

## Statistics and acceptance

Use consecutive UTC calendar-day marked equity changes for qualification, including zero-change days, with zero reference return and annualization by √365. Freeze bootstrap seed 0, 2,000 draws and circular five-day blocks. For the trade expectancy lower bound, resample aligned day clusters with their completed-trade sums and counts and take the ratio in each draw. This paired expectancy calculation remains a Phase 04 gate. The implemented synthetic diagnostics use daily realized-balance returns, with a separately labelled mean return interval, and cannot satisfy a marked-equity or trade expectancy requirement.

Require positive net expectancy, profit factor ≥1.30, at least 300 closed rolling OOS trades, daily annualized Sharpe ≥1.0, maximum drawdown ≤15%, DSR ≥0.95 with the full ten-trial family, positive lower 95% expectancy bound, positive expectancy at 1.5× costs under re-simulation and zero leakage violations. Retain the previous proposed breadth screens of positive net expectancy in six of eight folds and at most half of positive fold P&L from one fold. Report eight-block aligned CSCV PBO as a diagnostic. Partition consecutive days into contiguous blocks whose lengths differ by at most one day, retaining every day. The CSCV objective is mean return and differs from the fold ranking by mean USD per trade. Insufficient data, missing trials and undefined estimates preclude qualification. No cutoff was fit to observed returns.

Standalone research omits portfolio daily and weekly loss lockouts. Any portfolio qualification requires an explicit portfolio replay with the existing 1% daily and 3% weekly loss gates. Strategy decisions require the existing exact-close availability convention. Entry prices must be evaluated separately against executable bid/ask and transport latency before transfer to realtime.

## Confirmatory and prospective evidence

The 2025-01-01 through 2026-12-01 historical interval is confirmatory only. Independent QA documented processing of a March 2026 partition before S01–S05 were specified. A prospective test begins at the first full UTC calendar month after independent approval, signed source and data manifests, synchronized collection qualification and explicit authorization are all recorded. Register the exact start, duration of twelve full UTC months, engine and protocol hashes, evaluation cadence and quarantine before observing the first result. Make one terminal decision using the frozen criteria and the prespecified sample floor. Operational anomalies may trigger a safety stop. They may not trigger rule tuning, backfill of outcomes or extensions of the same evaluation. Any later strategy change requires a fresh prospective registration. A sparse or interrupted run is inconclusive. No forward period was opened.

## Owner research directive

Preserve initial equity USD 100 and per-trade risk scenarios 0.5%, 1%, 2%, 3%, 5% and 7%. Compare fixed fractional and equity-based adaptive risk and model compounding, minimum lot, spread, commission, slippage, margin and stop-out. Measure maximum drawdown, risk of ruin, losing streak, probability of losing 50% of capital and probability of capital growth. Monte Carlo and stress testing require prior qualification and authorization. Target win rate above 60% and positive expectancy with all acceptance thresholds intact. Compare capital-loss and growth trade-offs alongside profit. These scenarios confer no live risk approval.

## Reproduction

The source reference recorded in the registry is the research implementation commit. Each run also records a hash of the actual research source tree, normalized generated inputs, recipes, news policy and fixture. Recreate the registry using the exact source reference below.

```sh
python -m xauusd.research.phase03c.walk_forward_registry \
  --source-sha 136a66fb5dce9039e60f55f74d87115590dfccd6 \
  --output /tmp/walk-forward-registry.v2.json
cmp /tmp/walk-forward-registry.v2.json reports/phase04_refreeze/walk-forward-registry.v2.json
sha256sum -c reports/phase04_refreeze/SHA256SUMS
```

The prior registry and associated evidence remain at the 03C and independent 03BC audit pins.
