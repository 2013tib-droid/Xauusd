# Phase 02B INT-CAL architecture

The adapter reads one immutable INT publication and one explicitly pinned calendar for the same provider, feed and instrument. The existing INT verifier checks the dataset version, quarantine namespace and output hashes. INT-CAL rechecks the exact M1 bytes it reads and validates ordered, unique and closed native M1 observations.

Calendar evidence must partition its effective UTC range into explicit open and closed spans. The adapter checks the calendar and its source bytes against their digests and validates the declared offset transitions against the exact IANA TZif rules. The evidence receipt must declare availability at or before the requested start.

The adapter accounts for every minute in the requested window. It rejects missing open minutes, observations in closed spans, and unaccounted time. UTC-aligned M5 and M15 buckets use observed bid OHLC within one open span. Each candle becomes available at the right edge of its bucket.

The handoff emits one chronological bid-only CSV stream and a digest-bound audit. The approved loaders and backtests consume the stream via their public entry points. Their state and trade settlement remain inside the engine. This candidate adds no shared hook and leaves existing call sites on their current behavior.

The v1 check loads the INT publication locally, holds the requested M1 sequence in memory, and checks timezone offsets at minute resolution over the calendar's effective window. Large-scale memory, wall time and early historical sub-minute timezone transitions are outside the tested envelope.
