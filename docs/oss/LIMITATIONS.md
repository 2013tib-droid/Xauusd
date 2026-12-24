# What QuantLab results can establish

[Overview](../../README.md) · [Architecture](ARCHITECTURE.md)

**No qualified strategy. Profitability unknown.** The [Master Log](../../XAUUSD_MASTER_PROJECT_LOG.md)
and [blocker matrix](../../reports/XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md) govern readiness.
Provider qualification remains blocked, Phase 04 is unauthorized and the historical
pilot remains NO-GO. Synthetic checks do not establish Windows readiness, backup
recovery, or permission to use real data.

## Three different decisions

| Decision | Evidence and limits |
| --- | --- |
| Does a simulation pass the CLI screen? | [CLI metrics](../../xauusd/metrics.py) reject fewer than 200 trades and expectancy at or below 0.15R. There is no 12-month alternative to the trade count. |
| Does it meet the M15 plan? | [Section 8](../TRADING_PLAN.md) requires each strategy separately to cover at least 200 trades or 12 months of M15 data, profit factor ≥1.3, maximum drawdown ≤15% and expectancy **strictly above** 0.15R. |
| Does it meet formal research requirements? | [Phase 03C v2](../../configs/phase_03c.v2.json) requires at least 300 trades, profit factor ≥1.3, Sharpe ≥1, drawdown ≤15%, deflated Sharpe ratio ≥0.95, zero leakage and positive expectancy, lower expectancy bound and stressed expectancy. Formal qualification remains blocked even if numerical checks pass. |

The plan then requires a fully journaled demo stage (minimum one month / 30 trades),
results within 30% of the backtest and checklist adherence ≥90%. Only with separate
authorization can the 30-trade live stage at 0.25% precede full 1% risk. Step back
one stage on failure. Neither a verdict nor this sequence grants permission.

Phase 03C independently caps trade and aggregate risk at 0.25%, with one position,
1% daily and 3% weekly limits. The USD 100 study’s >60% win-rate target does
not replace any acceptance threshold. For example, 65 wins of 0.5R and 35 losses
of 1R yield −2.5R before costs. See the [methodology review](../../reports/XAUUSD_Q23_READINESS_20261212.md).

## Data and execution boundaries

- Keep the holdout sealed. Diagnostics can read an entire file before filtering.
  A date cutoff cannot isolate a mixed file. Development checks need physically
  separate inputs, an established time zone and explicit authorization.
  See [Phase 04 readiness](../../reports/XAUUSD_Q10_PHASE04_READINESS.md).
- OHLC bars omit the path between prices. Fixed spread and modeled fills cannot
  reproduce every gap or broker cost. Verify contract size, lot increments,
  commission, slippage, margin and stop-out before drawing affordability conclusions.
  Unknown costs cannot be assumed zero. See [engine limitations](../../reports/PHASE_02A_KNOWN_LIMITATIONS.md).
- The [binding rules](../../CLAUDE.md) require flat positions from 15 minutes
  before through 15 minutes after high-impact releases, extended to 30 minutes
  before and 60 minutes after FOMC. A break-even stop still leaves a position open.
  An unknown calendar cannot establish clearance.
- Master Log §9 reserves Monte Carlo and stress work until data and strategy
  validation and applicable authorization. Engine changes, historical execution,
  pilots and live trading each require separate approval. No actionable signals,
  merge, data release or licensing decision follows from these documents.
