# Peluncur seri jam B22 baru (disposisi IQA atas AUTO-FAIL #178). USULAN: belum dipasang di host.
# Beda dengan Mulai-SeriJam.ps1: semua lokasi berupa parameter, pengukur dari worktree alat #179
# (bukan K2), cek silang ke CSV baru, dan -Baru menolak CSV yang sudah ada.
# Jalankan dari sesi RDP Administrator (Windows PowerShell). Jangan resync manual (CLK-BOOT-01).
param(
    [Parameter(Mandatory = $true)][string]$Worktree,   # mis. C:\QuantLab\wt-b22b (detached di merge #179)
    [Parameter(Mandatory = $true)][string]$ConfigPath, # mis. C:\QuantLab\config\vps.config.b22-20261220.psd1
    [Parameter(Mandatory = $true)][string]$Evidence,   # harus sama dengan Paths.Evidence di konfigurasi
    [Parameter(Mandatory = $true)][double]$Hours,
    [switch]$Baru                                     # awal seri: tolak bila CSV sudah ada
)
$ErrorActionPreference = 'Stop'
$git = 'C:\Program Files\Git\cmd\git.exe'
$measure = Join-Path $Worktree 'deployment\vps\scripts\Measure-QuantLabClock.ps1'
$seri = Join-Path $Evidence ("clock-series-{0}.csv" -f $env:COMPUTERNAME)
$silang = Join-Path $Evidence 'clock-crosscheck.csv'
if (-not (Test-Path -LiteralPath $measure)) { throw "PENGUKUR_TIDAK_ADA $measure" }
if (-not (Test-Path -LiteralPath $Evidence)) { throw "EVIDENCE_TIDAK_ADA $Evidence" }
if ([IO.File]::ReadAllText($ConfigPath) -notmatch [regex]::Escape("'$Evidence'")) { throw 'EVIDENCE_TIDAK_COCOK_DENGAN_KONFIGURASI' }
if ($Baru -and ((Test-Path -LiteralPath $seri) -or (Test-Path -LiteralPath $silang))) { throw 'CSV_SUDAH_ADA (seri baru wajib CSV baru)' }
$jalan = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -match 'Measure-QuantLabClock|Cek-SilangJam' }
if ($jalan) { throw ('SUDAH_JALAN PID ' + (($jalan | ForEach-Object ProcessId) -join ', ')) }
$head = (& $git -C $Worktree rev-parse HEAD).Trim()
$c1 = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$measure`" -ConfigPath `"$ConfigPath`" -Hours $Hours -IntervalSeconds 300"
$c2 = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"C:\QuantLab\tools\Cek-SilangJam.ps1`" -Hours $Hours -Csv `"$silang`""
$a = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{ CommandLine = $c1; CurrentDirectory = $Evidence }
$b = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{ CommandLine = $c2; CurrentDirectory = $Evidence }
if ($a.ReturnValue -ne 0 -or $b.ReturnValue -ne 0) { throw "WMI_CREATE_GAGAL rc $($a.ReturnValue)/$($b.ReturnValue)" }
"{0} mulai seri PID {1}, cek-silang PID {2}, alat {3}, boot {4}, hours {5}, baru {6}" -f [DateTime]::UtcNow.ToString('o'),
    $a.ProcessId, $b.ProcessId, $head, (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o'),
    $Hours, [bool]$Baru | Tee-Object -Append (Join-Path $Evidence 'jalan.log')
