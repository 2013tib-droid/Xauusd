# Langkah operasi seri B22d: Pasang, Tugas, Verifikasi, Salin, Nilai, Tutup.
# TIDAK memberi izin operasi. Semua langkah selain Verifikasi memerlukan izin owner (-IzinOwner).
# Semua langkah terikat satu berkas pra-registrasi yang hash-nya disetujui tertulis oleh IQA dan owner
# sebelum Pasang (contoh: pra-registrasi-b22d.example.psd1). Metode hanya dibaca dari berkas itu.
# Tidak ada resync, perubahan W32Time, retry, pemangkasan CSV atau reboot dari alat ini.
# Exit: 0 berhasil, 1 langkah gagal atau ditolak, 2 Nilai selesai dengan AUTO-FAIL.
param(
    [Parameter(Mandatory = $true)][ValidateSet('Pasang', 'Tugas', 'Verifikasi', 'Salin', 'Nilai', 'Tutup')][string]$Langkah,
    [Parameter(Mandatory = $true)][string]$PraRegistrasi,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$PraRegistrasiSha256,
    [switch]$IzinOwner,
    # Khusus Pasang: komentar GitHub yang menyetujui hash pra-registrasi di atas.
    [string]$PersetujuanIqa = '',
    [string]$PersetujuanOwner = ''
)
$ErrorActionPreference = 'Stop'
$culture = [Globalization.CultureInfo]::InvariantCulture
$lab = 'C:\QuantLab'
$cfgPath = Join-Path $lab 'config\vps.config.b22d.psd1'
$cfgLama = Join-Path $lab 'config\vps.config.b22c.psd1'
$ev = Join-Path $lab 'evidence\b22d'
$state = Join-Path $lab 'state\b22d'
$skripReboot = Join-Path $lab 'tools\Reboot-B22d.ps1'
$git = 'C:\Program Files\Git\cmd\git.exe'
$shell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$skrip = Join-Path $root 'deployment\vps\scripts'
$measure = Join-Path $skrip 'Measure-QuantLabClock.ps1'
$validator = Join-Path $skrip 'Test-QuantLabVpsAcceptance.ps1'
$cross = Join-Path $PSScriptRoot 'Cek-SilangJam.ps1'
$peluncur = Join-Path $PSScriptRoot 'Lanjut-SeriJam-B22d.ps1'
$csv = Join-Path $ev "clock-series-$env:COMPUTERNAME.csv"
$csvSilang = Join-Path $ev 'clock-crosscheck.csv'
$tLanjut = 'QuantLab-B22d-Lanjut'
$tReboot = 'QuantLab-B22d-Reboot'
$argDasar = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}"'

function Baca-Utc([string]$Nilai) {
    if ($Nilai -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,7})?(Z|\+00:00)$') { throw "UTC_INVALID $Nilai" }
    [DateTimeOffset]::Parse($Nilai, $culture)
}

function Baca-Byte([string]$Path) {
    $share = [IO.FileShare]([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete)
    $fs = New-Object IO.FileStream($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, $share)
    try {
        $ms = New-Object IO.MemoryStream
        $fs.CopyTo($ms)
        , $ms.ToArray()
    } finally { $fs.Dispose() }
}

function Hash-Byte([byte[]]$Isi, [int]$Panjang) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { [BitConverter]::ToString($sha.ComputeHash($Isi, 0, $Panjang)).Replace('-', '').ToLowerInvariant() } finally { $sha.Dispose() }
}

function Hash-Berkas([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }

# Akhir baris worktree bergantung pada autocrlf, jadi hash berkas repo dihitung atas teks LF.
function Baca-TeksLf([string]$Path) { , [Text.Encoding]::UTF8.GetBytes([IO.File]::ReadAllText($Path).Replace("`r`n", "`n")) }

function Tulis-Log([string]$Pesan) {
    $b = [DateTime]::UtcNow.ToString('o') + " $Langkah $Pesan"
    if (Test-Path -LiteralPath $state) { [IO.File]::AppendAllText((Join-Path $state 'seri-b22d.log'), $b + [Environment]::NewLine) }
    Write-Output $b
}

function Baca-Baris([string]$Path) {
    $teks = [Text.Encoding]::UTF8.GetString((Baca-Byte $Path))
    if (-not $teks.EndsWith("`n")) { throw 'CSV_TERPOTONG' }
    $teks | ConvertFrom-Csv
}

function Cari-Proses {
    @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe'" -ErrorAction Stop |
        Where-Object { $_.CommandLine -match 'Measure-QuantLabClock|Cek-SilangJam' })
}

