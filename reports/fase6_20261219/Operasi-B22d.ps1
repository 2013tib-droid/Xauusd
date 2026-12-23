# Langkah operasi B22d: Pasang, Tugas, Salin, Nilai, Tutup. Verifikasi ada di Transisi-B22d.ps1.
# Turunan Transisi-B22b-B22c-20261221.ps1 (host tools, sha 89910C37) dengan jalur B22d,
# praregistrasi metode (#205 bagian 6) dan kunci "Nilai sekali". Windows PowerShell 5.1, Administrator.
# DRAFT: hanya ditulis dan diuji sintetis. Tidak ada izin operasi; setiap langkah perlu izin owner
# terpisah sesudah IQA dan owner menyetujui label metode, hash dokumen, SHA alat dan jadwal.
# Tidak ada resync, tidak mengubah K2, venv, vps.config.psd1, config waktu atau layanan jam.
#
#   -Langkah Pasang  -Metode M-A|M-B -Sha <40> -DokumenMetodeSha256 <64> -RebootUtc <Z>  -IzinOwner
#                    praregistrasi, wt-b22d, config b22d, evidence\b22d, peluncur -Mode Baru
#   -Langkah Tugas   -RebootUtc <Z sama dengan praregistrasi>                            -IzinOwner
#                    task QuantLab-B22d-Lanjut + uji SUDAH_JALAN, skrip reboot ke tools, task reboot sekali
#   -Langkah Salin   salinan bukti + SHA256SUMS + cek rentang 24 jam
#   -Langkah Nilai   validator dengan metode praregistrasi, SEKALI                     -IzinCakupanOwner
#   -Langkah Tutup   hentikan PID seri terverifikasi, ekspor + nonaktifkan task B22d     -IzinOwner
param(
    [Parameter(Mandatory = $true)][ValidateSet('Pasang', 'Tugas', 'Salin', 'Nilai', 'Tutup')][string]$Langkah,
    [string]$Metode = '',
    [string]$Sha = '',
    [string]$DokumenMetodeSha256 = '',
    [string]$RebootUtc = '',
    [switch]$IzinOwner,
    [switch]$IzinCakupanOwner,
    [string]$Akar = 'C:\QuantLab'
)
$ErrorActionPreference = 'Stop'
if ($env:QUANTLAB_VPS_FACTS) { throw 'SIMULATION_NOT_ALLOWED' }
if ($PSVersionTable.PSVersion.Major -ne 5) { throw 'Jalankan dengan Windows PowerShell 5.1' }

$culture = [Globalization.CultureInfo]::InvariantCulture
$ps51 = "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe"
$git = 'C:\Program Files\Git\cmd\git.exe'
$repo = Join-Path $Akar 'dev'
$state = Join-Path $Akar 'state'
$tools = Join-Path $Akar 'tools'
$cfgC = Join-Path $Akar 'config\vps.config.b22c.psd1'
$evC = Join-Path $Akar 'evidence\b22c'
$cfgD = Join-Path $Akar 'config\vps.config.b22d.psd1'
$evD = Join-Path $Akar 'evidence\b22d'
$wt = Join-Path $Akar 'wt-b22d'
$fase6 = Join-Path $wt 'reports\fase6_20261219'
$launcher = Join-Path $fase6 'Lanjut-SeriJam-B22d.ps1'
$cekPola = Join-Path $fase6 'Cek-SilangJam.ps1'
$logT = Join-Path $state 'operasi-b22d.log'
$praState = Join-Path $state 'praregistrasi-b22d.txt'
$praEv = Join-Path $evD 'praregistrasi.txt'
$fileFirst = Join-Path $state 'b22d-baris-pertama.txt'
$fileBukti = Join-Path $state 'bukti-terakhir-b22d.txt'
$nilaiMark = Join-Path $state 'nilai-b22d.txt'
$tugas = @('QuantLab-B22d-Lanjut', 'QuantLab-B22d-Reboot')
$nama = "clock-series-$env:COMPUTERNAME.csv"
$utf8 = New-Object Text.UTF8Encoding($false)

