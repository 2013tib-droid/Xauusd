# Phase 05C Windows setup and deployment

## Run the generated fixture first

Use Windows x64, Python 3.12 x64 with the Python Launcher, Git and Node.js 22. Run these commands in PowerShell from a fresh checkout. Use an owner-only directory under your profile for journals.

```powershell
git clone --branch codex/phase-05c-live-market-data https://github.com/2013tib-droid/Xauusd.git
Set-Location .\Xauusd
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-data.txt -r requirements-realtime.txt
npm.cmd ci --prefix web/quantlab
npm.cmd run build --prefix web/quantlab
$private = Join-Path $env:LOCALAPPDATA "QuantLab\Phase05C"
New-Item -ItemType Directory -Force $private | Out-Null
& $py -m xauusd.realtime replay --source mock --execution-contract v2 --db "$private\execution.sqlite3"
& $py -m xauusd.realtime.market_data fixture --db "$private\fixture.sqlite3"
& $py -m web.quantlab.serve --db "$private\execution.sqlite3" --market-data-db "$private\fixture.sqlite3"
```

Open `http://127.0.0.1:3000/market-data`. The fixture shows **SYNTHETIC** and **STOPPED**, with closed candles under M1, M5 and M15. Restart only the dashboard to change the attached market journal. Use new filenames when regenerating fixtures or creating replays.

## Owner-side MT5 demo observation

1. Confirm the demo broker entity permits local programmatic reading, storage and private display for the intended capture period. Select a demo account that lists gold versus USD and requires no deposit. Use the broker's Windows MT5 installation under your Windows user, with investor credentials where the broker offers them. Enter credentials only in MT5.
2. In MT5, leave Algo Trading off and enable **Disable automatic trading via external Python API** under **Tools → Options → Expert Advisors**. Open Market Watch and make the exact broker symbol visible. Synchronize the host clock. Use one terminal/account for this capture so MetaTrader's automatic terminal discovery resolves the intended instance.
3. From the checkout install the optional Windows dependency, then run the collector. Replace the sample symbol with the broker's exact Market Watch symbol.

```powershell
$py = ".\.venv\Scripts\python.exe"
$private = Join-Path $env:LOCALAPPDATA "QuantLab\Phase05C"
& $py -m pip install MetaTrader5==5.0.6231
& $py -m xauusd.realtime.market_data mt5 --db "$private\broker-demo.sqlite3" --symbol "XAUUSD" --environment "DEMO LIVE"
```

4. In a second PowerShell window, start the dashboard against the existing synthetic execution v2 journal and the new Phase 05C journal.

```powershell
$py = ".\.venv\Scripts\python.exe"
$private = Join-Path $env:LOCALAPPDATA "QuantLab\Phase05C"
& $py -m web.quantlab.serve --db "$private\execution.sqlite3" --market-data-db "$private\broker-demo.sqlite3"
```

During an active session check **DEMO LIVE**, **CONNECTED**, the exact symbol, bid and ask, and the reason codes. Record sanitized observations such as age and gap distributions, spread ranges, reconnect behavior, terminal and package versions, and market-session coverage. Confirm that closing or disconnecting the terminal makes the feed unavailable and that a later reconnect starts a fresh candle collection. Broker quotes and account details stay with the owner. This exercise establishes connectivity evidence only for the tested demo account. Provider qualification requires separate review of the evidence and applicable terms.

The explicit `LIVE` environment expects MT5 to report a real account and applies the same read-only controls. The Phase 05C owner exercise uses `DEMO LIVE` and requires no real account or deposit.

## Operate and replay

Keep the live collector and SQLite files on the same Windows host and local NTFS volume. Run one collector per journal. Assign a new journal to each broker/account, symbol, environment or policy revision. MT5 account continuity is checked in memory within a running collector. On collector restart, confirm the intended account in the terminal before resuming. Use Ctrl+C to stop cleanly. The collector returns to the connection loop with a 1–30 second backoff when the terminal is unavailable. Health evaluates quote age on each API request even if the process stops unexpectedly.

The collector writes structured JSON to stderr with fixed outcome codes. Monitor reconnects, `QUOTE_GAP`, `STALE_QUOTE`, `CLOCK_SKEW`, rejects and growing file size. At a one-second polling interval there can be about 86,400 observation rows per day including duplicates, plus indexes and candles. A zero or missing timestamp yields `FAULT`. A stationary market can produce duplicates or stale quotes, especially around closures. Determine feed thresholds and retention from approved demo evidence and license terms.

