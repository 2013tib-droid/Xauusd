<#
.SYNOPSIS
  Bagian otomatis checklist penerimaan VPS (V0-V2 + evaluasi seri jam). Read-only.

.DESCRIPTION
  Menjalankan pemeriksaan yang bisa diotomasi dan mencetak status per butir:
    AUTO-PASS / AUTO-FAIL   dinilai skrip
    MANUAL                  wajib dibuktikan owner/IQA (lihat docs/ACCEPTANCE_CHECKLIST.md)
  Hasil ditulis ke Evidence\vps-acceptance-<utc>\ (ringkasan.txt, deploy-plan.txt, preflight.txt)
  lalu dibuatkan SHA256SUMS dengan New-QuantLabManifest.ps1.
  Skrip ini TIDAK menjalankan L8, Drive, MT5 probe, collector atau pilot, dan tidak menutup blocker
  apa pun. AUTO-PASS hanya berarti syarat masuk terpenuhi; penutupan tetap lewat review independen.

  -MetodeJam M-A (default) menilai V1b asli tanpa perubahan. -MetodeJam M-B menerapkan definisi
  pengganti IQA yang diterima owner (#205, 7973697275 dan 7974512984), sebagai pelaksanaan
  perubahan gate yang diputuskan owner, bukan perbaikan teknis. M-B wajib -ResumeLog (log
  pemulihan seri yang sama) dan hasilnya "PASS metode M-B", bukan PASS V1b asli.
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [string]$ClockCsv = '',
    [ValidateSet('M-A', 'M-B')][string]$MetodeJam = 'M-A',
    [string]$ResumeLog = ''
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'QuantLabVps.psm1') -Force
$ctx = Initialize-QlContext -ConfigPath $ConfigPath
$cfg = $ctx.Config
$P = $cfg.Paths
$stamp = (Get-QlUtcNow).ToString('yyyyMMddTHHmmssZ')
$out = Join-QlPath $P.Evidence "vps-acceptance-$stamp"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$rows = New-Object System.Collections.Generic.List[string]
function Row([string]$id, [string]$status, [string]$text) { $l = '{0,-6} {1,-9} {2}' -f $id, $status, $text; $rows.Add($l); Write-QlLine $l }

# V0 provisioning: deploy dry-run harus 0 (semua langkah SESUAI)
$deploy = Join-Path $PSScriptRoot 'Deploy-QuantLabVps.ps1'
$psExe = (Get-Process -Id $PID).Path
$plan = & $psExe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $deploy -ConfigPath $ConfigPath *>&1 | ForEach-Object { "$_" }
$deployExit = $LASTEXITCODE
$plan | Out-File -LiteralPath (Join-QlPath $out 'deploy-plan.txt') -Encoding utf8
if ($deployExit -eq 0) { Row 'V0a' 'AUTO-PASS' 'Deploy dry-run: semua langkah SESUAI (exit 0)' } else { Row 'V0a' 'AUTO-FAIL' "Deploy dry-run exit $deployExit (lihat deploy-plan.txt)" }
$cur = Get-QlCurrent
$sha = "$($cfg.Candidate.Sha)"
$active = $cur -and $sha -match '^[0-9a-f]{40}$' -and $cur.sha -eq $sha -and
    $cur.worktree -eq (Join-QlPath $P.Worktrees (Get-QlShaShort $sha)) -and
    $cur.venv -eq (Join-QlPath $P.Venvs (Get-QlShaShort $sha))
if ($active) { Row 'V0b' 'AUTO-PASS' "current.json = Candidate.Sha $($cur.sha)" } else { Row 'V0b' 'AUTO-FAIL' 'current.json tidak sama dengan Candidate.Sha' }
Row 'V0c' 'MANUAL' 'tidak ada credential laptop di VPS: state.dpapi/client.oauth.json/login MT5 tidak disalin (pernyataan owner + daftar isi folder)'