# Hanya proses dengan perintah persis dari worktree B22d. Nomor PID saja tidak cukup.
function Cocok-B22d($Proses) {
    $exe = 'powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File'
    $m = '{0} "{1}" -ConfigPath "{2}" -Hours 30 -IntervalSeconds 300' -f $exe, $measure, $cfgPath
    $c = '{0} "{1}" -Hours 30 -Csv "{2}"' -f $exe, $cross, $csvSilang
    if ($Proses.CommandLine -ieq $m -or $Proses.CommandLine -ieq "$m -Lanjut") { 'Measure' }
    elseif ($Proses.CommandLine -ieq $c) { 'Silang' }
}

function Tuntut-SatuPasangan {
    $p = @(Cari-Proses)
    $jenis = @($p | ForEach-Object { Cocok-B22d $_ } | Sort-Object)
    if ($p.Count -ne 2 -or ($jenis -join ',') -ne 'Measure,Silang') { throw "BUKAN_SATU_PASANGAN aktif=$($p.Count)" }
    (@($p | ForEach-Object { [int]$_.ProcessId }) | Sort-Object) -join ','
}

function Tuntut-Sampel($Baris) {
    $o = 0.0
    $sumber = ($Baris.source -split '[,\s]+')[0]
    if ($Baris.synced -ne 'True' -or $peers -notcontains $sumber -or
        -not [double]::TryParse($Baris.offset_s, [Globalization.NumberStyles]::Float, $culture, [ref]$o) -or
        [double]::IsNaN($o) -or [Math]::Abs($o) -ge $batasOffset) {
        throw "SAMPEL_PERTAMA_GAGAL synced=$($Baris.synced) source=$($Baris.source) offset_s=$($Baris.offset_s)"
    }
}

function Salin-Berkas([string]$Sumber, [string]$Folder) {
    $isi = Baca-Byte $Sumber
    $tujuan = Join-Path $Folder (Split-Path $Sumber -Leaf)
    if (Test-Path -LiteralPath $tujuan) { throw "SALINAN_BENTROK $(Split-Path $Sumber -Leaf)" }
    [IO.File]::WriteAllBytes($tujuan, $isi)
    $ulang = Baca-Byte $Sumber
    $h = Hash-Byte $isi $isi.Length
    # Sumber boleh bertambah, tetapi awalannya harus identik dengan salinan.
    if ((Hash-Berkas $tujuan) -ne $h -or $ulang.Length -lt $isi.Length -or (Hash-Byte $ulang $isi.Length) -ne $h) {
        throw "PREFIKS_ATAU_HASH_BERUBAH $(Split-Path $Sumber -Leaf)"
    }
}

# Cmdlet ScheduledTasks adalah fungsi modul dan tidak mewarisi $ErrorActionPreference skrip ini.
# Galat Task Scheduler harus menghentikan langkah, bukan terbaca sebagai "task tidak ada".
function Cari-Task([string]$Nama) {
    $t = @(Get-ScheduledTask -ErrorAction Stop | Where-Object { $_.TaskName -eq $Nama })
    if ($t.Count -gt 1) { throw "TASK_GANDA $Nama" }
    $t
}

function Matikan-Task([string]$Nama) {
    Disable-ScheduledTask -TaskName $Nama -ErrorAction Stop | Out-Null
    $t = @(Cari-Task $Nama)
    if ($t.Count -ne 1 -or "$($t[0].State)" -ne 'Disabled') { throw "TASK_MASIH_AKTIF $Nama" }
}

