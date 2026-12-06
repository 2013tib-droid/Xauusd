# Phase 05C Windows operational readiness

R5.1 at `5acf8ec6f47be7bd2522b0229818bbb1b7194871` is the diagnostic batch collector pin. The [archived audit](PHASE_05C_R5_1_INDEPENDENT_QA.md) gives Linux synthetic engineering PASS WITH LIMITATIONS and a blocked pilot. Read its §8 alongside the pinned [Windows runbook](https://github.com/2013tib-droid/Xauusd/blob/5acf8ec6f47be7bd2522b0229818bbb1b7194871/docs/PHASE_05C_WINDOWS_DEPLOYMENT.md). Use the R4 diagnostic batch section with the R5.1 pin. The runbook also describes an older sampled path. Dashboard observations from that path do not attest batch coverage.

## Windows setup and offline rehearsal

Use a dedicated Windows x64 workstation and user, Python 3.12 x64, Git, and a local NTFS volume with owner-only ACLs. Node.js 22 and npm are required if building the optional local fixture dashboard. Use a clean pinned checkout and record host/terminal/package versions, checkout SHA and package lock hashes. From PowerShell:

```powershell
git switch --detach 5acf8ec6f47be7bd2522b0229818bbb1b7194871
git rev-parse HEAD
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-data.txt -r requirements-realtime.txt
& $py -m pip check
$private = Join-Path $env:LOCALAPPDATA "QuantLabPrivate\Phase05C"
New-Item -ItemType Directory -Force $private | Out-Null
& $py -m xauusd.realtime.market_data fixture --db (Join-Path $private "fresh-fixture.sqlite3")
& $py -m xauusd.realtime.market_data.tick_capture mt5-batch --help
```

Use fresh filenames for rehearsal outputs. For future authorized target-host work, install the broker's dedicated Windows MT5 terminal and `MetaTrader5==5.0.6231` in this venv. Algo Trading must be off, external Python trading disabled, and the account must be a demo account. Confirm login/server privately, exact Market Watch symbol and provider terms for read, storage and private review. Enter credentials locally in MT5 and keep them out of files and logs.

## Private configuration template and future start

This PowerShell template supplies the documented CLI, with limits proposed for the bounded pilot. Save a private copy outside Git. Keep the exact same configuration at restart. A different source binding or policy uses a new journal.

```powershell
$symbol = "<exact Market Watch symbol>"
$environment = "DEMO LIVE"
$journal = Join-Path $private "pilot-<UTC-session-id>.sqlite3"
$pollSeconds = 1
$minFreeMiB = 2048
$journalBudgetMiB = 1024
# Optional: $closures = "<private JSON path with evidenced UTC interval pairs>"
# Future startup after explicit owner authorization and the checklist gates:
# & $py -m xauusd.realtime.market_data.tick_capture mt5-batch --db $journal --symbol $symbol --environment $environment --poll-seconds $pollSeconds --min-free-mib $minFreeMiB --journal-budget-mib $journalBudgetMiB
```

Append `--closures $closures` only with evidenced broker/server/symbol closures; leave unknown intervals unresolved. Keep reconciliation off unless the approved observation scope calls for it. Launch one foreground writer from the pinned checkout. Confirm healthy clock attestation, account binding and first published progress. Reserve access to the journal and its sidecars for this version and read-only diagnostics.

## Monitoring and troubleshooting

| Question | How to observe and interpret |
|---|---|
| Are quotes fresh? | Record committed `freshness_ms` p50/p95/max and last published event age from trusted UTC. Also monitor time since last eligible publication so stopped logging does not bias summaries. Silence can be a closure, stale data or an outage. |
| Are observations missing? | Use cursor progress, coverage reads and intervals, and quality/gap reason counts. Report uncovered open minutes and queued, exhausted and recovered intervals. Polls are not an expected tick count. Returned coverage remains unverified. |
| Is the collector available? | Sample process and last successful publication every 10 s. Track connected, stale, stopped and unknown minutes separately. Compare availability with the operator timeline. |
| Is processing timely? | Convert logged `processing_ns` to ms. Record p50/p95/max and count watchdog stops independently from successful batches. This measures processing, not broker transport latency. |
| Is UTC trustworthy? | Record `w32tm /query /status /verbose` and `w32tm /query /source`, and compare host UTC to the owner's approved independent reference before, during and after the session. Verify direct TLS and provider RTT. Audit observed attestation RTT ≤500 ms, sample age ≤15 s and offset within ±(750 ms + RTT/2). Runtime rejects regression, forward steps over 2 s and lag over 250 ms. HTTP Date is coarse and checked once per start. |
| Is storage bounded? | Sample DB + WAL + SHM bytes and free disk. Use sizes before and after backup/checkpoint. Admission reserves 128 MiB for growth and temporary space and stops when limits fail. |
| Does recovery stay bounded? | Review fault/restart codes and recovery backlog age, attempt counts and exhausted intervals. A terminal failure uses backoff and a rolling restart limit. Compare the cursor before and after recovery. A quarantined journal requires preservation and review. |
| Are M1/M5/M15 candles available? | For each timeframe report eligible closed-candle count divided by expected complete open-session bins, plus first/last timestamps, gaps, corrections and quality flags. Exclude warmup/partial bins from the denominator and list them. Use only approved R5.1 eligible views/replay for this count. Raw tables are private forensic diagnostics and can include quarantined data. |

On stale publication, check market schedule, monotonic log timing, terminal, worker and quality records. On clock fault, preserve the latched journal and compare accepted time to trusted UTC. Resume only after independently verified time catches up, under the approved procedure. On SDK exhaustion, wait for the cooldown and inspect the process tree before considering another start. On storage stop, preserve the files and recheck headroom before any approved restart. On SQLITE_BUSY, acknowledgement failure or quarantine, stop, record the error and preserve DB/WAL/SHM. Keep older tools away from the journal and leave the marker intact.

At shutdown send Ctrl+C, wait for process exit, verify worker/terminal descendants against the initial process list, record terminal state and close readers. For a healthy journal use SQLite backup or copy a closed journal with its sidecars. Replay to a fresh path on a local hard-link-capable filesystem, with capture stopped on that volume. Run the pinned tool's replay and compare eligible state, ticks, candles, quality and corrections. Report replay refusal explicitly. A healthy restart reuses the same binding and durable cursor. A separately authorized fresh journal starts a new observation interval and leaves the old gap open.

## Storage and retention

The independent audit measured **13,895 B/poll** over 1,800 synthetic polls at four synthetic ticks/s. At one poll per second and continuous operation, extrapolation is:

| Duration | Estimated journal growth |
|---|---:|
| 1 hour | 50,022,000 B (47.7 MiB) |
| 1 day | 1,200,528,000 B (1.12 GiB) |
| 7 days | 8,403,696,000 B (7.83 GiB) |
| 30 days | 36,015,840,000 B (33.54 GiB) |

These estimates exclude extra copies and filesystem-specific overhead. The seven- and thirty-day rows are capacity illustrations and exceed the proposed bounded pilot. Measure actual peak rate and WAL growth on the target volume under separate authorization. Hold two extra journal-sized copies for replay/staging if using the same volume, beyond collector reserve and minimum free disk. No automatic retention or rotation exists. Agree license and private evidence retention before capture. Proposed private hold is up to 7 days after review, subject to a shorter binding limit and an approved incident hold. Keep authorized sanitized summaries and hashes separately. Delete expired raw captures and sidecars by the owner's agreed procedure after closing processes and readers.

Proposed separate engineering tasks cover classified acknowledgement failure and writer exclusion (R51-IQA-01), cross-version quarantine enforcement (R51-IQA-02), and recovery commit deadline instrumentation (R51-IQA-03). Target-host tests must cover the Job Object cleanup failure path and elapsed shutdown time. See the [pilot plan](PHASE_05C_BOUNDED_PILOT_PLAN.md) and [owner checklist](PHASE_05C_OWNER_CHECKLIST.md).
