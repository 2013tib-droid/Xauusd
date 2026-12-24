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

  -Metode M-A (default) = V1b asli. -Metode M-B = pelonggaran V1b yang diputuskan owner khusus B22d
  (#205, komentar 7973697275 dan 7974512984). Hasilnya ditulis sebagai baris V1b-MB dan BUKAN PASS V1b.
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [string]$ClockCsv = '',
    [ValidateSet('M-A', 'M-B')][string]$Metode = 'M-A'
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
$mb = $Metode -eq 'M-B'
$idSeri = $(if ($mb) { 'V1b-MB' } else { 'V1b' })
$jendela = New-Object System.Collections.Generic.List[string]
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
        $batasV1b = [math]::Min(0.1, [double]$cfg.Time.TargetOffsetS)
        $t0 = $null            # M-B: sampel terakhir sebelum satu-satunya reboot
        $akhirJendela = $null  # M-B: |offset| sampel terakhir di (T0, T0 + 600 s]
        $jendelaTutup = $false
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
            $diJendela = $false
            if ($mb) {
                if ($null -ne $prev -and $boot -ne $prevBoot) {
                    if ($null -ne $t0) { throw 'REBOOT_BUKAN_TEPAT_SATU' }
                    $t0 = $prev
                }
                $diJendela = $null -ne $t0 -and $t -le $t0.AddSeconds(600)
                if ($diJendela) { $jendela.Add("$($sample.utc)=$($sample.offset_s)") }
                elseif ($null -ne $t0 -and -not $jendelaTutup) {
                    $jendelaTutup = $true
                    # Jendela tanpa sampel berarti gap > 600 s dan ditolak pemeriksaan cadence di bawah.
                    if ($null -ne $akhirJendela -and $akhirJendela -ge $batasV1b) { throw 'SAMPEL_TERAKHIR_JENDELA_DI_LUAR_AMBANG' }
                }
            }
            $batas = $(if ($diJendela) { 1.0 } else { $batasV1b })
            $offset = [double]::Parse($sample.offset_s, $culture)
            if ([double]::IsNaN($offset) -or [double]::IsInfinity($offset) -or
                [math]::Abs($offset) -ge $batas) {
                throw 'OFFSET_INVALID_ATAU_DI_LUAR_AMBANG'
            }
            if ($diJendela) { $akhirJendela = [math]::Abs($offset) }
            else { $maxAbs = [math]::Max($maxAbs, [math]::Abs($offset)) }
            if ($null -eq $prev) { $first = $t }
            else {
                $gap = ($t - $prev).TotalSeconds
                if ($gap -le 0 -or $gap -gt 600) { throw 'CADENCE_INVALID_ATAU_GAP_PERLU_IQA' }
                $maxGap = [math]::Max($maxGap, $gap)
                if ($boot -ne $prevBoot) {
                    if ($boot -le $prev) { throw 'URUTAN_BOOT_INVALID' }
                    $reboots++
                }
            }
            $prev = $t
            $prevBoot = $boot
        }
        $span = ($prev - $first).TotalHours
        if ($span -lt 24 -or $reboots -lt 1) { throw 'DURASI_ATAU_REBOOT_BELUM_CUKUP' }
        if ($mb) {
            if (-not $jendelaTutup) { throw 'JENDELA_BELUM_TERTUTUP' }
            Row $idSeri 'AUTO-PASS' ("PASS metode M-B, BUKAN PASS V1b (pelonggaran owner #205): seri {0:N2} jam, {1} sampel, max |offset| di luar jendela {2:N4} s, max gap {3:N1} s, reboot {4}; T0 {5}; jendela {6}; tanpa resync manual tetap perlu bukti owner/IQA" -f $span, $series.Count, $maxAbs, $maxGap, $reboots, $t0.ToString('o', $culture), ($jendela -join ' '))
        } else { Row $idSeri 'AUTO-PASS' ("seri jam {0:N2} jam, {1} sampel, max |offset| {2:N4} s, max gap {3:N1} s, reboot {4}; tanpa resync manual tetap perlu bukti owner/IQA" -f $span, $series.Count, $maxAbs, $maxGap, $reboots) }
    } catch {
        Row $idSeri 'AUTO-FAIL' ("seri jam gagal validasi: {0}; snapshot disimpan, jangan rerun sampai hijau{1}" -f $_.Exception.Message, $(if ($jendela.Count) { '; jendela ' + ($jendela -join ' ') }))
    }
} else { Row $idSeri 'AUTO-FAIL' "seri jam belum ada ($ClockCsv); jalankan Measure-QuantLabClock.ps1 >= 24 jam termasuk satu reboot" }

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
