# Phase 05C-R4 workload qualification

## Measured SQLite workloads

The unchanged R3 qualification script ran 600 virtual one-second polls through
the real SQLite journal. Four slots yielded 600 arrivals, 1,440 recovery attempts,
180 active, zero deferred and 420 exhausted. Maximum first retry age was 62 s,
with zero overdue first retries. The workload performs SQLite operations and
advances scheduled time by one second per poll. The measured elapsed runtime
was below one second. The R4 600-poll collector test also advanced a deterministic
clock by 130 ms per recovery SDK reply and 30 ms per commit and checked that
first attempts stayed current, the active queue stayed at or below 200, and
at least 400 intervals exhausted. No terminal was used.

The storage probe repeated 1,800 polls at zero and four synthetic distinct ticks
per second. Main DB growth was 1,101.37 bytes/poll empty and 13,808.07 bytes/poll
with ticks. The incremental slope was 3,176.68 bytes per distinct arriving tick,
including overlap and recovery amplification. WAL at the final observation
was 4,165,352 and 4,177,712 bytes respectively. Linear 30-day projections at
1 Hz are 2.85 GB and 35.79 GB. Those sizes were not produced by either run.

## Spawned SDK and SQLite at real elapsed cadence

Each scenario starts with 400 artificially aged intervals. First-retry age
therefore includes the seed age. Arrivals and outcomes below are normalized
by actual elapsed wall time. The SDK is a spawned process, and commit delays
are injected after real SQLite writes. Twelve seconds is a bounded burst
measurement with no assertions about provider throughput or durable
steady-state performance.

| Scenario | Arrivals/s | Outcomes/s | Median first retry age (s) | Active / deferred / exhausted | Budget deferrals | SDK timeouts / restarts | Capture commits / max gap (s) | DB growth (bytes) |
| --- | ---: | ---: | ---: | --- | ---: | --- | --- | ---: |
| fast | 1.00 | 3.98 | 605.2 | 412 / 0 / 0 | 0 | 0 / 0 | 12 / 1.015 | 12288 |
| 120ms | 0.99 | 2.98 | 623.8 | 412 / 0 / 0 | 12 | 0 / 0 | 12 / 1.002 | 8192 |
| 130ms | 1.00 | 2.99 | 636.0 | 412 / 0 / 0 | 12 | 0 / 0 | 12 / 1.001 | 8192 |
| 140ms | 1.00 | 2.99 | 588.2 | 412 / 0 / 0 | 12 | 0 / 0 | 12 / 1.001 | 8192 |
| variable | 1.00 | 3.98 | 594.3 | 412 / 0 / 0 | 0 | 0 / 0 | 12 / 1.001 | 12288 |
| slow | 0.33 | 0.33 | 626.7 | 404 / 0 / 0 | 0 | 4 / 3 | 4 / 4.591 | 4096 |
| blocked | 0.33 | 0.33 | 638.9 | 404 / 0 / 0 | 0 | 4 / 3 | 4 / 4.590 | 4096 |
| transient_crash | 1.00 | 3.73 | 632.8 | 412 / 0 / 0 | 0 | 0 / 1 | 12 / 1.361 | 12288 |

Every run ended by the measurement timer. Slow and blocked recovery stalled
capture during backoff and rolling exhaustion. Variable read/commit latency
used reads of 10, 120, 140 and 80 ms and added commit delays of 2, 30, 45 and
12 ms. Synthetic clock faults stopped admission with a durable clock latch.
Simulated free-space and journal-size limits stopped the collector before
the first connection, with the respective storage reason.

At 120–140 ms with 30 ms added commit latency, the measured burst admitted
three requests per poll. Three attempts are required for a persistently
unverified interval. At that service rate, one new interval per poll consumes
essentially all service capacity and leaves no durable margin to drain bursts.
Fast reads admitted four requests per poll. For sustained overload, active
work remains capped at 1,024, deferred work stays on disk, and the collector
reports degradation until work drains or storage admission stops it. Capture
runs before recovery each cycle. Synchronous slow writes and transport
failures can delay the next capture. The default workload is unqualified on
the target host.

## Thirty-day synthetic projections

The original eight-scenario model ran unchanged. It uses abstract slots and
assumes 1 Hz, with no SDK or SQLite calls.

| Scenario | Arrivals/s | Attempts/s | First retry mean/max (s) | Active | Deferred | Exhausted | Interrupted polls / model restarts |
| --- | ---: | ---: | --- | ---: | ---: | ---: | --- |
| normal | 1.000 | 3.000 | 62.00 / 62.00 | 180 | 0 | 2,591,820 | 0 / 0 |
| persistent_omissions | 1.000 | 3.000 | 62.00 / 62.00 | 180 | 0 | 2,591,820 | 0 / 0 |
| empty | 1.000 | 3.000 | 62.00 / 62.00 | 180 | 0 | 2,591,820 | 0 / 0 |
| clock_anomalies | 0.999 | 2.998 | 62.04 / 122.00 | 180 | 0 | 2,590,020 | 1,800 / 0 |
| reconnect_storms | 0.997 | 2.992 | 62.06 / 72.00 | 180 | 0 | 2,584,620 | 7,200 / 720 |
| slow_sdk | 1.000 | 1.000 | 862881.16 / 1727648.00 | 1,024 | 1,727,646 | 863,330 | 0 / 0 |
| blocked_sdk | 0.001 | 0.004 | 62.00 / 62.00 | 180 | 0 | 3,419 | 2,588,401 / 3 |
| overload | 4.000 | 1.000 | 1187014.28 / 2375913.50 | 1,024 | 9,503,646 | 863,330 | 0 / 0 |

The original model's blocked-worker scenario assumes permanent exhaustion.
R4 uses a rolling window, so its blocked/restart results must be read from the
bounded worker measurements and restart tests. The original overload scenario
projects 9,503,646 deferred intervals at four arrivals/s and one service
attempt/s. That is a projection of service imbalance, not measured collector
storage or a proposed operating point.
