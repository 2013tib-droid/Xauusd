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
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [string]$ClockCsv = ''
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
if ($clk.Synced -and ($null -ne $clk.OffsetS) -and ([math]::Abs([double]$clk.OffsetS) -le $cfg.Time.TargetOffsetS)) {
    Row 'V1a' 'AUTO-PASS' ("jam sekarang: sumber '{0}', offset {1} s" -f $clk.Source, $clk.OffsetS)
} else { Row 'V1a' 'AUTO-FAIL' ("jam sekarang: sumber '{0}', synced {1}, offset {2}" -f $clk.Source, $clk.Synced, $clk.OffsetS) }
if (-not $ClockCsv) { $ClockCsv = Join-QlPath $P.Evidence ("clock-series-{0}.csv" -f $env:COMPUTERNAME) }
if (Test-Path -LiteralPath $ClockCsv) {
    $snapshot = Join-QlPath $out 'clock-series.csv'
    Copy-Item -LiteralPath $ClockCsv -Destination $snapshot
    $series = @(Import-Csv -LiteralPath $snapshot)
    $valid = @($series | Where-Object { $_.offset_s -ne '' })
    if ($valid.Count -ge 2) {
        $t0 = [datetime]::Parse($valid[0].utc, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal)
        $t1 = [datetime]::Parse($valid[-1].utc, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal)
        $span = ($t1 - $t0).TotalHours
        $maxAbs = ($valid | ForEach-Object { [math]::Abs([double]::Parse($_.offset_s, [Globalization.CultureInfo]::InvariantCulture)) } | Measure-Object -Maximum).Maximum
        $unsynced = @($series | Where-Object { $_.synced -ne 'True' }).Count
        $boots = @($series | Select-Object -ExpandProperty boot_utc -Unique).Count
        $ok = ($span -ge 24) -and ($maxAbs -lt $cfg.Time.TargetOffsetS) -and ($boots -ge 2) -and
            ($unsynced -eq 0) -and ($valid.Count -eq $series.Count) -and
            (@($series | Where-Object { -not $_.boot_utc }).Count -eq 0)
        $st = 'AUTO-FAIL'; if ($ok) { $st = 'AUTO-PASS' }
        Row 'V1b' $st ("seri jam {0:N1} jam, {1} sampel, max |offset| {2:N4} s (< {3}), boot berbeda {4} (>= 2 = ada reboot), sampel tidak sinkron {5}" -f $span, $valid.Count, $maxAbs, $cfg.Time.TargetOffsetS, $boots, $unsynced)
    } else { Row 'V1b' 'AUTO-FAIL' "seri jam $ClockCsv kurang dari 2 sampel" }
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
