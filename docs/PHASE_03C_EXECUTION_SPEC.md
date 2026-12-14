# Phase 03C execution specification

Each S01–S05 × M5/M15 experiment has independent equity and state. The strategy stage calls the approved Phase 03B-IQA SignalEngine and preserves its features, parameters, candidate logic, late strategy-candle policy, and preflight gates. The execution stage recomputes the v1 bracket and position size from the executable quote, ATR snapshot, and current standalone equity. The original `xauusd.research.replay.Replay` provides the M5/M15 comparison.

## Availability and execution

- Supply events in UTC availability order. At equal availability, M1 closes precede strategy closes, which precede executable quotes. A feed-native sequence number orders tick ties at the same timestamp. Strict ordering rejects duplicates and reversals. The clock has advanced to signal publication when the same-timestamp quote executes.
- Entry uses the first fresh executable quote within the configured 60-second window and before a strategy session expires. Quotes with delayed arrival are logged and ignored. Known market closure, invalid quote, position reservation, no quote by expiry, spread, news, and lot/risk constraints have explicit outcomes. A position carried into a quote reserves capacity through processing of that quote.
- A long buys at ask plus entry slippage and evaluates exits on bid. A short sells at bid minus entry slippage and evaluates exits on ask. Targets fill at the limit. A stop, timeout, or gap exit at a quote applies adverse slippage. Commission is round trip per lot. The v1 configuration defaults to zero commission and slippage.
- Select **tick** when ordered quotes are available. The first quote crossing a bracket side closes the position. A gap beyond the configured cadence liquidates on the first fresh quote unless point-in-time known closure covers the interval. The deadline is measured from the fill and a timeout executes at the first eligible quote at or after that deadline.
- Select **M1** as the fallback for streams without ordered intraminute ticks. Entry and gap handling require an independently observed minute opening quote. Intraminute touches use complete M1 bid/ask bars at publication, with a matching opening quote, continuous coverage and no known closure overlap. A stop takes precedence when both levels are touched. The event records ambiguity and `TICK_ORDER_UNAVAILABLE`. A missing or invalid bar never supplies a bracket fill. Late M1 bars cannot establish coverage. At reopen the actual quote drives the stop, target or timeout if scheduled closure covered the gap. An unverified gap instead triggers a market exit with `EXECUTION_COVERAGE_MISSING`.
- Execution resolution is fixed per account. Mixed or partially ordered tick feeds require a future coverage contract before choosing a resolution. A quote establishes an executable side within the simulation model. Depth, queue priority, latency calibration, and partial fills are outside this phase.
- Finalization records unfinished positions and pending signals. M1 exit times are the observation times and carry minute-level uncertainty. A missing final quote can leave a position open through the end of the input.

Native sequence numbers must be nonnegative integers. An M1 minute accepts one
valid opening quote. A second valid quote for that opening timestamp is rejected
before it can change coverage or trigger a fill.
