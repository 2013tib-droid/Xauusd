# Phase 02B HDR2 Windows owner runbook

Bounded historical pilot **NO-GO**. Full acquisition **NOT AUTHORIZED**. Provider qualification **NOT QUALIFIED**. Phase 04 **NOT AUTHORIZED**. The historical command examples require independent re-audit of the exact candidate and separate written owner authorization for the stage, feed, window and products. The command acknowledgements are local safeguards. Record the written authorization separately and keep it private.

## Pin the checkout and prepare the host

Use Windows 10 or 11 x64 with administrator-approved Windows PowerShell 5.1 (Desktop) or a supported PowerShell 7.x release (Core), in an x64 shell. The hosted jobs exercise the 5.1 and 7.x runtimes installed on the runner and log their exact versions. Install Git and Python 3.12 x64. Use official demo terminals and leave automated trading disabled. Keep raw data, receipts, approvals, evidence artifacts and credentials outside Git and sync folders on private local NTFS storage. Check the ACL and Windows Time status. Confirm the broker's retrieval and storage terms. Stop if the exact SHA, ACL, interpreter, disk reserve, tool versions, time synchronization or demo feed cannot be confirmed.

Open a standard-user PowerShell session. Check the runtime and effective execution policy before invoking any launcher.

~~~powershell
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
[Environment]::Is64BitProcess
Get-ExecutionPolicy -List
Get-ExecutionPolicy
~~~

Expect `5.1.*` and `Desktop`, or `7.*` and `Core`, with `True` for process bitness. `MachinePolicy` and `UserPolicy` take precedence. If Group Policy blocks a launcher, stop and ask the administrator for the approved signed or otherwise permitted distribution. If both Group Policy scopes are `Undefined`, the workstation policy permits it, and the effective policy blocks locally cloned scripts, use `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` in this standard-user session, then confirm with `Get-ExecutionPolicy`. Stop if policy still blocks execution or an administrator requires a signed script. Close the session when finished to discard the process setting.

Use the python.org Python 3.12 x64 installation with its `py.exe` launcher. `Get-Command py.exe -CommandType Application` must resolve to the official launcher. If it is absent, use the verified absolute Python 3.12 x64 executable with `-m venv` in place of `py -3.12 -m venv`.

~~~powershell
git clone --single-branch --branch codex/phase-02b-hdr2-r1-winprep-r2 https://github.com/2013tib-droid/Xauusd.git Xauusd-WINPREP-R2
if ($LASTEXITCODE -ne 0) { throw 'Clone failed' }
Set-Location Xauusd-WINPREP-R2
$approvedSha = Read-Host 'Enter the full SHA from the independent re-audit handoff'
if ($approvedSha -cnotmatch '^[0-9a-f]{40}$') { throw 'Expected a full lowercase Git SHA' }
git switch --detach $approvedSha
if ($LASTEXITCODE -ne 0) { throw 'Pinned checkout failed' }
if ((git rev-parse HEAD) -cne $approvedSha) { throw 'Wrong checkout' }
if (git status --porcelain) { throw 'Checkout must be clean' }
py -3.12 -m venv "$env:LOCALAPPDATA\Hdr2Venv"
if ($LASTEXITCODE -ne 0) { throw 'Python environment failed' }
$python = "$env:LOCALAPPDATA\Hdr2Venv\Scripts\python.exe"
& $python -c "import sys, struct; assert sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8"
if ($LASTEXITCODE -ne 0) { throw 'Expected Python 3.12 x64' }
$root = "$env:LOCALAPPDATA\Hdr2 Private"
New-Item -ItemType Directory -Force -Path $root -ErrorAction Stop | Out-Null
whoami
icacls "$root"
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect private-root ACL' }
icacls "$root" /verify
if ($LASTEXITCODE -ne 0) { throw 'Invalid private-root ACL' }
w32tm /query /status /verbose
if ($LASTEXITCODE -ne 0) { throw 'Windows time status unavailable' }
w32tm /query /source
if ($LASTEXITCODE -ne 0) { throw 'Windows time source unavailable' }
$common = @{ Python=$python; Root=$root }
~~~

Expect `icacls` to report one successfully processed file and zero failures in an English installation. Verify the account shown by `whoami` has inherited or explicit Modify or Full Control for child files and folders. The intended service or administrator principals may have their managed access. Stop if other ordinary users, Everyone, Authenticated Users, or broad groups can read or change the root or its children. Stop if the root or an ancestor is a junction, symlink, sync path or network share. Have the administrator review ambiguous inherited entries and remove inappropriate access through the approved configuration.

