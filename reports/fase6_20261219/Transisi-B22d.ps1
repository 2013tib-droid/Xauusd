# Alat Transisi khusus B22d. Verifikasi pascareboot (RUNBOOK_B22D langkah 5), dan PeriksaTask, yaitu
# pemeriksaan XML task yang sama sebelum reboot, tanpa menulis apa pun.
# Pasang, Tugas, Salin formal, Nilai dan Tutup ada di Seri-B22d.ps1, yang juga memanggil alat ini.
# Host hanya dibaca. Satu-satunya tulisan adalah folder salinan baru di Paths.Evidence.
# OK interim bukan PASS V1b. Setiap kegagalan: exit 1, tanpa OK, alasan di verifikasi.log dan stderr.
param(
    [Parameter(Mandatory = $true)][ValidateSet('Verifikasi', 'PeriksaTask')][string]$Langkah,
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$ConfigSha256,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$RebootScriptSha256,
    [Parameter(Mandatory = $true)][string]$RebootUtc,
    # M-A = V1b asli. M-B = pelonggaran yang diputuskan owner (#205, 7974512984).
    [ValidateSet('M-A', 'M-B')][string]$Metode = 'M-A'
)
$ErrorActionPreference = 'Stop'
$culture = [Globalization.CultureInfo]::InvariantCulture
# SHA-256 Assert-B22RebootSeries.ps1 dengan akhir baris LF. Guard sukses tanpa keluaran,
# jadi berkas kosong atau versi lain harus ditolak sebelum dipanggil.
$guardSha = '53f0276d7e0ca7aceaa89e54f137f55e4778d250283ef33082234fc326d59a4f'
$alasan = New-Object 'Collections.Generic.List[string]'
$dst = $null

function Baca-Utc([string]$Nilai) {
    if ($Nilai -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,7})?(Z|\+00:00)$') { throw "UTC_INVALID $Nilai" }
    [DateTimeOffset]::Parse($Nilai, $culture)
}

# Kumpulkan semua alasan. Satu alasan saja sudah menutup jalur OK di akhir.
# Nama parameter tidak boleh menutupi variabel yang dipakai di dalam blok.
function Periksa([string]$LabelPeriksa, [scriptblock]$BlokPeriksa) {
    try { & $BlokPeriksa } catch { $alasan.Add("$LabelPeriksa $($_.Exception.Message)") }
}

function Hash-Byte([byte[]]$Isi, [int]$Panjang) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { [BitConverter]::ToString($sha.ComputeHash($Isi, 0, $Panjang)).Replace('-', '').ToLowerInvariant() } finally { $sha.Dispose() }
}

