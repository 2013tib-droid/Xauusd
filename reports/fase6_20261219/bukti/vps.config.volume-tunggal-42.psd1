# PROFIL VOLUME TUNGGAL (keputusan owner 19 Des 2026, log v2.02): host dengan satu disk tanpa volume data
# terpisah, mis. Helipod (Windows Server 2022, 2 vCPU shared, RAM 8 GB, disk 80 GB, C: bebas 49,9-50,7 GiB).
# Data collector berupa folder di C:. Berkas ini sama dengan vps.config.example.psd1 kecuali Paths.Data,
# Requirements.MinDataFreeGiB dan Health.WarnDataFreeGiB (dikunci tes). Dasar angka: model kapasitas
# reports/RESOURCE_OPTIMIZATION.md, M = 21,1 + 2,42n GiB pada laju perencanaan 1,1 GiB/hari, eviction mati.
#   - Keputusan owner 19 Des 2026 (log v2.05): MinDataFreeGiB 46 -> 42. 42 GiB menjamin n = 8 hari kumulatif
#     (M(8) = 40,46 <= 42 < M(9) = 42,88), mis. lokal 3 + gangguan Drive 5; sebelumnya n = 10 (lokal 3 + Drive 7,
#     M = 45,30 -> 46). Alasan: di Helipod (satu disk 80 GB) 46 tidak tercapai lagi sesudah -Apply + MT5.
#     Cadangan 20 GiB di model = titik henti collector (Collector.MinFreeMiB 20480) = CRIT sistem 20.
#   - Eviction mati, jadi n dihitung sejak collector pertama jalan, juga saat Drive sehat: ambang menjamin sekitar
#     8 hari pengumpulan pada laju perencanaan (sekitar 15-21 hari pada kepadatan tick terukur 0,41-0,60 GiB/hari),
#     lalu collector berhenti sendiri di 20 GiB bebas. Perluasan ruang perlu keputusan owner sebelum itu.
#   - WARN data 35 (sekitar 4 hari sebelum CRIT 25, 6 hari sebelum collector berhenti); CRIT 25 tetap.
#   - Preflight L8 (V2/V3) tetap menuntut C: >= 40 GiB. Jalankan L8 sebelum collector mengisi C:.
#
# Salin ke C:\QuantLab\config\vps.config.psd1 lalu isi bagian yang bertanda WAJIB.
# Berkas ini TIDAK BOLEH memuat kredensial: tidak ada password Windows, login MT5, token OAuth,
# client secret, kunci AWS, atau email. Skrip menolak memuat config yang memuat pola semacam itu.
#
# Nilai bertanda "terverifikasi" dihitung dari sumber resmi pada 16 Des 2026 (lihat
# reports/DELIVERY_C_VPS_20261216.md §5). Nilai lain adalah default usulan yang boleh diubah owner.
@{
    SchemaVersion = 1

    Candidate = @{
        # WAJIB. SHA40 kandidat yang dipatok owner (pola OWN-20261215-01). Kosong = -Apply ditolak.
        Sha    = '44b41c81c2172cb1db05a3d9117e4f86cee7ca30'
        Remote = 'https://github.com/2013tib-droid/Xauusd.git'
        # Ref yang di-fetch agar SHA tersedia (main atau branch kandidat).
        FetchRef = 'main'
    }

    Paths = @{
        Root      = 'C:\QuantLab'
        Repo      = 'C:\QuantLab\repo'          # clone tanpa checkout, sumber worktree
        Worktrees = 'C:\QuantLab\wt'            # satu worktree terlepas per SHA (wt\<sha12>)
        Venvs     = 'C:\QuantLab\venv'          # satu venv per SHA (venv\<sha12>)
        Python    = 'C:\QuantLab\python\3.12.10'
        Downloads = 'C:\QuantLab\downloads'
        State     = 'C:\QuantLab\state'         # current.json, mandat, latch HALT, riwayat deploy
        Logs      = 'C:\QuantLab\logs'          # satu-satunya folder yang dirotasi
        Evidence  = 'C:\QuantLab\evidence'      # bukti uji; tidak pernah dirotasi atau dihapus skrip
        # Journal collector dan staging. Profil volume tunggal: folder di C: (S03/S03b memeriksa ambang gabungan).
        Data      = 'C:\QuantLab\data'
    }

    Account = @{
        # User lokal non-admin yang menjalankan MT5, collector dan tugas terjadwal.
        # Password diketik owner saat -Apply (Read-Host -AsSecureString), tidak pernah disimpan skrip.
        ServiceUser = 'quantlab'
    }

    Requirements = @{
        # Minimum (v1.74 §8.4, dipertahankan v1.75 §7). Deploy menolak lanjut di bawah ini.
        # CPU: keputusan owner 19 Des 2026 (log v2.02) mengganti syarat 4 CPU logis. Lantai 2 dipaksa skrip
        # (profil burner L8 L1/L2); kelayakan CPU diputuskan L8/DC-IQA-01 di host ini (V3, 150 ms, 0/30).
        # 4 vCPU non-burstable tetap disarankan: vCPU shared terbukti memberi jeda 218-331 ms (VPS-L8-01).
        MinLogicalCpu   = 2
        MinRamGiB       = 7.5     # 8 GB nominal; Windows melaporkan sedikit di bawahnya
        MinSystemFreeGiB = 40     # sama dengan gate C: di preflight_native.ps1
        MinDataFreeGiB  = 42      # volume tunggal: bebas total C:, model n = 8 hari (40,46 GiB, owner v2.05); tidak ditambah ke 40
        AllowedOsBuilds = @(20348, 26100)   # Windows Server 2022 (20348) dan 2025 (26100)
    }

    Python = @{
        Version  = '3.12.10'
        # Paket NuGet resmi PSF "python" 3.12.10 (x64, portable, memuat pip/venv/ensurepip).
        Url      = 'https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg'
        # terverifikasi 16 Des 2026: SHA-256 dihitung dari unduhan; SHA-512 cocok dengan
        # packageHash katalog NuGet (authors: Python Software Foundation, 14.515.433 byte).
        Sha256   = '0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8'
        Lock     = 'deployment\vps\pins\requirements-vps-win-py312.lock.txt'
    }

    Node = @{
        # S10b. Node.js portabel resmi untuk build web/quantlab/dist. Tanpa dist, suite penuh V3 langkah 3
        # (uji_native_05c.ps1) gagal 4 tes API dashboard, persis regresi laptop 17 Des.
        Version    = '22.24.0'
        Url        = 'https://nodejs.org/dist/v22.24.0/node-v22.24.0-win-x64.zip'
        # terverifikasi 18 Des 2026: SHA-256 = SHASUMS256.txt resmi nodejs.org = hash unduhan (35.732.120 byte).
        Sha256     = '4263b6f719b291ceec663d4416100e745429f3981e76eb97d362409e635e3366'
        InstallDir = 'C:\QuantLab\node\22.24.0'
    }

    Git = @{
        MinVersion = '2.45.0'
        # Opsional. Bila owner menaruh installer Git for Windows di Downloads, isi SHA-256 dari halaman
        # rilis resmi. Kosong = skrip tidak memasang Git dan hanya memeriksa versi yang ada.
        InstallerFile   = ''
        InstallerSha256 = ''
    }

    Mt5 = @{
        # MT5 dipasang owner secara interaktif dari situs broker. Build tidak bisa dipatok karena
        # terminal memperbarui diri; build yang terpasang dicatat di bukti.
        InstallDir     = 'C:\QuantLab\mt5'
        Portable       = $true       # data dir di dalam InstallDir, path deterministik
        ExpectedSigner = 'MetaQuotes'
        AutoStart      = $false      # true = tugas QuantLab\MT5Terminal dijalankan saat logon
        Server         = 'XMGlobal-MT5 2'
        Symbol         = 'GOLD'
    }

    Time = @{
        # VPS-CLK-01 opsi A (keputusan owner 18 Des 2026): sama persis dengan kebijakan penyedia
        # HKLM\SOFTWARE\Policies\Microsoft\W32Time; kebijakan tidak disentuh. Cek silang ke server independen.
        NtpServers        = 'time1.tencentyun.com,0x1 time2.tencentyun.com,0x1 time3.tencentyun.com,0x1 time4.tencentyun.com,0x1 time5.tencentyun.com,0x1'
        SpecialPollInterval = 300          # detik (nilai kebijakan penyedia)
        TargetOffsetS     = 0.1            # target B22/L8 (log §2a)
        # CLK-BOOT-01: penyetelan backoff/slew memerlukan keputusan owner. Default tidak diubah.
        ApplyBootTuning   = $false
        ResolvePeerBackoffMinutes = 1
        ResolvePeerBackoffMaxTimes = 3
    }

    Session = @{
        # ManualLogon (default): sesudah reboot owner login lewat RDP lalu memutus (disconnect, bukan
        # logoff). AutoLogon hanya dikonfigurasi owner sendiri (mis. Sysinternals Autologon); skrip
        # tidak pernah menyimpan password.
        Mode = 'ManualLogon'
    }

    Collector = @{
        # Collector tidak berjalan tanpa mandat tertulis (state\mandat-collector.json), walau Enabled.
        Enabled          = $false
        Symbol           = 'GOLD'
        Environment      = 'DEMO LIVE'
        JournalName      = 'ticks.sqlite3'
        PollSeconds      = 1.0
        ReattestSeconds  = 300
        MinFreeMiB       = 20480
        JournalBudgetMiB = 61440
        ClockWaitMinutes = 60          # tunggu sinkron NTP sesudah boot (CLK-BOOT-01), lalu menolak
        StopTimeoutSeconds = 60
    }

    Health = @{
        IntervalMinutes   = 5
        WarnDataFreeGiB   = 35      # volume tunggal: harus < MinDataFreeGiB agar WARN tidak menyala sejak awal (S03b)
        CritDataFreeGiB   = 25
        CritSystemFreeGiB = 20
        WarnDaysToFull    = 14
        MaxClockOffsetS   = 0.1
        MaxCollectorMemoryMiB = 1536
        StaleLogMinutes   = 10
    }

    Logs = @{
        MaxFileMiB = 20
        KeepDays   = 30
        KeepArchivesPerName = 20
    }

    WindowsUpdate = @{
        # Unduh otomatis, pasang manual pada jendela perawatan Sabtu (pasar tutup).
        AUOptions = 3
        NoAutoRebootWithLoggedOnUsers = 1
    }
}
