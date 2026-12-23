# Satu reboot terjadwal B22d. Dipasang oleh Seri-B22d.ps1 -Langkah Tugas ke C:\QuantLab\tools dan
# dijalankan sekali oleh task QuantLab-B22d-Reboot. Jangan dijalankan manual.
# Setiap syarat yang gagal membatalkan reboot. Tidak ada percobaan ulang atau perubahan jadwal.
$ErrorActionPreference = 'Stop'
$culture = [Globalization.CultureInfo]::InvariantCulture
$csv = "C:\QuantLab\evidence\b22d\clock-series-$env:COMPUTERNAME.csv"
$state = 'C:\QuantLab\state\b22d'

function Baca-Akhir {
    # Pembacaan tidak boleh menolak akses tulis kolektor.
    $share = [IO.FileShare]([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete)
    $fs = New-Object IO.FileStream($csv, [IO.FileMode]::Open, [IO.FileAccess]::Read, $share)
    try { $teks = (New-Object IO.StreamReader($fs)).ReadToEnd() } finally { $fs.Dispose() }
    if (-not $teks.EndsWith("`n")) { return $null }
    $teks | ConvertFrom-Csv | Select-Object -Last 1
}

try {
    if (Test-Path -LiteralPath "$csv.reboot.log") { throw 'REBOOT_SUDAH_PERNAH' }
    # Penanda ditulis Tugas sesudah kedua task lolos pemeriksaan. Tanpa itu task ini tidak boleh berlaku.
    if (-not (Test-Path -LiteralPath (Join-Path $state 'tugas-ok.txt') -PathType Leaf)) { throw 'TUGAS_BELUM_OK' }
    $pra = Import-PowerShellDataFile -LiteralPath (Join-Path $state 'pra-registrasi.psd1')
    $jadwal = [DateTimeOffset]::Parse($pra.RebootUtc, $culture)
    # Batas 360 s dihitung dari jadwal, bukan dari mulainya skrip (disposisi IQA butir 2).
    $batas = $jadwal.AddSeconds(360)
    $kini = [DateTimeOffset]::UtcNow
    if ($kini -lt $jadwal.AddSeconds(-60) -or $kini -gt $batas) { throw 'DI_LUAR_JADWAL' }
    while ([DateTimeOffset]::UtcNow -lt $jadwal) { Start-Sleep -Milliseconds 200 }
    $ambang = [math]::Min(0.1, [double](Import-PowerShellDataFile -LiteralPath 'C:\QuantLab\config\vps.config.b22d.psd1').Time.TargetOffsetS)
    $awal = $null
    while ($null -eq $awal) {
        if ([DateTimeOffset]::UtcNow -gt $batas) { throw 'NO_FRESH_SAMPLE' }
        $awal = Baca-Akhir
        if ($null -eq $awal) { Start-Sleep -Milliseconds 500 }
    }
    do {
        Start-Sleep -Seconds 2
        if ([DateTimeOffset]::UtcNow -gt $batas) { throw 'NO_FRESH_SAMPLE' }
        $baris = Baca-Akhir
    } until ($null -ne $baris -and $baris.utc -ne $awal.utc)
    $offset = 0.0
    if ($baris.synced -ne 'True' -or
        -not [double]::TryParse($baris.offset_s, [Globalization.NumberStyles]::Float, $culture, [ref]$offset) -or
        [double]::IsNaN($offset) -or [math]::Abs($offset) -ge $ambang) { throw 'SAMPEL_PRA_REBOOT_GAGAL' }
    $kini = [DateTimeOffset]::UtcNow
    $umur = ($kini - [DateTimeOffset]::Parse($baris.utc, $culture)).TotalSeconds
    if ($umur -lt 0 -or $umur -gt 10 -or $kini -gt $batas) { throw 'REBOOT_ABORT' }
    [IO.File]::AppendAllText("$csv.reboot.log", $kini.UtcDateTime.ToString('o') + " last=$($baris.utc)" + [Environment]::NewLine)
    shutdown.exe /r /t 0 /c 'B22d reboot terjadwal'
    if ($LASTEXITCODE -ne 0) { throw "REBOOT_FAILED rc=$LASTEXITCODE" }
} catch {
    [IO.File]::AppendAllText((Join-Path $state 'reboot-gagal.log'), [DateTime]::UtcNow.ToString('o') + " $($_.Exception.Message)" + [Environment]::NewLine)
    throw
}