For `w32tm`, expect an organization-approved time source, leap indicator 0, a valid synchronized stratum from 1 through 15, and a recent successful sync within twice the configured poll interval. Stop on free-running or local CMOS clock, no successful sync, leap indicator 3, an unavailable service, or an unapproved source. If the time source supports an authorized NTP query, confirm a maximum absolute offset of one second with `w32tm /stripchart /computer:<approved-NTP-host> /samples:5 /dataonly`, substituting the approved host. Stop for failed or out-of-tolerance samples. This checks the workstation clock. Provider historical UTC requires separate evidence.

Hosted Windows smoke exercises the launchers, synthetic preflight, and mocked or local preparation with temporary fixtures. It cannot verify the owner's executable, desktop strategy sandbox, ACLs, time service, broker account, connection, or historical data.

## Local preflight and connectivity-only checks

For XM, install the pinned packages in the selected virtual environment. Use the exact official executable and demo server from the terminal UI. For JForex, confirm the official client build in About and the API version 2.13.99. Verify the vendor JAR hash and set the desktop strategy files directory to the same absolute private root. Leave JForex strategy **Full access** disabled. Each preflight must exit 0 and emit a JSON object with `status` equal to `PREPARATION_OK`, the pinned `repository_sha`, expected `python_executable`, `powershell`, `writable_root`, positive `free_bytes` meeting the selected stage reserve, and an ISO UTC `utc_now`. XM must report the selected `terminal`. JForex must report `api_version` 2.13.99, the pinned `api_sha256`, and `desktop_connectivity` equal to `NOT VERIFIED`. Stop at the first failure and review the local diagnostic. The default preflight performs local checks. See the pinned [vendor API JAR](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar).

~~~powershell
& $python -m pip install 'MetaTrader5==5.0.6231' 'numpy==2.5.5'
if ($LASTEXITCODE -ne 0) { throw 'XM package installation failed' }
$terminal = Read-Host 'Absolute XM terminal64.exe path'
$server = Read-Host 'Exact XM demo server'
$xm = @{ Terminal=$terminal; Server=$server }
.\scripts\windows\00_preflight.ps1 @common -Provider XM -Terminal $terminal
$xmPreflight = $LASTEXITCODE
if ($xmPreflight -ne 0) { throw "XM preflight exit $xmPreflight" }

$jfx = Read-Host 'Absolute JForex executable or shortcut path'
$jar = Read-Host 'Absolute path to the official API 2.13.99 JAR'
if ((Get-FileHash -LiteralPath $jar -Algorithm SHA256).Hash.ToLowerInvariant() -cne 'bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2') { throw 'Vendor JAR fingerprint mismatch' }
.\scripts\windows\00_preflight.ps1 @common -Provider JForex -JForex $jfx -ApiJar $jar
$jforexPreflight = $LASTEXITCODE
if ($jforexPreflight -ne 0) { throw "JForex preflight exit $jforexPreflight" }
~~~

XM discovery requires the existing authorized demo session. Omit **-Symbol**, **-Run**, **-Resume**, **-Window** and **-ApproveHistory**. The expected result is **SELECT_EXPLICIT_SYMBOL** with exit 2 and a candidate list. Stop there and verify the exact visible XAU/USD spot/CFD symbol and zero start/expiry fields in Market Watch. Stop on **AUTH_FAILURE**, **DISCONNECTED**, unexpected identity or ambiguity. For JForex, use the official demo UI to confirm the XAU/USD subscription, current quotes and UTC display. Stop before starting any strategy. These checks make no historical requests.

~~~powershell
.\scripts\windows\01_xm_probe.ps1 @common @xm
$discoveryExit = $LASTEXITCODE
Write-Host "XM discovery exit $discoveryExit"
~~~

## Historical stages after independent review and owner approval

| Stage | Scope | Approval argument |
|---|---|---|
| Historical Probe | Five minutes from 14:00 UTC on the selected date | -ApproveHistory ACQUIRE-HISTORICAL-PROBE |
| Bounded Pilot | One hour from 14:00 UTC on the selected date | -ApproveHistory ACQUIRE-BOUNDED-PILOT |
| Full | January 2020 through November 2026. MT5 uses the fixed full range. JForex prepares calendar-month windows. | -AuthorizeFull ACQUIRE-2020-01-TO-2026-11 |

