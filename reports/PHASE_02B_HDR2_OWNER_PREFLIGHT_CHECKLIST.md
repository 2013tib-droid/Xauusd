# Phase 02B HDR2 owner preflight checklist

Perform this checklist as a standard Windows user. It ends after offline provider preflight. Disconnect any existing terminal sessions and keep both trading clients closed while following it. Use official installer and package sources. If a client requires a connection to complete setup or reveal a setting, pause that part and record it as pending. Keep a private record of each item, its result and any reason for stopping.

## 1. Check the workstation and pin R3

Use a maintained Windows 10 or 11 x64 installation, Git, Windows PowerShell 5.1 Desktop or a supported PowerShell 7.x Core release, and python.org Python 3.12 x64. Run the commands in an x64, standard-user PowerShell session.

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
[Environment]::Is64BitProcess
Get-ExecutionPolicy -List
Get-ExecutionPolicy
git --version
Get-Command py.exe -CommandType Application
```

Expect 5.1 Desktop or 7.x Core and process bitness `True`. If Group Policy blocks scripts or requires signing, stop for an administrator-approved distribution. If both policy scopes `MachinePolicy` and `UserPolicy` are `Undefined` and local policy permits it, an execution-policy block on locally cloned scripts can be addressed with `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`. Recheck the effective policy. Stop if it still blocks execution.

The SHA below is the published R3 implementation pin for preparation. The R3 owner runbook's example clone command still selects the R2 branch. Use the following commands for R3.

```powershell
Set-Location $env:LOCALAPPDATA
$pin = '3eb7bd9a3f6eb6c228287c0b916f04819af2755b'
git clone --single-branch --branch codex/phase-02b-hdr2-r1-winprep-r3 https://github.com/2013tib-droid/Xauusd.git Xauusd-HDR2-R3
if ($LASTEXITCODE -ne 0) { throw 'Clone failed' }
Set-Location Xauusd-HDR2-R3 -ErrorAction Stop
git switch --detach $pin
if ($LASTEXITCODE -ne 0) { throw 'Could not check out R3' }
$head = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $head -cne $pin) { throw 'Candidate SHA mismatch' }
$dirty = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Expected a clean checkout' }

