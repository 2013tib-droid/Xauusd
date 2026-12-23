# Guard read-only untuk Verifikasi. Sukses tanpa output, bukan keputusan V1b.
# -Metode M-A (default) = V1b asli. -Metode M-B = definisi pengganti IQA yang diterima owner
# (#205 7973697275, 7974512984): jendela (T0, T0 + 600 s] menurut utc, T0 = sampel terakhir
# sebelum satu-satunya reboot. Di jendela |offset| < 1,0 s (juga RECHECK dan RETRY_OFFSET),
# sampel terakhir di jendela dan semua sampel di luar jendela < min(0,1; TargetOffsetS).
# Usulan tambahan untuk IQA: pada M-B guard tidak lulus sebelum ada sampel utc > T0 + 600 s,
# karena sampel terakhir di jendela belum pasti selama jendela belum lewat.
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [Parameter(Mandatory = $true)][string]$ClockCsv,
    [Parameter(Mandatory = $true)][string]$Event12Utc,
    [string]$ResumeLog = "$ClockCsv.lanjut.log",
    [ValidateSet('M-A', 'M-B')][string]$Metode = 'M-A'
)
$ErrorActionPreference = 'Stop'
$culture = [Globalization.CultureInfo]::InvariantCulture
$cfg = Import-PowerShellDataFile -LiteralPath $ConfigPath
$target = [double]$cfg.Time.TargetOffsetS
if ($target -le 0 -or [double]::IsNaN($target) -or [double]::IsInfinity($target)) { throw 'TARGET_INVALID' }
$limit = [math]::Min(0.1, $target)
$plafon = 1.0
$mb = $Metode -eq 'M-B'
$peers = @($cfg.Time.NtpServers -split '\s+' | Where-Object { $_ } | ForEach-Object { ($_ -split ',')[0] })

function Read-Utc([string]$Value) {
    if ($Value -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,7})?(Z|\+00:00)$') {
        throw "TIMESTAMP_UTC_INVALID $Value"
    }
    [datetimeoffset]::Parse($Value, $culture)
}

# Format Measure: satu record per baris, selalu berakhir LF atau CRLF.
# Capture berulang menghitung field tanpa memecah koma atau "" di dalam kutipan.
$field = '(?<field>"(?:[^"\r\n]|"")*"|[^",\r\n]*)'
$record = [regex]::new('\A' + $field + '(?:,' + $field + '){4}\z')
function Read-Record([string]$Line) {
    $match = $record.Match($Line)
    if ($Line.Contains([char]0) -or -not $match.Success) { throw 'CSV_FIELDS_INVALID' }
    foreach ($part in $match.Groups['field'].Captures) {
        $value = $part.Value
        if ($value.StartsWith('"')) { $value = $value.Substring(1, $value.Length - 2).Replace('""', '"') }
        $value
    }
}

