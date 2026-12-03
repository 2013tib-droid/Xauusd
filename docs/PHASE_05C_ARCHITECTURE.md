# Phase 05C architecture decision record

## Context

The Phase 05A transport contract normalizes quote and connection events and provides synthetic historical warmup. Its MT5 adapter establishes a candidate instrument and polls the latest snapshot. Phase 05A's M1 accumulator and bid/ask aggregation provide reusable OHLC semantics. The execution v2 processor requires a synthetic instrument. Its journal, GET projections and the Phase 05B browser gate collectively depend on that synthetic-only contract. The dashboard validates v2 payloads and uses immutable history and a short authorization window for synthetic references.

## Decision

Add a quote observation pipeline with its own SQLite schema and an independent GET projection. Reuse the existing validated market event, bid/ask spread calculation, OHLC accumulator and aggregation. Keep the Phase 05A transport, historical warmup, verified calendars, execution v2 processor and existing API contracts at the supplied baseline. Giving live candidate events to the existing processor would mix the data-quality and execution responsibilities and require changing its synthetic gate.

```text
QuoteAdapter → Observation → validation and closed candles → Phase 05C SQLite
                                                                    ↓
                                      /api/market-data/v1/snapshot → Market data view

Synthetic fixture → Execution v2 journal → existing v2 API and dashboard views
```

- An adapter declares exact source identity, environment, timestamp unit and coverage. It provides only connect, observe and close. The MT5 adapter reads an existing terminal and requires the declared demo or real account mode and external Python trading disabled. A fixture exercises the same journal contract. Replay reads stored observations in receipt order without connecting to a provider.
- UTC receipt time controls availability and UTC market time selects a half-open bucket. Equal market timestamps retain distinct prices or sequences. Existing market event ordering breaks ties deterministically, with no inference of market order when the provider lacks a sequence. An exact retransmission leaves quote time unchanged. Conflicting sequence and price, older market-time ticks, future timestamps, receive clock regression, incorrect precision, stale quotes and invalid or excessive spreads fail closed on the current bucket. MT5 also compares wall-clock advance with monotonic elapsed time across polls.
- Default candidate thresholds are 5 seconds for quote age, 20 seconds for an inter-observation gap and USD 1.00 for spread. The thresholds are engineering defaults pending broker characterization. Long gaps reset collection. MT5 generates snapshots, so changes between polls can escape detection. Closures and outages are conservatively treated as gaps without a qualified session calendar.
- Exclude the first bucket after startup, reconnect, gap or reject. A valid quote in a later UTC minute seals the prior observed minute, provided continuous collection passed the gates. Heartbeats, wall time and shutdown cannot close a candle. M5 and M15 require all aligned component minutes. Each candle records the boundary observation's receipt time as its availability. The read API excludes candles whose availability is later than its observation clock. Published closes remain immutable.
- The journal atomically commits each input, outcome, deduplication key, closed candles and health revision. A failed write leaves the previous state intact. An optimistic revision check rejects concurrent appends by a stale collector. Restart retains committed identity, counters and time high-water marks, and discards all incomplete candle state. Replay checks recorded outcomes and publishes a new offline file after successful reconstruction.
- The same-origin dashboard links to the optional market data view when OpenAPI advertises the endpoint. It displays environment, capture or replay, freshness, connection, quality counters and sampled bid OHLC. The API exposes ask OHLC as well. All Phase 05C snapshots carry `qualified=false` and `execution_allowed=false`. No Phase 05C code constructs an order, publishes a trading signal, or produces a reference for execution v2.

## Consequences

The dashboard can inspect candidate prices while the live provider and its capture rights remain unresolved. Broker polling sacrifices tick completeness in exchange for a small Windows integration that can be exercised with read-only terminal stubs. Snapshot bars are diagnostic observations and can differ from the terminal's own bars. Append-only capture retains even repeated snapshots, so operators need a disk budget and a retention policy. This phase preserves historical qualification as blocked and leaves Phase 05B owner UAT pending and deferred.