$venv = Join-Path $env:LOCALAPPDATA 'Hdr2R3Venv'
py -3.12 -m venv $venv
if ($LASTEXITCODE -ne 0) { throw 'Could not create virtual environment' }
$python = Join-Path $venv 'Scripts\python.exe'
& $python -c "import sys, struct; assert sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8; print(sys.version, sys.executable)"
if ($LASTEXITCODE -ne 0) { throw 'Expected Python 3.12 x64' }
```

Use the verified absolute Python 3.12 executable for `-m venv` if the official `py.exe` launcher is absent. Stop on existing destination conflicts, unexpected executable paths, SHA or checkout differences, or an unsupported runtime.

## 2. Check private NTFS storage and time

```powershell
$root = Join-Path $env:LOCALAPPDATA 'Hdr2 R3 Private'
New-Item -ItemType Directory -Force -Path $root -ErrorAction Stop | Out-Null
$item = Get-Item -LiteralPath $root -Force -ErrorAction Stop
$drive = [System.IO.DriveInfo]::new($item.PSDrive.Root)
if ($drive.DriveType -ne 'Fixed' -or $drive.DriveFormat -ne 'NTFS') { throw 'Expected local fixed NTFS storage' }
while ($item) {
    if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { throw "Redirected storage path $item" }
    $item = $item.Parent
}
whoami
icacls $root
if ($LASTEXITCODE -ne 0) { throw 'ACL read failed' }
icacls $root /verify
if ($LASTEXITCODE -ne 0) { throw 'ACL verification failed' }
$drive | Select-Object Name, DriveFormat, AvailableFreeSpace
if ($drive.AvailableFreeSpace -lt 1GB) { throw 'Less than 1 GiB free' }
w32tm /query /status /verbose
if ($LASTEXITCODE -ne 0) { throw 'Time status unavailable' }
w32tm /query /source
if ($LASTEXITCODE -ne 0) { throw 'Time source unavailable' }
```

Keep the private root outside Git, shared drives and sync folders. The current user needs Modify or Full Control for child items. Stop if other ordinary users or broad groups have access, permissions are ambiguous, a path is redirected, or the drive is unsuitable. Keep at least 1 GiB free for preflight and any later approved stage. Later Full thresholds are 8 GiB for XM M1 and 250 GiB for ticks or JForex. Record actual free bytes before any separately approved stage.

Expect the approved time source, leap indicator 0, stratum 1–15 and a successful sync within twice the poll interval. Stop on local/free-running clock, failed or stale sync, unavailable service or an unapproved source. If permitted by the administrator, check five samples against the approved NTP host via `w32tm /stripchart /computer:HOST /samples:5 /dataonly` and stop for errors or any absolute offset above one second. This verifies the workstation clock only.

## 3. Prepare the tools and run local preflight

- **XM MT5.** Install the official XM x64 MT5 terminal and locate `terminal64.exe` from the shortcut target. Keep automated trading disabled. Use the pinned SDK and NumPy in the dedicated environment.
- **JForex.** Install official Dukascopy JForex Desktop and locate its executable or shortcut. Record the client build from About when accessible offline and verify API 2.13.99. Confirm the desktop strategy files directory is the exact private root and keep strategy Full access disabled. Defer settings that cannot be verified with the client offline. Use the vendor JAR artifact linked below. [JForex API 2.13.99](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar)

```powershell
& $python -m pip install 'MetaTrader5==5.0.6231' 'numpy==2.5.5'
if ($LASTEXITCODE -ne 0) { throw 'XM package installation failed' }
& $python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
$terminal = Read-Host 'Absolute XM terminal64.exe path'
$jfx = Read-Host 'Absolute JForex executable or shortcut path'
$jar = Read-Host 'Absolute path to official API 2.13.99 JAR'
$hash = (Get-FileHash -LiteralPath $jar -Algorithm SHA256 -ErrorAction Stop).Hash
if ($hash -ine 'bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2') { throw 'Vendor JAR fingerprint mismatch' }

$common = @{ Python = $python; Root = $root }
.\scripts\windows\00_preflight.ps1 @common -Provider XM -Terminal $terminal
if ($LASTEXITCODE -ne 0) { throw 'XM preflight failed' }
.\scripts\windows\00_preflight.ps1 @common -Provider JForex -JForex $jfx -ApiJar $jar
if ($LASTEXITCODE -ne 0) { throw 'JForex preflight failed' }
```

Use `00_preflight.ps1` with the arguments shown. The expected output per provider is exit 0 and JSON with `status=PREPARATION_OK`, the R3 `repository_sha`, the selected `python_executable`, the actual `powershell` runtime, the private `writable_root`, `free_bytes` at or above the reserve, and ISO UTC `utc_now`. XM must show the expected `terminal`. JForex must show the API version and matching SHA-256, with `desktop_connectivity=NOT VERIFIED`. Stop on any mismatch or missing field. Record the Windows build, terminal/build identifiers, free bytes, ACL and clock checks, and sanitized diagnostics privately. Keep credentials, local identity details and evidence outside Git.

## Separate approval gates

Stop after recording the preflight. Omit `-CheckNetwork`, broker sign-in, XM symbol discovery and JForex session checks in this task. These require a separately authorized connectivity exercise. Starting either exporter, preparing historical JForex launch settings, requesting Probe or Pilot history, starting or resuming Full acquisition, and sending evidence require the applicable separate approval. Confirm independent re-audit of the exact implementation and stage-specific written owner authorization before any historical execution. Provider qualification and Phase 04 each require their own decision. Preserve the entire operation and its sibling commitment store and SQLite journal if evidence is missing or ambiguous. [R3 owner runbook](PHASE_02B_HDR2_OWNER_RUNBOOK.md)
