# Ukur jeda CPU bersih (VPS-L8-01). Read-only: tidak mengubah sistem. Karakterisasi, bukan L8.
$ErrorActionPreference = 'Stop'
$py    = 'C:\QuantLab\diag\venv-29c9f44cb7e5\Scripts\python.exe'
$probe = 'C:\QuantLab\tools\probe_jeda_cpu.py'
$ts    = Get-Date -Format 'yyyyMMdd-HHmmss'
$ev    = "C:\QuantLab\evidence\probe-bersih-$ts"

$terlarang = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match '^(Code|claude|msedge|chrome|firefox|terminal64|python|node)$' }
if ($terlarang) {
    Write-Host "DITOLAK: tutup dulu proses ini lalu jalankan ulang:" -ForegroundColor Red
    $terlarang | Group-Object ProcessName | ForEach-Object { Write-Host ("  {0} x{1}" -f $_.Name, $_.Count) }
    Read-Host 'Tekan Enter untuk keluar'; exit 3
}
New-Item -ItemType Directory -Force $ev | Out-Null
Write-Host "Menunggu 30 detik agar sistem tenang. Jangan sentuh VPS sampai selesai (+-6 menit)..."
Start-Sleep -Seconds 30

$job = Start-Job -ArgumentList $ev {
    param($ev)
    $c = '\Processor(_Total)\% Processor Time', '\Processor(_Total)\% DPC Time', '\Processor(_Total)\% Interrupt Time', '\System\Processor Queue Length'
    'waktu,cpu,dpc,interrupt,antrean' | Set-Content "$ev\counter.csv"
    Get-Counter $c -SampleInterval 2 -MaxSamples 155 | ForEach-Object {
        $v = $_.CounterSamples | ForEach-Object { [string]::Format([Globalization.CultureInfo]::InvariantCulture, '{0:F2}', $_.CookedValue) }
        "$($_.Timestamp.ToString('HH:mm:ss')),$($v -join ',')" | Add-Content "$ev\counter.csv"
    }
}
Get-Process | Sort-Object CPU -Descending | Select-Object -First 15 ProcessName, Id, CPU, @{n='WS_MB';e={[int]($_.WorkingSet64/1MB)}} |
    Format-Table -AutoSize | Out-File "$ev\proses-awal.txt"
& $py -I $probe --detik 300 --prioritas-tinggi --json "$ev\probe.json" | Tee-Object "$ev\ringkas.txt"
Receive-Job $job -Wait | Out-Null
$r = Import-Csv "$ev\counter.csv"
$s = "CPU rata {0:N1}% | DPC maks {1:N2}% | interrupt maks {2:N2}%" -f `
    ($r | Measure-Object cpu -Average).Average, ($r | Measure-Object dpc -Maximum).Maximum, ($r | Measure-Object interrupt -Maximum).Maximum
$s | Tee-Object -Append "$ev\ringkas.txt"
Get-ChildItem $ev -File | Get-FileHash -Algorithm SHA256 | ForEach-Object { "{0}  {1}" -f $_.Hash.ToLower(), (Split-Path $_.Path -Leaf) } | Set-Content "$ev\SHA256SUMS.txt"
Write-Host "`nSELESAI. Hasil: $ev" -ForegroundColor Green
Write-Host "Buka lagi VS Code + Claude dan tulis: 'probe bersih selesai'."
Read-Host 'Tekan Enter untuk menutup'