function Salin-Seri([string]$Folder, [switch]$BolehHilang) {
    New-Item -ItemType Directory -Path $Folder -ErrorAction Stop | Out-Null
    # Berkas pendukung bisa tidak ada pada seri yang gagal. Ketiadaannya dicatat, bukan disembunyikan.
    # Saat Tutup hal itu juga berlaku untuk berkas utama, supaya peluncuran parsial tetap bisa diarsipkan.
    $hilang = @()
    foreach ($f in $csv, $csvSilang, (Join-Path $ev 'jalan.log')) {
        if ($BolehHilang -and -not (Test-Path -LiteralPath $f -PathType Leaf)) { $hilang += Split-Path $f -Leaf } else { Salin-Berkas $f $Folder }
    }
    foreach ($f in "$csv.lanjut.log", "$csv.reboot.log", "$csv.errors.log", (Join-Path $state 'reboot-gagal.log'),
        (Join-Path $state 'seri-b22d.log'), (Join-Path $state 'tugas-ok.txt'), $skripReboot, $cfgPath, (Join-Path $state 'pra-registrasi.psd1')) {
        if (Test-Path -LiteralPath $f -PathType Leaf) { Salin-Berkas $f $Folder } else { $hilang += Split-Path $f -Leaf }
    }
    foreach ($n in $tLanjut, $tReboot) {
        if (Cari-Task $n) {
            [IO.File]::WriteAllText((Join-Path $Folder "$n.xml"), (Export-ScheduledTask -TaskName $n -ErrorAction Stop))
        } else { $hilang += "$n.xml" }
    }
    [IO.File]::WriteAllText((Join-Path $Folder 'tidak-ada.txt'), ($hilang -join "`n") + "`n")
    $daftar = @(Get-ChildItem -LiteralPath $Folder -File | Sort-Object Name | ForEach-Object { '{0}  {1}' -f (Hash-Berkas $_.FullName), $_.Name })
    [IO.File]::WriteAllText((Join-Path $Folder 'SHA256SUMS'), ($daftar -join "`n") + "`n")
}

function Cek-Manifes([string]$Folder) {
    $daftar = @([IO.File]::ReadAllText((Join-Path $Folder 'SHA256SUMS')) -split "`n" | Where-Object { $_ })
    $berkas = @(Get-ChildItem -LiteralPath $Folder -File | Where-Object { $_.Name -notin 'SHA256SUMS', 'validator-konsol.txt' })
    if (-not $daftar.Count -or $daftar.Count -ne $berkas.Count) { throw 'MANIFES_TIDAK_LENGKAP' }
    foreach ($d in $daftar) {
        if ($d -cnotmatch '^([0-9a-f]{64})  ([^\\/]+)$') { throw 'MANIFES_INVALID' }
        $h = $Matches[1]; $n = $Matches[2]
        if ((Hash-Berkas (Join-Path $Folder $n)) -ne $h) { throw "BUKTI_BERUBAH $n" }
    }
}

function Cari-SalinanFormal {
    $f = @(Get-ChildItem -LiteralPath $ev -Directory | Where-Object { $_.Name -like 'bukti-*' })
    if ($f.Count -gt 1) { throw 'SALINAN_FORMAL_GANDA' }
    if ($f.Count) { $f[0].FullName }
}

function Cari-FolderVerifikasi {
    # Nama folder memuat stempel UTC, jadi urutan nama adalah urutan waktu.
    @(Get-ChildItem -LiteralPath $ev -Directory | Where-Object { $_.Name -like 'verifikasi-*' } | Sort-Object Name)
}

# Validator hanya membaca CSV. RECHECK/RETRY, Event 12 dan 1074 hanya diperiksa Verifikasi, jadi hasil
# Nilai baru sah bila Verifikasi terakhir OK dengan metode yang sama atas awalan CSV formal.
function Tuntut-Verifikasi([string]$SeriFormal) {
    $f = @(Cari-FolderVerifikasi)[-1].FullName
    $catatan = Join-Path $f 'verifikasi.log'
    if (-not (Test-Path -LiteralPath $catatan -PathType Leaf)) { throw 'VERIFIKASI_TANPA_HASIL' }
    if ([IO.File]::ReadAllText($catatan) -cnotmatch '\A\S+ VERIFIKASI_B22D_OK_INTERIM metode=(\S+) event12=\S+ \(bukan PASS V1b\)\r?\n\z') { throw 'VERIFIKASI_TIDAK_OK' }
    if ($Matches[1] -cne $pra.Metode) { throw "VERIFIKASI_METODE_BERBEDA $($Matches[1])" }
    $a = Baca-Byte (Join-Path $f (Split-Path $csv -Leaf))
    $b = Baca-Byte $SeriFormal
    $h = Hash-Byte $a $a.Length
    if (@([IO.File]::ReadAllLines((Join-Path $f 'hash.txt'))) -cnotcontains "$h  $(Split-Path $csv -Leaf)") { throw 'VERIFIKASI_HASH_BERBEDA' }
    if (-not $a.Length -or $b.Length -lt $a.Length -or (Hash-Byte $b $a.Length) -ne $h) { throw 'VERIFIKASI_BUKAN_AWALAN_SERI' }
    Split-Path $f -Leaf
}

