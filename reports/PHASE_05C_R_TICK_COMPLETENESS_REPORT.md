# Phase 05C-R tick completeness

**Verdict: unverified.** MT5 stubs establish collector behavior under the
modeled API contract. The candidate collects broker-terminal event history for
audit and retains coverage uncertainty.

| Classification | Recorded meaning |
| --- | --- |
| `SNAPSHOT` | One latest quote per poll in the existing diagnostic path. Intermediate events may be missed |
| `BATCH_UNVERIFIED` | A closed diagnostic M1 passed local gates. API success proves only which rows were returned |
| `RECOVERED_UNVERIFIED` | Affected by startup recovery or reconnect backfill. Excluded from diagnostic publication |
| `SCHEDULED_CLOSURE` | An empty minute falls fully within an explicitly supplied broker closure |
| `DEGRADED` | Local evidence is ambiguous or invalid. See `quality` for individual reasons, including partial, late, gapped, or inconsistent overlap |
| `FAULT` | Capture status with cause and attempted interval, if known. The cursor remains at the last committed result |
| `RECONNECT` | Capture status marks an unverified recovery interval. Old ticks remain available for private audit |

The collector keys the full normalized MT5 record and timestamps in epoch
milliseconds. It preserves different records at the same timestamp. For
byte-equivalent field values without a provider event ID, the largest count in
a complete returned window is a reproducible observed multiplicity. Summing
overlaps could manufacture duplicates. Taking a set could erase distinct
observed multiplicity. Any repeated identical row is ambiguous, and same-time
conflicting prices have unverified ordering. Deterministic field ordering
serves diagnostic replay only.

Page saturation, a future or pre-request timestamp, invalid quote and wall
clock discontinuity fail the batch. Short replies and quiet periods can hide
omissions. A returned row beyond the request's exclusive end is a pagination
witness under the ordered MT5 contract. It does not establish broker-side
delivery. An unexplained quiet market can look the same as missing history.
Evidence discovered after the normal overlap requires a separate audit.
Recovery can stall permanently if the terminal cannot return a safe page or
has lost the relevant history.

## Time and latency evidence

| Field or measure | Meaning |
| --- | --- |
| Market event time | MT5 tick `time_msc`, cross-checked against `time` |
| Retrieval timestamp | UTC timestamp when the page returns through the guarded SDK call |
| First receipt time | Earliest committed observation of the tick fingerprint. Overlap retains the original time |
| Candle availability | UTC decision time after its input receipts. SQLite makes it readable on commit |
| Observation delay | First receipt minus market event time. Includes provider and host clock error, polling cadence and any recovery age |
| Retrieval duration | Monotonic elapsed interval around a guarded SDK call, per accepted page |
| Processing duration | Monotonic time from accepted page assembly completion through commit, logged for successful batches |
| Freshness | Current observation clock minus the latest stored event time. Cursor age is a separate retrieval-progress measure |

No live timing measurements were collected. Broker-native bid OHLC agreement
is a same-provider check and can hold despite missing ticks that do not change
OHLC. Native chart prices can use a different convention. MT5 BID chart
mode and exactly aligned M1 openings are required. Native ask candles are
outside this comparison. Timestamp and session claims for a broker require
owner evidence for its specific server and instrument.
