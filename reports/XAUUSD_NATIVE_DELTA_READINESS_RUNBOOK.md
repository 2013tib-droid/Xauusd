# Native Windows / MT5 delta readiness runbook

Preparation record, 2026-12-06. Owner execution requires a pin and scope release. Keep installed tools and prior evidence where the versions and identities still match. [Canonical Jalur C record](https://github.com/2013tib-droid/Xauusd/blob/cde6a1bc785d5fabb6607f8dabf58505774ed855/XAUUSD_MASTER_PROJECT_LOG.md) · [Owner UAT report](https://github.com/2013tib-droid/Xauusd/blob/69b45062ebb8b615b46f200c28a078e71b4e503c/reports/PHASE_05B_OWNER_UAT_REPORT.md) · [Prior Windows plan](https://github.com/2013tib-droid/Xauusd/blob/db34963263e0fba6b97bb37e4cae55ea58af22b5/reports/PHASE_05C_WINDOWS_OPERATIONAL_READINESS.md)

| Evidence already recorded | Delta still needed |
|---|---|
| Windows setup, Python 3.12.10, installed MT5, XM demo USD 10,000, Python/MT5 and broker connectivity, GOLD and a checkout were reported by the owner recap. | Attach prior redacted artifacts if available. Check only changed or missing build, interpreter, terminal, account product, server and symbol evidence. |
| Initial Windows dashboard startup, 12 desktop checks, five responsive routes, health and verbal shutdown. Report gives PowerShell 5.1, Node 22.23.4 and npm 10.9.9. | Repeat UAT-01 on the approved Windows integration pin and add Market Data error-path delta. Physical mobile remains separate if required. Initial UAT withheld release. |
| UAT-01 fix and overlay synthetic Linux/Chromium checks passed. Synthetic writer and completeness receipts passed engineering tests. | Native UTC, recovery, completeness and clock-session handoff remain unverified. OS clock confidence, bounded restart and fault propagation must be demonstrated for the actual bridge. |
| Dukascopy network block was reported. | Route to acquisition plan. No bearing on XM target-host comparison. |

## Owner preflight and offline delta

Use a standard-user x64 PowerShell and clean detached worktree. Use the integrated pin below only if the audit accepts it and the owner releases this scope. If a subsequently approved pin replaces it, record and review the diff first. Store transcripts outside Git on private NTFS. Avoid collecting login, server credentials or terminal data files in transcripts.

~~~powershell
$pin = '98950e3d194cbbfce5953ae4b4951ae242cf2d30'
git switch --detach $pin
if ($LASTEXITCODE -or ((git rev-parse HEAD) -cne $pin) -or (git status --porcelain)) { throw 'Pin or worktree mismatch' }
$private = Join-Path $env:LOCALAPPDATA 'XauusdNativeEvidence'
New-Item -ItemType Directory -Force $private | Out-Null
icacls $private
icacls $private /verify
Get-Volume -DriveLetter $private.Substring(0,1) | Select-Object FileSystem,SizeRemaining
$PSVersionTable
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,OSArchitecture
$py = Read-Host 'Absolute Python 3.12 x64 virtual environment executable'
& $py -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8; print(sys.version)"
& $py -m pip check
& $py -m pip show MetaTrader5
node --version
npm.cmd --version
w32tm /query /status /verbose
w32tm /query /source
~~~

Expected: owner-controlled ACL, private local NTFS, Python 3.12 x64, dependency check clean, MT5 5.0.6231 for the collector environment and Node 22 for the build. Verify official terminal64.exe path, file version and About build, single intended terminal, confirmed demo mode, exact Market Watch symbol with no expiry, and quote/trade sessions and symbol properties. In MT5 leave Algo Trading off and enable **Disable automatic trading via external Python API**. Record private binding evidence before any approved native read. Windows Time must show a valid synchronized source and recent success. At separately permitted network check, run `w32tm /stripchart /computer:$approvedNtp /samples:5 /dataonly` using the approved host and retain all samples. Reject unsynchronized/local CMOS or failed offsets. HDR2 workstation preflight’s ±1 s is a coarse check; apply the reviewed collector and v2 writer confidence bounds separately at startup and throughout the session. The pinned collector guide identifies `https://www.google.com/generate_204` as its TLS Date source. Obtain permission for that outbound destination and verify the actual collector’s TLS trust, monotonic turnaround and offset against the approved reference. Windows Time evidence alone does not attest that source.

For the synthetic UAT delta, after owner clearance, use the existing venv or install the pinned requirements in an isolated venv, then run:

~~~powershell
& $py -m pip install -r requirements-data.txt -r requirements-realtime.txt
npm.cmd ci --prefix web/quantlab
npm.cmd run build --prefix web/quantlab
& $py -m web.quantlab.demo --no-browser
# From a second PowerShell while the loopback process is up
curl.exe -sS -i http://127.0.0.1:3000/health
~~~

Expect build success, loopback URL, stale fixture/NO TRADE and HTTP 503 with stale feed, connection, calendar and news blockers. On History M15/S01 page 2 capture 09:45 WIB, navigate away, switch to UTC on System, return, capture 02:45 UTC and detail deadline 02:45:05 UTC with unchanged decision and filter. Switch back and check reload preference. For the Market Data overlay reuse the reviewed fixture-journal startup command from the [collector Windows deployment runbook](https://github.com/2013tib-droid/Xauusd/blob/6e2608d3606c370e38e149f414faf08a1bebf0f1/docs/PHASE_05C_WINDOWS_DEPLOYMENT.md), with fresh private paths and the matching reviewed code. Verify synthetic STOPPED, M1/M5/M15 present where complete, and capture blocked/503 UI through the existing browser fixture path. Confirm no route exposes execution controls. Save PNGs with UTC and SHA, HTTP output and clean-browser console. Ctrl+C and record clean shutdown. Fixture work supplies Windows UI evidence only.

## Authorized native sequence and stop rules

1. **Native read prerequisite.** After written read-only demo authorization and approved collector pin, collect an active-market UTC comparison. Record OS UTC immediately before/after a read, terminal displayed time plus zone, MT5 raw `time` and `time_msc`, API query UTC bounds and returned first/last ticks. Convert milliseconds with `[DateTimeOffset]::FromUnixTimeMilliseconds($tickMs).UtcDateTime.ToString('o')`. Check second/millisecond consistency, monotone order with legitimate ties, independent session-aligned quote reference and physically plausible arrival age against the approved clock window. Preserve samples including rollover/clock boundaries only when authorized. A later or earlier range sample cannot establish historic offset on its own.
   For a single authorized current-tick sample, use the intended already-open terminal. $terminal is the approved absolute executable and $symbol is the confirmed Market Watch symbol. Save output privately. Verify terminal/account preconditions in the UI first.

   ~~~powershell
   $env:XAU_NATIVE_TERMINAL = $terminal
   $env:XAU_NATIVE_SYMBOL = $symbol
   @'
from datetime import datetime, timezone
from os import environ
import json
import MetaTrader5 as mt5

assert mt5.initialize(path=environ["XAU_NATIVE_TERMINAL"], timeout=5000), mt5.last_error()
try:
    account, terminal = mt5.account_info(), mt5.terminal_info()
    assert account and account.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO
    assert terminal and terminal.connected and not terminal.trade_allowed and terminal.tradeapi_disabled
    symbol = environ["XAU_NATIVE_SYMBOL"]
    props = mt5.symbol_info(symbol)
    assert props and props.visible and props.start_time == 0 and props.expiration_time == 0
    before = datetime.now(timezone.utc)
    quote = mt5.symbol_info_tick(symbol)
    after = datetime.now(timezone.utc)
    assert quote and quote.time_msc // 1000 == quote.time and 0 < quote.bid <= quote.ask
    print(json.dumps(dict(before_utc=before.isoformat(), after_utc=after.isoformat(),
        quote_utc=datetime.fromtimestamp(quote.time_msc / 1000, timezone.utc).isoformat(),
        time=quote.time, time_msc=quote.time_msc, bid=quote.bid, ask=quote.ask, build=terminal.build)))
finally:
    mt5.shutdown()
'@ | & $py -
   if ($LASTEXITCODE) { throw 'Native read evidence failed' }
   ~~~

   A current-tick sample records the call interval and quoted event age. Record query bounds only for a separately approved range/recovery read. Stop on any identity or freshness mismatch.

2. **Native recovery prerequisite.** Complete the companion timing protocol on the target host. For real-feed evidence, use the reviewed bounded demo-read procedure and instrument the exact operational worker and supervisor path. Capture per-call latency, deadline and session outcome. A single timeout stops the capture generation. Leave the older sampled v1 launcher outside this qualification.
3. **Bridge/heartbeat prerequisite.** The integrated synthetic adapter consumes acknowledged exact quote sequence/timestamps and supplies the actual v2 writer. Before an end-to-end native run, approve the native adapter, generation/sequence binding, external high-watermark or recovery design, trusted cross-process clock session distribution, per-minute heartbeat with complete acknowledged interval evidence, restart policy and consumer wiring. No native v2 launch command is approved by the current evidence. Require timestamp order, receipt coverage, explicit incomplete/stale generation, trusted processing and post-commit receipt, API suppression on expiry or clock distrust, and observed restart fencing. The 50,000-event/20-second observed replay limits are synthetic engineering bounds. [Writer verification](https://github.com/2013tib-droid/Xauusd/blob/f699000df06e16721bd7377c78e9f94cdc6aa0db/reports/XAUUSD_REALTIME_WRITER_INTEGRATION_VERIFICATION.md)
4. **Later separately approved bounded diagnostic capture.** With approved collector SHA, confirmed symbol, fresh private journal, no other writer and a two-hour explicit pilot release, the reviewed entry point is below. This is collector-only diagnostic capture. Choose $py, $symbol and $journal from the approved binding. Keep 5 GiB free at startup with shared staging; stop on 1,024 MiB cap or at 2,048 MiB free. Prior synthetic rate 1.12 GiB/day implies ~96 MiB in two hours; use 4× plus 128 MiB reserve as an initial envelope and revise with measured host bytes, WAL and peak tick rate.

~~~powershell
& $py -m xauusd.realtime.market_data.tick_capture mt5-batch --db $journal --symbol $symbol --environment 'DEMO LIVE' --poll-seconds 1 --min-free-mib 2048 --journal-budget-mib 1024
# After healthy shutdown, on a fresh output path
& $py -m xauusd.realtime.market_data.tick_capture replay --db $journal --output $replay
~~~

Follow the existing [two-hour criteria](https://github.com/2013tib-droid/Xauusd/blob/db34963263e0fba6b97bb37e4cae55ea58af22b5/reports/PHASE_05C_BOUNDED_PILOT_PLAN.md) for freshness, expected open bins, restart and evidence. Retain scheduled 10-second denominators even during unavailable samples, CPU/RSS and free space, append-only clock/recovery logs and hashes of closed evidence. Stop and preserve journal/sidecars on timeout, clock loss, ACK failure, quarantine, stale generation, storage exhaustion or unexpected descendant. Verify no eligible publication from failed calls, no cursor/seal advance from a failed recovery and no continuation on the same failed generation. Quarantine must refuse replay/export; a persistent storage lock can prevent writing a FAULT, in which case retain the quarantine and log the failed attempt. Keep recording UI/health as diagnostic. A fail-closed stop makes the pilot window inconclusive and requires review before rescheduling.

Estimate 30–60 minutes for local preflight and Windows UAT delta, 30–60 minutes for an approved focused native evidence window excluding Track C’s synthetic campaign, and a separate two-hour pilot plus ~30 minutes evidence review if all gates open. Owner input needed: prior redacted evidence, approved time endpoints/feed, exact Windows run pins and written scope releases.