# V1 jam
$clk = Get-QlClockStatus
if ($clk.Synced -and ($null -ne $clk.OffsetS) -and ([math]::Abs([double]$clk.OffsetS) -le [math]::Min(0.1, [double]$cfg.Time.TargetOffsetS))) {
    Row 'V1a' 'AUTO-PASS' ("jam sekarang: sumber '{0}', offset {1} s" -f $clk.Source, $clk.OffsetS)
} else { Row 'V1a' 'AUTO-FAIL' ("jam sekarang: sumber '{0}', synced {1}, offset {2}" -f $clk.Source, $clk.Synced, $clk.OffsetS) }
if (-not $ClockCsv) { $ClockCsv = Join-QlPath $P.Evidence ("clock-series-{0}.csv" -f $env:COMPUTERNAME) }
if (Test-Path -LiteralPath $ClockCsv) {
    $snapshot = Join-QlPath $out 'clock-series.csv'
    Copy-Item -LiteralPath $ClockCsv -Destination $snapshot
    # Konservatif: cadence runbook 300 detik, toleransi satu sampel terlambat.
    # Gap yang lebih panjang (termasuk reboot) memerlukan disposisi IQA, bukan AUTO-PASS.
    try {
        $series = @(Import-Csv -LiteralPath $snapshot)
        if ($series.Count -lt 2) { throw 'SERI_KURANG_DARI_2' }
        $culture = [Globalization.CultureInfo]::InvariantCulture
        $peers = @($cfg.Time.NtpServers -split '\s+' | ForEach-Object { ($_ -split ',')[0] })
        $prev = $null
        $prevBoot = $null
        $first = $null
        $reboots = 0
        $maxAbs = 0.0
        $maxGap = 0.0
        $t0 = $null
        $offsets = New-Object System.Collections.Generic.List[object]
        foreach ($sample in $series) {
            # UTC eksplisit; jangan menerima tanggal lokal/boot kosong atau palsu.
            foreach ($value in @($sample.utc, $sample.boot_utc)) {
                if ($value -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,7})?(Z|\+00:00)$') {
                    throw 'TIMESTAMP_UTC_INVALID'
                }
            }
            $t = [datetimeoffset]::Parse($sample.utc, $culture)
            $boot = [datetimeoffset]::Parse($sample.boot_utc, $culture)
            if ($boot -gt $t) { throw 'BOOT_SETELAH_SAMPEL' }
            if ($t -gt ([datetimeoffset](Get-QlUtcNow))) { throw 'SAMPEL_MASA_DEPAN' }
            if ($sample.synced -ne 'True' -or $peers -notcontains (($sample.source -split '[,\s]+')[0])) {
                throw 'SUMBER_NTP_ATAU_SYNC_INVALID'
            }
            $offset = [double]::Parse($sample.offset_s, $culture)
            if ($MetodeJam -eq 'M-A') {
                if ([double]::IsNaN($offset) -or [double]::IsInfinity($offset) -or
                    [math]::Abs($offset) -ge [math]::Min(0.1, [double]$cfg.Time.TargetOffsetS)) {
                    throw 'OFFSET_INVALID_ATAU_DI_LUAR_AMBANG'
                }
            } else {
                # M-B: ambang per sampel baru bisa dipilih sesudah T0 diketahui (lihat di bawah).
                if ([double]::IsNaN($offset) -or [double]::IsInfinity($offset)) { throw 'OFFSET_INVALID_ATAU_DI_LUAR_AMBANG' }
                $offsets.Add([pscustomobject]@{ T = $t; Offset = $offset })
            }
            $maxAbs = [math]::Max($maxAbs, [math]::Abs($offset))
            if ($null -eq $prev) { $first = $t }
            else {
                $gap = ($t - $prev).TotalSeconds
                if ($gap -le 0 -or $gap -gt 600) { throw 'CADENCE_INVALID_ATAU_GAP_PERLU_IQA' }
                $maxGap = [math]::Max($maxGap, $gap)
                if ($boot -ne $prevBoot) {
                    if ($boot -le $prev) { throw 'URUTAN_BOOT_INVALID' }
                    $reboots++
                    $t0 = $prev
                }
            }
            $prev = $t
            $prevBoot = $boot
        }
        $span = ($prev - $first).TotalHours
        if ($span -lt 24 -or $reboots -lt 1) { throw 'DURASI_ATAU_REBOOT_BELUM_CUKUP' }
        if ($MetodeJam -eq 'M-A') {
            Row 'V1b' 'AUTO-PASS' ("seri jam {0:N2} jam, {1} sampel, max |offset| {2:N4} s, max gap {3:N1} s, reboot {4}; tanpa resync manual tetap perlu bukti owner/IQA" -f $span, $series.Count, $maxAbs, $maxGap, $reboots)
        } else {
            # M-B aturan 4: tepat satu pergantian boot. Reboot tak terjadwal sesudah Verifikasi gagal di sini.
            if ($reboots -ne 1) { throw "M-B_REBOOT_BUKAN_TEPAT_SATU reboot=$reboots" }
            $limit = [math]::Min(0.1, [double]$cfg.Time.TargetOffsetS)
            $windowEnd = $t0.AddSeconds(600)
            $lastIn = $null
            $inCount = 0
            $maxIn = 0.0
            foreach ($o in $offsets) {
                # Jendela (T0, T0 + 600 s] menurut utc sampel, batas akhir inklusif.
                if ($o.T -gt $t0 -and $o.T -le $windowEnd) {
                    if ([math]::Abs($o.Offset) -ge 1.0) { throw ('OFFSET_JENDELA_DI_LUAR_PLAFON_1S utc={0}' -f $o.T.ToString('o')) }
                    $lastIn = $o
                    $inCount++
                    $maxIn = [math]::Max($maxIn, [math]::Abs($o.Offset))
                } elseif ([math]::Abs($o.Offset) -ge $limit) {
                    throw ('OFFSET_INVALID_ATAU_DI_LUAR_AMBANG utc={0}' -f $o.T.ToString('o'))
                }
            }
            if ($null -eq $lastIn) { throw 'JENDELA_M_B_TANPA_SAMPEL' }
            if ([math]::Abs($lastIn.Offset) -ge $limit) { throw ('OFFSET_SAMPEL_TERAKHIR_JENDELA utc={0}' -f $lastIn.T.ToString('o')) }
            # Aturan 1 juga untuk RECHECK dan RETRY_OFFSET di log pemulihan seri yang sama.
            if (-not $ResumeLog -or -not (Test-Path -LiteralPath $ResumeLog -PathType Leaf)) { throw 'M-B_RESUMELOG_WAJIB' }
            Copy-Item -LiteralPath $ResumeLog -Destination (Join-QlPath $out 'clock-series.csv.lanjut.log')
            $rechecks = 0
            foreach ($entry in [IO.File]::ReadAllLines((Join-QlPath $out 'clock-series.csv.lanjut.log'))) {
                if ($entry -notmatch '^\S+ (RECHECK|RETRY_OFFSET) ') { continue }
                if ($Matches[1] -eq 'RECHECK') { $rechecks++ }
                if ($entry -cnotmatch ' offset_s=(\S+)$') { throw 'OFFSET_LOG_TANPA_NILAI' }
                if ($Matches[1] -ceq 'OFFSET_UNMEASURED') { continue }
                $x = 0.0
                if (-not [double]::TryParse($Matches[1], [Globalization.NumberStyles]::Float, $culture, [ref]$x) -or
                    [double]::IsNaN($x) -or [double]::IsInfinity($x) -or [math]::Abs($x) -ge 1.0) {
                    throw "OFFSET_LOG_DI_LUAR_PLAFON_1S offset_s=$($Matches[1])"
                }
            }
            if ($rechecks -lt 1) { throw 'M-B_RECHECK_HILANG' }
            Row 'V1b' 'AUTO-PASS' ("metode M-B: PASS metode M-B, bukan PASS V1b asli; seri {0:N2} jam, {1} sampel, max gap {2:N1} s, reboot 1, T0 {3}, jendela {4} sampel max |offset| {5:N6} s, sampel terakhir jendela {6:N6} s; pelonggaran V1b yang diputuskan owner; tanpa resync manual tetap perlu bukti owner/IQA" -f $span, $series.Count, $maxGap, $t0.ToString('o'), $inCount, $maxIn, $lastIn.Offset)
        }
    } catch {
        $label = ''
        if ($MetodeJam -eq 'M-B') { $label = 'metode M-B: ' }
        Row 'V1b' 'AUTO-FAIL' ("{0}seri jam gagal validasi: {1}; snapshot disimpan, jangan rerun sampai hijau" -f $label, $_.Exception.Message)
    }
} else { Row 'V1b' 'AUTO-FAIL' "seri jam belum ada ($ClockCsv); jalankan Measure-QuantLabClock.ps1 >= 24 jam termasuk satu reboot" }