try {
    if ($env:QUANTLAB_VPS_FACTS) { throw 'SIMULATION_NOT_ALLOWED' }
    if ($PSVersionTable.PSVersion.Major -ne 5) { throw 'PERLU_WINDOWS_POWERSHELL_5_1' }
    $akun = [Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not (New-Object Security.Principal.WindowsPrincipal($akun)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'PERLU_ADMINISTRATOR' }
    if ($Langkah -ne 'Verifikasi' -and -not $IzinOwner) { throw 'PERLU_IZIN_OWNER' }

    # Pra-registrasi: satu hash yang disetujui mengikat metode, dokumen, alat, config dan jadwal.
    $PraRegistrasi = (Resolve-Path -LiteralPath $PraRegistrasi).Path
    if ((Hash-Berkas $PraRegistrasi) -ne $PraRegistrasiSha256.ToLowerInvariant()) { throw 'PRA_REGISTRASI_HASH_BERBEDA' }
    $pra = Import-PowerShellDataFile -LiteralPath $PraRegistrasi
    foreach ($k in 'Metode', 'DokumenMetodeSha256', 'AlatSha', 'ConfigSha256', 'RebootScriptSha256', 'RebootUtc') {
        if (-not $pra[$k]) { throw "PRA_REGISTRASI_KOSONG $k" }
    }
    if ($pra.Metode -cnotin 'M-A', 'M-B') { throw 'METODE_INVALID' }
    if ($pra.Metode -ceq 'M-A' -and -not $pra.BuktiPenyedia) { throw 'M_A_PERLU_BUKTI_PENYEDIA' }
    if ($pra.BatasRebootS -ne 360 -or $pra.JendelaS -ne 600 -or $pra.AmbangS -ne 0.1 -or $pra.PlafonS -ne 1.0) { throw 'BATAS_PRA_REGISTRASI_BERBEDA' }
    if ($Langkah -eq 'Pasang') {
        foreach ($tautan in $PersetujuanIqa, $PersetujuanOwner) {
            if ($tautan -notmatch '^https://github\.com/2013tib-droid/Xauusd/(pull|issues)/\d+#\S+$') { throw "PERSETUJUAN_INVALID $tautan" }
        }
        if ($PersetujuanIqa -eq $PersetujuanOwner) { throw 'PERSETUJUAN_IQA_DAN_OWNER_SAMA' }
    }
    $reboot = Baca-Utc $pra.RebootUtc
    if ($reboot.Ticks % [TimeSpan]::TicksPerSecond) { throw 'JADWAL_BUKAN_DETIK_BULAT' }

    $head = "$(& $git -C $root rev-parse HEAD)".Trim()
    if ($LASTEXITCODE -ne 0 -or $head -ne $pra.AlatSha) { throw "ALAT_SHA_BERBEDA $head" }
    $kotor = @(& $git -C $root status --porcelain)
    if ($LASTEXITCODE -ne 0 -or $kotor.Count) { throw 'WORKTREE_KOTOR' }
    foreach ($f in $measure, $validator, $cross, $peluncur) { if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { throw "ALAT_HILANG $(Split-Path $f -Leaf)" } }
    $dok = Baca-TeksLf (Join-Path $PSScriptRoot 'USULAN_METODE_B22D_20261223.md')
    if ((Hash-Byte $dok $dok.Length) -ne $pra.DokumenMetodeSha256) { throw 'DOKUMEN_METODE_HASH_BERBEDA' }
    $isiReboot = Baca-TeksLf (Join-Path $PSScriptRoot 'Reboot-B22d.ps1')
    if ((Hash-Byte $isiReboot $isiReboot.Length) -ne $pra.RebootScriptSha256) { throw 'SKRIP_REBOOT_HASH_BERBEDA' }
    if ((Hash-Berkas $cfgPath) -ne $pra.ConfigSha256) { throw 'CONFIG_HASH_BERBEDA' }
    $cfg = Import-PowerShellDataFile -LiteralPath $cfgPath
    if ($cfg.Paths.Evidence -ne $ev) { throw 'EVIDENCE_MISMATCH' }
    $peers = @($cfg.Time.NtpServers -split '\s+' | Where-Object { $_ } | ForEach-Object { ($_ -split ',')[0] })
    $batasOffset = [Math]::Min(0.1, [double]$cfg.Time.TargetOffsetS)

    if ($Langkah -ne 'Pasang') {
        # Berkas yang dibekukan saat Pasang harus tetap yang sama sampai Tutup.
        if ((Hash-Berkas (Join-Path $state 'pra-registrasi.psd1')) -ne $PraRegistrasiSha256.ToLowerInvariant()) { throw 'PRA_REGISTRASI_BERUBAH_SESUDAH_PASANG' }
        $dicatat = @([IO.File]::ReadAllLines((Join-Path $state 'seri-b22d.log')) | Where-Object { $_ -cmatch '^\S+ Pasang PRA_REGISTRASI ' })
        if ($dicatat.Count -ne 1 -or $dicatat[0] -notmatch " sha256=$PraRegistrasiSha256 ") { throw 'PRA_REGISTRASI_BERBEDA_DARI_LOG_PASANG' }
    }

    switch ($Langkah) {
        'Pasang' {
            # Semua syarat diperiksa sebelum perubahan pertama.
            foreach ($d in $ev, $state) { if (Test-Path -LiteralPath $d) { throw "FOLDER_SUDAH_ADA $d" } }
            if (-not (Test-Path -LiteralPath (Split-Path $skripReboot) -PathType Container)) { throw 'FOLDER_TOOLS_TIDAK_ADA' }
            if (Test-Path -LiteralPath $skripReboot) { throw 'SKRIP_REBOOT_SUDAH_ADA' }
            foreach ($n in $tLanjut, $tReboot) { if (Cari-Task $n) { throw "TASK_SUDAH_ADA $n" } }
            foreach ($t in @(Get-ScheduledTask -ErrorAction Stop | Where-Object { $_.TaskName -match '^QuantLab-B22' })) { if ("$($t.State)" -ne 'Disabled') { throw "TASK_LAMA_AKTIF $($t.TaskName)" } }
            if (@(Cari-Proses).Count) { throw 'PROSES_LAMA_AKTIF' }
            # Config hanya boleh berbeda dari B22c di Paths.Evidence.
            $lama = [IO.File]::ReadAllText($cfgLama)
            $harap = $lama.Replace((Join-Path $lab 'evidence\b22c'), $ev)
            if ($harap -ceq $lama -or $harap -cne [IO.File]::ReadAllText($cfgPath)) { throw 'CONFIG_BEDA_SELAIN_EVIDENCE' }
            $kini = [DateTimeOffset]::UtcNow
            if ($reboot -lt $kini.AddMinutes(65) -or $reboot -gt $kini.AddHours(3)) { throw 'JADWAL_DI_LUAR_1_3_JAM' }
            foreach ($k in 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired',
                'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending') {
                if (Test-Path -LiteralPath $k) { throw 'REBOOT_TERTUNDA' }
            }
            $e12 = @(Get-WinEvent -LogName 'System' -FilterXPath "*[System[Provider[@Name='Microsoft-Windows-Kernel-General'] and EventID=12]]" -MaxEvents 1 -ErrorAction Stop)[0].TimeCreated.ToUniversalTime()
            $cim = (Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).LastBootUpTime.ToUniversalTime()
            if ([Math]::Abs(($e12 - $cim).TotalSeconds) -gt 60) { throw 'EVENT12_TIDAK_COCOK_DENGAN_BOOT' }
            Import-Module (Join-Path $skrip 'QuantLabVps.psm1') -Force
            Initialize-QlContext -ConfigPath $cfgPath | Out-Null
            $jam = Get-QlClockStatus
            if (-not $jam.Synced -or $null -eq $jam.OffsetS -or [Math]::Abs([double]$jam.OffsetS) -ge $batasOffset) { throw "JAM_BELUM_SIAP source=$($jam.Source) LI=$($jam.Leap) offset_s=$($jam.OffsetS)" }

            New-Item -ItemType Directory -Path $state | Out-Null
            Salin-Berkas $PraRegistrasi $state
            $salinan = Join-Path $state (Split-Path $PraRegistrasi -Leaf)
            $tetap = Join-Path $state 'pra-registrasi.psd1'
            if ($salinan -ne $tetap) { Move-Item -LiteralPath $salinan -Destination $tetap }
            Tulis-Log "PRA_REGISTRASI metode=$($pra.Metode) sha256=$PraRegistrasiSha256 alat=$head reboot=$($pra.RebootUtc) iqa=$PersetujuanIqa owner=$PersetujuanOwner"
            New-Item -ItemType Directory -Path $ev | Out-Null
            & $peluncur -Mode Baru
            $sw = [Diagnostics.Stopwatch]::StartNew()
            do {
                Start-Sleep -Seconds 2
                # Berkas dapat terbaca kosong tepat saat dibuat. Batas 180 s tetap berlaku.
                $baris = @(try { if (Test-Path -LiteralPath $csv) { Baca-Baris $csv } } catch { })
            } until ($baris.Count -or $sw.Elapsed.TotalSeconds -gt 180)
            if (-not $baris.Count) { throw 'SAMPEL_PERTAMA_TIDAK_ADA' }
            Tuntut-Sampel $baris[0]
            $idProses = Tuntut-SatuPasangan
            Tulis-Log "PASANG_OK pertama=$($baris[0].utc) offset_s=$($baris[0].offset_s) PID=$idProses"
        }
        'Tugas' {
            foreach ($n in $tLanjut, $tReboot) { if (Cari-Task $n) { throw "TASK_SUDAH_ADA $n" } }
            if (Test-Path -LiteralPath $skripReboot) { throw 'SKRIP_REBOOT_SUDAH_ADA' }
            $sebelum = Tuntut-SatuPasangan
            $baris = @(Baca-Baris $csv)
            Tuntut-Sampel $baris[0]
            $awal = Baca-Utc $baris[0].utc
            if ($reboot -lt $awal.AddHours(1) -or $reboot -gt $awal.AddHours(3)) { throw 'JADWAL_DI_LUAR_1_3_JAM' }
            if ($reboot -lt [DateTimeOffset]::UtcNow.AddMinutes(15)) { throw 'JADWAL_TERLALU_DEKAT' }

            $prinsipal = New-ScheduledTaskPrincipal -UserId $akun.Name -LogonType S4U -RunLevel Highest -ErrorAction Stop
            $setelan = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ErrorAction Stop
            $aksi = New-ScheduledTaskAction -Execute $shell -Argument (($argDasar -f $peluncur) + ' -Mode Lanjut') -ErrorAction Stop
            Register-ScheduledTask -TaskName $tLanjut -Action $aksi -Trigger (New-ScheduledTaskTrigger -AtStartup -ErrorAction Stop) -Principal $prinsipal -Settings $setelan -ErrorAction Stop | Out-Null

            # Uji selagi seri aktif: task harus menolak dengan SUDAH_JALAN tanpa proses baru.
            $jalan = Join-Path $ev 'jalan.log'
            $panjang = (Baca-Byte $jalan).Length
            Start-ScheduledTask -TaskName $tLanjut -ErrorAction Stop
            $sw = [Diagnostics.Stopwatch]::StartNew()
            do {
                Start-Sleep -Seconds 2
                $isi = Baca-Byte $jalan
                $baru = [Text.Encoding]::UTF8.GetString($isi, $panjang, $isi.Length - $panjang)
            } until ($baru -or $sw.Elapsed.TotalSeconds -gt 60)
            if ($baru -cnotmatch '^\S+ Lanjut FAIL SUDAH_JALAN\r?\n$') { throw "UJI_TASK_GAGAL $baru" }
            if ((Tuntut-SatuPasangan) -ne $sebelum) { throw 'PID_BERUBAH_SAAT_UJI' }

            [IO.File]::WriteAllBytes($skripReboot, $isiReboot)
            if ((Hash-Berkas $skripReboot) -ne $pra.RebootScriptSha256) { throw 'SKRIP_REBOOT_HASH_BERBEDA' }
            $aksi = New-ScheduledTaskAction -Execute $shell -Argument ($argDasar -f $skripReboot) -ErrorAction Stop
            $pemicu = New-ScheduledTaskTrigger -Once -At $reboot.LocalDateTime -ErrorAction Stop
            try {
                Register-ScheduledTask -TaskName $tReboot -Action $aksi -Trigger $pemicu -Principal $prinsipal -Settings $setelan -ErrorAction Stop | Out-Null
                # Pemeriksaan XML yang sama dengan Verifikasi, selagi reboot masih bisa dibatalkan.
                $global:LASTEXITCODE = 0
                & (Join-Path $PSScriptRoot 'Transisi-B22d.ps1') -Langkah PeriksaTask -ConfigPath $cfgPath -ConfigSha256 $pra.ConfigSha256 `
                    -RebootScriptSha256 $pra.RebootScriptSha256 -RebootUtc $pra.RebootUtc -Metode $pra.Metode
                if ($LASTEXITCODE -ne 0) { throw 'TASK_TERPASANG_TIDAK_SESUAI' }
                Tulis-Log "TUGAS_OK reboot=$($pra.RebootUtc) PID=$sebelum"
                # Reboot-B22d.ps1 menolak berjalan tanpa penanda ini.
                [IO.File]::WriteAllText((Join-Path $state 'tugas-ok.txt'), "$($pra.RebootUtc) $PraRegistrasiSha256`n")
            } catch {
                $sebab = $_.Exception.Message
                try { if (Cari-Task $tReboot) { Matikan-Task $tReboot } } catch {
                    throw "$sebab. TASK REBOOT MUNGKIN MASIH AKTIF ($($_.Exception.Message)), nonaktifkan $tReboot manual. Skrip reboot tetap menolak tanpa tugas-ok.txt"
                }
                throw "$sebab. Task reboot tidak aktif"
            }
        }
        'Verifikasi' {
            # Baca-saja. Pada M-B tunggu sampel pertama sesudah T0 + 600 s, kalau tidak guard menolak.
            $global:LASTEXITCODE = 0
            & (Join-Path $PSScriptRoot 'Transisi-B22d.ps1') -Langkah Verifikasi -ConfigPath $cfgPath -ConfigSha256 $pra.ConfigSha256 `
                -RebootScriptSha256 $pra.RebootScriptSha256 -RebootUtc $pra.RebootUtc -Metode $pra.Metode
            if ($LASTEXITCODE -ne 0) { throw 'VERIFIKASI_GAGAL' }
        }
        'Salin' {
            if (Cari-SalinanFormal) { throw 'SALINAN_FORMAL_SUDAH_ADA' }
            # Salinan Verifikasi harus lebih dulu, supaya menjadi awalan salinan formal yang dinilai.
            if (-not @(Cari-FolderVerifikasi).Count) { throw 'VERIFIKASI_BELUM_DIJALANKAN' }
            $baris = @(Baca-Baris $csv)
            if ($baris.Count -lt 2 -or (Baca-Utc $baris[-1].utc) -lt (Baca-Utc $baris[0].utc).AddHours(24)) { throw 'BELUM_24_JAM' }
            # Nama formal baru dipakai setelah salinan lengkap dan terverifikasi.
            $cap = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
            $dst = Join-Path $ev "parsial-$cap"
            Salin-Seri $dst
            $salin = @(Baca-Baris (Join-Path $dst (Split-Path $csv -Leaf)))
            if ((Baca-Utc $salin[-1].utc) -lt (Baca-Utc $salin[0].utc).AddHours(24) -or $salin[0].utc -cne $baris[0].utc) { throw 'SALINAN_BELUM_24_JAM' }
            Cek-Manifes $dst
            Rename-Item -LiteralPath $dst -NewName "bukti-$cap"
            $dst = Join-Path $ev "bukti-$cap"
            Tulis-Log "SALIN_OK $dst baris=$($salin.Count) pertama=$($salin[0].utc) terakhir=$($salin[-1].utc) sha256sums=$(Hash-Berkas (Join-Path $dst 'SHA256SUMS'))"
        }
        'Nilai' {
            $formal = Cari-SalinanFormal
            if (-not $formal) { throw 'SALINAN_FORMAL_BELUM_ADA' }
            Cek-Manifes $formal
            $seri = Join-Path $formal (Split-Path $csv -Leaf)
            if (-not @(Cari-FolderVerifikasi).Count) { throw 'VERIFIKASI_BELUM_DIJALANKAN' }
            $tolak = ''
            try { $terverifikasi = Tuntut-Verifikasi $seri } catch { $tolak = $_.Exception.Message }
            # Penanda dibuat sebelum validator, jadi kegagalan di tengah jalan pun tidak membuka Nilai kedua.
            $penanda = Join-Path $state 'nilai-sekali.txt'
            if (Test-Path -LiteralPath $penanda) { throw 'NILAI_SUDAH_DIJALANKAN' }
            if (@(Get-ChildItem -LiteralPath $ev | Where-Object { $_.Name -like 'vps-acceptance-*' }).Count) { throw 'PAKET_PENILAIAN_SUDAH_ADA' }
            $fs = New-Object IO.FileStream($penanda, [IO.FileMode]::CreateNew)
            $fs.Dispose()
            Tulis-Log "NILAI_MULAI metode=$($pra.Metode) pra_registrasi=$PraRegistrasiSha256 $formal"
            $konsol = @(& $shell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $validator -ConfigPath $cfgPath -ClockCsv $seri -Metode $pra.Metode | ForEach-Object { "$_" })
            $kode = $LASTEXITCODE
            [IO.File]::WriteAllText((Join-Path $formal 'validator-konsol.txt'), ($konsol -join "`n") + "`nexit=$kode`n")
            if (-not $tolak) { $konsol }
            $id = $(if ($pra.Metode -ceq 'M-B') { 'V1b-MB' } else { 'V1b' })
            $hasil = @($konsol | Where-Object { $_ -cmatch "^$id\s+AUTO-(PASS|FAIL) " })
            if ($hasil.Count -ne 1) { throw "BARIS_$($id)_TIDAK_TUNGGAL" }
            $paket = @(Get-ChildItem -LiteralPath $ev -Directory | Where-Object { $_.Name -like 'vps-acceptance-*' })
            if ($paket.Count -ne 1 -or (Hash-Berkas (Join-Path $paket[0].FullName 'clock-series.csv')) -ne (Hash-Berkas $seri)) { throw 'PAKET_TIDAK_COCOK' }
            if (-not (Test-Path -LiteralPath "$($paket[0].FullName).SHA256SUMS")) { throw 'MANIFES_PAKET_HILANG' }
            Tulis-Log "NILAI_SELESAI metode=$($pra.Metode) exit_validator=$kode paket=$($paket[0].Name) manifes=$(Hash-Berkas "$($paket[0].FullName).SHA256SUMS")"
            if ($tolak) {
                # Validator tetap dijalankan untuk arsip, tetapi hasilnya tidak boleh terbaca sebagai lulus.
                Tulis-Log "HASIL_TIDAK_SAH $tolak (keluaran validator hanya di arsip)"
                exit 2
            }
            Tulis-Log "VERIFIKASI $terverifikasi"
            Tulis-Log "HASIL $($hasil[0]) (bukan penerimaan, menunggu disposisi IQA)"
            if ($hasil[0] -cnotmatch "^$id\s+AUTO-PASS ") { exit 2 }
        }
        'Tutup' {
            # Task lanjut dinonaktifkan lebih dulu, supaya reboot tak terduga tidak meluncurkan seri lagi.
            foreach ($n in $tLanjut, $tReboot) {
                if (-not (Cari-Task $n)) { Tulis-Log "TASK_TIDAK_ADA $n"; continue }
                $xmlAwal = Join-Path $state "tutup-$n.xml"
                if (-not (Test-Path -LiteralPath $xmlAwal)) { [IO.File]::WriteAllText($xmlAwal, (Export-ScheduledTask -TaskName $n -ErrorAction Stop)) }
                Matikan-Task $n
                Tulis-Log "TASK_NONAKTIF $n"
            }
            $p = @(Cari-Proses)
            foreach ($x in $p) { if (-not (Cocok-B22d $x)) { throw "PROSES_ASING PID=$($x.ProcessId)" } }
            foreach ($x in $p) {
                Stop-Process -Id $x.ProcessId -Force
                Tulis-Log "PROSES_DIHENTIKAN PID=$($x.ProcessId)"
            }
            $sw = [Diagnostics.Stopwatch]::StartNew()
            while (@(Cari-Proses).Count) {
                if ($sw.Elapsed.TotalSeconds -gt 30) { throw 'PROSES_MASIH_ADA' }
                Start-Sleep -Seconds 1
            }
            $formal = Cari-SalinanFormal
            if ($formal) { Cek-Manifes $formal }
            $dst = Join-Path $ev ('arsip-final-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ'))
            Salin-Seri $dst -BolehHilang
            $dinilai = Test-Path -LiteralPath (Join-Path $state 'nilai-sekali.txt')
            Tulis-Log "TUTUP_OK arsip=$dst sha256sums=$(Hash-Berkas (Join-Path $dst 'SHA256SUMS')) salinan_formal=$([bool]$formal) pernah_dinilai=$dinilai"
        }
    }
} catch {
    [Console]::Error.WriteLine("$Langkah GAGAL $($_.Exception.Message)")
    if (Test-Path -LiteralPath $state) { Tulis-Log "GAGAL $($_.Exception.Message)" | Out-Null }
    exit 1
}
exit 0