For Probe or Pilot always pass **-Window** with the single owner-approved date. Supported dates are 2020-01-15, 2020-03-09, 2023-03-13, 2026-03-09 and 2026-11-30. Use a fresh short **-Run** for each new operation. XM defaults to M1. Set **-Ticks** on **02_xm_acquire.ps1** only if the written approval includes ticks. Full requires a separate release, the fixed range with **-Window** omitted, and at least 8 GiB for XM M1 or 250 GiB for tick or JForex acquisition. All stages require at least 1 GiB and an authorized demo session.

~~~powershell
$symbol = Read-Host 'Exact confirmed XM spot XAU/USD symbol'
# Run only the one approved stage. Record the exit immediately.
.\scripts\windows\01_xm_probe.ps1 @common @xm -Symbol $symbol -Run xm-probe-1 -Window 2026-11-30 -ApproveHistory ACQUIRE-HISTORICAL-PROBE
$probeExit = $LASTEXITCODE

.\scripts\windows\02_xm_acquire.ps1 @common @xm -Symbol $symbol -Run xm-pilot-1 -Stage Pilot -Window 2026-11-30 -ApproveHistory ACQUIRE-BOUNDED-PILOT
$pilotExit = $LASTEXITCODE
~~~

Only **02_xm_acquire.ps1** takes **-Evidence**. For an approved pilot with a reviewed bundle, pass the absolute JSON file path and a fresh run name on the first invocation.

~~~powershell
$bundle = Join-Path $root 'xm-evidence\evidence.json'
.\scripts\windows\02_xm_acquire.ps1 @common @xm -Symbol $symbol -Run xm-mapped-1 -Stage Pilot -Window 2026-11-30 -ApproveHistory ACQUIRE-BOUNDED-PILOT -Evidence $bundle
$mappedExit = $LASTEXITCODE
~~~

For JForex Pilot, prepare the single window. To prepare a separately approved Probe, use **-Stage Probe**, the Probe acknowledgement in the table and a distinct run name. Preparation emits the private **settings_file**, folder, bounds, stage, build, session UUID and absolute approval file path. Exit 0 means preparation succeeded.

~~~powershell
$clientBuild = Read-Host 'Exact numeric JForex About build'
$jf = @{ JForex=$jfx; ApiJar=$jar; ClientBuild=$clientBuild }
.\scripts\windows\03_jforex_prepare.ps1 @common @jf -Run jf-pilot-1 -Stage Pilot -Window 2026-11-30 -ApproveHistory ACQUIRE-BOUNDED-PILOT
$prepareExit = $LASTEXITCODE
if ($prepareExit -ne 0) { throw "JForex preparation exit $prepareExit" }
~~~

After successful preparation and only under the written approval, import and compile **scripts/JForexHistoryExport.java** as a local strategy. Use the emitted **start_utc**, **end_exclusive_utc**, **folder**, **stage**, **session_id**, **client_build** and **approval_file** values for **startUtc**, **endUtc**, **folder**, **stage**, **sessionId**, **clientBuild** and **approvalFile**. Set **environment** to **DEMO** and **apiVersion** to **2.13.99**. Stop if the strategy files root, demo feed, approved file or any editor value differs. Normal completion prints counts for observed, unclassified empty and excluded-row chunks. Treat **AUTHORIZATION_REQUIRED**, **OUTPUT_COLLISION**, **RAW_FINGERPRINT_MISMATCH**, **RECEIPT_MISMATCH**, **HISTORY_API_ERROR**, or **LOCAL_IO_FAILURE** as stop conditions. An observed chunk still requires independently verified coverage.

## Interruption, integrity failure and evidence review

Stop XM with Ctrl+C and use **Stop** in the JForex editor. Keep all files including **interrupted** archives and record the exit or console message privately. For XM, repeat the precise original launcher command and add **-Resume**. Keep the same commit, terminal, feed, products, destination, bounds and evidence revision. For JForex, repeat the exact prepare command with **-Resume**. If it succeeds and the same desktop session remains in use, restart with identical settings. Keep the operation folder and its execution results. Keep each export's sibling `<folder>.mt5-commitment.sqlite` or `<folder>.jforex-commitment` with its original private path. If an MT5 SQLite `-journal` sidecar is present, preserve it with the database. Retain versioned custody separately from raw export copies and review packages. Stop on a missing store, unexpected generation, missing evidence, or mismatch. Leave pre-R2 evidence in place for separate review. R2 does not adopt it into a new commitment. The legacy historical entry points are disabled. Use the launchers below the appropriate approval gate; XM discovery remains available without historical authorization.