# V2 preflight resmi, tanpa perubahan ambang
if ($active -and $deployExit -eq 0) {
    $pre = Join-QlPath $cur.worktree 'tools\owner\preflight_native.ps1'
    $preOut = Join-QlPath $out 'preflight.txt'
    if ($ctx.Simulated) {
        $preExit = [int](Get-QlFact 'PreflightExit' { 1 })
    } else {
        & "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File $pre -Venv $cur.venv -Sha $cur.sha -Repo $cur.worktree -Keluaran $preOut | Out-Null
        $preExit = $LASTEXITCODE
    }
    if ($preExit -eq 0) { Row 'V2' 'AUTO-PASS' 'preflight_native.ps1 exit 0 (ambang tidak diubah)' }
    else { Row 'V2' 'AUTO-FAIL' "preflight_native.ps1 exit $preExit (lihat preflight.txt; gate charger di VM: dependensi DEP-C-01)" }
} else { Row 'V2' 'AUTO-FAIL' 'tidak ada deployment aktif untuk preflight' }

Row 'V3' 'MANUAL' 'L8/B20/DC-IQA-01: uji_l8_native.ps1 lewat l8_tanpa_agen.ps1 di VPS, agen di luar host; 0/30; kontrol 060ab84 10x; suite penuh hijau'
Row 'V4' 'MANUAL' 'B8/B13: lifecycle/restart/recovery fail-closed tanpa worker yatim di VPS (bagian dari V3) + penerimaan IQA'
Row 'V5' 'MANUAL' 'B4/OA-NAT-03: lane A/B/C sintetis dengan grant BARU di VPS; restore SHA-256; review independen trace'
Row 'V6' 'MANUAL' 'B7/C1-25: restore lintas mesin dari manifest owner (Test-QuantLabManifest exit 0) + receipt N6/C1-20; Drive saja bukan backup independen'
Row 'V7' 'MANUAL' 'MT5 read-only probe: DEMO, trade_allowed=false, tradeapi_disabled=true, zona server, spec GOLD sama (B17 tetap OPEN)'
Row 'V8' 'MANUAL' 'pemulihan host: reboot + putus RDP tidak menyalakan collector tanpa mandat (wrapper.jsonl: REBOOT_REQUIRES_MANDATE_RENEWAL / NO_MANDATE)'

$rows | Out-File -LiteralPath (Join-QlPath $out 'ringkasan.txt') -Encoding utf8
& (Join-Path $PSScriptRoot 'New-QuantLabManifest.ps1') -Root $out -Output (Join-QlPath $P.Evidence "vps-acceptance-$stamp.SHA256SUMS") | Out-Null
$fails = @($rows | Where-Object { $_ -match 'AUTO-FAIL' }).Count
Write-QlLine ''
Write-QlLine "Penerimaan otomatis: $fails AUTO-FAIL. Butir MANUAL tetap terbuka sampai bukti + review independen."
if ($fails -gt 0) { exit 1 }
exit 0
