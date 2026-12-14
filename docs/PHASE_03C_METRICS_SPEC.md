# Phase 03C metrics specification

All trade statistics use closed trades and net USD after modeled costs. An unfinished trade contributes to marked equity and exposure through the last observation. It contributes no closed PnL or count.

| Metric | Definition |
|---|---|
| Gross and net PnL | Executable gross is signed price change using the quoted entry side and raw exit price before slippage and commission, times units. Net subtracts slippage and commission. Midpoint gross, when identifiable, equals net plus modeled spread, slippage and commission. For quote-triggered targets the exit midpoint is inferred at the limit using the observed half-spread. |
| Win rate and average win/loss | Positive net trades divided by closed count. Averages condition on strictly positive and strictly negative net trades. Flat trades count in win rate. Average loss is signed. |
| Expectancy | Arithmetic mean of net USD or the arithmetic mean of net USD divided by each trade's positive planned dollar risk. |
| Profit factor | Positive net sum divided by absolute negative net sum. All-loss is zero. No negative trades and at least one positive trade is flagged UNBOUNDED. No nonzero trade outcomes gives UNDEFINED. Both flags serialize the numeric value as null. |
| Daily returns and ratios | Consecutive calendar-day UTC equity marks at a consistent instant, including initial equity. Returns are current divided by previous equity minus one. The previous equity must be positive. Sharpe uses sample standard deviation, Sortino uses the root mean square of negative-part returns over all days. Both use zero hurdle and multiply by square root of the configured annual observation count, 365 by default. |
| Drawdown | Maximum of one minus daily equity over its high-water mark, including the initial anchor. Duration is elapsed calendar days from the peak to recovery or censoring at the last mark. No underwater interval gives zero days. Intraday drawdown can be larger. |
| MAE and MFE | Minimum and maximum signed, side-correct liquidation price displacement in USD relative to filled entry before exit costs, initialized at zero. Tick values use observed quotes including the trigger. M1 extrema bound the excursions and can include price action after an intraminute exit. |
| Exposure and duration | Union of observed open intervals divided by the elapsed wall-clock horizon, including closed market time. Trade duration is elapsed seconds from entry to exit observation. |
| Consecutive losses | Longest sequence of strictly negative net trades in exit order. A zero or positive trade ends the streak. |
| Costs and breakdown | Sum quoted spread contribution, slippage and commission separately. Intraminute M1 touch spread is unknown, so aggregate spread and midpoint gross are undefined when such trades are present. Report trade metrics by strategy, signal timeframe, regime, entry session and direction. |

Empty trade sets have zero count and additive totals and null conditional statistics. Zero variance or downside deviation gives an undefined ratio. A daily series that contains an undefined return has undefined ratios. Use the separate profit-factor status when mapping all-win samples to acceptance. A flat cash-only account can have zero drawdown and undefined Sharpe and Sortino. Last-observation valuation and overnight gaps limit marked equity precision. The registry uses marks immediately before events at each UTC midnight.

Independent test oracles use rational arithmetic for PnL, expectancy, profit factor and variance, a hand-constructed peak/trough trajectory, an interval-union example and an independent error-function calculation for DSR.

The registry labels `max_drawdown` as `DAILY_UTC` and reports
`observed_intraday_drawdown` separately. The intraday measure resets its high
water mark each UTC day and uses account valuations after each replay event.
Its coverage depends on the observed quotes and M1 marks. It is a sampled
measure with no inference about unobserved intraminute equity.