function Test-AppendEvidence {
    if (-not (Test-Path -LiteralPath $ResumeLog -PathType Leaf)) { throw 'APPEND_LOG_MISSING' }
    $log = [IO.File]::ReadAllText((Resolve-Path -LiteralPath $ResumeLog).Path)
    if (-not $log.EndsWith("`n")) { $failures.Add('APPEND_LOG_TRUNCATED') }
    $starts = 0
    $appends = 0
    $lineNo = 0
    foreach ($entry in ($log -split '\r?\n')) {
        $lineNo++
        if (-not $entry) { continue }
        if ($entry -match '^\s*\S+\s+FAIL(?:\s|$)') { $failures.Add($entry); continue }
        if ($entry -notmatch '^\S+ (START|APPEND|CHECK|RECHECK|RETRY_OFFSET|RETRY|BOOT_CONFIRM) ') {
            $failures.Add("APPEND_LOG_INVALID line=$lineNo")
            continue
        }
        if ($appends -gt 0 -or ($starts -eq 0 -and $Matches[1] -ne 'START')) {
            $failures.Add("APPEND_LOG_ORDER line=$lineNo")
        }
        if ($mb -and $entry -match '^\S+ (RECHECK|RETRY_OFFSET) ') {
            # M-B aturan 1: plafon juga berlaku untuk nilai ukur di log pemulihan.
            $nilai = 0.0
            if ($entry -cnotmatch ' offset_s=(\S+)$') { $failures.Add("OFFSET_LOG_TANPA_NILAI line=$lineNo") }
            elseif ($Matches[1] -cne 'OFFSET_UNMEASURED' -and (
                    -not [double]::TryParse($Matches[1], [Globalization.NumberStyles]::Float, $culture, [ref]$nilai) -or
                    [double]::IsNaN($nilai) -or [double]::IsInfinity($nilai) -or [math]::Abs($nilai) -ge $plafon)) {
                $failures.Add("OFFSET_LOG_DI_LUAR_PLAFON_1S line=$lineNo offset_s=$($Matches[1])")
            }
        }
        if ($entry -match '^\S+ START ') {
            $starts++
            if ($entry -cnotmatch '^(\S+) START last=(\S+) deadline=(\S+) budget_ticks=([0-9]+)$') {
                throw 'APPEND_START_INVALID'
            }
            $started = Read-Utc $Matches[1]
            $last = Read-Utc $Matches[2]
            $due = Read-Utc $Matches[3]
            $budgetTicks = [long]$Matches[4]
            if ($last -ne $preBoot -or $due -ne $deadline -or $started -lt $eventBoot -or $started -lt $last -or
                $budgetTicks -ne ($deadline - $started).Ticks) { $failures.Add('APPEND_BUDGET_INVALID') }
        }
        if ($entry -match '^\S+ APPEND ') {
            $appends++
            if ($starts -ne 1 -or $entry -cnotmatch '^(\S+) APPEND utc=(\S+) boot=(\S+) elapsed_ticks=([0-9]+)$') {
                throw 'APPEND_INVALID'
            }
            $completed = Read-Utc $Matches[1]
            $stamp = Read-Utc $Matches[2]
            $loggedBoot = Read-Utc $Matches[3]
            $elapsedTicks = [long]$Matches[4]
            if ($stamp -ne $firstPost -or $loggedBoot -ne $eventBoot) { $failures.Add('APPEND_MISMATCH') }
            if ($stamp -lt $started -or $completed -lt $stamp) { $failures.Add('RESUME_CLOCK_ROLLBACK') }
            if ($completed -gt $deadline) { $failures.Add('TIMEOUT_600S_UTC') }
            if ($elapsedTicks -gt $budgetTicks) { $failures.Add('TIMEOUT_600S_MONOTONIC') }
        }
    }
    if ($starts -ne 1 -or $appends -ne 1) { $failures.Add("APPEND_COUNT start=$starts append=$appends") }
}

$eventBoot = Read-Utc $Event12Utc
$failures = [Collections.Generic.List[string]]::new()
$previous = $null
$preBoot = $null
$deadline = $null
$post = 0
$recovery = 'UNCONFIRMED'
$lastWindow = $null
$afterWindow = $false
$content = [IO.File]::ReadAllText((Resolve-Path -LiteralPath $ClockCsv).Path)
$lines = $content -split '\r?\n'
$header = @(Read-Record $lines[0])
if (-not [string]::Equals(($header -join ','), 'utc,boot_utc,source,synced,offset_s', [StringComparison]::Ordinal)) { throw 'CSV_HEADER_INVALID' }

