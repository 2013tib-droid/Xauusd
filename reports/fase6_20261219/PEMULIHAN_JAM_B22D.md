# B22d · Pemulihan jam Windows Server 2022 sesudah reboot

**Usulan untuk IQA dan owner · NO-GO operasi · 21 Desember 2026.** Tidak ada pemeriksaan VPS, perubahan host, resync, reboot atau hasil uji native baru. Feature freeze tetap berlaku. Dokumen ini memisahkan diagnosis jam dari perbaikan verifikasi di [#195][pr195]. Tidak ada perubahan gate, hitungan, K2, konfigurasi atau seri.

**Keputusan yang disarankan.** Dahulukan rekonstruksi jam awal guest KVM bersama penyedia. Gunakan event historis sebelum meminta reboot baru. Jangan menetapkan `UpdateInterval=100` sebagai perbaikan. Uji hanya bila konfigurasi efektif menunjukkan batas yang relevan. Kandidat harus menjaga akurasi **sampel pertama menurut protokol yang ada**. Mempercepat pemulihan di menit berikutnya saja tidak cukup.

### Pembaruan 22 Desember (log v2.21)

Sumber: laporan operator VPS 22 Des 09.06 WIB (02:06Z), dicocokkan dengan paket privat operator (§3 ringkasan blocker). Data mentah tidak ada di repo. `UpdateInterval` efektif sudah **100 dari Policy**. Event Operational 257 **tidak tercatat** pada jendela boot, dengan retensi log mencukupi. Event 262 menunjukkan koreksi bertahap sekitar **0,998 s**. Rincian status lima tugas ada di [B22D_BLOCKER_20261222.md](B22D_BLOCKER_20261222.md).

- **Kandidat C (U) gugur.** U sudah di batas bawah yang bermakna (§2: ≤100 → singkirkan). Nilainya datang dari Policy, sehingga perubahan apa pun berarti menyentuh GPO dan berada di luar cakupan. Aritmetika di bawah juga menunjukkan tidak ada parameter laju yang dapat meluluskan baris 23.
- **Cacat zona waktu §3 diperbaiki.** Blok lama mengirim `DateTime` UTC ke `-FilterHashtable`. Get-WinEvent mengubah nilai itu menjadi teks tanpa zona, lalu membacanya sebagai waktu lokal. Di host UTC+8 (`China Standard Time`, [inventaris][inventory]) jendela 11:25–11:55Z menjadi **03:25–03:55Z**, delapan jam sebelum reboot. Laporan 257/262 **tidak terdampak**: operator menemukan cacat yang sama dan memakai jendela yang benar.
- **Batas koreksi bertahap.** Antara Time-Service 37/35 (≈11:33:20.03Z) dan stempel baris 23 (11:33:20.6854513Z) hanya ada ≈0,66 s. Syarat slew di §2 membatasi koreksi per periode jam sistem C hingga C/2. Penyesuaian itu diterapkan pada setiap interupsi jam ([SetSystemTimeAdjustment](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-setsystemtimeadjustment)), bukan sekali per pembaruan U, sehingga laju koreksi maksimum 0,5 s per detik, berapa pun nilai C. Penyesuaian 262 pertama bahkan baru terjadi sesudah stempel baris 23, jadi belum ada koreksi pada baris itu. Seandainya koreksi penuh dimulai tepat pada event 37 pun, paling banyak ≈0,33 s tertutup sebelum stempel baris 23, kurang dari >879 ms yang dibutuhkan. Pada laju maksimum itu pun perlu ≥1,76 s. Laju rata-rata yang teramati jauh lebih rendah, sekitar 1,04 s dalam ≈5 menit (orde 3–4 ms/s; waktu ≈11:38 masih perkiraan). Jadi baris pertama hanya bisa lolos bila **offset awal guest sudah kecil** sebelum W32Time menerima sumber (kandidat B). Cara lainnya adalah step, yang ditolak di kandidat E. Aritmetika ini dikoreksi setelah [review Codex](https://github.com/2013tib-droid/Xauusd/pull/204#discussion_r5010797229).
- **0,998 s dekat `MaxAllowedPhaseOffset` baku 1 s.** Fase sedikit di bawah batas menghasilkan slew, sedikit di atasnya dapat menghasilkan step. Ini dapat menjelaskan perbedaan antarreboot, tetapi bukan kandidat. Mengubah ambang itu tetap ditolak. Fase 262 dan offset stripchart CSV (+0,978997 s) adalah besaran berbeda dan tidak boleh dikurangkan satu sama lain.
- **Tidak ada pengecualian sampel.** Semua desain di §4–§5 tetap menilai setiap baris formal sejak sampel pertama pascaboot. Kandidat yang hanya bekerja dengan menunda, melewati atau mengganti sampel pertama bukan perbaikan dan tidak diusulkan.

## 1. Fakta yang membatasi solusi

Basis [main c38987a][main] sudah memuat [#194][pr194] dan [#195][pr195]. [Serah terima #196][handoff] memisahkan pekerjaan jam dari revisi kode. Bila head atau disposisi berubah, cocokkan ulang sebelum meminta izin.

- [IQA awal][early] → [bukti operator][native] → [directive owner][directive] → [IQA final #194][final]. Hotfix rename PASS, reboot terbukti, laporan layak digabung pada head tersebut. V1b B22c gagal permanen. Hasil formal Nilai belum dilaporkan dalam bukti itu. B22b sudah AUTO-FAIL, unsynced pada baris data 19 (baris berkas 20). Pergeseran CIM B22b tidak membuktikan penyebab fisik yang sama.
- Pertahankan B22c tanpa intervensi. Baris terakhir ≥ `2026-12-22T09:46:00.5685490Z`, Salin utuh dan verifikasi rentang/hash, Nilai satu kali dalam P6, arsip. Tutup menunggu disposisi atas hasil formal dan izin owner. Larangan reboot tambahan, pengujian ulang, resync dan perubahan jam tetap berlaku.
- [IQA awal #195][iqa] menemukan masalah parser CSV dan tenggat selesai APPEND. [Revisi 9eb03a4][revision] diterima dalam [review ulang][rereview]. Fixture Windows memeriksa data sintetis. Integrasi wrapper Transisi eksternal dan pemulihan fisik jam tetap HOLD. Replay B22c tetap gagal.


### Rekonstruksi 21 Desember dari laporan native

| UTC | Sejak T0 | Makna |
|---|---:|---|
| 11:31:02.8989017 | 0 s | T0, baris terakhir pra-reboot. Maksimum absolut pra-boot dilaporkan 0,911 ms. |
| 11:31:15.8348384 | 12,9359367 s | Kernel-General 12 baru. CIM berbeda sekitar 0,33 s. |
| 11:31:43.854 | ≈40,96 s | START. 46 CHECK mendapati Local CMOS Clock, LI 3. |
| 11:31:45 | ≈42 s | time.windows.com +978,2667 ms dan pool.ntp.org +977,7548 ms. |
| 11:33:20.03 | ≈137,13 s | Time-Service 37/35, lalu CHECK time1 LI 0 pada 11:33:20.108. |
| 11:33:20.6854513 | 137,7865496 s | Baris data 23, **+978,997 ms**. Gap sah, offset gagal. |
| ≈11:38 | sekitar 5 menit setelah baris 23 | −63,7 ms. Kembali dalam batas pada pengamatan ini. |
| 11:41:02.8989017 | 600 s | Batas dari T0. Tidak ada perpanjangan dari boot atau sync. |
| ≈11:43, 11:48 | setelah D | −21,9 → +3,9 ms. Ada perubahan tanda. |

**Dua masalah waktu yang berbeda.** Guest tampak sudah tertinggal hampir satu detik sebelum W32Time menerima sumber. Lalu hanya ada sekitar 0,66 s dari event valid hingga stempel baris, bahkan lebih sedikit hingga pengukuran. Dari kondisi +978,997 ms perlu pengurangan lebih dari 878,997 ms agar masuk ambang. Sisa 462,2134504 s setelah stempel adalah cadangan tenggat, bukan izin mengabaikan baris. Data sekitar lima menit kemudian hanya membatasi waktu observasi pemulihan. Tidak ada pengukuran kontinu atau bukti persis pada T0+480.

Kesepakatan dua tujuan lain (beda 0,5119 ms), time1 dan ketiadaan Kernel-General 1 pascaboot yang dilaporkan mendukung selisih guest nyata lalu koreksi bertahap (*slew*). Jalur jaringan dapat berbagi infrastruktur. Ketiadaan event tunggal tidak meniadakan seluruh kemungkinan koreksi mendadak (*step*). Label Local CMOS Clock menunjukkan status sumber lokal. Belum ada pembuktian tentang RTC virtual, injeksi jam host, beban vCPU, kebijakan atau asimetri. Verifikasi lama melewatkan kegagalan offset. Hotfix nama variabel tidak mengatur jam.

## 2. Mekanisme dan uji kelayakan parameter

[Arsitektur Windows Time][arch] memisahkan penyedia sampel, seleksi sumber dan disiplin jam. [Get-QlClockStatus][clock] menilai sumber terdaftar dan LI 0/1/2. Offset utama berasal dari satu stripchart ke **peer pertama** di config. Sumber aktif bisa peer lain. Phase Offset internal, stripchart, Root Dispersion dan cek silang adalah empat besaran berbeda. Status tersinkron dan event 35/37 tidak menyatakan galat <100 ms. Stripchart memakai port sumber UDP sementara, klien W32Time menggunakan UDP 123. Keberhasilan satu jalur belum membuktikan jalur lainnya.

### Hitung sebelum memilih perubahan

Gunakan [rumus Microsoft untuk Server 2016 dan sesudahnya][tools], termasuk catatan Server 2022 dengan pembaruan kumulatif sejak KB5006744. Konfirmasikan build lengkap dan revisi. Contoh empat menit untuk Server 2012 R2 pada halaman itu memakai rumus lama.

1. Periksa penerimaan sampel dan arah koreksi. `MaxPosPhaseCorrection` dan `MaxNegPhaseCorrection` membatasi koreksi yang boleh diterima (detik). `LargePhaseOffset` di registry memakai unit 100 ns, `SpikeWatchPeriod` dan `HoldPeriod` memengaruhi penanganan lonjakan. Jangan mengubah filter untuk meloloskan sampel.
2. Untuk magnitudo fase internal yang diterima, sampai dengan `MaxAllowedPhaseOffset` (registry dalam detik) Windows mencoba mengatur laju. Di atasnya jam dapat langsung disetel. Nilai baku yang didokumentasikan 1 s untuk standalone dan 300 s untuk anggota domain. Bila 1 s berlaku dan fase mendekati 0,979 s, posisi dekat batas dapat menjelaskan perbedaan antarreboot. Fase aktual di saat keputusan belum diketahui.
3. Untuk besar fase nonnol E dalam tick 100 ns, R = `PhaseCorrectRate` positif, P = **detik** dalam tanda kurung Poll Interval, U = `UpdateInterval` efektif positif, C = ClockRate dalam detik × 10.000.000, hitung berikut ini. Untuk nilai khusus, perlakukan U=0 sesuai referensi registry sebagai 1. Cocokkan waktu pengambilan parameter dengan waktu koreksi.

~~~text
raw    = E / (16 × R × P)
cap    = E / (U / 100)
koreksi fase = min(raw, cap) = E / max(16 × R × P, U / 100)
koreksi bertahap mensyaratkan    koreksi fase ≤ C / 2
~~~

Bila syarat akhir gagal, perhitungkan risiko penyetelan langsung. **Menurunkan U memperbesar hasil minimum hanya jika U > 1.600 × R × P** pada awalnya. Saat sama, menurunkannya lagi tidak menambah hasil. U juga mengatur interval penyesuaian. Tabel registry Microsoft menyatakan unit 10 ms, [panduan Server][improvements] memetakan 100 ke sekali per detik. Jangan menyamakan U dengan tick 100 ns milik E, interval NTP atau durasi menuju akurasi. Persamaan ini menyaring hipotesis amplitudo, tidak memprediksi detik konvergensi atau waktu penyesuaian pertama.

Contoh sensitivitas, **bukan hasil host**. Ambil E = 9.789.970 tick sebagai ilustrasi skala baris 23 dan C = 156.250 tick (contoh Microsoft). U awal 360.000 adalah contoh default standalone. Semua hasil di bawah C/2 = 78.125 tick.

| R | P (s) | 16 × R × P | Koreksi pada U 360.000 (tick) | Pada U 100 (tick) |
|---:|---:|---:|---:|---:|
| 7 | 1.024 | 114.688 | 85,362 | 85,362 |
| 7 | 300 | 33.600 | 291,368 | 291,368 |
| 1 | 64 | 1.024 | 2.719,436 | 9.560,518 |

Pada dua baris pertama, raw sudah lebih kecil. Pada baris ketiga cap semula membatasi. Jangan menyimpulkan percepatan 3.600 kali dari rasio U. Bila nilai efektif ≤100, terkunci, tidak didukung, atau tidak ada bukti batas amplitudo maupun jeda penyesuaian, singkirkan opsi U.

### Kondisi khusus Helipod

- [Inventaris 18 Desember][inventory] menyebut Server 2022 Datacenter 20348, KVM/VirtIO dan dua vCPU. [Pemeriksaan S07][s07] membaca `Enabled` VMIC. [Hasil S07][apply] mencatat Automatic tanpa delay dan VMIC aktif. Itu belum membuktikan VMIC didukung, dipilih, atau mengatur RTC saat boot. Jangan menerapkan petunjuk Hyper-V/Azure langsung pada KVM. Minta penyedia mengidentifikasi pengatur waktu awal guest, presisi RTC virtual, sinkronisasi node, tindakan guest agent, pause/migrasi dan antrean vCPU pada 21 Desember 11:31–11:34 UTC. Minta perbandingan waktu node dan RTC yang disajikan saat boot dengan acuan UTC beserta ketidakpastiannya. Jika node akurat tetapi seed guest menyimpang, fokuskan penyelidikan pada jalur inisialisasi guest.
- [VPS-CLK-01 opsi A][policy] dan [config historis][config] memuat NTP time1–time5.tencentyun.com dengan flag `0x1` (SpecialInterval), `SpecialPollInterval=300` s dan `ApplyBootTuning=false`. Namun [status 18 Desember][oldpoll] menunjukkan time5, **Poll Interval 10 (1024s)**. Sejak build 1703, interval khusus dibatasi Min/MaxPollInterval dalam log₂ detik. Jika Min=10, batas bawah 1.024 s. Verifikasi runtime, HostPoll/PeerPoll dan jarak sync yang teramati. [KB3205089][special] membahas workgroup, tidak membuktikan kasus ini. Angka 300 s pada Measure merupakan jadwal pengukuran terpisah. Tidak satu pun angka itu otomatis menjelaskan 137 s saat boot.
- [Profil akurasi tinggi Microsoft][accuracy] mencakup Automatic, Min/Max=6/6, SpecialPollInterval=64 s, U=100, FrequencyCorrectRate=2 dan UtilizeSslTimeData=0. FrequencyCorrectRate mengatur koreksi frekuensi, R memengaruhi koreksi fase dan nilai terlalu kecil berisiko tidak stabil. Secure Time Seeding menangani jam yang sangat meleset. Tidak ada dasar mematikannya di sini. Backoff resolusi DNS hanya relevan bila ada bukti gagal resolusi. [Alat diagnosis lama][legacy] juga membuat berkas dan mengirim probe, profil akurasi-tinggi mengubah beberapa parameter. Jangan gunakan sebagai eksperimen satu variabel.
- [Batas dukungan Microsoft][support] untuk sasaran 50 ms mencakup latensi <5 ms, stratum ≤5, ≤6 hop dan CPU rata-rata harian ≤90% termasuk host virtualisasi. Itu acuan lingkungan. Microsoft tidak menjamin tercapainya syarat B22d pada boot. Ukur variasi RTT, asimetri yang mungkin, beban dan sumber hulu. RTT/2 hanya perkiraan jika simetris.

## 3. Pemeriksaan minimum baca saja untuk operator

**Belum dijalankan.** Minta izin baca tersendiri. Dahulukan arsip yang sudah ada. Untuk host, Windows PowerShell 5.1 64-bit lokal berhak baca, konsol privat. Blok berikut tidak mengirim probe NTP, tidak menulis berkas, tidak mengaktifkan log, layanan, tugas atau kebijakan. Pertahankan keluaran asli, UTC mulai/selesai, error dan kode keluar melalui kanal bukti yang diizinkan. Jangan unggah identitas mesin, IP atau XML mentah ke PR.

~~~powershell
[DateTime]::UtcNow.ToString('o')
$PSVersionTable.PSVersion
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' |
    Format-List -Property @('ProductName','CurrentBuild','UBR')
Get-CimInstance Win32_ComputerSystem |
    Format-List -Property @('Manufacturer','Model','HypervisorPresent','PartOfDomain','DomainRole')
Get-CimInstance Win32_Service -Filter "Name='W32Time' OR Name='vmictimesync' OR Name='QEMU-GA'" |
    Format-List -Property @('Name','State','StartMode')
foreach ($q in '/configuration','/status','/peers') {
    [DateTime]::UtcNow.ToString('o')
    w32tm.exe /query $q /verbose
    "query=$q exit=$LASTEXITCODE"
}
$root = 'HKLM\SYSTEM\CurrentControlSet\Services\W32Time'
reg.exe query $root /v DelayedAutoStart
"DelayedAutoStart exit=$LASTEXITCODE"
foreach ($key in "$root\Config","$root\Parameters","$root\TimeProviders",
                  'HKLM\SOFTWARE\Policies\Microsoft\W32Time') {
    reg.exe query $key /s
    "key=$key exit=$LASTEXITCODE"
}
[DateTime]::UtcNow.ToString('o')
~~~

1. Salin nilai efektif beserta asal **Policy/Local** per parameter, bedakan undefined/unused dari aktif. Bandingkan dengan kunci lokal, policy, hash dan `Time` pada salinan config seri. Konversi DWORD heksadesimal ke desimal. Bandingkan Type, NtpServer beserta urutan dan flag, provider Enabled/InputProvider, U, R, P, C, Min/Max, SpecialPoll, FrequencyCorrectRate, ambang dan filter di §2, backoff, seeding dan status layanan. Jangan menganggap kunci tak ada sama dengan nol atau akses ditolak sama dengan tak terpasang.
2. Pertahankan Source lengkap, LI, Phase Offset, Last Successful Sync/Last Sync Error, stratum, reference ID, Root Delay/Dispersion, status tiap peer, waktu tersisa dan poll. Tandai nilai berubah atau tidak terbaca. Jika asal kebijakan ambigu, minta hasil kebijakan efektif dari admin. Jangan menimpa policy. Nama layanan saja tidak mengidentifikasi semua agen.
3. Rekonstruksi saat boot, karena query sekarang tidak dapat menetapkan parameter saat B22c. Contoh jendela historis UTC mencakup shutdown hingga pemulihan. Untuk run baru tetapkan jendela sebelum mulai. Tinjau XML beserta RecordId, UTC, tick, sumber dan pesan, cocokkan dengan log task dan CSV. Kanal hilang, retensi habis atau akses ditolak berarti bukti kurang.

~~~powershell
# Jendela UTC sebagai string XPath. Jangan pakai StartTime/EndTime di -FilterHashtable:
# Get-WinEvent membaca DateTime itu ulang sebagai waktu lokal (di host UTC+8 bergeser -8 jam).
$fromZ = '2026-12-21T11:25:00.000Z'
$toZ = '2026-12-21T11:55:00.000Z'
$inv = [Globalization.CultureInfo]::InvariantCulture
$fromU = [DateTimeOffset]::Parse($fromZ, $inv).UtcDateTime
$toU = [DateTimeOffset]::Parse($toZ, $inv).UtcDateTime
"tz=$([TimeZoneInfo]::Local.Id) offset=$([DateTimeOffset]::Now.Offset)"
$op = 'Microsoft-Windows-Time-Service/Operational'
Get-WinEvent -ListLog 'System',$op |
    Format-List -Property @('LogName','IsEnabled','RecordCount','MaximumSizeInBytes','LogMode')
foreach ($log in 'System',$op) {
    $old = Get-WinEvent -LogName $log -Oldest -MaxEvents 1 -ErrorAction SilentlyContinue
    "log=$log oldest_utc=$(if ($old) { $old.TimeCreated.ToUniversalTime().ToString('o') } else { 'TIDAK_TERBACA' })"
}
$w = "TimeCreated[@SystemTime>='$fromZ' and @SystemTime<='$toZ']"
$queries = @(
    @{Log='System'; XPath="*[System[Provider[@Name='Microsoft-Windows-Kernel-General'] and (EventID=1 or EventID=12 or EventID=25) and $w]]"}
    @{Log='System'; XPath="*[System[Provider[@Name='User32'] and EventID=1074 and $w]]"}
    @{Log='System'; XPath="*[System[Provider[@Name='Microsoft-Windows-Time-Service'] and $w]]"}
    @{Log=$op; XPath="*[System[$w]]"}
)
foreach ($q in $queries) {
    "log=$($q.Log) xpath=$($q.XPath)"
    try {
        $ev = @(Get-WinEvent -LogName $q.Log -FilterXPath $q.XPath -Oldest -ErrorAction Stop)
    } catch {
        if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*') { $ev = @() }
        else { "error=$($_.FullyQualifiedErrorId) $($_.Exception.Message)"; continue }
    }
    "count=$($ev.Count)"
    foreach ($e in $ev) {
        $u = $e.TimeCreated.ToUniversalTime()
        "record=$($e.RecordId) id=$($e.Id) utc=$($u.ToString('o')) dalam_jendela=$(($u -ge $fromU) -and ($u -le $toU))"
        $e.ToXml()
    }
}
~~~

**Interpretasi waktu.** XML event menyimpan `SystemTime` dalam UTC. `TimeCreated` di PowerShell bertipe waktu lokal, jadi selalu tampilkan `ToUniversalTime()`. Setiap event harus `dalam_jendela=True`. Nilai `False`, `count=0` tanpa `oldest_utc` yang lebih tua dari jendela, `IsEnabled=False` atau `error=` berarti bukti kurang, bukan bukti ketiadaan event. Catat zona dan offset host di samping keluaran. Hasil dari blok lama `-FilterHashtable` dengan `StartTime` UTC tidak dipakai untuk menyimpulkan ada atau tidaknya event pada jendela boot.

Cari [Operational 257][events] untuk konfigurasi runtime, penyedia dan ClockRate saat start. Bandingkan 261/262 (set waktu/perubahan frekuensi), 263–265 (konfigurasi, peer, sumber/stratum), 266 (permintaan sinkronisasi, juga bisa otomatis), System 35/37, kegagalan peer/DNS, Kernel-General 12/25/1 dan 1074 User32 bila tersedia. Sebagian event dibatasi frekuensi atau ambang. Gunakan bukti penyedia dan pernyataan operator untuk melengkapi. Jika perlu, minta log NetworkProfile, SCM dan TaskScheduler yang sudah ada.

**RTT terpisah.** Gunakan rekaman yang ada dahulu. Hanya pada jendela diagnostik berizin, di luar seri aktif, `w32tm.exe /stripchart /computer:time1.tencentyun.com /rdtsc /samples:1` memberi RoundtripDelay dan NtpOffset. Ini trafik aktif. Jangan memicu lagi berdasarkan hasil. Catat target aktual, resolusi, timeout, UTC, keluaran dan exit. Jangan mencampurnya dengan CSV utama.

## 4. Pemilihan mitigasi

| Kandidat | Manfaat yang harus terlihat | Risiko dan reversibilitas | Integritas dan keputusan |
|---|---|---|---|
| A. Kontrol persis konfigurasi efektif | Memisahkan variasi boot dari efek perubahan | Tanpa tuning, reboot tetap disruptif | Wajib pembanding. Reboot yang kebetulan baik tidak membuktikan perbaikan. |
| B. Penyedia memperbaiki inisialisasi waktu VM | Offset awal sudah kecil sebelum 35/37, paling langsung untuk baris pertama | Bergantung penyedia. Perubahan node/image dapat sulit dibalik dan membatalkan kesetaraan | Prioritas bila offset awal lintas peer besar. Minta bukti sebelum/sesudah dan rencana kembali. Host baru perlu kualifikasi ulang. |
| C. ~~U=100 saja pada replika~~ **GUGUR 22 Des** | — | — | U efektif sudah 100 dari Policy. Perubahan lebih lanjut berarti mengubah GPO dan tidak dapat meluluskan baris pertama (pembaruan 22 Des). Jangan dipakai sebagai X. |
| D. Kesiapan jaringan/DNS atau interval poll | Memajukan data valid bila ada timeout, backoff atau batas poll terukur | Trafik, kebijakan penyedia, potensi perubahan sumber. Pulihkan satu nilai asal | Uji hipotesis terpisah. Sync lebih cepat dapat memajukan APPEND juga. Jangan mengubah peer, flag atau daftar sah untuk mengejar hasil. |
| E. Profil penuh, R agresif, mematikan VMIC/agen, mengganti peer atau memaksa step | Dampak tidak terisolasi, step dapat mengubah urutan UTC | Risiko tinggi, pengembalian setting tidak memulihkan kronologi | Tolak dalam tahap ini. Termasuk manipulasi MaxAllowedPhaseOffset dan resync manual. |
| F. Jadwal tetap T0+480 s | Menguji apakah jam pulih pada satu titik dengan cadangan nominal 120 s | Jadwal mudah dibatalkan prospektif, populasi sampel berubah bila diterapkan ke seri | Hanya penanda diagnostik. Bukan perbaikan fisik. Tidak boleh menggantikan baris pertama. Metode baru memerlukan IQA dan owner tertulis sebelum data. |

**Aturan pemilihan sebelum uji.** Sejak 22 Des, X hanya boleh B, atau D bila ada bukti timeout/backoff terukur. Kandidat yang tidak mengurangi offset guest **sebelum** sumber diterima tidak memenuhi syarat untuk baris pertama. Jika offset awal serupa pada beberapa referensi sebelum sync, minta bukti seed RTC/node dari penyedia terlebih dahulu. Jika hanya satu tujuan menyimpang, telusuri sumber, rute dan RTT. Jika 35/37 terlambat, pisahkan jaringan siap → resolusi → respons → pemilihan peer. Jika fase besar tersisa setelah respons valid, bandingkan penyesuaian 262 dan fase terhadap perhitungan §2. Bila tidak ada kandidat yang dapat diisolasi dan dibalik, tahan eksperimen perubahan.

## 5. Runbook uji pendek yang diusulkan

**Tidak ada otorisasi eksekusi.** Ini eksperimen diagnostik, terpisah dari direktori, task, identitas dan penilaian formal. Semua angka rancangan berikut memerlukan prapersetujuan. Tidak ada hasil yang boleh dimasukkan ke V1b.

### A. Bekukan rancangan dan pembanding

1. Setelah pembacaan §3, tetapkan kontrol A dan satu kandidat X dari §4. Catat mekanisme yang diprediksi, satu perbedaan, tiket penyedia, izin rollback, operator, SHA alat, hash config, jadwal UTC dan zona host. Bekukan daftar slot, beban, batas waktu dan kriteria sebelum hasil terlihat. Jangan menggeser fraksi detik reboot untuk mengejar RTC yang menguntungkan.
2. Replika Server 2022 setara (build/UBR, KVM/image, vCPU, agen, GPO, jalur NTP, PS 5.1 dan beban). Usulan empat run tetap **A1, X1, X2, A2**, satu reboot per run. Tujuannya dua pengulangan per kondisi dengan kontrol di awal dan akhir. Pulihkan A sebelum A2. Bila penyedia tidak dapat membalik X, jangan pakai desain ini. Minta pasangan replika sebanding dan rancangan baru dengan jumlah sama atau HOLD. Tidak boleh mengatur jam untuk menyuntikkan offset.
3. Hanya setelah review seluruh run replika dan izin baru, usulkan **satu** uji pendek native dengan kandidat yang sama pada VPS sesudah B22c ditutup sah. Replika tidak mengesahkan host. Tidak ada uji native jika belum tersedia alat terisolasi dengan operasi satu reboot, akhir otomatis terbatas atau prosedur penutupan yang disetujui. Jangan memakai launcher B22c, Transisi lama atau Nilai sebagai alat uji.
4. Untuk tiap run, verifikasi baseline efektif sebelum dan sesudah boot, kontrol perubahan lain, ruang disk, tidak ada update/reboot lain, akses pemulihan di luar guest, waktu acuan penyedia, tanpa simulasi dan tanpa seri aktif. Pisahkan direktori bukti lokal kosong tanpa tautan. Pastikan satu Measure dan satu cek silang yang disetujui, XML startup S4U Highest IgnoreNew tanpa delay/restart/retry, task reboot sekali tanpa susulan. Gunakan implementasi pendek yang sudah ditinjau. Tidak ada alat baru yang dipasang dari dokumen ini.

Sebelum menyetujui X, isi lembar praregistrasi ini. Gunakan nilai asli dari §3. Jika ada kolom penentu yang belum diketahui, tahan pemilihan.

~~~text
A dan X     U + asal | R | P(s) | ClockRate(s) | fase internal(s) | batas step(s)
Perhitungan 16×R×P | U/100 | raw | cap | min | C/2 | waktu penyesuaian teramati
Prediksi    besaran yang harus berubah | letak waktunya terhadap 35/37 | bukti pembantah
Protokol    SHA | satu delta X | tiket izin | slot UTC A1/X1/X2/A2 | target probe | rollback
~~~

### B. Jadwal per run

| Titik yang dikunci | Tindakan dan bukti |
|---|---|
| Pra-boot, sekitar 5 menit | Rekam sekurangnya dua baris berurutan nominal 300 s. Tetapkan pemicu sebelum baris kedua. Tunggu hanya baris baru pertama maksimal 360 s. Umur 0–10 s, peer sah, LI 0/1/2, synced dan offset di bawah ambang. Jika gagal, batalkan run, jangan tunggu baris lain. |
| T0 | UTC penuh baris terakhir pra-reboot yang ditetapkan tadi. Catat bukti tindakan terjadwal satu kali, User32 1074 dan start aktual task. Bila baris terakhir berbeda, run tidak sesuai protokol. D = T0+600 s. |
| Startup sampai D | Cocokkan Kernel-General 12 baru. Ikuti jalur normal [Measure][measure] tanpa penundaan tambahan. CHECK lokal sekitar tiap 2 s sampai peer sah dan LI siap. RECHECK dan ukur segera sesuai alat. Simpan nilai pertama, termasuk gagal. Hanya penanganan offset tidak terukur bawaan (sekali setelah 60 s bila anggaran cukup) boleh terjadi. Tidak ada retry nilai tinggi. |
| T0+60, +120, …, +600 s | Sepuluh slot diagnostik tetap. Rekam status lokal verbose, fase, LI dan provider. Pada replika, bila diizinkan, satu stripchart /rdtsc per slot ke satu referensi diagnostik tetap khusus yang tidak dipakai Measure atau cek silang. Tetapkan referensi sejak awal. Tanpa izin, batasi ke status lokal dan cek silang standar, nyatakan keterbatasan resolusi. |
| T0+480 s | Tandai slot kedelapan untuk evaluasi hipotesis IQA. Sisa nominal 120 s termasuk semua I/O. Jangan menahan, mengganti atau menjadwalkan ulang APPEND. Satu pembacaan baik tidak membuktikan stabilitas. |
| Sampai T0+960 s | Teruskan pengamatan tetap hingga akhir jendela, juga bila offset tinggi. Rekam seluruh baris berikut pada cadence normal 300 s dan cek silang sejak startup ke time.windows.com dan pool.ntp.org. Harus ada setidaknya dua baris pascaboot. Jendela setelah D hanya untuk observasi. |

Total nominal sekitar 21 menit per run di luar persiapan dan rollback. Jalankan observasi terpisah dari jalur APPEND tanpa menghambatnya. Gunakan jadwal absolut UTC, log jam monotonik lokal sejak startup dan pembanding eksternal yang melintasi reboot bila tersedia. Catat waktu target, mulai, selesai dan keterlambatan. Untuk slot diagnostik usulkan toleransi mulai 0–5 s. Slot saat guest belum tersedia dicatat `UNAVAILABLE`. Lewat toleransi catat `MISSED`, tanpa mengejar slot. Catat error, timeout dan nilai kosong apa adanya. Gunakan referensi khusus yang disetujui hanya di jaringan uji. Jangan menambah probe pada target publik. Tanpa pengukuran offset eksternal di +480, laporkan offset slot itu tidak diketahui. Fase internal tidak menggantikannya. Jika jam mundur, jangan ulangi slot. Bila D terlewat, catat timeout walaupun data datang kemudian.

### C. Pelaksanaan native bersyarat dan verifikasi

**HOLD sampai keputusan 1–4 di §6 lengkap.** Operator dan pemeriksa mencocokkan izin dengan host, satu slot UTC, versi wrapper, hash alat dan konfigurasi, delta X serta batas penghentian. Bekukan A asli host secara terpisah dari A replika. Bila konfigurasi atau ketelitian pengukuran berbeda secara material dari rancangan, kembali ke IQA sebelum mengubah apa pun.

1. Pastikan akses konsol pemulihan dan otoritas membatalkan pemicu masih tersedia. Cocokkan kondisi §5A. Terapkan hanya X yang disetujui melalui pengelola asal, periksa ulang §3 dan catat selisih terhadap A. Bila perlu reboot tambahan untuk mengaktifkan X, tahan rancangan satu reboot.
2. Gunakan Windows PowerShell 5.1 x64 dan wrapper pendek yang lulus uji integrasi. Jalankan satu jadwal §5B dengan status lokal saja untuk sepuluh slot tambahan. Periksa kedua baris awal sebelum mengizinkan pemicu sekali jalan. Sesudah boot, cocokkan 1074, Event 12 baru, XML dan riwayat tugas, PID dan argumen kedua proses. Jika startup gagal, jangan meluncurkan ulang secara manual.
3. Sesudah baris kedua pascaboot, ambil salinan konsisten CSV dan log dari run yang sama. Ikuti [Verifikasi langkah 5][run195] dengan config terikat hash dan UTC Event 12 dari System. Wajib ada BOOT_CONFIRM yang cocok sebelum APPEND. Periksa sendiri urutan log, identitas dan jumlah proses karena guard tidak memeriksa semuanya. Exception atau exit nonzero melarang OK. Sukses tanpa keluaran hanya menyelesaikan pemeriksaan guard.
4. Pada akhir jendela, tutup uji sesuai izin, salin ulang seluruh bukti final, cocokkan prefiks dengan salinan sebelumnya dan ulangi guard pada salinan final. Nilai seluruh baris menurut §5D, termasuk yang muncul setelah Verifikasi awal. Simpan hasil kedua pemeriksaan dan lakukan rollback §6. Jangan menjalankan Nilai formal.

Gunakan lembar berikut untuk setiap run. Satu entri untuk setiap slot dan upaya, termasuk run batal. Simpan output mentah di samping ringkasan. Pisahkan domain waktu, besaran dan satuan. Jangan mengurangkan dua offset terhadap peer berbeda sebagai estimasi laju.

~~~text
run_id | kondisi | host_samaran | build_UBR | SHA_alat | hash_config | izin | delta_efektif
T0_utc | event12_utc | start_utc | D_utc | budget_ticks | first_valid_utc | sumber_aktif
slot | kanal | target_utc | mulai_utc | selesai_utc | elapsed_ticks | peer | LI | synced
offset_s_raw | phase_s | RTT_s | status_error | event_record_id | path_bukti | SHA256
baris | stamp_utc | append_selesai_utc | gap_s | sisa_UTC_s | sisa_ticks | step | alasan
hasil_run | bukti_rollback | penyimpangan | disposisi_IQA | keputusan_owner
~~~

- **Primer** — offset bertanda dan absolut baris pertama dari jalur normal, maksimum absolut seluruh baris utama, baris pelanggaran pertama beserta semua alasan, gap maksimum, waktu selesai APPEND dan margin kedua jam. Ukur T0 → boot → start → 37/35 → RECHECK → selesai. Bedakan waktu tunggu sumber dari galat sesudah valid.
- **Diagnostik** — offset awal sebelum sync bila teramati, seluruh lintasan per referensi, waktu pengamatan pertama dalam batas dengan sync sah, pasangan dua observasi terjadwal berturut-turut dalam batas, pelanggaran berikut, overshoot (puncak absolut sisi berlawanan), pergantian sumber, RTT dan step. Laporkan interval antara pengamatan yang mengapit perubahan. Laporkan tidak teramati bila data tidak cukup. Jangan menginterpolasi. Jika belum pulih sampai D, catat demikian. LI 3 sebelum siap tetap tercatat, terpisah dari hilangnya sync setelah siap.
- **Bandingkan semua run** dalam urutan rencana. Tampilkan hasil individual, jumlah gagal/total dan nilai terburuk per kondisi. Untuk hipotesis seed, cari penyusutan galat **sebelum** data valid. Kandidat U sudah gugur dan tidak dibandingkan. Bila A tidak mereproduksi masalah, X mulai dengan jam yang jauh lebih baik tanpa sebab yang diprediksi, atau kondisi berubah bersamaan, simpulkan efek belum terisolasi. Jangan tambah run sampai hijau. Dua pengulangan hanya penyaringan risiko.

### D. Acceptance dan keputusan berhenti

| Keputusan | Syarat |
|---|---|
| Run gagal | Satu baris utama gagal, termasuk yang pertama walau pulih kemudian. Juga gagal jika step tak diharapkan, jam mundur, sync hilang setelah siap, reboot salah/ganda, sumber tidak sah, timeout atau tulisan terlambat. Pertahankan semua pelanggaran. |
| HOLD bukti | Slot tak terjelaskan, hash/prefiks berubah, status efektif tidak pasti, log inti hilang, alat tidak identik, duplikasi proses atau intervensi. Jangan menyebutnya lulus. Timeout cek silang dilaporkan tersendiri, tidak mengisi offset utama. |
| Kandidat layak diajukan untuk uji native | Kedua X memenuhi seluruh syarat teknis di bawah, kontrol lengkap, efek yang diprediksi teramati, tidak ada regresi/ketidakpastian material dan rollback terverifikasi. Kegagalan offset A adalah data pembanding. |
| Layak meminta izin formal | Uji pendek native memenuhi syarat yang sama pada konfigurasi final, review IQA menerima bukti, tidak ada perubahan lanjutan yang memutus kesetaraan, semua prasyarat §6 lengkap. Ini belum PASS V1b. |

Kegagalan terukur tetap GAGAL sekalipun bukti lain kurang. Catat juga HOLD untuk keputusan lanjutan. Tanpa pelanggaran terukur, bukti tidak lengkap tetap HOLD. Hanya run lengkap yang memenuhi semua syarat dapat dinyatakan lulus uji pendek. `first_in_limit`, slot +480 dan cek silang tidak mengubah keputusan primer.

**Syarat teknis untuk setiap run kandidat**

- CSV utama lengkap, header persis `utc,boot_utc,source,synced,offset_s`, terminator LF/CRLF dan lima field per record sesuai kontrak [#195][run195]. UTC eksplisit naik ketat, tidak di masa depan, setiap gap **(0,600] s**. Tepat satu transisi untuk uji ini, `T0 < Event12 ≤ baris pertama pascaboot`. Boot sah tidak melewati sampel. Baca Event 12 System secara independen dan cocokkan BOOT_CONFIRM. Dua nilai boot yang di-cache tidak cukup.
- Target positif berhingga, peer di daftar sah, `synced=True`, offset terukur berhingga dan `abs(offset_s) < min(0.1, Time.TargetOffsetS)` **pada setiap baris**. ±100 ms gagal pada target 100 ms. Jangan membulatkan untuk meluluskan. Bandingkan log presisi penuh dengan CSV enam desimal, eskalasikan selisih keputusan. Satu offset tinggi di RECHECK tidak boleh hilang karena jalur error berikutnya.
- Satu START dan satu APPEND cocok, tanpa FAIL. Stempel sampel dan waktu **selesai** append ≤ D, urutan `Event12 ≤ START ≤ stamp ≤ selesai`. Awal stopwatch di proses pascaboot, `budget_ticks = (D − START).Ticks` dalam rentang 0 sampai 6.000.000.000, `0 ≤ elapsed_ticks ≤ budget_ticks` dari stopwatch asal (TimeSpan 100 ns). Jangan mulai ulang anggaran saat siap. Tepat 600 s diterima jika semua syarat lain terpenuhi. Lebih satu tick gagal. Jangan menciptakan log B22c yang tidak ada.
- Tanpa resync manual, perubahan waktu, konfigurasi di tengah run atau pengulangan task. Tepat satu pasangan proses dengan path, PID dan CommandLine benar. Simpan XML, riwayat, exit, kedua CSV, prefiks pra-boot, jalan.log, reboot.log, lanjut.log lengkap (CHECK/RECHECK, percobaan, BOOT_CONFIRM, APPEND/FAIL), errors.log jika ada, konfigurasi, event dan pernyataan operator. Salin utuh, bandingkan hash sumber/salinan pada batas konsisten dan verifikasi manifes SHA256 terpisah. Pertahankan asli privat.

## 6. Rollback dan keputusan owner

### Abort dan pengamanan bukti

- **Sebelum reboot** — bila izin, isolasi, akses pemulihan, identitas, baseline atau syarat pra-boot gagal, jangan pasang pemicu. Bila sudah terpasang, batalkan hanya pemicu uji yang cocok sesuai mandat dan verifikasi tidak ada eksekusi tertunda. Bila statusnya tidak pasti, segera eskalasikan ke operator dan penyedia. Jangan kirim reboot kedua.
- **Sesudah pemicu** — pada konflik proses, intervensi, step tak terduga, jam mundur, hilang akses atau risiko terhadap host, hentikan tindakan lanjutan. Utamakan pemulihan aman melalui jalur berizin. Simpan bukti yang aman diambil, tandai slot tersisa belum dijalankan. Jangan menghentikan seri aktif atau mengubah data.
- **Pelanggaran pengukuran tanpa bahaya** — kunci hasil gagal dan biarkan observasi terjadwal selesai sampai batas tetap bila aman. Jangan mengejar sampel pengganti. Offset tinggi pada kontrol A sesudah reboot boleh menjadi pembanding sesuai praregistrasi. Kegagalan X menutup jalur ke native atau seri formal. Hentikan run berikut jika keselamatan atau integritas bukti diragukan. Laporkan alasan, UTC, status pemicu dan sisa run kepada IQA serta owner.

### Pemulihan kondisi asal

Rollback berlaku setelah perubahan, termasuk jika batal sebelum reboot atau uji berhasil. Pulihkan A sebelum A2 dan setelah uji native kecuali ada persetujuan tertulis untuk mempertahankan X. Catat siapa yang melakukan dan memeriksa pemulihan, waktu, selisih sebelum/sesudah dan bukti pemeriksaan. Jika pemulihan belum dapat dibuktikan, tetap HOLD dan eskalasikan tanpa mencoba delta lain.

**Rollback hanya untuk eksperimen yang kelak diizinkan.** Sebelum perubahan, simpan kondisi A per kunci (ada/tidak, tipe, nilai, sumber policy/lokal), status layanan, task/XML, config, hash dan prosedur pemulihan penyedia. Setelah bukti diamankan dan penutupan berizin, akhiri hanya proses dan tugas uji yang identitasnya cocok. Kembalikan satu delta lewat pengelola asal. Kandidat U gugur sejak 22 Des, jadi tidak ada nilai `UpdateInterval` yang diusulkan atau perlu dipulihkan. Jangan impor seluruh hive atau menulis di atas GPO. Pengaktifan kembali setting, restart layanan atau reboot pemulihan perlu cakupan izin tersendiri. Tanpa resync. Ulangi pemeriksaan §3, cocokkan A, sumber, layanan, tugas dan sinkronisasi otomatis. Bila tidak cocok, isolasi eksperimen dan HOLD. Jangan memutar balik jam, snapshot atau bukti. Perubahan node/host menuntut keputusan kesetaraan baru.

| Urutan keputusan tertulis | Cakupan yang perlu ditetapkan |
|---|---|
| 1. Owner, operator dan penyedia | Izin baca §3, batas waktu log dan kanal privat. Konfirmasi kebijakan provider, RTC/guest agent dan apakah eksperimen didukung. Tanpa izin mengubah VPS. |
| 2. Owner dan IQA | Terima atau tolak hipotesis dan desain A/X, kesetaraan replika, satu delta persis, probe dan beban, empat jendela lab, biaya, penghentian dan rollback. Belum ada izin native. |
| 3. IQA teknis sebelum memakai wrapper | Pastikan SHA alat yang diterima tersedia termasuk #195. Uji wrapper Transisi sebenarnya secara terisolasi pada Windows PowerShell 5.1, guard sebelum satu-satunya OK, exception/exit nonzero dan tanpa OK pada replay B22c, CSV rusak, waktu lewat, Event 12 salah, proses parsial/ganda. Verifikasi start serentak paling banyak satu pasangan. Ikuti matriks [IQA][iqa] seluruhnya. |
| 4. Owner dan IQA, sesudah Tutup B22c yang sah | Putuskan kelayakan replika, izin perubahan native jika perlu, satu jendela uji pendek VPS tersendiri, alat dan bukti terisolasi, akses pemulihan, rollback atau retensi kandidat. Tanpa mandat eksplisit, tetap HOLD. |
| 5. Owner dan IQA, sesudah hasil native | Putuskan metode dan SHA formal, kesetaraan konfigurasi yang dibekukan, izin seri, jendela satu reboot formal, Salin/Nilai beserta cakupan dry-run/V2, serta penutupan terpisah. |

**Seri formal tetap baru dan utuh.** Worktree bersih SHA merge yang diterima, K2 tidak berubah, config seri hanya membedakan Paths.Evidence dari baseline yang disahkan. Ikuti [checklist][accept], [prosedur penilaian][assessment] dan runbook yang telah disetujui. Cadence 300 s, durasi proses rencana 30 jam, satu reboot terjadwal 1–3 jam setelah mulai **di dalam** seri, seluruh syarat teknis, rentang baris terakhir dikurangi pertama ≥24 jam, pernyataan tanpa resync, paket/hash serta disposisi independen. Uji pendek tidak menggantikan reboot ini. Jangan mengambil baris pertama yang lolos, memangkas, menggabungkan, mengulang Nilai atau mengubah populasi V1b. S15, V0a dan L8 HOLD. Pilot, backtest historis dan trading NO-GO.

[main]: https://github.com/2013tib-droid/Xauusd/tree/c38987a924d47a49767680955c6d363450af2df4
[pr194]: https://github.com/2013tib-droid/Xauusd/pull/194
[pr195]: https://github.com/2013tib-droid/Xauusd/pull/195
[handoff]: https://github.com/2013tib-droid/Xauusd/pull/196
[early]: https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7908289861
[native]: https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7911204359
[directive]: https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7911778195
[final]: https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7912401548
[iqa]: https://github.com/2013tib-droid/Xauusd/pull/195#issuecomment-7912436842
[revision]: https://github.com/2013tib-droid/Xauusd/pull/195#issuecomment-7912759716
[rereview]: https://github.com/2013tib-droid/Xauusd/pull/195#issuecomment-6450811696
[arch]: https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/how-the-windows-time-service-works
[tools]: https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/windows-time-service-tools-and-settings
[accuracy]: https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/configuring-systems-for-high-accuracy
[improvements]: https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/windows-server-2016-improvements
[events]: https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/windows-time-for-traceability
[support]: https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/support-boundary-high-accuracy-time
[special]: https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/w32time-sync-specialpollinterval-ignored
[clock]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/deployment/vps/scripts/QuantLabVps.psm1#L285-L330
[inventory]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/reports/vps_deploy_20261218/inventaris.txt
[s07]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/deployment/vps/scripts/Deploy-QuantLabVps.ps1#L110-L116
[apply]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/reports/fase6_20261219/bukti/apply-20261219/apply-s01-s13-20261219-155802.txt#L20-L22
[config]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/reports/fase6_20261219/bukti/vps.config.b22.psd1
[policy]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/reports/DELIVERY_VPS_DEPLOY_20261218.md#L183-L193
[oldpoll]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/reports/vps_deploy_20261218/ronde3/clk01a-cek-silang-independen.txt#L46-L55
[legacy]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/tools/owner/diagnosa_jam_boot.ps1
[measure]: https://github.com/2013tib-droid/Xauusd/blob/c38987a924d47a49767680955c6d363450af2df4/deployment/vps/scripts/Measure-QuantLabClock.ps1
[run195]: https://github.com/2013tib-droid/Xauusd/blob/c38987a924d47a49767680955c6d363450af2df4/reports/fase6_20261219/RUNBOOK_B22D.md
[accept]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/deployment/vps/docs/ACCEPTANCE_CHECKLIST.md
[assessment]: https://github.com/2013tib-droid/Xauusd/blob/a015f6ba2eb9bf004b0f4622e0ad4f493d58d5c7/reports/fase6_20261219/PERSIAPAN_PENILAIAN_B22.md