function Baca-Byte([string]$Path) {
    # Kolektor masih menulis, jadi pembacaan tidak boleh mengunci berkasnya.
    $share = [IO.FileShare]([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete)
    $fs = New-Object IO.FileStream($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, $share)
    try {
        $ms = New-Object IO.MemoryStream
        $fs.CopyTo($ms)
        , $ms.ToArray()
    } finally { $fs.Dispose() }
}

function Salin-Bukti([string]$Sumber) {
    if (-not (Test-Path -LiteralPath $Sumber -PathType Leaf)) { throw "BUKTI_HILANG $(Split-Path $Sumber -Leaf)" }
    $isi = Baca-Byte $Sumber
    $tujuan = Join-Path $dst (Split-Path $Sumber -Leaf)
    [IO.File]::WriteAllBytes($tujuan, $isi)
    $salinan = Baca-Byte $tujuan
    $ulang = Baca-Byte $Sumber
    $hash = Hash-Byte $isi $isi.Length
    # Sumber boleh bertambah, tetapi awalannya harus identik dengan salinan.
    if ($salinan.Length -ne $isi.Length -or (Hash-Byte $salinan $salinan.Length) -ne $hash -or
        $ulang.Length -lt $isi.Length -or (Hash-Byte $ulang $isi.Length) -ne $hash) {
        throw "PREFIKS_ATAU_HASH_BERUBAH $(Split-Path $Sumber -Leaf)"
    }
}

function Cari-Event([string]$Provider, [int]$Id, [string]$Dari, [string]$Sampai) {
    # Jendela UTC sebagai string XPath. StartTime Kind=Utc di -FilterHashtable dibaca ulang
    # sebagai waktu lokal dan di host UTC+8 bergeser 8 jam (#197).
    $x = "*[System[Provider[@Name='$Provider'] and EventID=$Id and TimeCreated[@SystemTime>='$Dari' and @SystemTime<='$Sampai']]]"
    @(Get-WinEvent -LogName 'System' -FilterXPath $x -ErrorAction Stop)
}

function Baca-Errors {
    $p = "$snapshot.errors.log"
    if (-not (Test-Path -LiteralPath $p)) { return }
    $peer = [regex]::Escape((($cfg.Time.NtpServers -split '\s+')[0] -split ',')[0])
    foreach ($b in @([IO.File]::ReadAllText($p) -split '\r?\n' | Where-Object { $_ })) {
        if ($b -cnotmatch "^(\S+) OFFSET_UNMEASURED peer=$peer attempt=([12])$") { throw 'ERRORS_LOG_INVALID' }
        $ke = [int]$Matches[2]
        [pscustomobject]@{ Utc = Baca-Utc $Matches[1]; Ke = $ke }
    }
}

function Baca-Tugas([string]$Nama) {
    $t = ([xml](Export-ScheduledTask -TaskName $Nama -ErrorAction Stop)).Task
    if (@($t.Actions.ChildNodes).Count -ne 1 -or -not $t.Actions.Exec -or @($t.Triggers.ChildNodes).Count -ne 1) { throw 'AKSI_ATAU_PEMICU_TIDAK_TUNGGAL' }
    if ($t.Settings.MultipleInstancesPolicy -ne 'IgnoreNew') { throw 'BUKAN_IGNORENEW' }
    if ($t.Settings.RestartOnFailure -or $t.Settings.StartWhenAvailable -eq 'true') { throw 'RETRY_ATAU_SUSULAN_AKTIF' }
    if ($t.Principals.Principal.LogonType -ne 'S4U' -or $t.Principals.Principal.RunLevel -ne 'HighestAvailable') { throw 'PRINCIPAL_BUKAN_S4U_HIGHEST' }
    if ($t.Actions.Exec.Command -notmatch '\\WindowsPowerShell\\v1\.0\\powershell\.exe$') { throw 'AKSI_TIDAK_COCOK' }
    $t
}

function Cek-TaskLanjut {
    $t = Baca-Tugas 'QuantLab-B22d-Lanjut'
    $b = $t.Triggers.ChildNodes[0]
    if ($b.LocalName -ne 'BootTrigger' -or $b.Delay -or $b.Repetition) { throw 'PEMICU_BUKAN_STARTUP_TANPA_DELAY' }
    $arg = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}" -Mode Lanjut' -f (Join-Path $PSScriptRoot 'Lanjut-SeriJam-B22d.ps1')
    if ($t.Actions.Exec.Arguments -ine $arg) { throw 'AKSI_TIDAK_COCOK' }
}