A registered MT5 interruption resumes from verified bytes. Staging from before registration is archived and may be retried. An unregistered published `.pending` requires manual review. If an MT5 operation result records a finished window and its plan or commitment store is missing, the launcher requires manual review. An orphan CSV without a matching publication record, edited approval, missing snapshot, invalid chain, changed desktop session or uncertain identity requires stopping and preserving the whole operation. Ask QA to review it before starting a fresh approved run. Leave existing files in place. Keep at least the applicable disk reserve.

| Exit | Action |
|---|---|
| 0 | Inspect the operation, receipts and diagnostics. Export status alone does not qualify a provider. |
| 2 | Stop and inspect preflight, authorization, fingerprint, or provider error. XM discovery has the documented SELECT_EXPLICIT_SYMBOL exception. |
| 3 | Stop on unclassified missing data. Independently verify the calendar and data extent. |
| 4 | Stop for evidence review. Inspect clock, coverage or replay diagnostics. |
| 130 | Interrupted. Use the identical authorized resume procedure above. |

After the exporter is stopped and private continuity checks pass, use fresh destination names for validation and packaging. Choose **mt5** or **jforex** and the exact generated source folder. Check every exit immediately. Review **manifest.json**, **coverage.json**, **validation.json** and **raw-inventory.json**. Check the ZIP SHA-256 and internal **SHA256SUMS** locally. Send only reviewed, approved metadata through the agreed private channel.

~~~powershell
.\scripts\windows\04_validate_exports.ps1 @common -Source mt5 -InputFolder xm-pilot-1-20261130 -Destination xm-validation-1
$validateExit = $LASTEXITCODE
if ($validateExit -ne 0) { throw "Review validation exit $validateExit before packaging" }
.\scripts\windows\05_package_evidence.ps1 @common -Source mt5 -InputFolder xm-pilot-1-20261130 -Destination xm-package-1
$packageExit = $LASTEXITCODE
if ($packageExit -ne 0) { throw "Review package exit $packageExit before sharing" }
Get-FileHash (Join-Path $root 'xm-package-1\evidence.zip') -Algorithm SHA256
Get-Content (Join-Path $root 'xm-package-1\evidence.zip.sha256')
~~~

For the JForex equivalent, supply **-Source jforex -InputFolder jf-pilot-1-20261130** and fresh JForex destination names. Clock offsets, quiet periods and coverage require separate evidence. Local samples, stable repeats and empty responses leave historical UTC and market closure unverified.

## Private evidence bundle format

Build the private evidence bundle with the following fields. Place each referenced artifact beside the JSON file. Compute lowercase digests with `(Get-FileHash $file -Algorithm SHA256).Hash.ToLowerInvariant()`. The exporter verifies local artifact hashes. The owner and QA must independently establish their authority, coverage and applicability.

| Field | Format and evidence required |
|---|---|
| `schema`, `revision`, `identity` | Schema `1`, an immutable owner revision string, and the exact `identity` object from the R1 raw pilot plan. |
| `artifacts` | Object mapping SHA-256 digests to local basenames. Keep each artifact private. |
| `active_sessions` | Entries with `start`, `end`, `evidence`. Use minute-aligned UTC bounds and the digest of a dated quote-session notice for the intended feed. A bundle with only active-session evidence can be used for the clock diagnostic. |
| `clock` | Chronological, non-overlapping entries with the same fields plus `season` (`summer` or `winter`), `request_offset_minutes` and `source_offset_minutes`. Evidence must support both offsets, both seasons and applicable historical periods including transition dates, for the actual SDK, terminal build, server and symbol. The SDK query epoch is UTC plus request offset. The converted record is source epoch minus source offset. Zero also requires evidence. |
| `closures` | Entries with the same UTC bounds and an `evidence` digest for the authoritative, dated closure on this feed. Include holiday and maintenance exceptions as applicable. |
| `coverage` | Optional object keyed by checkpoint basename without `.json`. Each entry has `row_count`, `sha256`, `evidence`. Independently establish complete expected owned-row count and canonical SDK CSV SHA-256 for the exact chunk, including the inclusive SDK endpoint response if present. An R1 read or a second matching R1 read alone is insufficient. |
