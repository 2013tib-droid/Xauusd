# Owner runbook for Windows and MT5

Main baseline `18f7510802f4fc8bde244564a787fe4e9377bdd9`, readiness audit `db34963263e0fba6b97bb37e4cae55ea58af22b5`, synthetic integration implementation `97d4419270648493379612864b0c141725a80c01`. The target-host procedure uses the audited collector `5acf8ec6f47be7bd2522b0229818bbb1b7194871` and independent audit `3239619552f46b4cafcc2a5932fd6403c01cf011`. The later combined dashboard QA SHA is an isolated synthetic test ref. Native preparation, demo verification and pilot approval are pending. [Pinned Windows deployment guide](https://github.com/2013tib-droid/Xauusd/blob/5acf8ec6f47be7bd2522b0229818bbb1b7194871/docs/PHASE_05C_WINDOWS_DEPLOYMENT.md)

## Offline preflight

1. Use a dedicated Windows x64 account and workstation, local NTFS with owner-only ACLs, Git and Python 3.12 x64. Install Node.js 22 and npm for optional dashboard fixture checks. Record Windows build, drive filesystem and ACL verification, Python, package versions and hashes, initial process tree, Git SHA and clean status.
2. Rehearse with fresh paths. Keep the SDK and terminal dedicated to the later authorized demo scope.

```powershell
git switch --detach 5acf8ec6f47be7bd2522b0229818bbb1b7194871
git rev-parse HEAD
git status --short
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-data.txt -r requirements-realtime.txt
& $py -m pip check
$private = Join-Path $env:LOCALAPPDATA "QuantLabPrivate\Phase05C"
New-Item -ItemType Directory -Force $private | Out-Null
$fixture = Join-Path $private ("fixture-" + [guid]::NewGuid() + ".sqlite3")
& $py -m xauusd.realtime.market_data fixture --db $fixture
& $py -m xauusd.realtime.market_data.tick_capture mt5-batch --help
w32tm /query /status /verbose
w32tm /query /source
```

Expect the exact collector SHA, clean status, no broken requirements, a generated SQLite journal with integrity `ok`, and batch CLI help. Use the sampled fixture view to confirm SYNTHETIC/STOPPED and closed M1/M5/M15 display. Run the pinned synthetic timeout/crash, Job Object descendant and failed-close drills, single-writer exclusion, restart, storage and quarantine/replay refusal tests on NTFS. Record cleanup timings and identities. Keep execution isolated. [Offline rehearsal and metrics](https://github.com/2013tib-droid/Xauusd/blob/db34963263e0fba6b97bb37e4cae55ea58af22b5/reports/PHASE_05C_WINDOWS_OPERATIONAL_READINESS.md)

## Owner approval before each operational step

- Approve demo verification separately after offline checks. Install the broker’s dedicated Windows MT5 terminal and `MetaTrader5==5.0.6231` in the venv. Verify demo account, exact server and Market Watch symbol privately. Disable Algo Trading and external Python trading. Enter credentials locally in MT5. Confirm broker rights for observation, storage and private review. Verify approved UTC reference and direct TLS to `www.google.com/generate_204`, RTT, clock offsets and W32Time source. Verify worker replacement and descendant handling with the dedicated terminal.
- Review target-host evidence and disposition R51-IQA-01/02/03 before authorizing any pilot. Record owner approval, operator, abort authority, account/symbol binding, capture window, storage, retention and evidence access. Approve the proposed thresholds against actual demo host measurements. Use a single foreground writer and matching diagnostic tools. [Independent audit and findings](PHASE_05C_R5_1_INDEPENDENT_QA.md)
- Future pilot start, only under explicit written approval for the two-hour diagnostic window, with 15 minutes startup, 80 steady and up to 25 supervised restart/shutdown. In the above PowerShell environment, set `$symbol` to the exact approved demo symbol and `$journal` to a fresh private session filename. Start `& $py -m xauusd.realtime.market_data.tick_capture mt5-batch --db $journal --symbol $symbol --environment "DEMO LIVE" --poll-seconds 1 --min-free-mib 2048 --journal-budget-mib 1024`. Expect valid startup clock/account attestation and advances in eligible committed progress. Keep reconciliation off unless separately authorized and add a closures file only with approved evidence.
- Monitor progress and availability every 10 seconds, resource pressure each minute, and clock/storage throughout. Stop on identity or trading-settings change, clock fault, lost attestation, 60 seconds without eligible progress, publication deadline, quarantine, acknowledgement failure, SQLITE_BUSY, restart exhaustion, unexpected descendants, projected storage overrun or sustained host pressure. Use the approved limits and stop at the manual end timer.
- Stop with Ctrl+C, wait for termination, verify writer/worker/descendants and terminal state, and close readers. Preserve faulted journals and DB/WAL/SHM with markers intact. For a healthy closed journal, verify SQLite integrity and use SQLite backup or copy the closed journal with sidecars. With capture stopped, run `& $py -m xauusd.realtime.market_data.tick_capture replay --db $journal --output $freshReplay` to a fresh NTFS destination. Compare eligible state, ticks, candles, quality and corrections. Record and preserve any refusal. A supervised healthy restart uses the same binding and durable cursor.

## Evidence and storage

Reserve 2,048 MiB free and 1,024 MiB journal budget, including the program's 128 MiB admission reserve. Require at least 5 GiB free at start when replay/staging shares the volume and allow two additional journal-sized copies. The Linux synthetic measurement was 13,895 B/poll, about 95.4 MiB for two hours at 1 Hz before sidecars, copies and headroom. Measure the target host separately. Keep raw quotes and credentials private and outside Git. Agree retention before capture, with a proposed private hold up to seven days after review subject to license limits and approved incident hold.

Hash evidence and record approvals, UTC timeline, versions, clock comparison, process tree, cursor/restart, fault codes, availability/freshness and latency distributions, eligible/expected candle counts for each timeframe, DB/WAL/SHM peaks, integrity and replay outcome. Sign pass/fail/inconclusive for each approved pilot criterion. Historical execution, actionable signals, trading and production remain outside this authorization. [Pilot thresholds and owner checklist](https://github.com/2013tib-droid/Xauusd/blob/db34963263e0fba6b97bb37e4cae55ea58af22b5/reports/PHASE_05C_BOUNDED_PILOT_PLAN.md)
