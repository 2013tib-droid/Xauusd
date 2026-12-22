# Alat Transisi khusus B22d. Hanya langkah Verifikasi pascareboot (RUNBOOK_B22D langkah 5).
# Pasang, Tugas, Salin formal, Nilai dan Tutup sengaja tidak ada: metode, SHA dan izinnya belum disetujui.
# Host hanya dibaca. Satu-satunya tulisan adalah folder salinan baru di Paths.Evidence.
# OK interim bukan PASS V1b. Setiap kegagalan: exit 1, tanpa OK, alasan di verifikasi.log dan stderr.
param(
    [Parameter(Mandatory = $true)][ValidateSet('Verifikasi')][string]$Langkah,
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$ConfigSha256,
    [Parameter(Mandatory = $true)][string]$RebootUtc
)
$ErrorActionPreference = 'Stop'
$culture = [Globalization.CultureInfo]::InvariantCulture
# SHA-256 Assert-B22RebootSeries.ps1 dengan akhir baris LF. Guard sukses tanpa keluaran,
# jadi berkas kosong atau versi lain harus ditolak sebelum dipanggil.
$guardSha = 'b6e1d549f3772b30e6051b9188ab5832e4f0ddc33b3f708d66cb3a8f40891017'
$alasan = New-Object 'Collections.Generic.List[string]'
$dst = $null

function Baca-Utc([string]$Nilai) {
    if ($Nilai -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,7})?(Z|\+00:00)$') { throw "UTC_INVALID $Nilai" }
    [DateTimeOffset]::Parse($Nilai, $culture)
}

# Kumpulkan semua alasan. Satu alasan saja sudah menutup jalur OK di akhir.
function Periksa([string]$Nama, [scriptblock]$Blok) {
    try { & $Blok } catch { $alasan.Add("$Nama $($_.Exception.Message)") }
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

function Baca-Tugas([string]$Nama) {
    $t = ([xml](Export-ScheduledTask -TaskName $Nama -ErrorAction Stop)).Task
    if (@($t.Actions.ChildNodes).Count -ne 1 -or -not $t.Actions.Exec -or @($t.Triggers.ChildNodes).Count -ne 1) { throw 'AKSI_ATAU_PEMICU_TIDAK_TUNGGAL' }
    if ($t.Settings.MultipleInstancesPolicy -ne 'IgnoreNew') { throw 'BUKAN_IGNORENEW' }
    if ($t.Settings.RestartOnFailure -or $t.Settings.StartWhenAvailable -eq 'true') { throw 'RETRY_ATAU_SUSULAN_AKTIF' }
    if ($t.Principals.Principal.LogonType -ne 'S4U' -or $t.Principals.Principal.RunLevel -ne 'HighestAvailable') { throw 'PRINCIPAL_BUKAN_S4U_HIGHEST' }
    $t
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
            $batas = [Math]::Min(0.1, [double]$cfg.Time.TargetOffsetS)
            $ukur = @($baris | Where-Object { $_ -match '^\S+ (RECHECK|RETRY_OFFSET) ' })
            if (-not @($ukur | Where-Object { $_ -match '^\S+ RECHECK ' }).Count) { throw 'RECHECK_HILANG' }
            foreach ($u in $ukur) {
                if ($u -notmatch ' offset_s=(\S+)$') { throw 'RECHECK_TANPA_OFFSET' }
                if ($Matches[1] -ceq 'OFFSET_UNMEASURED') { continue }
                $x = [double]::Parse($Matches[1], $culture)
                if ([double]::IsNaN($x) -or [double]::IsInfinity($x) -or [Math]::Abs($x) -ge $batas) { throw "OFFSET_LOG_DI_LUAR_AMBANG $x" }
            }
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

    Periksa 'JADWAL' {
        $awal = Baca-Utc (([IO.File]::ReadAllText($snapshot) -split '\r?\n')[1] -split ',')[0]
        if ($reboot -lt $awal.AddHours(1) -or $reboot -gt $awal.AddHours(3)) { throw "JADWAL_DI_LUAR_1_3_JAM awal=$($awal.ToString('o', $culture))" }
    }
    Periksa 'TASK_LANJUT' {
        $t = Baca-Tugas 'QuantLab-B22d-Lanjut'
        $b = $t.Triggers.ChildNodes[0]
        if ($b.LocalName -ne 'BootTrigger' -or $b.Delay -or $b.Repetition) { throw 'PEMICU_BUKAN_STARTUP_TANPA_DELAY' }
        $arg = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}" -Mode Lanjut' -f (Join-Path $PSScriptRoot 'Lanjut-SeriJam-B22d.ps1')
        if ($t.Actions.Exec.Command -notmatch '\\WindowsPowerShell\\v1\.0\\powershell\.exe$' -or $t.Actions.Exec.Arguments -ine $arg) { throw 'AKSI_TIDAK_COCOK' }
    }
    Periksa 'TASK_REBOOT' {
        $b = (Baca-Tugas 'QuantLab-B22d-Reboot').Triggers.ChildNodes[0]
        if ($b.LocalName -ne 'TimeTrigger' -or $b.Repetition) { throw 'PEMICU_BUKAN_SEKALI' }
        # StartBoundary tanpa offset berarti waktu lokal host.
        if ([DateTimeOffset]::Parse($b.StartBoundary, $culture) -ne $reboot) { throw 'JADWAL_TIDAK_COCOK' }
    }

    # Guard #195 di proses yang sama, sebelum satu-satunya OK. Exception langsung ke catch luar.
    if ($null -eq $e12) { throw 'GUARD_TIDAK_DIJALANKAN Event 12 tidak sah' }
    $global:LASTEXITCODE = 0
    $keluaran = @(& $guard -ConfigPath $ConfigPath -ClockCsv $snapshot -ResumeLog $resumeSnapshot -Event12Utc $e12Teks)
    if ($LASTEXITCODE -ne 0 -or $keluaran.Count) { throw 'GUARD_TIDAK_BERSIH' }
    if ($alasan.Count) { throw 'PEMERIKSAAN_WRAPPER_GAGAL' }

    $hash = @(Get-ChildItem -LiteralPath $dst -File | Sort-Object Name) + @($PSCommandPath, $guard, $cross, $measure | ForEach-Object { Get-Item -LiteralPath $_ }) |
        ForEach-Object { '{0}  {1}' -f (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant(), $_.Name }
    [IO.File]::WriteAllLines((Join-Path $dst 'hash.txt'), [string[]]$hash)
    $ok = "VERIFIKASI_B22D_OK_INTERIM event12=$e12Teks (bukan PASS V1b)"
    [IO.File]::WriteAllText((Join-Path $dst 'verifikasi.log'), [DateTime]::UtcNow.ToString('o') + " $ok" + [Environment]::NewLine)
    Write-Output $ok
} catch {
    $alasan.Add($_.Exception.Message)
    $pesan = 'VERIFIKASI_B22D_GAGAL' + [Environment]::NewLine + ($alasan -join [Environment]::NewLine)
    [Console]::Error.WriteLine($pesan)
    if ($dst -and (Test-Path -LiteralPath $dst)) {
        [IO.File]::WriteAllText((Join-Path $dst 'verifikasi.log'), [DateTime]::UtcNow.ToString('o') + " $pesan" + [Environment]::NewLine)
    }
    exit 1
}
exit 0
