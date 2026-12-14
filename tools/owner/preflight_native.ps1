<#
.SYNOPSIS
  Preflight uji native Windows (L8 / W-NAT / DC-IQA-01). READ-ONLY.

.DESCRIPTION
  Versi kanonik dari preflight ronde 2 (bukti: reports/owner_evidence_20261212_r2/env/).
  Tidak mengubah apa pun: tidak menyinkronkan jam, tidak menutup aplikasi, tidak
  menginstal software. Exit 0 = semua syarat OK; 1 = ada [GAGAL]; hasil ditulis ke
  layar dan, bila -Keluaran diberikan, ke berkas teks.

  Syarat (gate):
    1. HEAD worktree = SHA kandidat, worktree bersih, bukan checkout bersama.
    2. Python venv 3.12.10 x64 (sama dengan CI Windows), pip check bersih.
    3. RAM bebas >= 2 GiB, C: bebas >= 40 GiB, CPU rata-rata <= 25 %, MT5 tertutup.
    4. Charger tersambung.
    5. Jam: W32Time tersinkron ke NTP (bukan "Local CMOS Clock") dan selisih
       dengan header Date HTTPS <= 2 dtk.
    6. Jaringan non-kantor: NTP (UDP 123) bisa dijangkau. Wi-Fi kantor GUEST memblokir
       UDP 123 (laporan ronde 2 §3), jadi gate ini sekaligus membedakan jaringan.
  Info (bukan gate): host PowerShell, pwsh, SSID, jam Python, basetemp.

  PowerShell 5.1 atau 7:
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\preflight_native.ps1 `
      -Venv <path venv> -Sha <sha40> [-Repo <worktree>] [-Keluaran <berkas.txt>]
#>
param(
  [Parameter(Mandatory = $true)][string]$Venv,
  [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{7,40}$')][string]$Sha,
  [string]$Repo = (Get-Location).Path,
  [string]$Keluaran = '',
  [double]$MinRamGiB = 2.0,
  [double]$MinDiskGiB = 40,
  [int]$MaxCpu = 25,
  [double]$MaxClockOffsetS = 2.0
)
$ErrorActionPreference = 'Continue'
$script:fail = 0
$script:lines = New-Object System.Collections.Generic.List[string]
function Emit($m) { Write-Host $m; $script:lines.Add($m) }
function Gate($ok, $msg) { if ($ok) { Emit "[OK]    $msg" } else { Emit "[GAGAL] $msg"; $script:fail++ } }
function Info($msg) { Emit "[INFO]  $msg" }

Emit ("Preflight native L8 - {0} (jam lokal laptop)" -f (Get-Date -Format o))

# 1. Kode dipatok
$head = (git -C $Repo rev-parse HEAD 2>$null)
if ($head) { $head = $head.Trim() } else { $head = '' }
Gate ($head.StartsWith($Sha)) "HEAD '$head' = SHA kandidat $Sha"
$dirty = git -C $Repo status --porcelain --untracked-files=no 2>$null
Gate (-not $dirty) "worktree bersih (tanpa perubahan tracked)"
Gate ($Repo -notlike '*COWORK OS\XAUUSD*') "bukan checkout bersama yang dipakai sesi paralel"

# 2. Interpreter
$py = Join-Path $Venv 'Scripts\python.exe'
Gate (Test-Path $py) "venv ada: $py"
if (Test-Path $py) {
  $ver = (& $py -c "import sys, platform; print(sys.version.split()[0], platform.machine())").Trim()
  Gate ($ver -eq '3.12.10 AMD64') "Python $ver (CI Windows = 3.12.10 AMD64; 3.13 hanya diagnosis, bukan bukti)"
  & $py -m pip check --disable-pip-version-check | Out-Null
  Gate ($LASTEXITCODE -eq 0) "pip check bersih"
  Info ("jam Python: " + (& $py -c "import time; print({n: (time.get_clock_info(n).implementation, time.get_clock_info(n).resolution) for n in ('monotonic', 'perf_counter')})"))
}

# 3. Sumber daya
$os = Get-CimInstance Win32_OperatingSystem
$ram = $os.FreePhysicalMemory / 1MB
Gate ($ram -ge $MinRamGiB) ("RAM bebas {0:N2} GiB >= {1} (ronde 2: 1,33 GiB = GAGAL)" -f $ram, $MinRamGiB)
$disk = (Get-PSDrive C).Free / 1GB
Gate ($disk -ge $MinDiskGiB) ("C: bebas {0:N1} GiB >= {1}" -f $disk, $MinDiskGiB)
$samples = 1..5 | ForEach-Object {
  (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
  Start-Sleep -Milliseconds 800
}
$cpu = ($samples | Measure-Object -Average).Average
Gate ($cpu -le $MaxCpu) ("CPU rata-rata {0:N0}% <= {1}% (DC-IQA-01 gagal 10/10 saat CPU penuh)" -f $cpu, $MaxCpu)
Gate (-not (Get-Process terminal64 -ErrorAction SilentlyContinue)) "terminal MT5 tertutup"
$logical = (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors
Info ("CPU logis: {0}; RAM total {1:N2} GiB" -f $logical, ($os.TotalVisibleMemorySize / 1MB))
$heavy = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -in @('chrome', 'msedge', 'Code', 'python', 'pythonw', 'pytest') }
Info ("proses berat yang masih jalan: " + (($heavy | Group-Object ProcessName | ForEach-Object { "$($_.Name)x$($_.Count)" }) -join ', '))

# 4. Daya
Add-Type -AssemblyName System.Windows.Forms
$pw = [System.Windows.Forms.SystemInformation]::PowerStatus
Gate ($pw.PowerLineStatus -eq 'Online') ("charger tersambung (baterai {0}%; jangan dicabut selama uji)" -f [int]($pw.BatteryLifePercent * 100))
$scheme = (powercfg /getactivescheme 2>$null) -join ' '
Info "skema daya: $scheme"

# 5. Jam
$w32 = (w32tm /query /status 2>$null) -join "`n"
Gate (($w32 -match 'Source:') -and ($w32 -notmatch 'Local CMOS Clock') -and ($w32 -notmatch 'Free-running')) "W32Time tersinkron ke sumber NTP (bukan Local CMOS Clock)"
try {
  $resp = Invoke-WebRequest https://www.google.com/generate_204 -UseBasicParsing -TimeoutSec 10
  $d = [datetime]::Parse($resp.Headers['Date']).ToUniversalTime()
  $off = ((Get-Date).ToUniversalTime() - $d).TotalSeconds
  Gate ([math]::Abs($off) -le $MaxClockOffsetS) ("selisih jam vs header Date Google {0:N1} dtk (<= {1})" -f $off, $MaxClockOffsetS)
} catch {
  Gate $false "header Date HTTPS tidak terbaca; selisih jam tidak bisa diukur"
}