Use loopback for broker data. For a separately authorized internal deployment, place an authenticated TLS boundary in front of the dashboard and keep market storage private under the broker's applicable terms. Keep capture files, SQLite sidecars and provider credentials outside Git. Use SQLite backup or stop the collector and close readers before moving the database, so committed WAL entries travel with the backup. The fixture, replay and dashboard run on ordinary Linux or Windows Python. Direct MT5 capture uses the Windows package and a local terminal.

```powershell
& $py -m xauusd.realtime.market_data replay --db "$private\broker-demo.sqlite3" --output "$private\broker-demo-replay.sqlite3"
```

The destination must be a new filename on a local filesystem supporting hard links. Replay retains original timestamps, marks **REPLAY** and cannot claim fresh connectivity. Restart the dashboard with the replay path to inspect it. For deployment outside Windows, run the same Python and dashboard build commands in a venv, and attach a fixture or an authorized offline copy.

[MetaQuotes Python terminal setup](https://www.mql5.com/en/book/advanced/python/python_install) · [Windows x64 package](https://pypi.org/project/MetaTrader5/5.0.6231/)

## Phase 05C-R isolated batch capture

Use the existing Windows terminal prerequisites and keep external Python trading
disabled. Use the exact broker symbol and a demo session for qualification.
Set the private folder and its access controls before capture. Always use a new
database for a different broker, account, instrument specification or session
schedule. The observation journal can contain account identity, broker server,
quotes and derived prices. Keep the database, its SQLite sidecars, replay
output and configuration outside the checkout.

```powershell
$privateData = Join-Path $env:LOCALAPPDATA 'QuantLabPrivate'
New-Item -ItemType Directory -Force $privateData | Out-Null
python -m xauusd.realtime.market_data.tick_capture mt5-batch --db (Join-Path $privateData 'ticks.sqlite3') --symbol XAUUSD --environment 'DEMO LIVE' --min-free-mib 2048 --journal-budget-mib 4096
python -m xauusd.realtime.market_data.tick_capture replay --db (Join-Path $privateData 'ticks.sqlite3') --output (Join-Path $privateData 'ticks-replay.sqlite3')
```

Use the original `python -m xauusd.realtime.market_data mt5` command for
sampled diagnostics and the existing dashboard. Batch capture is a separate
CLI for evidence collection. Inspect `inputs`, `tick_timing`, `state`,
`coverage_reads`, `coverage_intervals`, `quality`, `candles`, `corrections`
and `reconciliation` with a read-only
SQLite client. Compare cursor progression and last event time against UTC
wall time. Stale data may remain on disk after capture stops. The CLI prints
processing duration and observed freshness after successful commits. Neither
those measurements nor reconciliation qualify a feed.

Pass `--closures` a private JSON array of pairs of ISO 8601 UTC timestamps with
explicit offsets. Include only evidenced closures for the exact symbol and
broker server. Convert server schedule and holidays with the correct
date-specific offset before capture. The same configuration must be supplied
when restarting. Unknown quiet periods remain unexplained gaps. A partially
closed minute is excluded.

After a terminal outage or restart, point the command at the same private
database. Capture resumes from the last atomic scan checkpoint. A saturated
second or page-budget failure leaves scan progress at the preceding window.
Historical recovery uses the durable coverage queue, with a separate capped
attempt count per interval and a persistent exhausted state.
Inspect the fault record and retain the affected database for review. A fresh
capture in a separate database starts a new observation period and leaves the
earlier gap unresolved. Use SQLite's backup facility for a running capture or
stop the writer before moving a capture. Track available disk space and
apply the retention period authorized by the provider.

Treat every MT5 batch coverage interval as unverified. Clock faults use the
`CLOCK_REGRESSION`, `CLOCK_MONOTONIC_REGRESSION` and `CLOCK_SKEW` codes, and
in the pilot also `CLOCK_REFERENCE_UNAVAILABLE`, `CLOCK_ATTESTATION_MISMATCH`,
`CLOCK_ATTESTATION_DISAGREEMENT`, `CLOCK_ATTESTATION_QUORUM` and
`CLOCK_ATTESTATION_REPLAY`.
Inspect the coverage journal and host time synchronization after a clock fault.

Batch replay defaults to a new destination on a local filesystem supporting
hard links. Use `--replace` to replace a completed replay artifact after closing
readers. Consume final artifacts read-only. Any `.tick-replay-*` directory left
after a hard process stop is staging data and can be removed after confirming
the producing process has exited. Windows broker and filesystem behavior
require separate qualification.

## Phase 05C-R4 diagnostic pilot procedure

For a bounded two-hour owner pilot (written approval, pinned checkout, abort
criteria, offline density measurement and the evidence to send back), follow
`docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md`.

Run the batch command above in a Python 3.12 environment on the approved
diagnostic Windows host, with a dedicated MT5 installation already open on a
demo account. Disable algorithmic trading and trading through the external
Python API. Take an authorized capture duration and a dedicated local volume
into account when setting the two example limits.

The collector itself obtains the HTTPS UTC observations after Python startup
and again every `--reattest-seconds` (default 300, allowed 60-900) while it
runs. Each attestation sends one fresh challenge to every configured provider
and reads each server's HTTP Date and the monotonic latency. The default,
disclosed providers are:

- `https://www.google.com/generate_204` (Google, expects HTTP 204)
- `https://www.cloudflare.com/cdn-cgi/trace` (Cloudflare, expects HTTP 200)

Replace them with `--utc-provider URL`, repeated once per provider; at least
two distinct hosts are required. Every provider must answer within 500 ms,
the providers must agree with one another, and each must place the host clock
within its own uncertainty (±(750 ms + RTT/2)). There is no fallback: one
unavailable, slow or disagreeing provider rejects the attestation. The URLs
of all providers are stored in the `CLOCK_ATTESTED` evidence. The host must
reach those endpoints directly with certificate and hostname verification and
without a TLS-intercepting proxy. A local ISO timestamp or evidence label
cannot be supplied. Audit outbound connectivity, trust roots, latency and each
source's measured offset from a qualified reference before authorizing a
pilot. The endpoints' clock quality and availability on the target workstation
remain unverified.

Between attestations the wall clock must track the monotonic clock within
±100 ms per sample and within ±250 ms of the sample taken at the last
successful attestation. A failed, mismatching, replayed or unreachable
re-attestation is a clock fault: the journal is latched `UNTRUSTED` and the
command stops before any further batch or recovery. Captured time remains
adequate for M15 diagnostics only and is not tick-precise.

On a clock fault, the command terminates with an error and leaves the latch in
the journal. Stop and investigate the host clock and accepted timestamp before
relaunching. If the accepted timestamp is ahead of verified UTC, leave the
affected journal intact. Resume only when fresh independent UTC reaches that
timestamp or use a separately authorized journal for a new observation period.

A transport failure terminates the worker and applies exponential backoff.
Four failures within 60 seconds block new spawns until the oldest of those
failures ages out and the backoff ends. Spawning successfully does not erase
failure history. A full supervisor restart starts an empty rolling window.
Allow the in-process cooldown and investigate persistent errors before
manually relaunching. Ctrl+C or SIGTERM cancels outstanding requests and exits.

**Native Windows Job Object behavior is NOT VERIFIED.** The worker joins a
kill-on-close job before the first SDK request. A terminal the SDK launches
could join the job and be terminated at worker replacement. Verify attachment,
descendant cleanup, and behavior with a dedicated terminal before a pilot.

The capture guard counts the database, WAL and shared-memory sidecar and
reserves 128 MiB for SQLite growth and temporary writes. It checks free disk
space and the journal budget before scheduling work. Storage stop messages
report the measured sizes and available bytes. Keep the journal and sidecars
together. Plan replay output and staging on a volume with separate headroom
for at least two journal-sized copies in addition to capture headroom. Stop
capture before running a replay on the same volume. Preserve existing evidence
when adding storage or moving the closed journal.

For a read-only recovery snapshot, use SQLite against the live database or its
backup. Use trusted `:now_ms` for the age calculation and compare cumulative
attempt counts across snapshots to obtain attempt throughput. Historical
queries can read many rows, so run expensive reports against a backup.

```sql
SELECT recovery_status, count(*) AS intervals, sum(attempts) AS attempts,
       CASE WHEN recovery_status != 'EXHAUSTED' THEN max(0, :now_ms - min(end_ms)) END AS oldest_ms
FROM coverage_intervals GROUP BY recovery_status;
SELECT status, at_ms, evidence FROM clock_trust;
```
