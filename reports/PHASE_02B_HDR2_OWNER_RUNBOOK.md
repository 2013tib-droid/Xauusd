# Phase 02B-HDR2-R1 Windows owner pilot

Use an existing authorized demo terminal, Windows x64, and private storage outside Git and sync folders. Keep automated trading disabled. Limit each pilot to one hour. Confirm the broker's retrieval and storage terms for the specific entity and feed before running the pilot. Keep credentials, account details, terminal caches, raw files, evidence artifacts and receipts on the owner's machine.

## XM MT5

```powershell
git clone --single-branch --branch codex/phase-02b-hdr2-r1 https://github.com/2013tib-droid/Xauusd.git Xauusd-HDR2-R1
Set-Location Xauusd-HDR2-R1
git rev-parse HEAD
py -3.12 -m venv "$env:LOCALAPPDATA\XauusdHdr2R1Venv"
$python = "$env:LOCALAPPDATA\XauusdHdr2R1Venv\Scripts\python.exe"
& $python -m pip install "MetaTrader5==5.0.6231" "numpy==2.5.5"
$private = "$env:LOCALAPPDATA\XauusdHdr2R1Private"
New-Item -ItemType Directory -Force $private | Out-Null
icacls $private
$terminal = Read-Host "XM terminal64.exe full path"
$server = Read-Host "Exact XM demo server"
$symbol = Read-Host "Exact visible non-expiring spot XAU/USD symbol"
$xm = @("--terminal", $terminal, "--server", $server, "--symbol", $symbol)
& $python -m scripts.mt5_history_export preflight @xm
```

Check the printed symbol specification against the terminal. The exporter requires the explicit XAU/USD currency pair, a supported spot/CFD calculation mode and zero start/expiry fields. If the catalog uses different fields or the specification is ambiguous, preserve the preflight result and request dated product evidence before modifying the allowlist.

Choose an authorized historical hour supported by a dated schedule. The following bounds are an example. The end is exclusive. Use unique directories for every changed plan or new evidence revision.

```powershell
$window = @("--start", "2026-11-30T14:00:00Z", "--end", "2026-11-30T15:00:00Z")
& $python -m scripts.mt5_history_export acquire @xm @window --output "$private\xm-r1-raw"
Get-Content "$private\xm-r1-raw\acquisition_summary.json"
& $python -m scripts.mt5_history_export validate --input "$private\xm-r1-raw" --output "$private\xm-r1-raw-review"
```

The unverified pilot stores the original SDK fields and `source_epoch_ms` in content-addressed CSVs. Requested UTC dates identify the intended windows. The request epochs, returned epochs and count classifications are recorded separately. Treat the overlap with a nominal window as a diagnostic. Schema 1 exports require a separate archived workflow and remain unverified.

### Clock diagnostic and evidence

Record the Windows time provider and synchronization status with `w32tm /query /status`. During a dated, evidenced active quote session, confirm the terminal is receiving current ticks. Sample more than once while quotes update.

```powershell
$evidence = "$private\xm-evidence\evidence.json"
& $python -m scripts.mt5_history_export clock-diagnostic @xm --evidence $evidence
& $python -m scripts.mt5_history_export acquire @xm @window --evidence $evidence --output "$private\xm-r1-mapped"
# Use identical inputs, evidence and output to resume an interrupted run.
& $python -m scripts.mt5_history_export acquire @xm @window --evidence $evidence --output "$private\xm-r1-mapped" --resume
& $python -m scripts.mt5_history_export validate --input "$private\xm-r1-mapped" --output "$private\xm-r1-mapped-review"
```

The clock command calls only the current quote endpoint after preflight and an active-session evidence check. It records host UTC before and after the call and the source epoch. Its delta includes quote age, transport delay and any clock offset. One or more live samples alone leave historical UTC and DST behavior unverified.

Build the private evidence bundle with the following fields. Place each referenced artifact beside the JSON file. Compute lowercase digests with `(Get-FileHash $file -Algorithm SHA256).Hash.ToLowerInvariant()`. The exporter verifies local artifact hashes. The owner and QA must independently establish their authority, coverage and applicability.

