# Preflight uji native Windows (laptop owner) - READ-ONLY. Jalankan sebelum tiap uji native (L8/W-NAT, Drive, MT5).
# Tidak mengubah apa pun. Keluar 0 = boleh lanjut, 1 = ada syarat GAGAL (baca baris [GAGAL]).
# Pemakaian:  powershell -NoProfile -ExecutionPolicy Bypass -File preflight_uji_native.ps1 -Venv <path venv> -Sha <commit>
param([Parameter(Mandatory)] [string]$Venv, [Parameter(Mandatory)] [string]$Sha, [string]$Repo = (Get-Location).Path,
      [double]$MinRamGiB = 2.0, [double]$MinDiskGiB = 40, [int]$MaxCpu = 25)
$fail = 0
function Test-Gate($ok, $msg) { if ($ok) { "[OK]    $msg" } else { "[GAGAL] $msg"; $script:fail++ } }
function Write-Info($msg) { "[INFO]  $msg" }

# 1. Kode yang diuji dipatok
$head = (git -C $Repo rev-parse HEAD).Trim(); $dirty = git -C $Repo status --porcelain --untracked-files=no
Test-Gate ($head.StartsWith($Sha)) "HEAD $head = SHA yang diminta $Sha"
Test-Gate (-not $dirty) "worktree bersih (tanpa perubahan tracked)"
Test-Gate ($Repo -notlike '*COWORK OS\XAUUSD*') "bukan checkout bersama (dipakai sesi paralel)"

# 2. Interpreter dan dependency
$py = Join-Path $Venv 'Scripts\python.exe'
Test-Gate (Test-Path $py) "venv ada: $py"
if (Test-Path $py) {
  $ver = (& $py -c "import sys;print(sys.version.split()[0])").Trim()
  Test-Gate ($ver -eq '3.12.10') "Python $ver (CI Windows = 3.12.10; 3.13 hanya untuk diagnosis)"
  & $py -m pip check --disable-pip-version-check | Out-Null; Test-Gate ($LASTEXITCODE -eq 0) "pip check bersih"
}
Write-Info ("pwsh: " + $(if (Get-Command pwsh -EA 0) { 'ada' } else { 'TIDAK ADA -> 5 tes windows_store akan ERROR (diketahui, ENV-PWSH-01)' }))

# 3. Sumber daya
$os = Get-CimInstance Win32_OperatingSystem
$ram = $os.FreePhysicalMemory / 1MB; Test-Gate ($ram -ge $MinRamGiB) ("RAM bebas {0:N2} GiB >= {1}" -f $ram, $MinRamGiB)
$disk = (Get-PSDrive C).Free / 1GB; Test-Gate ($disk -ge $MinDiskGiB) ("C: bebas {0:N1} GiB >= {1} (suite Drive menulis 25 MiB/tes)" -f $disk, $MinDiskGiB)
$cpu = (1..5 | ForEach-Object { (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average; Start-Sleep -Milliseconds 800 } | Measure-Object -Average).Average
Test-Gate ($cpu -le $MaxCpu) ("CPU rata-rata {0:N0}% <= {1}% (DC-IQA-01 gagal 10/10 saat CPU penuh)" -f $cpu, $MaxCpu)
Test-Gate (-not (Get-Process terminal64 -EA 0)) "terminal MT5 tertutup (kecuali uji MT5)"

# 4. Daya dan jam
Add-Type -AssemblyName System.Windows.Forms
$pw = [System.Windows.Forms.SystemInformation]::PowerStatus
Test-Gate ($pw.PowerLineStatus -eq 'Online') ("charger tersambung (baterai {0}% - jangan dicabut selama uji)" -f [int]($pw.BatteryLifePercent * 100))
$w32 = w32tm /query /status 2>$null | Out-String
Test-Gate ($w32 -notmatch 'Local CMOS Clock') "W32Time sinkron ke sumber NTP (bukan Local CMOS Clock)"
try { $d = [datetime](Invoke-WebRequest https://www.google.com/generate_204 -UseBasicParsing -TimeoutSec 10).Headers.Date
      $off = ((Get-Date).ToUniversalTime() - $d.ToUniversalTime()).TotalSeconds
      Test-Gate ([math]::Abs($off) -le 2) ("selisih jam vs header Date Google {0:N1} dtk (<= 2)" -f $off) }
catch { Write-Info "header Date tidak terbaca (jaringan); selisih jam tidak diukur" }

# 5. Temp dan basetemp
$bt = Join-Path $env:LOCALAPPDATA "QuantLab\basetemp-$($Sha.Substring(0,7))-$(Get-Date -f yyyyMMddHHmm)"
Write-Info "pakai --basetemp `"$bt`" (buat parent dulu; default %TEMP%\pytest-of-Aitecf\pytest-current = Access denied)"
$old = (Get-ChildItem "$env:TEMP\pytest-of-Aitecf" -Recurse -File -Force -EA 0 | Measure-Object Length -Sum).Sum / 1MB
Write-Info ("%TEMP%\pytest-of-Aitecf sekarang {0:N0} MB (bersihkan basetemp milik sendiri setelah tiap batch)" -f $old)

"`nPreflight selesai: $fail syarat GAGAL."; exit [int]($fail -gt 0)
