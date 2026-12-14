# Phase 05C-R2 MT5 coverage model

`state.cursor_ms` is the exclusive endpoint of committed **scan progress**.
The normal collector requests half-open UTC intervals, overlaps 15 seconds and
advances the frontier by at most 30 seconds per poll. An accepted empty or short
reply can advance that frontier. Failed or invalid requests leave it at the
previous committed endpoint. A full page needs a sorted exclusive-end witness or
subdivision. Saturated seconds, page exhaustion and invalid observations reject
the whole attempt. Coverage writes, accepted observations, correction records
and any cursor update share the input transaction and its checkpoint comparison.

| Durable record | Interpretation |
| --- | --- |
| `coverage_reads` | Per-input accepted leaf range or rejected request range, receipt time for accepted replies, first and last observed event millisecond, and observed row count including multiplicity. |
| `OBSERVED_UNVERIFIED` | Some observations were returned. Observed extrema describe only the returned records. |
| `EMPTY_UNVERIFIED` | A successful reply returned no rows in the interval. Market activity and closure are unknown. |
| `INCOMPLETE` | A request was rejected. The reason records the failure. Saturation and page-budget exhaustion indicate suspected truncation. |
| `suspected_truncation` | Also set when a successful overlapping read lacks a prior observed fingerprint or has lower multiplicity. Provider revisions and omissions are indistinguishable here. |
| `coverage_intervals` | Every newly scanned interval and failed request range persists as `UNVERIFIED`. Ranges can overlap when failed requests overlap a scan. Recovery status tracks scheduling, including `EXHAUSTED`. |

Recovery chooses one eligible interval per collector poll in due-time,
start-time, end-time order. Its end must lie at or before the rolling-overlap
boundary. The first attempt is due 60 seconds after the scan decision, and
completed attempts are spaced by at least 60 seconds per interval. Three
recorded attempts exhaust the schedule. Each attempt uses at most 32
terminal calls, 2,048 records per call, and the monotonic attempt deadline.
The synchronous SDK call itself must return before the deadline can be acted
on. A killed process can retry an uncommitted attempt on restart. Duplicate
completed attempts with stale checkpoint or attempt identifiers cannot
commit. The append-only evidence grows with capture duration.

Recovery consumes no scan progress and seals no candles. It retains distinct
fingerprints and maximum observed multiplicity. Newly observed historical rows
are quarantined in the diagnostic journal. A correction can add quality
evidence and revise diagnostic values while the original published candle
stays immutable. Observations and candles remain unqualified and
execution-ineligible.

Legacy journals build the new coverage tables from committed inputs on first
writable open. Original projections stay intact. Explicit replay applies the
current projection rules to the recorded input prefix. Restart and reconnect
retain unresolved and exhausted intervals. Clock faults record the observed
fault time and leave the last accepted time in place.

MT5 offers no independent sequence, history coverage proof, completeness
cursor, or coverage attestation through this interface. A consistently omitted
middle or final tick may be invisible in every reply. Returned history can
change or age out. Empty success, repeated agreement, a boundary witness, and
native BID reconciliation cannot establish complete tick history. Scheduled
closure requires separately evidenced broker and symbol session intervals.
