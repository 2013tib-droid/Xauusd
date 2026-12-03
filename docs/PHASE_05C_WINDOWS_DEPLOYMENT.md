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
python -m xauusd.realtime.market_data.tick_capture mt5-batch --db (Join-Path $privateData 'ticks.sqlite3') --symbol XAUUSD --environment 'DEMO LIVE' --trusted-utc $independentUtcSample --clock-evidence $operatorEvidence --reconcile-bid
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
`CLOCK_REGRESSION`, `CLOCK_MONOTONIC_REGRESSION` and `CLOCK_SKEW` codes.
Inspect the coverage journal and host time synchronization after a clock fault.

Batch replay defaults to a new destination on a local filesystem supporting
hard links. Use `--replace` to replace a completed replay artifact after closing
readers. Consume final artifacts read-only. Any `.tick-replay-*` directory left
after a hard process stop is staging data and can be removed after confirming
the producing process has exited. Windows broker and filesystem behavior
require separate qualification.

## Phase 05C-R3 clock recovery and worker exhaustion

Supply a fresh independent ISO-8601 UTC reference as `$independentUtcSample` and the operator and
source reference as `$operatorEvidence` at each batch start. Prepare the remaining arguments before
obtaining the time sample. The launch check compares the reference with host UTC using elapsed
monotonic time. Follow the [clock model](../reports/PHASE_05C_R3_CLOCK_TRUST_MODEL.md) for recovery
after a clock incident or an accepted timestamp poisoned by an older collector.

The collector uses a spawned SDK worker attached to a kill-on-close Windows Job Object. If that
attachment fails, SDK operation stops. After restart exhaustion inspect the diagnostic logs, address
the terminal or workstation fault and restart with fresh UTC evidence. Keep the existing database
and its SQLite sidecars together. The [worker containment report](../reports/PHASE_05C_R3_WORKER_CONTAINMENT.md)
records Linux synthetic evidence. Windows runtime validation is pending.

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
