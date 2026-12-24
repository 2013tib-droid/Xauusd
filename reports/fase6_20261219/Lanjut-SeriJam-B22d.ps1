# Entry point khusus B22d. Sama dengan peluncur B22c kecuali jalur dan kunci peluncuran.
# Kolektor memiliki loop kesiapan sendiri. Peluncur tidak menunggu atau menilai offset.
param([Parameter(Mandatory = $true)][ValidateSet('Baru','Lanjut')][string]$Mode)
$ErrorActionPreference = 'Stop'
if ($env:QUANTLAB_VPS_FACTS) { throw 'SIMULATION_NOT_ALLOWED' }
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$cfg = 'C:\QuantLab\config\vps.config.b22d.psd1'
$ev = 'C:\QuantLab\evidence\b22d'
$measure = Join-Path $root 'deployment\vps\scripts\Measure-QuantLabClock.ps1'
$cross = Join-Path $PSScriptRoot 'Cek-SilangJam.ps1'
$csv = Join-Path $ev "clock-series-$env:COMPUTERNAME.csv"
$other = Join-Path $ev 'clock-crosscheck.csv'
if ((Import-PowerShellDataFile -LiteralPath $cfg).Paths.Evidence -ne $ev) { throw 'EVIDENCE_MISMATCH' }
foreach ($file in @($measure, $cross)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "MISSING $file" }
}
if ((Get-Item -LiteralPath $ev).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'EVIDENCE_LINK' }
$log = Join-Path $ev 'jalan.log'
function Write-LaunchLog([string]$Message) {
    [IO.File]::AppendAllText($log, [DateTime]::UtcNow.ToString('o') + " $Mode $Message" + [Environment]::NewLine)
}
if ($Mode -eq 'Baru' -and (Get-ChildItem -LiteralPath $ev -Force)) { throw 'EVIDENCE_NOT_EMPTY' }
$kunci = New-Object Threading.Mutex($false, 'Global\QuantLab-B22d-Peluncur')
$pegang = $false
try {
    # Dua peluncur serentak tidak boleh sama-sama lolos dari pemeriksaan proses di bawah.
    $pegang = $kunci.WaitOne(0)
    if (-not $pegang) { throw 'PELUNCUR_LAIN_AKTIF' }
    $active = Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe'" |
        Where-Object { $_.CommandLine -match 'Measure-QuantLabClock|Cek-SilangJam' }
    if ($active) { throw 'SUDAH_JALAN' }
    $resume = ''
    if ($Mode -eq 'Lanjut') {
        if (-not (Test-Path -LiteralPath $csv -PathType Leaf)) { throw 'RESUME_CSV_MISSING' }
        $resume = ' -Lanjut'
    }
    $exe = 'powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File'
    function Start-Probe([string]$Command) {
        $proc = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{
            CommandLine = $Command
            CurrentDirectory = $ev
        }
        if ($proc.ReturnValue -ne 0) { throw "WMI_CREATE_GAGAL rc=$($proc.ReturnValue)" }
        Write-LaunchLog "PID=$($proc.ProcessId) $Command"
    }
    Start-Probe ('{0} "{1}" -ConfigPath "{2}" -Hours 30 -IntervalSeconds 300{3}' -f $exe,$measure,$cfg,$resume)
    Start-Probe ('{0} "{1}" -Hours 30 -Csv "{2}"' -f $exe,$cross,$other)
} catch {
    Write-LaunchLog "FAIL $($_.Exception.Message)"
    throw
} finally {
    if ($pegang) { $kunci.ReleaseMutex() }
    $kunci.Dispose()
}
