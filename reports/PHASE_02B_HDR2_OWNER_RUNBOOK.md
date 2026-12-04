# Phase 02B-HDR2 owner runbook

## XM on Windows

Use Windows 64-bit, Python 3.12 x64, the official XM MT5 terminal, and an existing account authorized to retrieve and store history. Use demo for the first probe. For execution evidence, repeat on the intended XM entity, server, product and account environment. Log in through the terminal UI and keep automated trading disabled. In Market Watch, activate the exact spot XAU/USD CFD. Record its specification and Quote/Trade sessions locally. Record effective dates and historical exceptions separately. Protect your output directory with your Windows account's ACL and keep it outside Git, shared folders, and sync clients.

Run from PowerShell. If you already have the repository, fetch the branch and use a separate checkout.

```powershell
git clone --single-branch --branch codex/phase-02b-hdr2-direct-broker https://github.com/2013tib-droid/Xauusd.git Xauusd-HDR2
Set-Location Xauusd-HDR2
py -3.12 -m venv "$env:LOCALAPPDATA\XauusdHdr2Venv"
$python = "$env:LOCALAPPDATA\XauusdHdr2Venv\Scripts\python.exe"
& $python -m pip install "MetaTrader5==5.0.6231" "numpy==2.5.5"
$private = "$env:LOCALAPPDATA\XauusdHdr2Private"
New-Item -ItemType Directory -Force $private | Out-Null
icacls $private
$terminal = Read-Host "XM terminal64.exe full path"
$server = Read-Host "Exact connected XM server"
$xmt = @("--terminal", $terminal, "--server", $server)
& $python -m scripts.mt5_history_export preflight @xmt
```

Review the gold candidates. Select the exact spot CFD, including any suffix. An explicit symbol is required for every acquisition.

```powershell
$symbol = Read-Host "Exact spot XAU/USD symbol shown in XM Market Watch"
$xmt += @("--symbol", $symbol)
& $python -m scripts.mt5_history_export preflight @xmt
& $python -m scripts.mt5_history_export acquire @xmt --start 2026-11-30T14:00:00Z --end 2026-11-30T15:00:00Z --output "$private\xm-pilot"
& $python -m scripts.mt5_history_export validate --input "$private\xm-pilot" --output "$private\xm-pilot-diagnostics"
& $python -m scripts.mt5_history_export probe @xmt --output "$private\xm-probes"
Get-Content "$private\xm-probes\acquisition_summary.json"
```

The probes request three one-hour UTC windows in each of January 2020, March 2020, March 2023, March 2025 and November 2026. Review both product statuses and observed extents. Check representative broker-clock and DST anchors and compare native Order/Market Watch timestamps with an independent UTC reference where available. A local timezone display can differ from an epoch in the API response.

After verifying the pilot, checking storage projections and confirming rights, run the full request. A chunk is six hours by default and the exclusive end includes all of November 30 UTC. Use the same dates, products, chunk width and feed on resume. Keep the same authorized account attached between runs. Each call checks the active account within the worker, and the saved plan checks server, account environment and instrument identity across workers. Account numbers stay in memory.

```powershell
$full = @("--start", "2020-01-01T00:00:00Z", "--end", "2026-12-01T00:00:00Z", "--chunk-minutes", "360", "--output", "$private\xm-full")
& $python -m scripts.mt5_history_export acquire @xmt @full
# Resume after interruption or retry unobserved chunks
& $python -m scripts.mt5_history_export acquire @xmt @full --resume
& $python -m scripts.mt5_history_export validate --input "$private\xm-full" --output "$private\xm-full-diagnostics"
```

Run `validate` again with a separate output and `--cutoff 2023-03-27T10:15:00Z` for a historical prefix comparison. Compare only bars whose `available_at_utc` is at or before the cutoff. When replaying a November pilot, choose a cutoff inside that pilot. Use `--reference` with the diagnostic directory from a comparable, matched UTC window. Matching bid OHLC is a price comparison. Establish feed independence separately through provenance evidence.

## Output and error handling

| Path or status | Interpretation |
|---|---|
| `preflight.json`, `plan.json` | Local runtime, exact feed, symbol, chart mode, period and chunk policy. Record quote/trade sessions in the terminal because Python preflight has no documented historical session interface. |
| `raw/*.csv`, `checkpoints/*.json` | Source-order rows and per-chunk status, original fields, UTC epoch conversion, attempts, extents, sizes and SHA-256. Raw tick and chart records are separate. |
| `acquisition_summary.json` | Terminal statuses, counts, bytes, per-product and monthly observed extents. An interrupted run can be inspected through individual checkpoints. |
| `normalized/`, `derived/`, `diagnostic_summary.json` | Private diagnostic replay, closed-bar labels, gap intervals and fingerprints. A null missing ratio means there is no verified active-time denominator. Exit 2 flags incomplete or anomalous capture/replay. Ordinary market closures can produce this exit pending calendar reconciliation. |
| `EMPTY_UNCLASSIFIED` or `SDK_NO_HISTORY` | Successful empty payload or SDK code -4, respectively. Record duration and exact interval. Market closure requires dated schedule evidence. A recent control sample plus documented broker retention or a confirmed platform history cap can establish the relevant limit. |
| `DISCONNECTED`, `IPC_CONNECT_FAILURE`, `TIMEOUT`, `SDK_TIMEOUT` | Check terminal connection and matching x64 Python/terminal. A timed-out native call is isolated in a child process and cannot publish a completed checkpoint. Retry with a larger `--timeout`, or a shorter chunk size in a new plan. |
| `SDK_EXCEPTION`, `SDK_VERSION_MISMATCH`, `SDK_FAILURE` | Record status and numeric code where present. Check terminal build and the pinned package. Full SDK exception text stays out of evidence. |
| `AUTH_FAILURE`, `SDK_PERMISSION_FAILURE` | Resolve with the broker and existing account locally. Keep automated trading disabled. |
| `INVALID_SYMBOL`, `SYMBOL_NOT_VISIBLE`, identity mismatch | Confirm broker server and exact spot contract. Enable visibility in Market Watch and repeat preflight. |
| Fingerprint mismatch | Preserve the original checkpoint and bytes. Compare to a private backup or use a new capture directory and record the snapshot change. |