# Mengembalikan jalur skrip reboot yang ditunjuk task.
function Cek-TaskReboot {
    $t = Baca-Tugas 'QuantLab-B22d-Reboot'
    $b = $t.Triggers.ChildNodes[0]
    if ($b.LocalName -ne 'TimeTrigger' -or $b.Repetition) { throw 'PEMICU_BUKAN_SEKALI' }
    # StartBoundary tanpa offset berarti waktu lokal host.
    if ([DateTimeOffset]::Parse($b.StartBoundary, $culture) -ne $reboot) { throw 'JADWAL_TIDAK_COCOK' }
    if ($t.Actions.Exec.Arguments -notmatch '^-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "([^"]+[\\/]Reboot-B22d\.ps1)"$') { throw 'AKSI_TIDAK_COCOK' }
    $jalur = [IO.Path]::GetFullPath($Matches[1])
    if ($jalur.StartsWith($root + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw 'SKRIP_REBOOT_DI_WORKTREE' }
    $jalur
}

try {
    if ($env:QUANTLAB_VPS_FACTS) { throw 'SIMULATION_NOT_ALLOWED' }
    if ($PSVersionTable.PSVersion.Major -ne 5) { throw 'PERLU_WINDOWS_POWERSHELL_5_1' }

    # Identitas: hanya konfigurasi dan folder B22d, terikat hash yang disetujui.
    $reboot = Baca-Utc $RebootUtc
    $ConfigPath = (Resolve-Path -LiteralPath $ConfigPath).Path
    if ((Get-FileHash -LiteralPath $ConfigPath -Algorithm SHA256).Hash -ne $ConfigSha256) { throw 'CONFIG_HASH_BERBEDA' }
    $cfg = Import-PowerShellDataFile -LiteralPath $ConfigPath
    $ev = [string]$cfg.Paths.Evidence
    if ((Split-Path $ConfigPath -Leaf) -notmatch 'b22d' -or (Split-Path $ev -Leaf) -notmatch '^b22d') { throw 'BUKAN_SERI_B22D' }
    if ((Get-Item -LiteralPath $ev).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'EVIDENCE_LINK' }

    $root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
    $guard = Join-Path $PSScriptRoot 'Assert-B22RebootSeries.ps1'
    $cross = Join-Path $PSScriptRoot 'Cek-SilangJam.ps1'
    $measure = Join-Path $root 'deployment\vps\scripts\Measure-QuantLabClock.ps1'
    foreach ($f in $guard, $cross, $measure) { if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { throw "ALAT_HILANG $(Split-Path $f -Leaf)" } }
    $teks = [Text.Encoding]::UTF8.GetBytes([IO.File]::ReadAllText($guard).Replace("`r`n", "`n"))
    if ((Hash-Byte $teks $teks.Length) -ne $guardSha) { throw 'GUARD_HASH_BERBEDA' }

    if ($Langkah -eq 'PeriksaTask') {
        Periksa 'TASK_LANJUT' { Cek-TaskLanjut }
        Periksa 'TASK_REBOOT' {
            if ((Get-FileHash -LiteralPath (Cek-TaskReboot) -Algorithm SHA256).Hash -ne $RebootScriptSha256) { throw 'SKRIP_REBOOT_HASH_BERBEDA' }
        }
        if ($alasan.Count) { throw 'TASK_TIDAK_SESUAI' }
        Write-Output 'TASK_B22D_SESUAI'
        exit 0
    }

    $nama = "clock-series-$env:COMPUTERNAME.csv"
    $dst = Join-Path $ev ('verifikasi-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ'))
    if (Test-Path -LiteralPath $dst) { throw 'FOLDER_SALINAN_SUDAH_ADA' }
    New-Item -ItemType Directory -Path $dst | Out-Null
    $snapshot = Join-Path $dst $nama
    $resumeSnapshot = "$snapshot.lanjut.log"
    foreach ($f in $nama, "$nama.lanjut.log", "$nama.reboot.log", 'jalan.log', 'clock-crosscheck.csv') {
        Periksa 'SALINAN' { Salin-Bukti (Join-Path $ev $f) }
    }
    if (Test-Path -LiteralPath (Join-Path $ev "$nama.errors.log")) { Periksa 'SALINAN' { Salin-Bukti (Join-Path $ev "$nama.errors.log") } }
    Copy-Item -LiteralPath $ConfigPath -Destination $dst

    # Event 12 dibaca langsung dari System, tidak diambil dari CSV atau log kolektor.
    # Jendela = jadwal + 360 s menunggu sampel + 600 s tenggat.
    $dari = $reboot.UtcDateTime.ToString('yyyy-MM-ddTHH:mm:ss.fffZ', $culture)
    $sampai = $reboot.UtcDateTime.AddSeconds(960).ToString('yyyy-MM-ddTHH:mm:ss.fffZ', $culture)
    $kernel = 'Microsoft-Windows-Kernel-General'
    $script:e12 = $null
    Periksa 'EVENT12' {
        $e = @(Cari-Event $kernel 12 $dari $sampai)
        if ($e.Count -ne 1) { throw "JUMLAH_EVENT12=$($e.Count)" }
        $terbaru = @(Get-WinEvent -LogName 'System' -FilterXPath "*[System[Provider[@Name='$kernel'] and EventID=12]]" -MaxEvents 1 -ErrorAction Stop)
        $script:e12 = $e[0].TimeCreated.ToUniversalTime()
        if ($terbaru[0].TimeCreated.ToUniversalTime() -ne $script:e12) { throw 'ADA_BOOT_LEBIH_BARU' }
    }
    $e12 = $script:e12

    if ($null -ne $e12) {
        $e12Teks = $e12.ToString('o', $culture)
        Periksa 'EVENT1074' {
            $r = @(Cari-Event 'User32' 1074 $dari $sampai | Where-Object { $_.TimeCreated.ToUniversalTime() -lt $e12 })
            if ($r.Count -ne 1) { throw "JUMLAH_1074=$($r.Count)" }
        }

        Periksa 'LANJUT_LOG' {
            $baris = @([IO.File]::ReadAllText($resumeSnapshot) -split '\r?\n' | Where-Object { $_ })
            $konfirmasi = @($baris | Where-Object { $_ -match '^\S+ BOOT_CONFIRM ' })
            if ($konfirmasi.Count -ne 1) { throw "BOOT_CONFIRM_COUNT=$($konfirmasi.Count)" }
            if ($konfirmasi[0] -cnotmatch '^\S+ BOOT_CONFIRM boot=(\S+) offset_csv=\S+$' -or (Baca-Utc $Matches[1]).UtcDateTime -ne $e12) { throw 'BOOT_CONFIRM_TIDAK_COCOK' }
            $i = [Array]::IndexOf([string[]]$baris, [string]$konfirmasi[0])
            if ($i + 1 -ge $baris.Count -or $baris[$i + 1] -notmatch '^\S+ APPEND ') { throw 'BOOT_CONFIRM_BUKAN_TEPAT_SEBELUM_APPEND' }

            # Offset presisi penuh. CSV enam desimal atau galat berikutnya tidak boleh menyembunyikannya.
            # Pada M-B kedua nilai ini selalu berada di jendela pemulihan, jadi plafonnya 1,0 s.
            # Sampel terakhir di jendela tetap diuji guard terhadap ambang asli.
            $batas = $(if ($Metode -eq 'M-B') { 1.0 } else { [Math]::Min(0.1, [double]$cfg.Time.TargetOffsetS) })
            $ukur = @($baris | Where-Object { $_ -match '^\S+ (RECHECK|RETRY_OFFSET) ' })
            if (-not @($ukur | Where-Object { $_ -match '^\S+ RECHECK ' }).Count) { throw 'RECHECK_HILANG' }
            foreach ($u in $ukur) {
                if ($u -notmatch ' offset_s=(\S+)$') { throw 'RECHECK_TANPA_OFFSET' }
                if ($Matches[1] -ceq 'OFFSET_UNMEASURED') { continue }
                $x = [double]::Parse($Matches[1], $culture)
                if ([double]::IsNaN($x) -or [double]::IsInfinity($x) -or [Math]::Abs($x) -ge $batas) { throw "OFFSET_LOG_DI_LUAR_AMBANG $x" }
            }

            # Urutan tulisan Measure -Lanjut: CHECK sampai sync, RECHECK, satu retry hanya bila offset tak terukur.
            $urut = @($baris | ForEach-Object { ($_ -split ' ')[1] }) -join ' '
            if ($urut -cnotmatch '^START( CHECK)+ RECHECK( RETRY_OFFSET RETRY)? BOOT_CONFIRM APPEND$') { throw "URUTAN_LOG_TIDAK_SESUAI $urut" }
            $ulang = [bool]$Matches[2]
            $cek = @($baris | Where-Object { $_ -match '^\S+ CHECK ' })
            for ($n = 0; $n -lt $cek.Count; $n++) {
                if ($cek[$n] -cnotmatch " synced=$($n -eq $cek.Count - 1)$") { throw 'CHECK_SYNC_TIDAK_SESUAI' }
            }
            $recheck = @($ukur | Where-Object { $_ -match '^\S+ RECHECK ' })[0]
            if ($recheck -cnotmatch ' synced=True boot=(\S+) offset_s=(\S+)$' -or (Baca-Utc $Matches[1]).UtcDateTime -ne $e12) { throw 'RECHECK_TIDAK_COCOK' }
            $akhir = $Matches[2]
            if ($ulang -ne ($akhir -ceq 'OFFSET_UNMEASURED')) { throw 'RETRY_TIDAK_SESUAI' }
            if ($ulang) {
                if (@($baris | Where-Object { $_ -cmatch '^\S+ RETRY .* synced=True$' }).Count -ne 1) { throw 'RETRY_TIDAK_SESUAI' }
                $hasil = @($ukur | Where-Object { $_ -match '^\S+ RETRY_OFFSET ' })[0]
                $akhir = ($hasil -split ' offset_s=')[1]
                # Measure mencatat percobaan pertama di errors.log di antara RECHECK dan RETRY_OFFSET.
                $dariUlang = Baca-Utc ($recheck -split ' ')[0]; $sampaiUlang = Baca-Utc ($hasil -split ' ')[0]
                $gagal = @(Baca-Errors | Where-Object { $_.Ke -eq 1 -and $_.Utc -ge $dariUlang -and $_.Utc -le $sampaiUlang })
                if ($gagal.Count -ne 1) { throw 'RETRY_TANPA_ERRORS_LOG' }
            }
            if ($akhir -cne 'OFFSET_UNMEASURED') { $akhir = [double]::Parse($akhir, $culture).ToString('0.000000', $culture) }
            $pertama = @(Import-Csv -LiteralPath $snapshot | Where-Object { (Baca-Utc $_.boot_utc).UtcDateTime -eq $e12 })[0]
            $tertulis = ($konfirmasi[0] -split ' offset_csv=')[1]
            if ($tertulis -cne $akhir -or $tertulis -cne $pertama.offset_s) { throw "OFFSET_CSV_TIDAK_COCOK log=$tertulis ukur=$akhir csv=$($pertama.offset_s)" }
        }

        Periksa 'REBOOT_LOG' {
            $baris = @([IO.File]::ReadAllText("$snapshot.reboot.log") -split '\r?\n' | Where-Object { $_ })
            if ($baris.Count -ne 1 -or $baris[0] -cnotmatch '^(\S+) last=(\S+)$') { throw 'BUKAN_SATU_REBOOT' }
            $akhir = $Matches[2]
            $saat = (Baca-Utc $Matches[1]).UtcDateTime
            if ($saat -lt $reboot.UtcDateTime -or $saat -ge $e12) { throw 'WAKTU_REBOOT_TIDAK_COCOK' }
            if ($saat -gt $reboot.UtcDateTime.AddSeconds(360)) { throw 'MENUNGGU_LEBIH_360S' }
            # Syarat runbook: sampel terakhir berumur 0-10 s ketika reboot dicatat.
            $umur = ($saat - (Baca-Utc $akhir).UtcDateTime).Ticks
            if ($umur -lt 0 -or $umur -gt 100000000) { throw "UMUR_SAMPEL_PRA_REBOOT ticks=$umur" }
            $mulai = @([IO.File]::ReadAllText($resumeSnapshot) -split '\r?\n' | Where-Object { $_ -match '^\S+ START last=' })
            if ($mulai.Count -ne 1 -or $mulai[0] -notmatch ' last=(\S+) ' -or (Baca-Utc $Matches[1]) -ne (Baca-Utc $akhir)) { throw 'SAMPEL_PRA_REBOOT_TIDAK_COCOK' }
        }

        # Cek silang bukan bagian V1b: offsetnya tidak dinilai, hanya keutuhan dan kelanjutannya.
        Periksa 'CEK_SILANG' {
            $teks = [IO.File]::ReadAllText((Join-Path $dst 'clock-crosscheck.csv'))
            if (-not $teks.EndsWith("`n")) { throw 'CEK_SILANG_TERPOTONG' }
            $baris = @($teks.Substring(0, $teks.Length - 1) -split '\r?\n')
            if ($baris[0] -cne 'utc,boot_utc,server,offset_s,raw') { throw 'CEK_SILANG_INVALID header' }
            $ada = @{}
            for ($n = 1; $n -lt $baris.Count; $n++) {
                if ($baris[$n] -cnotmatch '^([^,"]+),([^,"]+),(time\.windows\.com|pool\.ntp\.org),([+-]\d+\.\d+)?,"[^"]*"$') { throw "CEK_SILANG_INVALID row=$n" }
                $utc = $Matches[1]; $boot = $Matches[2]; $server = $Matches[3]
                $null = Baca-Utc $boot
                $ada["$server $((Baca-Utc $utc).UtcDateTime -gt $e12)"] = Baca-Utc $utc
            }
            if ($ada.Count -ne 4) { throw 'CEK_SILANG_TIDAK_LENGKAP perlu kedua server sebelum dan sesudah boot' }
            # CSV utama disalin lebih dulu, jadi cek silang tidak boleh tertinggal lebih dari dua interval.
            $utama = Baca-Utc (Import-Csv -LiteralPath $snapshot | Select-Object -Last 1).utc
            foreach ($server in 'time.windows.com', 'pool.ntp.org') {
                if ($ada["$server True"] -lt $utama.AddSeconds(-600)) { throw "CEK_SILANG_BERHENTI $server" }
            }
        }

        # Satu pasangan proses: perintah persis, PID sama dengan jalan.log sesudah boot ini.
        Periksa 'PROSES' {
            $exe = 'powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File'
            $harap = @(
                ('{0} "{1}" -ConfigPath "{2}" -Hours 30 -IntervalSeconds 300 -Lanjut' -f $exe, $measure, $ConfigPath),
                ('{0} "{1}" -Hours 30 -Csv "{2}"' -f $exe, $cross, (Join-Path $ev 'clock-crosscheck.csv'))
            )
            $catatan = @()
            foreach ($b in @([IO.File]::ReadAllText((Join-Path $dst 'jalan.log')) -split '\r?\n' | Where-Object { $_ })) {
                if ($b -cnotmatch '^(\S+) (Baru|Lanjut) (.+)$') { throw 'JALAN_LOG_INVALID' }
                $saat = $Matches[1]; $isi = $Matches[3]
                if ((Baca-Utc $saat).UtcDateTime -lt $e12) { continue }
                if ($isi -cnotmatch '^PID=(\d+) (.+)$') { throw "PELUNCURAN_GAGAL $isi" }
                $catatan += [pscustomobject]@{ Id = [int]$Matches[1]; Cmd = $Matches[2] }
            }
            $hidup = @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe'" -ErrorAction Stop |
                Where-Object { $_.CommandLine -match 'Measure-QuantLabClock|Cek-SilangJam' })
            if ($catatan.Count -ne 2 -or $hidup.Count -ne 2) { throw "BUKAN_SATU_PASANGAN log=$($catatan.Count) aktif=$($hidup.Count)" }
            foreach ($h in $harap) {
                $l = @($catatan | Where-Object { $_.Cmd -ieq $h })
                $p = @($hidup | Where-Object { $_.CommandLine -ieq $h })
                if ($l.Count -ne 1 -or $p.Count -ne 1 -or $l[0].Id -ne [int]$p[0].ProcessId) { throw 'PERINTAH_ATAU_PID_TIDAK_COCOK' }
            }
        }
    }

    # attempt=2 berarti retry gagal dan CSV berisi penanda. Itu bukan sampel sah.
    Periksa 'ERRORS_LOG' { if (@(Baca-Errors | Where-Object { $_.Ke -eq 2 }).Count) { throw 'RETRY_GAGAL' } }

    Periksa 'JADWAL' {
        $awal = Baca-Utc (Import-Csv -LiteralPath $snapshot | Select-Object -First 1).utc
        if ($reboot -lt $awal.AddHours(1) -or $reboot -gt $awal.AddHours(3)) { throw "JADWAL_DI_LUAR_1_3_JAM awal=$($awal.ToString('o', $culture))" }
    }
    Periksa 'TASK_LANJUT' { Cek-TaskLanjut }
    Periksa 'TASK_REBOOT' {
        Salin-Bukti (Cek-TaskReboot)
        if ((Get-FileHash -LiteralPath (Join-Path $dst 'Reboot-B22d.ps1') -Algorithm SHA256).Hash -ne $RebootScriptSha256) { throw 'SKRIP_REBOOT_HASH_BERBEDA' }
    }

    # Guard #195 di proses yang sama, sebelum satu-satunya OK. Exception langsung ke catch luar.
    if ($null -eq $e12) { throw 'GUARD_TIDAK_DIJALANKAN Event 12 tidak sah' }
    $global:LASTEXITCODE = 0
    $keluaran = @(& $guard -ConfigPath $ConfigPath -ClockCsv $snapshot -ResumeLog $resumeSnapshot -Event12Utc $e12Teks -Metode $Metode)
    if ($LASTEXITCODE -ne 0 -or $keluaran.Count) { throw 'GUARD_TIDAK_BERSIH' }
    if ($alasan.Count) { throw 'PEMERIKSAAN_WRAPPER_GAGAL' }

    $hash = @(Get-ChildItem -LiteralPath $dst -File | Sort-Object Name) + @($PSCommandPath, $guard, $cross, $measure | ForEach-Object { Get-Item -LiteralPath $_ }) |
        ForEach-Object { '{0}  {1}' -f (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant(), $_.Name }
    [IO.File]::WriteAllLines((Join-Path $dst 'hash.txt'), [string[]]$hash)
    $ok = "VERIFIKASI_B22D_OK_INTERIM metode=$Metode event12=$e12Teks (bukan PASS V1b)"
    [IO.File]::WriteAllText((Join-Path $dst 'verifikasi.log'), [DateTime]::UtcNow.ToString('o') + " $ok" + [Environment]::NewLine)
    Write-Output $ok
} catch {
    $alasan.Add($_.Exception.Message)
    $pesan = $(if ($Langkah -eq 'PeriksaTask') { 'PERIKSA_TASK_B22D_GAGAL' } else { 'VERIFIKASI_B22D_GAGAL' }) + [Environment]::NewLine + ($alasan -join [Environment]::NewLine)
    [Console]::Error.WriteLine($pesan)
    if ($dst -and (Test-Path -LiteralPath $dst)) {
        [IO.File]::WriteAllText((Join-Path $dst 'verifikasi.log'), [DateTime]::UtcNow.ToString('o') + " $pesan" + [Environment]::NewLine)
    }
    exit 1
}
exit 0
