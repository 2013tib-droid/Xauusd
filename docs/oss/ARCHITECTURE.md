# How QuantLab processes a research question

[Overview](../../README.md) · [Evidence and limits](LIMITATIONS.md)

## From bars to simulated results

1. [The CLI](../../xauusd/run.py) selects a generated M15 series or loads M5/M15
   bars through [the data module](../../xauusd/data.py). The source time zone
   affects which bars fall inside a session. [CSV diagnostics](../../xauusd/cekdata.py)
   help investigate gaps and timestamps. They do not establish provider approval.
2. [Indicators](../../xauusd/indicators.py) shift higher-timeframe bias by one
   period before aligning it with entry bars. This keeps a still-forming higher
   bar out of the bias. The [strategy modules](../../xauusd/strategies/) evaluate
   range breakouts, trend pullbacks and liquidity sweeps. The CLI runs each
   selected strategy separately.
3. [The bar engine](../../xauusd/engine.py) processes a close-confirmed entry
   at the next open. It derives ask from bid plus configured spread and applies
   slippage. Its sizing function accounts for the loss budget and lot constraints.
   If both stop and target are reachable and their order is ambiguous, the stop
   takes priority.
4. Realized fills change balance. Marking an open position at its exit quote
   gives equity. [Metrics](../../xauusd/metrics.py) use the equity series for
   drawdown. The CLI can export trades and a JSON summary for comparison with
   [journal records](../../xauusd/forward.py).

## Other ways to review the rules

The [browser port](../../web/js/) implements the bar workflow in JavaScript.
A [Python fixture generator](../../web/tests/make_fixture.py) records reference
cases for the [parity check](../../web/tests/parity.mjs). Matching those cases
tests agreement within their coverage. It cannot establish market realism.

[The briefing CLI](../../xauusd/now.py) combines price history with supplied
macro and news context to render HTML. [Briefing calculations](../../xauusd/brief.py)
reuse the engine’s `size_position` function. A displayed setup has no authority
to trigger an order.

## Separate research and operational components

- [Phase 03C](../../xauusd/research/phase03c/) has its own execution, portfolio,
  walk-forward and statistical modules. The [protocol](../../xauusd/research/phase03c/protocol.py)
  separates numerical evaluation from formal qualification. Its gate rejects
  non-synthetic sources and holdout access.
- [Small-capital feasibility](../../xauusd/smallcap/kelayakan.py) examines whether
  position constraints fit the risk budget. This is a different question from
  whether a strategy earns a positive return.
- [Realtime components](../../xauusd/realtime/) include adapters, candle processing
  and eligibility checks. Native qualification has its own evidence requirements.
  A browser parity result cannot clear a collector or historical research gate.
