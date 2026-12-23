# Reboot terjadwal B22d. Salinan blok Reboot-B22c (RUNBOOK_B22C bagian 2) dengan jalur B22d saja.
# Operasi-B22d.ps1 -Langkah Tugas menyalinnya byte per byte ke C:\QuantLab\tools\Reboot-B22d.ps1
# (di luar worktree), lalu QuantLab-B22d-Reboot memanggilnya sekali. Transisi-B22d.ps1 mencocokkan hash.
# Sama untuk M-A dan M-B. Tidak ada resync, tidak ada perubahan config waktu.
$ErrorActionPreference = 'Stop'
$csv = "C:\QuantLab\evidence\b22d\clock-series-$env:COMPUTERNAME.csv"
$old = (Import-Csv $csv | Select-Object -Last 1).utc
$sw = [Diagnostics.Stopwatch]::StartNew()
do {
    Start-Sleep -Seconds 2
    $row = Import-Csv $csv | Select-Object -Last 1
    if ($sw.Elapsed.TotalSeconds -gt 360) { throw 'NO_FRESH_SAMPLE' }
} until ($row.utc -ne $old)
$age = ([DateTimeOffset]::UtcNow - [DateTimeOffset]::Parse($row.utc)).TotalSeconds
if ($age -lt 0 -or $age -gt 10 -or $row.synced -ne 'True') { throw 'REBOOT_ABORT' }
[IO.File]::AppendAllText("$csv.reboot.log", [DateTime]::UtcNow.ToString('o') + " last=$($row.utc)" + [Environment]::NewLine)
shutdown.exe /r /t 0 /c "B22d reboot terjadwal"
if ($LASTEXITCODE -ne 0) { throw 'REBOOT_FAILED' }