# 6. Jaringan non-kantor (UDP 123)
$strip = (w32tm /stripchart /computer:time.windows.com /dataonly /samples:1 2>&1) -join ' '
Gate (($strip -match '[+-]\d+\.\d+s') -and ($strip -notmatch 'error')) "NTP UDP 123 ke time.windows.com terjangkau (bukan Wi-Fi kantor)"
$ssid = (netsh wlan show interfaces 2>$null | Select-String '^\s*SSID\s*:' | Select-Object -First 1)
Info ("Wi-Fi: " + $(if ($ssid) { $ssid.Line.Trim() } else { 'tidak ada / kabel' }))

# Info lain
Info ("host PowerShell: {0} {1}" -f $PSVersionTable.PSEdition, $PSVersionTable.PSVersion)
Info ("pwsh: " + $(if (Get-Command pwsh -ErrorAction SilentlyContinue) { 'ada' } else { 'tidak ada (tidak wajib: fixture memakai Windows PowerShell 5.1, ENV-PWSH-01)' }))
$tmpPytest = Join-Path $env:TEMP "pytest-of-$env:USERNAME"
$old = (Get-ChildItem $tmpPytest -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1MB
Info ("{0} sekarang {1:N0} MB; selalu pakai --basetemp eksplisit" -f $tmpPytest, $old)

Emit ""
Emit "Preflight selesai: $script:fail syarat GAGAL."
if ($Keluaran) { $script:lines | Out-File -Encoding utf8 $Keluaran }
exit [int]($script:fail -gt 0)
