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

## Phase 05C-R batch auditing

The original snapshot path and dashboard retain their sampled semantics. An
independent CLI runs `MT5TickBatchAdapter` and writes a separate SQLite capture.
Keep the batch database separate from the Phase 05C dashboard database and the
execution database. The batch collector has no signal consumer, order API, or
execution reference output.

The collector requests all tick types using count-bounded `copy_ticks_from`.
Its scan cursor points to the exclusive end of the last committed scan window. Each
cycle re-reads 15 seconds and advances at most 30 seconds toward a target two
seconds behind the host clock. The request starts on a whole UTC second. The
result is sliced to a half-open interval in milliseconds. A saturated response
needs monotonically ordered timestamps and a row past the requested interval,
or the collector bisects the interval at a whole-second boundary. A saturated
second or exhausted call budget leaves the cursor in place. This approach
preserves an entire millisecond cohort at a boundary. A successful short page
still provides only a terminal observation. Broker history retention, silent
truncation below the count limit, reordering, and provider-side omissions are
qualification risks.

SQLite binds capture to the terminal account, broker server, exact instrument
specification and closure configuration. A transaction commits accepted page
inputs, tick observations, quality evidence, immutable closed candles,
corrections, unresolved coverage evidence and the scan cursor together. A checkpoint check rejects concurrent
updates. Restart resumes at the committed cursor and quarantines recovery
windows. Max observed multiplicity per full MT5 record is retained. An
identical row may represent separate events or repeated provider records.
Distinct records with equal timestamps survive and sort by their full field
tuple for deterministic diagnostics. Conflicting quotes at equal timestamps
prevent candle publication because provider order is unverified.

The collector excludes partial first minutes, sparse minutes with more than
20 seconds of silence, invalid spreads, recovered minutes, overlap conflicts,
late or delayed ticks and session-boundary minutes. It seals diagnostic M1 bars
after cursor progression reaches five seconds beyond close. A later overlap
observation cannot rewrite a sealed candle. Where a published candle exists,
the journal appends revised diagnostic OHLC to `corrections` and records the
quality issue separately. Conflicting same-millisecond quotes carry
`AMBIGUOUS_ORDER`. Per-side open or close values are null in corrections if the
endpoint has multiple possible prices. High and low remain observed extrema.
The full-field sort is a deterministic computation order. Coverage remains unqualified even when a diagnostic
candle passes its local gates.

MT5 epoch time selects the UTC bucket. Each completed page has its own retrieval
timestamp and monotonic SDK call duration. A tick retains its first observed
receipt even when found again in later pages. Candle availability is the
recorded decision time after all its input pages are received. The candle can
be read after the enclosing SQLite transaction commits. Replay consumes inputs
in journal order and uses recorded decision and receipt times. It never assigns
a historic market timestamp as availability.

Bid reconciliation is opt-in and compares closed UTC M1 candles against a
matching open timestamp on the same broker's BID chart. Other chart modes,
shifted timestamps and malformed bars are incomparable. Missing evidence is
recorded separately. A match is same-provider consistency evidence. Ask OHLC
uses the observed ask values and remains independently unvalidated.

## Phase 05C-R2 integrity controls

The scan cursor measures requested interval progression. The coverage journal
retains that request history and observed tick bounds independently, including
empty and incomplete reads. R2 used one historical retry per poll outside
the normal overlap. R3's operational control below supersedes that limit. Recovered ticks are diagnostic,
the original candle stays immutable, and even exhausted intervals remain
`UNVERIFIED`. See the [coverage model](../reports/PHASE_05C_R2_COVERAGE_MODEL.md).

UTC wall time supplies receipt and decision timestamps. A monotonic clock
measures read duration and bounds the total page attempt. Backward UTC steps,
monotonic regressions and excess divergence discard the affected attempt.
The collector checks continuity from poll and page entry through the final
decision, and on restart requires time at or after the last committed decision.

Batch replay builds and validates a sibling SQLite database before publishing
the final filename atomically. Use the batch CLI and consume completed
artifacts read-only. See the [durability report](../reports/PHASE_05C_R2_REPLAY_DURABILITY_REPORT.md).

## Phase 05C-R3 operational control

The tick-capture CLI owns SQLite state and invokes MT5 in an independently time-bounded read-only child. Durable clock anomalies suspend both scan publication and recovery until a fresh independent UTC attestation. See the [clock model](../reports/PHASE_05C_R3_CLOCK_TRUST_MODEL.md) and [worker containment](../reports/PHASE_05C_R3_WORKER_CONTAINMENT.md).

Recovery uses an active cap of 1,024 intervals. When slots fill, additional uncertainty becomes deferred and is promoted by oldest coverage end as active intervals exhaust. Both deferred and exhausted rows remain unverified. The operator can inspect `coverage_intervals` for scheduling states, `unverified_coverage_ranges` for the coalesced spatial union, and `coverage_reads` for per-observation provenance. The collector reserves the first recovery slot for eligible first retries, then uses oldest due ordering for remaining slots. Recovery is subject to the per-poll time and request budget. See the [workload qualification](../reports/PHASE_05C_R3_WORKLOAD_QUALIFICATION.md).