for ($i = 1; $i -lt $lines.Count; $i++) {
    if ($i -eq $lines.Count - 1) {
        if ($lines[$i].Length) { $failures.Add("CSV_TRUNCATED row=$i") }
        break
    }
    try {
        $stampText, $bootText, $source, $synced, $offsetText = Read-Record $lines[$i]
        $utc = Read-Utc $stampText
        $boot = Read-Utc $bootText
    } catch {
        $failures.Add("$($_.Exception.Message) row=$i")
        continue
    }
    $before = $failures.Count
    if ($boot -gt $utc -or $utc -gt [datetimeoffset]::UtcNow) { $failures.Add("TIME_INVALID row=$i") }
    if ($synced -ne 'True' -or -not $source -or $peers -notcontains (($source -split '[,\s]+')[0])) {
        $failures.Add("SUMBER_NTP_ATAU_SYNC_INVALID row=$i")
    }
    if ($null -ne $previous) {
        $gap = ($utc - $previous).TotalSeconds
        if ($gap -le 0 -or $gap -gt 600) { $failures.Add("CADENCE_INVALID_ATAU_GAP_PERLU_IQA row=$i") }
        if ($boot -ne $previousBoot -and ($boot -ne $eventBoot -or $boot -le $previous)) {
            $failures.Add("BOOT_INVALID row=$i")
        }
    } elseif ($boot -eq $eventBoot) { $failures.Add("PRE_BOOT_MISSING row=$i") }
    $isPost = $boot -eq $eventBoot
    if ($isPost) {
        if ($post -eq 0) {
            $firstPost = $utc
            $preBoot = $previous
            if ($null -ne $preBoot) { $deadline = $preBoot.AddSeconds(600) }
        }
        $post++
    }
    $offset = 0.0
    # M-B: jendela hanya menurut utc, tidak menurut nilai. Batas inklusif T0 + 600 s.
    $inWindow = $mb -and $isPost -and $null -ne $deadline -and $utc -le $deadline
    if ($mb -and $isPost -and $null -ne $deadline -and $utc -gt $deadline) { $afterWindow = $true }
    $bound = $limit
    if ($inWindow) { $bound = $plafon }
    $measured = [double]::TryParse($offsetText, [Globalization.NumberStyles]::Float, $culture, [ref]$offset) -and
        -not [double]::IsNaN($offset) -and -not [double]::IsInfinity($offset)
    if (-not $measured -or [math]::Abs($offset) -ge $bound) {
        $code = 'OFFSET_INVALID_ATAU_DI_LUAR_AMBANG'
        if ($inWindow) { $code = 'OFFSET_JENDELA_INVALID_ATAU_DI_LUAR_PLAFON_1S' }
        $failures.Add("$code row=$i utc=$stampText offset_s=$offsetText")
    } elseif ($isPost -and $before -eq $failures.Count -and $utc -le $deadline -and $recovery -eq 'UNCONFIRMED' -and
        [math]::Abs($offset) -lt $limit) {
        $recovery = $stampText
    }
    if ($inWindow) { $lastWindow = @{ Row = $i; Stamp = $stampText; Text = $offsetText; Ok = $measured -and [math]::Abs($offset) -lt $limit } }
    if ($isPost -and $utc -ge $deadline -and $recovery -eq 'UNCONFIRMED') { $recovery = 'TIMEOUT_600S' }
    $previous = $utc
    $previousBoot = $boot
}
if ($post -lt 2) { $failures.Add('BOOT_STABILITY_UNCONFIRMED') }
if ($mb -and $null -ne $deadline) {
    # M-B aturan 2: sampel terakhir di jendela, dipilih menurut waktu.
    if ($null -eq $lastWindow) { $failures.Add('JENDELA_M_B_TANPA_SAMPEL') }
    elseif (-not $lastWindow.Ok) {
        $failures.Add("OFFSET_SAMPEL_TERAKHIR_JENDELA row=$($lastWindow.Row) utc=$($lastWindow.Stamp) offset_s=$($lastWindow.Text)")
    }
    # Usulan tambahan: selama belum ada sampel sesudah T0 + 600 s, sampel terakhir di jendela belum pasti.
    if (-not $afterWindow) { $failures.Add("JENDELA_M_B_BELUM_LEWAT batas=$($deadline.ToString('o', $culture))") }
}
if ($null -ne $preBoot) {
    try { Test-AppendEvidence } catch { $failures.Add("APPEND_EVIDENCE_INVALID $($_.Exception.Message)") }
}
if ($failures.Count) { throw (($failures -join [Environment]::NewLine) + "`nfirst_in_limit=$recovery") }
