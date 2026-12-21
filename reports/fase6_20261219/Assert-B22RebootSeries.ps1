# Guard read-only untuk Verifikasi. Sukses tanpa output, bukan keputusan V1b.
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [Parameter(Mandatory = $true)][string]$ClockCsv,
    [Parameter(Mandatory = $true)][string]$Event12Utc
)
$ErrorActionPreference = 'Stop'
$culture = [Globalization.CultureInfo]::InvariantCulture
$cfg = Import-PowerShellDataFile -LiteralPath $ConfigPath
$target = [double]$cfg.Time.TargetOffsetS
if ($target -le 0 -or [double]::IsNaN($target) -or [double]::IsInfinity($target)) { throw 'TARGET_INVALID' }
$limit = [math]::Min(0.1, $target)
$peers = @($cfg.Time.NtpServers -split '\s+' | Where-Object { $_ } | ForEach-Object { ($_ -split ',')[0] })

function Read-Utc([string]$Value) {
    if ($Value -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,7})?(Z|\+00:00)$') {
        throw "TIMESTAMP_UTC_INVALID $Value"
    }
    [datetimeoffset]::Parse($Value, $culture)
}

$eventBoot = Read-Utc $Event12Utc
$previous = $null
$post = 0
$firstFailure = $null
$recovery = 'UNCONFIRMED'
$i = 0
foreach ($row in (Import-Csv -LiteralPath $ClockCsv)) {
    $i++
    $utc = Read-Utc $row.utc
    $boot = Read-Utc $row.boot_utc
    if ($boot -gt $utc -or $utc -gt [datetimeoffset]::UtcNow) { throw "TIME_INVALID row=$i" }
    if ($row.synced -ne 'True' -or -not $row.source -or $peers -notcontains (($row.source -split '[,\s]+')[0])) {
        throw "SUMBER_NTP_ATAU_SYNC_INVALID row=$i"
    }
    if ($null -ne $previous) {
        $gap = ($utc - $previous).TotalSeconds
        if ($gap -le 0 -or $gap -gt 600) { throw "CADENCE_INVALID_ATAU_GAP_PERLU_IQA row=$i" }
        if ($boot -ne $previousBoot -and ($boot -ne $eventBoot -or $boot -le $previous)) {
            throw "BOOT_INVALID row=$i"
        }
    } elseif ($boot -eq $eventBoot) { throw 'PRE_BOOT_MISSING' }
    $isPost = $boot -eq $eventBoot
    if ($isPost) {
        if ($post -eq 0) { $deadline = $previous.AddSeconds(600) }
        $post++
    }
    $offset = 0.0
    if (-not [double]::TryParse($row.offset_s, [Globalization.NumberStyles]::Float, $culture, [ref]$offset) -or
        [double]::IsNaN($offset) -or [double]::IsInfinity($offset) -or [math]::Abs($offset) -ge $limit) {
        if (-not $firstFailure) {
            $firstFailure = "OFFSET_INVALID_ATAU_DI_LUAR_AMBANG row=$i utc=$($row.utc) offset_s=$($row.offset_s)"
        }
    } elseif ($isPost -and $utc -le $deadline -and $recovery -eq 'UNCONFIRMED') {
        # Diagnostik saja. Offset gagal tetap menggagalkan seluruh seri.
        $recovery = $row.utc
    }
    if ($isPost -and $utc -ge $deadline -and $recovery -eq 'UNCONFIRMED') {
        $recovery = 'TIMEOUT_600S'
    }
    $previous = $utc
    $previousBoot = $boot
}
if ($firstFailure) { throw "$firstFailure first_in_limit=$recovery" }
if ($post -lt 2) { throw 'BOOT_STABILITY_UNCONFIRMED' }
