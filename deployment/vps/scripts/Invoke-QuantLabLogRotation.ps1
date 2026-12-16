<#
.SYNOPSIS
  Rotasi log QuantLab. DRY-RUN DEFAULT. Hanya menyentuh Paths.Logs.

.DESCRIPTION
  Aturan (dari config Logs):
    - Berkas *.log / *.jsonl > MaxFileMiB yang tidak sedang dibuka penulis dipadatkan menjadi
      <nama>.<utc>.zip lalu berkas aslinya dihapus SESUDAH arsip terverifikasi (isi = ukuran asli).
    - Berkas yang terakhir ditulis sebelum hari ini (UTC) juga diarsipkan, agar log harian tertutup.
    - Arsip lebih tua dari KeepDays dihapus; per nama dasar disimpan paling banyak KeepArchivesPerName.
  Tidak pernah menyentuh Paths.Evidence, Paths.Data, Paths.State, journal SQLite, atau berkas di luar
  Paths.Logs. Berkas yang terkunci (sedang ditulis collector) dilewati dan dicatat.
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'QuantLabVps.psm1') -Force
$ctx = Initialize-QlContext -ConfigPath $ConfigPath -Apply:$Apply
$cfg = $ctx.Config
$root = $cfg.Paths.Logs
$L = $cfg.Logs
if (-not (Test-Path -LiteralPath $root)) { Write-QlLine "[INFO]    $root belum ada"; exit (Complete-QlRun -Title 'Rotasi') }
$rootFull = (Resolve-Path -LiteralPath $root).Path
foreach ($forbidden in @($cfg.Paths.Evidence, $cfg.Paths.Data, $cfg.Paths.State)) {
    if ($forbidden -and (Test-Path -LiteralPath $forbidden)) {
        $fFull = (Resolve-Path -LiteralPath $forbidden).Path
        if ($fFull.StartsWith($rootFull, [StringComparison]::OrdinalIgnoreCase) -or $rootFull.StartsWith($fFull, [StringComparison]::OrdinalIgnoreCase)) {
            throw "LOG_ROOT_OVERLAPS_PROTECTED_PATH $fFull"
        }
    }
}
$now = Get-QlUtcNow
$today = $now.Date

function Test-Locked([string]$path) {
    try { $s = [IO.File]::Open($path, 'Open', 'ReadWrite', 'None'); $s.Close(); return $false } catch { return $true }
}

$files = Get-ChildItem -LiteralPath $rootFull -Recurse -File | Where-Object { $_.Extension -in @('.log', '.jsonl') }
foreach ($file in $files) {
    $f = $file
    $big = $f.Length -gt ([double]$L.MaxFileMiB * 1MB)
    $old = $f.LastWriteTimeUtc -lt $today
    if (-not ($big -or $old)) { continue }
    if (Test-Locked $f.FullName) { Write-QlLine "[INFO]    dilewati (terkunci): $($f.FullName)"; continue }
    $why = 'kemarin'; if ($big) { $why = ('> {0} MiB' -f $L.MaxFileMiB) }
    Invoke-QlStep -Id 'R01' -Name ("arsipkan {0} ({1})" -f $f.FullName, $why) -Test { -not (Test-Path -LiteralPath $f.FullName) } -Change {
        $zip = '{0}.{1}.zip' -f $f.FullName, $f.LastWriteTimeUtc.ToString('yyyyMMddTHHmmssZ')
        if (Test-Path -LiteralPath $zip) { $zip = '{0}.{1}-{2}.zip' -f $f.FullName, $f.LastWriteTimeUtc.ToString('yyyyMMddTHHmmssZ'), $PID }
        $size = $f.Length
        Compress-Archive -LiteralPath $f.FullName -DestinationPath $zip -CompressionLevel Optimal
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $z = [IO.Compression.ZipFile]::OpenRead($zip)
        try { $entry = $z.Entries | Select-Object -First 1; $ok = ($z.Entries.Count -eq 1) -and ($entry.Length -eq $size) } finally { $z.Dispose() }
        if (-not $ok) { throw "ARCHIVE_VERIFY_FAILED $zip (asli tidak dihapus)" }
        Remove-Item -LiteralPath $f.FullName -Force
    } | Out-Null
}

$archives = Get-ChildItem -LiteralPath $rootFull -Recurse -File -Filter '*.zip' | Where-Object { $_.Name -match '^(.+\.(log|jsonl))\.\d{8}T\d{6}Z(-\d+)?\.zip$' }
$groups = $archives | Group-Object { Join-Path $_.DirectoryName (($_.Name -replace '\.\d{8}T\d{6}Z(-\d+)?\.zip$', '') -replace '-\d{8}(T\d{6}Z)?(?=\.(log|jsonl)$)', '') }
foreach ($g in $groups) {
    $sorted = @($g.Group | Sort-Object LastWriteTimeUtc -Descending)
    for ($i = 0; $i -lt $sorted.Count; $i++) {
        $a = $sorted[$i]
        $tooOld = ($now - $a.LastWriteTimeUtc).TotalDays -gt [double]$L.KeepDays
        $tooMany = $i -ge [int]$L.KeepArchivesPerName
        if (-not ($tooOld -or $tooMany)) { continue }
        $why = 'lebih dari batas jumlah'; if ($tooOld) { $why = ('> {0} hari' -f $L.KeepDays) }
        Invoke-QlStep -Id 'R02' -Name ("hapus arsip {0} ({1})" -f $a.FullName, $why) -Test { -not (Test-Path -LiteralPath $a.FullName) } -Change {
            Remove-Item -LiteralPath $a.FullName -Force
        } | Out-Null
    }
}

exit (Complete-QlRun -Title 'Rotasi')