function Catat([string]$Pesan) {
    $l = '{0} [{1}] {2}' -f [DateTime]::UtcNow.ToString('o'), $Langkah, $Pesan
    [IO.File]::AppendAllText($logT, $l + [Environment]::NewLine, $utf8)
    Write-Host $l
}
function Wajib([bool]$Ok, [string]$Kode) { if (-not $Ok) { Catat "BERHENTI $Kode"; throw $Kode } }
function Baca-Utc([string]$Nilai) {
    if ($Nilai -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,7})?(Z|\+00:00)$') { throw "UTC_INVALID $Nilai" }
    [DateTimeOffset]::Parse($Nilai, $culture)
}
function Proses-Seri {
    @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe'" |
        Where-Object { $_.CommandLine -match 'Measure-QuantLabClock|Cek-SilangJam' })
}
function Milik([object]$P) {
    $c = $P.CommandLine
    (($c -match 'Measure-QuantLabClock') -and $c.Contains($wt + '\') -and $c.Contains($cfgD)) -or
    (($c -match 'Cek-SilangJam') -and $c.Contains($cekPola) -and $c.Contains($evD + '\'))
}
function Jam-Status {
    # Hanya query status, tidak ada perintah yang mengubah W32Time.
    $t = (& w32tm /query /status) -join "`n"
    $src = if ($t -match '(?m)^\s*Source:\s*([^\r\n]+)') { $Matches[1].Trim() } else { '' }
    $li = if ($t -match '(?m)^\s*Leap Indicator:\s*([0-3])') { $Matches[1] } else { 'unknown' }
    [pscustomobject]@{ Source = $src; Leap = $li; Ok = ($src -match '^time\d\.tencentyun\.com') -and ($li -in '0', '1', '2') }
}
function Boot-Event12 {
    # Jendela tanpa StartTime: -FilterHashtable hanya dengan Id dan MaxEvents 1 tidak terkena geser UTC+8 (#197).
    (Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-General'; Id = 12 } -MaxEvents 1).TimeCreated.ToUniversalTime()
}
function Rata([object]$O, [string]$P) {
    if ($O -is [hashtable]) { foreach ($k in ($O.Keys | Sort-Object)) { Rata $O[$k] "$P.$k" } }
    elseif ($O -is [array]) { for ($i = 0; $i -lt $O.Count; $i++) { Rata $O[$i] "$P[$i]" } }
    else { "$P=$O" }
}
function Hash([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Baca-Pra([string]$Path) {
    $h = @{}
    foreach ($b in [IO.File]::ReadAllLines($Path)) {
        if ($b -cnotmatch '^([a-z0-9_]+)=(.*)$') { throw 'PRAREGISTRASI_INVALID' }
        if ($h.ContainsKey($Matches[1])) { throw 'PRAREGISTRASI_GANDA' }
        $h[$Matches[1]] = $Matches[2]
    }
    if ($h.metode -cnotmatch '^M-[AB]$') { throw 'PRAREGISTRASI_TANPA_METODE' }
    $h
}

New-Item -ItemType Directory -Force -Path $state | Out-Null
Catat "mulai host=$env:COMPUTERNAME user=$env:USERNAME akar=$Akar"

switch ($Langkah) {

'Pasang' {
    Wajib $IzinOwner.IsPresent 'PERLU_IZIN_OWNER_PEMASANGAN'
    Wajib ($Metode -cmatch '^M-[AB]$') 'METODE_WAJIB (M-A atau M-B, dikunci sebelum Pasang)'
    Wajib ($Sha -cmatch '^[0-9a-f]{40}$') 'SHA_ALAT_WAJIB (40 hex, disetujui IQA dan owner)'
    Wajib ($DokumenMetodeSha256 -match '^[0-9A-Fa-f]{64}$') 'HASH_DOKUMEN_METODE_WAJIB'
    Wajib ([bool]$RebootUtc) 'REBOOTUTC_WAJIB (jadwal dipraregistrasi sebelum Pasang)'
    $rb = Baca-Utc $RebootUtc
    $kini = [DateTimeOffset]::UtcNow
    # Baris pertama muncul beberapa detik sesudah peluncuran. Tugas memeriksa ulang terhadap baris pertama.
    Wajib ($rb -ge $kini.AddMinutes(70) -and $rb -le $kini.AddMinutes(170)) "REBOOT_DI_LUAR_1_3_JAM_DARI_SEKARANG rb=$($rb.ToString('o'))"

    # Prasyarat host
    Wajib ((Proses-Seri).Count -eq 0) 'SERI_LAIN_MASIH_AKTIF'
    foreach ($t in 'QuantLab-B22c-Lanjut', 'QuantLab-B22c-Reboot') {
        $x = Get-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue
        Wajib (-not $x -or $x.State -eq 'Disabled') "TASK_B22C_AKTIF $t"
    }
    foreach ($t in $tugas) { Wajib (-not (Get-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue)) "TASK_B22D_SUDAH_ADA $t" }
    $free = (Get-PSDrive C).Free / 1GB; Wajib ($free -ge 40) "DISK_C_KURANG $free"
    Wajib (-not (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired')) 'WU_REBOOT_PENDING'
    Wajib (-not (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending')) 'CBS_REBOOT_PENDING'
    Wajib (-not (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -ErrorAction SilentlyContinue).PendingFileRenameOperations) 'PFRO_PENDING'
    $e12 = Boot-Event12; $cim = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime()
    Wajib ([Math]::Abs(($cim - $e12).TotalSeconds) -le 10) "EVENT12_TIDAK_COCOK e12=$($e12.ToString('o')) cim=$($cim.ToString('o'))"
    $j = Jam-Status; Wajib $j.Ok "JAM_BELUM_SIAP source=$($j.Source) LI=$($j.Leap)"
    Catat ("prasyarat OK free={0:N2}GiB e12={1} source={2} LI={3}" -f $free, $e12.ToString('o'), $j.Source, $j.Leap)

    # Worktree bersih pada SHA yang disetujui
    Wajib (-not (Test-Path -LiteralPath $wt)) 'WT_B22D_SUDAH_ADA'
    $ErrorActionPreference = 'Continue'
    & $git -C $repo fetch -q origin 2>&1 | Out-Null
    & $git -C $repo worktree add -q --detach $wt $Sha 2>&1 | ForEach-Object { Catat "git: $_" }
    $rcWt = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    Wajib ($rcWt -eq 0) 'WORKTREE_GAGAL'
    $head = (& $git -C $wt rev-parse HEAD).Trim(); $por = (& $git -C $wt status --porcelain) -join ';'
    Wajib ($head -eq $Sha -and -not $por) "WT_TIDAK_BERSIH head=$head status=$por"
    $alat = [ordered]@{
        guard_sha256 = Join-Path $fase6 'Assert-B22RebootSeries.ps1'
        transisi_sha256 = Join-Path $fase6 'Transisi-B22d.ps1'
        operasi_sha256 = Join-Path $fase6 'Operasi-B22d.ps1'
        peluncur_sha256 = $launcher
        reboot_skrip_sha256 = Join-Path $fase6 'Reboot-B22d.ps1'
        cek_silang_sha256 = $cekPola
        measure_sha256 = Join-Path $wt 'deployment\vps\scripts\Measure-QuantLabClock.ps1'
        modul_sha256 = Join-Path $wt 'deployment\vps\scripts\QuantLabVps.psm1'
        validator_sha256 = Join-Path $wt 'deployment\vps\scripts\Test-QuantLabVpsAcceptance.ps1'
        dokumen_metode_sha256 = Join-Path $fase6 'USULAN_METODE_B22D_20261223.md'
    }
    foreach ($k in @($alat.Keys)) { Wajib (Test-Path -LiteralPath $alat[$k] -PathType Leaf) "ALAT_HILANG $k" }
    Wajib ((Hash $alat.dokumen_metode_sha256) -eq $DokumenMetodeSha256.ToLowerInvariant()) 'DOKUMEN_METODE_HASH_BERBEDA'
    Catat "wt-b22d HEAD=$head status=bersih"

    # Konfigurasi: salinan B22c, hanya Paths.Evidence berubah
    Wajib (-not (Test-Path -LiteralPath $cfgD)) 'CFG_B22D_SUDAH_ADA'
    $teks = [IO.File]::ReadAllText($cfgC, $utf8)
    $lama = "Evidence  = '$evC'"
    Wajib (([regex]::Matches($teks, [regex]::Escape($lama))).Count -eq 1) 'BARIS_EVIDENCE_TIDAK_UNIK'
    [IO.File]::WriteAllText($cfgD, $teks.Replace($lama, "Evidence  = '$evD'"), $utf8)
    $fc = @(Rata (Import-PowerShellDataFile -LiteralPath $cfgC) ''); $fd = @(Rata (Import-PowerShellDataFile -LiteralPath $cfgD) '')
    $beda = @(Compare-Object $fc $fd | ForEach-Object { $_.InputObject })
    Wajib ($beda.Count -eq 2 -and @($beda | Where-Object { $_ -notmatch '^\.Paths\.Evidence=' }).Count -eq 0) ('CFG_BEDA_LAIN ' + ($beda -join ' ; '))
    Catat 'config b22d OK; beda hanya Paths.Evidence'

    # Praregistrasi sebelum baris pertama (#205 bagian 6). Disalin ke evidence sesudah peluncuran,
    # karena peluncur -Mode Baru menolak folder bukti yang tidak kosong.
    Wajib (-not (Test-Path -LiteralPath $praState)) 'PRAREGISTRASI_SUDAH_ADA'
    $isi = @("metode=$Metode", "sha_alat=$Sha", "reboot_utc=$($rb.UtcDateTime.ToString('o', $culture))",
        "config_sha256=$(Hash $cfgD)")
    foreach ($k in @($alat.Keys)) { $isi += "$k=$(Hash $alat[$k])" }
    $isi += @('batas_tunggu_reboot_s=360', 'gap_maks_s=600', 'jendela_m_b_s=600', 'plafon_jendela_m_b_s=1.0',
        'ambang_s=0.1', "dicatat_utc=$([DateTime]::UtcNow.ToString('o'))")
    [IO.File]::WriteAllLines($praState, [string[]]$isi, $utf8)
    $null = Baca-Pra $praState
    Catat "praregistrasi metode=$Metode sha=$Sha hash=$(Hash $praState)"

    # Direktori bukti baru, kosong, lokal, bukan tautan
    Wajib (-not (Test-Path -LiteralPath $evD)) 'EVIDENCE_B22D_SUDAH_ADA'
    New-Item -ItemType Directory -Path $evD | Out-Null
    Wajib (-not ((Get-Item -LiteralPath $evD).Attributes -band [IO.FileAttributes]::ReparsePoint)) 'EVIDENCE_LINK'

    $ErrorActionPreference = 'Continue'
    & $ps51 -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $launcher -Mode Baru 2>&1 | ForEach-Object { Catat "peluncur: $_" }
    $rcL = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    Wajib ($rcL -eq 0) "PELUNCUR_GAGAL exit=$rcL"
    $csv = Join-Path $evD $nama
    $batas = [DateTime]::UtcNow.AddSeconds(120)
    while (-not ((Test-Path $csv) -and @(Import-Csv $csv).Count -ge 1)) {
        Wajib ([DateTime]::UtcNow -lt $batas) 'SAMPEL_PERTAMA_TIDAK_MUNCUL'; Start-Sleep -Seconds 2
    }
    $p = Proses-Seri; $m = @($p | Where-Object { Milik $_ })
    Wajib ($p.Count -eq 2 -and $m.Count -eq 2) ('PELUNCURAN_PARSIAL ' + (($p | ForEach-Object { $_.ProcessId }) -join ','))
    $r0 = @(Import-Csv $csv)[0]
    Wajib ($r0.synced -eq 'True') "SAMPEL_PERTAMA_TIDAK_SYNC $($r0.synced)"
    [IO.File]::WriteAllText($fileFirst, $r0.utc)
    Copy-Item -LiteralPath $praState -Destination $praEv
    Wajib ((Hash $praEv) -eq (Hash $praState)) 'PRAREGISTRASI_SALINAN_BERBEDA'
    Catat ("PASANG_OK metode={0} PID={1} pertama={2} boot={3} source={4} offset={5}" -f $Metode, (($m | ForEach-Object { $_.ProcessId }) -join ','), $r0.utc, $r0.boot_utc, $r0.source, $r0.offset_s)
}

'Tugas' {
    Wajib $IzinOwner.IsPresent 'PERLU_IZIN_OWNER_TASK_DAN_REBOOT'
    Wajib (Test-Path -LiteralPath $fileFirst) 'PASANG_BELUM'
    $pra = Baca-Pra $praEv
    Wajib ((Hash $praEv) -eq (Hash $praState)) 'PRAREGISTRASI_BERUBAH'
    Wajib ([bool]$RebootUtc) 'REBOOTUTC_WAJIB'
    $rb = Baca-Utc $RebootUtc
    Wajib ($rb -eq (Baca-Utc $pra.reboot_utc)) "REBOOT_BEDA_DENGAN_PRAREGISTRASI pra=$($pra.reboot_utc)"
    $first = Baca-Utc ([IO.File]::ReadAllText($fileFirst).Trim())
    Wajib ($rb -ge $first.AddHours(1) -and $rb -le $first.AddHours(3) -and $rb -gt [DateTimeOffset]::UtcNow.AddMinutes(10)) "REBOOT_DI_LUAR_1_3_JAM rb=$($rb.ToString('o'))"
    Wajib (@(Proses-Seri | Where-Object { Milik $_ }).Count -eq 2 -and (Proses-Seri).Count -eq 2) 'SERI_B22D_TIDAK_AKTIF'
    foreach ($t in $tugas) { Wajib (-not (Get-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue)) "TASK_SUDAH_ADA $t" }
    Wajib ((Hash $launcher) -eq $pra.peluncur_sha256) 'PELUNCUR_HASH_BERBEDA'

    $set = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $pr = New-ScheduledTaskPrincipal -UserId 'Administrator' -LogonType S4U -RunLevel Highest
    $act = New-ScheduledTaskAction -Execute $ps51 -WorkingDirectory $evD -Argument ('-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}" -Mode Lanjut' -f $launcher)
    Register-ScheduledTask -TaskName $tugas[0] -Action $act -Trigger (New-ScheduledTaskTrigger -AtStartup) -Principal $pr -Settings $set | Out-Null
    Catat "task $($tugas[0]) terdaftar (AtStartup, S4U, Highest, IgnoreNew, tanpa delay/retry)"
    # Uji: harus SUDAH_JALAN tanpa PID baru
    $jl = Join-Path $evD 'jalan.log'
    $pidSebelum = (@(Proses-Seri) | ForEach-Object { $_.ProcessId } | Sort-Object) -join ','
    $n = @(Get-Content -LiteralPath $jl).Count
    Start-ScheduledTask -TaskName $tugas[0]
    $batas = [DateTime]::UtcNow.AddSeconds(60)
    do { Start-Sleep -Seconds 2; $baru = @(Get-Content -LiteralPath $jl | Select-Object -Skip $n) } until ($baru.Count -gt 0 -or [DateTime]::UtcNow -gt $batas)
    $pidSesudah = (@(Proses-Seri) | ForEach-Object { $_.ProcessId } | Sort-Object) -join ','
    Wajib ((($baru -join ' ') -match 'Lanjut FAIL SUDAH_JALAN') -and $pidSebelum -eq $pidSesudah) "UJI_TASK_GAGAL baru=[$($baru -join ' | ')] pid=$pidSebelum->$pidSesudah"
    Wajib ((Get-ScheduledTask -TaskName $tugas[0]).State -ne 'Disabled') 'TASK_LANJUT_NONAKTIF'
    Catat "uji task OK: SUDAH_JALAN, PID tetap $pidSesudah"

    # Skrip reboot: salinan byte per byte dari worktree ke luar worktree (Transisi menolak skrip di worktree).
    $rbSumber = Join-Path $fase6 'Reboot-B22d.ps1'
    $rbScript = Join-Path $tools 'Reboot-B22d.ps1'
    Wajib ((Hash $rbSumber) -eq $pra.reboot_skrip_sha256) 'SKRIP_REBOOT_SUMBER_HASH_BERBEDA'
    if (-not (Test-Path -LiteralPath $rbScript)) { Copy-Item -LiteralPath $rbSumber -Destination $rbScript }
    Wajib ((Hash $rbScript) -eq $pra.reboot_skrip_sha256) 'SKRIP_REBOOT_BEDA'
    $setR = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $actR = New-ScheduledTaskAction -Execute $ps51 -WorkingDirectory $tools -Argument ('-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}"' -f $rbScript)
    $trgR = New-ScheduledTaskTrigger -Once -At $rb.UtcDateTime.ToLocalTime()
    Register-ScheduledTask -TaskName $tugas[1] -Action $actR -Trigger $trgR -Principal $pr -Settings $setR | Out-Null
    $info = Get-ScheduledTask -TaskName $tugas[1] | Get-ScheduledTaskInfo
    Catat ("TUGAS_OK task {0} sekali pada {1} (lokal {2}); hash skrip={3}" -f $tugas[1], $rb.UtcDateTime.ToString('o'), $info.NextRunTime, (Hash $rbScript))
}

'Salin' {
    Wajib (Test-Path -LiteralPath $fileFirst) 'BARIS_PERTAMA_TIDAK_DIKETAHUI'
    $pertama = [IO.File]::ReadAllText($fileFirst).Trim()
    $pra = Baca-Pra $praEv
    $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
    $dst = Join-Path $evD "bukti-$stamp"
    Wajib (-not (Test-Path -LiteralPath $dst)) 'FOLDER_BUKTI_SUDAH_ADA'
    New-Item -ItemType Directory -Path $dst | Out-Null
    $seriCsv = Join-Path $dst 'b22d-clock-series.csv'
    $silang = Join-Path $dst 'b22d-clock-crosscheck.csv'
    Copy-Item -LiteralPath (Join-Path $evD $nama) -Destination $seriCsv
    Copy-Item -LiteralPath (Join-Path $evD 'clock-crosscheck.csv') -Destination $silang
    $rows = @(Import-Csv -LiteralPath $seriCsv)
    Wajib ($rows.Count -ge 2 -and $rows[0].utc -eq $pertama) 'ASAL_SERI_TIDAK_COCOK_LAPOR_IQA'
    $span = ((Baca-Utc $rows[-1].utc) - (Baca-Utc $rows[0].utc)).TotalHours
    Wajib ($span -ge 24) ("BELUM_24_JAM span={0:N4}h; tunggu sampel berikut lalu salin ulang" -f $span)
    foreach ($f in @('jalan.log', 'praregistrasi.txt', "$nama.lanjut.log", "$nama.errors.log", "$nama.reboot.log")) {
        $p = Join-Path $evD $f; if (Test-Path -LiteralPath $p) { Copy-Item -LiteralPath $p -Destination (Join-Path $dst "pendukung-$f") }
    }
    Copy-Item -LiteralPath $cfgD -Destination (Join-Path $dst ('pendukung-' + (Split-Path $cfgD -Leaf)))
    foreach ($t in $tugas) {
        if (Get-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue) {
            Export-ScheduledTask -TaskName $t | Set-Content -LiteralPath (Join-Path $dst "pendukung-task-$t.xml") -Encoding Unicode
        }
    }
    $sums = Get-ChildItem -LiteralPath $dst -File | Sort-Object Name |
        ForEach-Object { '{0}  {1}' -f (Hash $_.FullName), $_.Name }
    [IO.File]::WriteAllLines((Join-Path $dst 'SHA256SUMS'), [string[]]$sums)
    [IO.File]::WriteAllText($fileBukti, $dst)
    $bad = @($rows | Where-Object { $_.synced -ne 'True' }).Count
    Catat ("SALIN_OK metode={0} dst={1} baris={2} pertama={3} terakhir={4} span={5:N4}h synced_false={6}" -f $pra.metode, $dst, $rows.Count, $rows[0].utc, $rows[-1].utc, $span, $bad)
}

'Nilai' {
    Wajib $IzinCakupanOwner.IsPresent 'PERLU_IZIN_CAKUPAN_OWNER (dry-run deploy + preflight V2)'
    # Nilai dijalankan sekali (#205 bagian 6 butir 3). Penanda ditulis sebelum validator agar crash pun tidak membuka rerun.
    Wajib (-not (Test-Path -LiteralPath $nilaiMark)) 'NILAI_SUDAH_DIJALANKAN (tidak diulang; lapor IQA)'
    Wajib (Test-Path -LiteralPath $fileBukti) 'SALIN_BELUM_DIJALANKAN'
    $dst = [IO.File]::ReadAllText($fileBukti).Trim()
    $seriCsv = Join-Path $dst 'b22d-clock-series.csv'
    $lanjut = Join-Path $dst "pendukung-$nama.lanjut.log"
    $praSalin = Join-Path $dst 'pendukung-praregistrasi.txt'
    foreach ($f in $seriCsv, $lanjut, $praSalin) { Wajib (Test-Path -LiteralPath $f -PathType Leaf) "SALINAN_TIDAK_ADA $(Split-Path $f -Leaf)" }
    # Integritas salinan terhadap SHA256SUMS Salin.
    foreach ($b in [IO.File]::ReadAllLines((Join-Path $dst 'SHA256SUMS'))) {
        Wajib ($b -cmatch '^([0-9a-f]{64})  (.+)$') 'SHA256SUMS_INVALID'
        $h = $Matches[1]; $f = $Matches[2]
        Wajib ((Hash (Join-Path $dst $f)) -eq $h) "SALINAN_BERUBAH $f"
    }
    # Metode diambil dari praregistrasi, bukan dari pemanggil. Tidak ada pindah metode sesudah data.
    $pra = Baca-Pra $praSalin
    Wajib ((Hash $praSalin) -eq (Hash $praState)) 'PRAREGISTRASI_BERUBAH'
    $test = Join-Path $wt 'deployment\vps\scripts\Test-QuantLabVpsAcceptance.ps1'
    Wajib ((Hash $test) -eq $pra.validator_sha256) 'VALIDATOR_HASH_BERBEDA'
    [IO.File]::WriteAllText($nilaiMark, "$([DateTime]::UtcNow.ToString('o')) metode=$($pra.metode) dst=$dst")
    $mulai = Get-Date
    $ErrorActionPreference = 'Continue'
    $out = & $ps51 -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $test -ConfigPath $cfgD -ClockCsv $seriCsv -MetodeJam $pra.metode -ResumeLog $lanjut 2>&1 | ForEach-Object { "$_" }
    $kode = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    [IO.File]::WriteAllLines((Join-Path $dst 'validator-konsol.txt'), [string[]]$out)
    $pak = Get-ChildItem -LiteralPath $evD -Directory -Filter 'vps-acceptance-*' | Where-Object { $_.CreationTime -ge $mulai } | Sort-Object CreationTime | Select-Object -Last 1
    $v1b = ($out | Where-Object { $_ -match '^\s*V1b\b' }) -join ' | '
    Catat "NILAI metode=$($pra.metode) exit=$kode paket=$($pak.FullName) V1b=[$v1b]"
    if (-not $v1b) { Catat 'V1b TIDAK ADA: hasil belum tersedia, lapor IQA. Jangan diulang.' }
}

'Tutup' {
    Wajib $IzinOwner.IsPresent 'PERLU_IZIN_OWNER_PENUTUPAN'
    Wajib (Test-Path -LiteralPath $fileBukti) 'SALIN_BELUM_DIJALANKAN'
    $semua = Proses-Seri
    $milik = @($semua | Where-Object { Milik $_ })
    Wajib ($milik.Count -eq $semua.Count) ('PROSES_ASING ' + (($semua | ForEach-Object { $_.ProcessId }) -join ','))
    foreach ($p in $milik) { Catat "henti PID=$($p.ProcessId) cmd=$($p.CommandLine)" }
    if ($milik) { Stop-Process -Id ($milik | ForEach-Object { $_.ProcessId }) -Force }
    Start-Sleep -Seconds 3
    Wajib ((Proses-Seri).Count -eq 0) 'PROSES_MASIH_AKTIF'
    $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
    foreach ($t in $tugas) {
        if (Get-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue) {
            Export-ScheduledTask -TaskName $t | Set-Content -LiteralPath (Join-Path $state "task-$t-$stamp.xml") -Encoding Unicode
            # Dinonaktifkan, tidak dihapus, seperti B22c. Boot berikutnya tidak menyalakan seri lagi.
            Disable-ScheduledTask -TaskName $t | Out-Null
            Wajib ((Get-ScheduledTask -TaskName $t).State -eq 'Disabled') "TASK_MASIH_AKTIF $t"
            Catat "task $t diekspor dan dinonaktifkan"
        }
    }
    $msg = '{0} penutupan_B22d izin_owner PID={1}' -f [DateTime]::UtcNow.ToString('o'), (($milik | ForEach-Object { $_.ProcessId }) -join ',')
    [IO.File]::AppendAllText((Join-Path $evD 'jalan.log'), $msg + [Environment]::NewLine)
    Catat 'TUTUP_OK'
}
}