| Field | Format and evidence required |
|---|---|
| `schema`, `revision`, `identity` | Schema `1`, an immutable owner revision string, and the exact `identity` object from the R1 raw pilot plan. |
| `artifacts` | Object mapping SHA-256 digests to local basenames. Keep each artifact private. |
| `active_sessions` | Entries with `start`, `end`, `evidence`. Use minute-aligned UTC bounds and the digest of a dated quote-session notice for the intended feed. A bundle with only active-session evidence can be used for the clock diagnostic. |
| `clock` | Chronological, non-overlapping entries with the same fields plus `season` (`summer` or `winter`), `request_offset_minutes` and `source_offset_minutes`. Evidence must support both offsets, both seasons and applicable historical periods including transition dates, for the actual SDK, terminal build, server and symbol. The SDK query epoch is UTC plus request offset. The converted record is source epoch minus source offset. Zero also requires evidence. |
| `closures` | Entries with the same UTC bounds and an `evidence` digest for the authoritative, dated closure on this feed. Include holiday and maintenance exceptions as applicable. |
| `coverage` | Optional object keyed by checkpoint basename without `.json`. Each entry has `row_count`, `sha256`, `evidence`. Independently establish complete expected owned-row count and canonical SDK CSV SHA-256 for the exact chunk, including the inclusive SDK endpoint response if present. An R1 read or a second matching R1 read alone is insufficient. |

Use a new capture directory each time the evidence revision changes. Keep failed and raw-only attempts for review. A clock gap, window crossing an offset change, or overlapping source/request epoch ranges blocks UTC conversion for the affected window. Choose smaller, separately evidenced pilot windows away from the transition to compare both sides. The transition itself remains a separate QA case.

| Outcome | Interpretation |
|---|---|
| `COMPLETE`, exit 0 | Each requested chunk has independent extent evidence and matching consecutive content reads, or a fully enclosing dated closure. Scope is the requested pilot. |
| `CAPTURE_FAILED`, exit 2 | Review per-chunk statuses and the SDK code if present. Unexpected exclusions and unstable reads appear here. |
| `UNCLASSIFIED_MISSING_DATA`, exit 3 | Empty or SDK no-history with no authoritative dated closure. The lifetime limit is two empty/no-history reads per chunk in that plan. Calendar weekday is insufficient. |
| `EVIDENCE_REQUIRED`, exit 4 | Raw clock is unverified or stable history lacks matching independent coverage evidence. |
| Validation exit 0 or 2 | Check `diagnostic_summary.json` for the diagnostic result, UTC extents, exclusion counters and fingerprints. The missing ratio stays null. |

An exact inclusive upper-bound record is retained in the response CSV and belongs to the next UTC chunk. Other exclusions are counted and fail diagnostics. On a brief interruption, inspect `checkpoints/` and `raw/`; the summary is written after the run. Each chunk retains matching or differing raw snapshots and counts across attempts. Use the same Timeframe/Max bars settings, authorized terminal and SDK build when resuming. Preserve artifacts and use a new directory after a fingerprint mismatch.

## Dukascopy JForex

1. Use the official desktop client and an existing authorized demo session. Subscribe to XAU/USD. Record the client build from About and the API version from the client. Confirm the endpoint environment and UTC display.
2. Open `scripts/JForexHistoryExport.java` in the local strategy editor. Configure the same UTC bounds as the XM pilot and a new folder. Keep full access disabled. Set `environment` to `DEMO`, and enter actual numeric dotted `clientBuild` and `apiVersion` values. Generate a fresh random session UUID with `[guid]::NewGuid().ToString()` and enter it as `sessionId`. The UUID identifies the pilot and must be unrelated to any account.
3. Resume with the same settings and UUID only while you can attest that the same authenticated desktop session is still in use. Restarted or reconnected clients, a changed account, or uncertain identity require a fresh folder and UUID. The strategy matches the API package version when the client supplies it. The desktop build and environment are owner-attested. A re-used UUID with identical settings cannot independently establish account continuity.
4. Stop the strategy before replay. Inspect the manifest and receipts. An `IN_PROGRESS` receipt indicates an interrupted attempt. Completed receipts preserve API error, interruption and excluded-row counters. An empty hour is an immutable unclassified observation for this pilot. Use a fresh pilot for re-sampling it.

```powershell
$jforex = Read-Host "Private JForex R1 folder"
& $python -m scripts.mt5_history_export validate --source jforex --input "$jforex" --output "$private\jforex-r1-review"
# When both sources have matched, evidenced UTC windows, compare the private diagnostics.
& $python -m scripts.mt5_history_export validate --source jforex --input "$jforex" --output "$private\jforex-r1-compared" --reference "$private\xm-r1-mapped-review"
```

Record the tested Git SHA and Windows/runtime versions. Give independent QA only approved, redacted summaries and fingerprints. Keep clock, calendar, coverage, product identity, permissions and execution gates marked **NOT VERIFIED** until actual evidence is reviewed. This runbook covers the short owner pilot. Full backfill and Phase 04 remain outside this pilot.