To distinguish a terminal M1 limit from a broker retention limit, record Max bars in chart and compare the same old interval in the terminal UI and SDK after history synchronization. If authorized, try the same server and cutoff with a higher chart-bar limit and restart the terminal. Changed returned extent supports a terminal cap. Broker retention needs dated server/product confirmation or equivalent evidence. Record closure, maintenance and DST evidence at the interval level. Keep inconclusive observations marked unclassified.

Estimate disk before backfill. Sample several active trading days across quiet, volatile, rollover and recent periods. Compute bytes per elapsed hour separately for raw ticks, chart bars and diagnostic layers. Multiply a conservative active-hour estimate by the elapsed hours of the target, or use documented active hours after the calendar is verified. Add space for the largest raw chunk, terminal cache growth, and a second diagnostic run for prefix/rebuild QA. The 83-month target has 60,624 elapsed hours. Use the highest observed tick-density sample if calendar and rate estimates are uncertain. On Windows, use `Get-PSDrive -PSProvider FileSystem` and the `bytes` values in the pilot summary.

## Dukascopy JForex

1. Use the official JForex desktop client and sign in locally with an existing authorized account. Record entity, demo/live, exact client build, API version, UTC display and the instrument specification. Add `XAU/USD` to the subscribed instrument list. Check usage rights for the actual channel and account before storing a full archive. [Official platform login and download](https://www.dukascopy.com/swiss/english/forex/trading_login/) · [Gold instrument](https://www.dukascopy.com/swiss/english/cfd/range-of-markets/gold/) · [Terms of use](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/)
2. Open `scripts/JForexHistoryExport.java` in the client strategy editor, compile and run it locally with the default one-hour November 30 pilot. Leave full-access privileges disabled. The client supplies `IStrategy`, `IContext`, `IHistory` and the sandbox. Record the reported private folder. The source compiles to Java 8 bytecode against `com.dukascopy.api:JForex-API:2.13.99`, referenced by `com.dukascopy.dds2:DDS2-jClient-JForex:3.6.51`. A separate Java or Maven installation is unnecessary for the desktop route. [API](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/IHistory.html) · [Official Maven metadata](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/dds2/DDS2-jClient-JForex/maven-metadata.xml)
3. For anchor checks, enter the same start/end as the XM pilot and use unique output folder names. For the five-month reconnaissance, use the dates in `scripts/mt5_history_export.py`. For backfill, set start `2020-01-01T00:00:00Z`, end `2026-12-01T00:00:00Z` and a new folder. The SDK loads at most one hour per call. If the UI stops or an SDK request errors, rerun with identical settings to resume. The program verifies observed receipts against their CSV and attempts empty chunks again. If the SDK waits indefinitely, stop the local strategy and resume after checking connectivity. Runtime, cancellation behavior and cache requirements are still to be verified in the client.
4. Use the platform's Historical Data Manager if available for a separately fingerprinted comparison. Select UTC and fixed XAU/USD. For supplemental bid/ask M1, obtain side-labelled platform exports or test documented `IHistory.getBars` with explicit `OfferSide` and no invented spreads. The HDR2 strategy exports paired ticks and observed quote sizes. Its diagnostic M1 comes from those ticks. [Historical API](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/IHistory.html)
5. After stopping the strategy, validate its folder. For a same-window XM vs JForex pilot, supply the XM diagnostics as the reference.

```powershell
$jforex = Read-Host "Private HDR2 folder reported by JForex"
& $python -m scripts.mt5_history_export validate --source jforex --input "$jforex" --output "$private\jforex-pilot-diagnostics" --reference "$private\xm-pilot-diagnostics"
```

Keep credentials, terminal caches, quotes, attached receipts and diagnostic CSVs local. Before sharing, review summary JSON for paths, account labels, publisher restrictions and commercially sensitive metadata. Share only approved redacted summaries and fingerprints through the agreed private QA channel. The existing Phase 02B accepted-export path must be used only after verified clock, feed, rights, schedule and other gates are supplied. [Existing data pipeline](../docs/DATA_PIPELINE_RUNBOOK.md)
