# Phase 05C-R5 workload qualification

## Measured elapsed time on Linux

The independent blocked case uses the unchanged R4 harness at one-second
polls, with 400 due intervals, immediate foreground SDK responses and a
60-second sleep only on recovery. Both runs used a 91-second time limit.
R5 stopped early by design. Both journals replayed.

| Revision | Elapsed | Foreground commits | Maximum inter-commit gap | SDK failures / replacements | Active / deferred / exhausted |
| --- | ---: | ---: | ---: | ---: | ---: |
| R4 pinned | 91.012 s | 5 | 54.885 s | 5 timeouts / 4 | 405 / 0 / 0 |
| R5 local | 1.159 s | 2 | 0.143 s | 1 timeout / 0 | 402 / 0 / 0 |

The R5 gap measures the commits that preceded the fail-stop. The remainder
of the 91-second window represents collector unavailability. The independent
blocked-foreground test uses the 12.5-second workload limit and verifies
that the cursor and seal do not advance. Another test delivers a foreground
result after the monotonic deadline, without any SDK error, and checks that
its capture window remains uncommitted.

The latency runs each used real elapsed time for roughly 20 seconds, a
spawned SDK, real SQLite, and an additional 30 ms of injected delay after
each recovery commit. Concurrent runs added a separate SQLite writer and
CPU loop. The timed SDK returns immediate empty pages for foreground, and
delays only recovery. These are burst-service measurements with due work.

| Run | SDK recovery delay | Recovery outcomes/s | Capture batches / maximum gap | Timeout / restart |
| --- | ---: | ---: | ---: | ---: |
| Standalone | 130 ms | 3.839 | 20 / 1.005 s | 0 / 0 |
| CPU and SQLite contention | 130 ms | 3.839 | 20 / 1.001 s | 0 / 0 |
| CPU and SQLite contention | 140 ms | 3.839 | 20 / 1.009 s | 0 / 0 |

Each row had 77 recovery measurements. At this sample count nearest-rank
p99 equals the observed maximum. Values below are in milliseconds, drawn
from the per-stage distributions in the JSON Lines artifact.

| Run | Dispatch p99 | SDK p99 | Serialize p99 | IPC + decode p99 | Supervisor scheduling p99 | End-to-end p99 | Recovery commit p99 | Poll wake lateness p99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Standalone 130 ms | 2.24 | 132.31 | 0.89 | 1.60 | 0.51 | 134.32 | 34.04 | 1.78 |
| Concurrent 130 ms | 0.72 | 130.53 | 0.45 | 0.45 | 0.25 | 131.79 | 32.57 | 0.28 |
| Concurrent 140 ms | 7.74 | 140.40 | 0.13 | 0.63 | 0.36 | 148.22 | 32.08 | 3.00 |

An earlier 130 ms run, started while the baseline and other local checks
were active, stopped at 6.54 seconds with one deadline miss and commit
latency reaching 131 ms. That run captured timing for completed calls only.
R5 now emits worker progress for missed deadlines. The IPC congestion
regression holds supervisor delivery after the child completes and verifies
that the deadline event identifies that distinction. Under stress, safe
stop is an expected outcome. The 140 ms run used 148.22 ms of the 150 ms
deadline and is a stress point with little remaining margin.

At 1 Hz the nominal envelope is at most one persistent arrival per poll,
130 ms synthetic SDK work and 30 ms injected commit delay under the
measured contention. Three attempts per arrival require 3 outcomes/s,
leaving observed burst headroom of 0.839 outcomes/s or about 28%. Recovery
admission reserves the full 150 ms end-to-end deadline, at least 40 ms for
commit and 5 ms for scheduling. Four slots require 780 ms within the
800 ms cycle allocation. Actual elapsed time and a larger observed commit
cost can defer a slot. The 40 ms floor exceeds the measured nominal commit
tail and the 5 ms floor covers nominal poll wake lateness. Foreground work
uses a 750 ms SDK deadline and an independent 2.0 s inter-commit stop at
1 Hz. Native reconciliation uses a 100 ms deadline if admitted. Qualification
covers these bounded Linux synthetic workloads.

## Deterministic scheduling with real SQLite

A 5,000-cycle run at 0.25 s on pinned R4 recorded zero attempts, 1,024 active,
345 deferred and about 1,308 overdue first attempts, depending on overdue
boundary convention. R5 rejected it before connection or polling. At 1 Hz
with 130 ms simulated recovery and 350 ms simulated commit, pinned R4
admitted one request per cycle and accumulated 3,071 deferred intervals.
R5 reached its 128-deferred stop after 1,032 waits with 1,024 active and
128 deferred. The limits preserve the existing active-queue cap.

An oldest pending age of 240 s, a 5 s overdue eligible retry or any
increase in deferred work makes degradation observable. At 1,800 s oldest
age, 1,200 s overdue age or 128 deferred intervals the collector stops.
Cursor lag warns at 10 s and stops at 300 s independently of the
inter-commit watchdog. Storage stops use the existing free-space and journal
budget checks, including DB, WAL, SHM and the 128 MiB write reserve.

## Projections

The R4 storage probe's 30-day estimates of 2.85 GB empty and 35.79 GB at four
distinct ticks per second remain linear estimates from its bounded
1,800-poll experiment. A Windows host, real broker tick density, WAL
pinning, or shared volume consumption can change the slope and stop time.
The 20-second R5 bursts establish neither steady-state capacity nor pilot
storage sizing.
