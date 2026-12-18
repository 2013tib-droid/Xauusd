# VPS deployment & native delivery · 18 Desember 2026 (log v1.94, ronde 4 v1.96)

Sesi Claude Code di VPS baru (Windows Server 2022, region Singapura), dijalankan dari RDP owner. Basis main
`29c9f44cb7e5fa8604068a93051045bdbaef1e39` (#141). PR terbuka saat mulai: #142 (`87daeeb`, pre-VPS acceptance
delta, belum merged, sebagian CI masih berjalan). Branch ini tidak menyentuh berkas #142.

**Ringkasnya: VPS ini tidak memenuhi kelas minimum K1** (runbook §0–1: ≥ 4 vCPU *non-burstable*, volume data
D: ≥ 100 GiB). Dry-run deploy resmi menolak di S02 dan S03, sehingga stop-rule H1.5 berlaku: `-Apply` tidak
dijalankan. Pengukuran diagnostik juga menemukan jeda CPU 218–331 ms yang tidak terlihat dari guest (VPS-L8-01),
lebih panjang dari deadline recovery 150 ms. Tidak ada ambang yang diubah. Tidak ada blocker tertutup.

Tanpa: historical backtest, holdout, pilot, order demo/live, collector, OAuth/Drive, transfer data, perubahan
firewall/RDP/kredensial/KMS, restart, atau `w32tm /resync`.

## 1. Infrastruktur dan bootstrap (VPS-01)

| Butir | Hasil |
|---|---|
| OS | Windows Server 2022 Datacenter build 20348 (S01 SESUAI) |
| CPU | Intel Xeon E5-26xx v4, **2 CPU logis**, shared, guest KVM (Red Hat VirtIO) |
| RAM | 8,0 GiB; bebas 3,3–3,6 GiB dengan VS Code (±2,0 GB), Edge (±1,0 GB) dan agen terbuka |
| Disk | satu disk VirtIO 80 GB; C: bebas 49,9–50,7 GiB; **D: adalah CD-ROM**, tidak ada volume data |
| Zona waktu | China Standard Time (UTC+8). Runbook §2 menyarankan UTC; **tidak diubah** (keputusan owner) |
| Defender | real-time protection aktif, signature 18 Des |
| RDP NLA | aktif (S09 SESUAI) |
| Firewall Windows | **OFF di ketiga profil** (VPS-SEC-01); tidak diubah agar tidak memutus RDP |
| Windows Update | 3 tertunda (KB890830, KB5139776, KB5143584), reboot pending False; tidak dipasang (butuh reboot, jendela Sabtu) |
| Agen penyedia | BaradAgentSvc dan StargateSvc berjalan, cloudbase-init berhenti (image Tencent Cloud) |

Perangkat lunak yang dipasang, semuanya dari sumber resmi:

| Paket | Versi | Verifikasi |
|---|---|---|
| Git for Windows | 2.56.1.windows.2 | SHA-256 = digest rilis GitHub, Authenticode Valid; `core.autocrlf=false` system + global (WIN-PIN-01) |
| Python (sistem) | 3.12.10 AMD64, python.org | Authenticode Valid (Python Software Foundation). **Bukan** S10; S10 (NuGet PSF ke `C:\QuantLab\python`) belum diterapkan |
| GitHub CLI | 2.108.0 | SHA-256 = digest rilis, Authenticode Valid; login menunggu owner (device flow) |

## 2. Deployment QuantLab (VPS-02)

- Clone kerja `C:\QuantLab\dev`; bootstrap runbook §3 `C:\QuantLab\bootstrap` (`clone --no-checkout`,
  `checkout --detach 29c9f44`), lock tanpa CRLF.
- Config `C:\QuantLab\config\vps.config.psd1` dari template; `Candidate.Sha = 29c9f44…` **hanya untuk dry-run
  diagnostik**, bukan keputusan K2. Collector/MT5 AutoStart tetap `$false`.
- Dry-run `Deploy-QuantLabVps.ps1` (tanpa perubahan): **sesuai 7, rencana 21, gagal 3, exit 1**
  ([dryrun.txt](vps_deploy_20261218/dryrun.txt)).

| Langkah | Hasil |
|---|---|
| S02 | **GAGAL**: 2 CPU logis (min 4); RAM 8,0 GiB (min 7,5) |
| S03 | **GAGAL**: C: 50,4 GiB (min 40) sesuai; volume data D: 0 GiB (min 100, NTFS) |
| S07b | RENCANA, tetapi lihat VPS-CLK-01: NTP diatur kebijakan lokal image penyedia |
| S14 | GAGAL (diharapkan): MT5 belum dipasang |

- Venv diagnostik `C:\QuantLab\diag\venv-29c9f44cb7e5` dari lock `--require-hashes --no-deps`: 44/44 paket,
  `pip check` bersih, 3.12.10 AMD64. Tidak ada paket di luar lock. Ini bukan S13.
- Smoke native di VPS: `deployment/vps/tests` + `tools/owner/tests` pada `29c9f44`: **92 passed, 0 failed**,
  `git status` bersih ([ringkas](vps_deploy_20261218/smoke-ringkas.txt)).
- Kandidat: K2 di [HARI_PERTAMA_VPS](https://github.com/2013tib-droid/Xauusd/blob/claude/pre-vps-acceptance-delta/deployment/vps/docs/HARI_PERTAMA_VPS.md)
  (#142) adalah SHA merge #142. #142 belum merged dan tinjauan independennya masih terbuka.

## 3. B22 dan L8 (VPS-04)

### B22: NOT RUN (formal); diagnostik sangat baik, tetapi ada ketidakcocokan konfigurasi

- `w32tm /stripchart` 5 sampel: time.windows.com +0,000006…+0,000321 s; tencentyun +0,0008 s maks;
  pool.ntp.org −0,0034…−0,0041 s (2/5 timeout `0x800705B4`). Header Date Google selisih 0,1–0,3 s (resolusi 1 s).
- `Measure-QuantLabClock.ps1` 4 sampel 60 s: offset 0,000072–0,000258 s, sumber `time5.tencentyun.com`,
  **`synced=False`** ([CSV](vps_deploy_20261218/clock-series-diag.csv)).
- **VPS-CLK-01 (MEDIUM, baru).** NTP diatur kebijakan lokal `HKLM\SOFTWARE\Policies\Microsoft\W32Time`
  (tencentyun ×5, SpecialPollInterval 300; mesin bukan anggota domain). `Get-QlClockStatus` menganggap tersinkron
  hanya bila sumber ada di `Time.NtpServers` (time.windows.com/pool.ntp.org). S07b menulis kunci non-kebijakan,
  sehingga kebijakan tetap menang dan seri V1b akan `synced=False` sepanjang 24 jam walau offset < 1 ms.
  Pilihan (keputusan owner, ambang 0,1 s tidak berubah): (a) `Time.NtpServers` diisi server penyedia dan offset
  tetap dicek silang ke time.windows.com; (b) hapus kebijakan penyedia agar S07b berlaku (perubahan sistem,
  cadangan registry wajib). Seri 24 jam resmi belum dimulai: deploy berhenti di S02/S03 dan V1b butuh reboot
  yang memerlukan izin owner.

### L8: NOT RUN; karakterisasi CPU menemukan jeda hypervisor (VPS-L8-01)

L8/DC-IQA-01 resmi tidak dijalankan: (1) S02 gagal, (2) PF-02 melarang agen/IDE di host saat L8, padahal sesi
ini adalah agen, (3) K4/K5 belum ada, (4) B22/V1b harus lebih dulu. Preflight resmi (read-only) **0 GAGAL**
sebagai diagnosis: RAM 3,35 GiB, C: 49,9 GiB, CPU 16%, gate charger lulus di VM (DEP-C-01 tidak muncul), W32Time
NTP, UDP 123 terjangkau ([preflight](vps_deploy_20261218/preflight-diag.txt)).

Probe busy-loop satu thread (bukan L8, bukan gate):

| Probe | Durasi | Celah > 150 ms | Maks | Catatan |
|---|---|---|---|---|
| prioritas Normal | 180 s | **11** (3,7/menit) | 245,7 ms | pola 218–246 ms lalu 50–100 ms |
| prioritas **High** | 180 s | **10** (3,3/menit) | **331,3 ms** | pasangan berulang ±8,3 s |
| High + counter DPC/interrupt | 90 s | 5 | 235,8 ms | % DPC rata 0,06 (maks 0,8), % interrupt rata 0,03 (maks 0,8) |
| `sleep(1 ms)` 3.000× | ±70 s | 1 | 220,2 ms | CPU rata 28,8%, antrean maks 8 |

Proses Normal di guest (VS Code, Edge) tidak dapat mendahului thread High, dan jeda 230 ms di kernel akan
terlihat ≥ 10% DPC pada sampel 1 detik. Maka jeda tidak berasal dari guest: konsisten dengan steal/kuota CPU
hypervisor pada vCPU shared. **Batasan:** IDE, peramban dan agen terbuka selama probe dan bisa ikut menghabiskan
kuota host. Ukuran bersih (semua ditutup) diperlukan sebelum kesimpulan final. Alatnya ditambahkan di PR ini:
`tools/owner/probe_jeda_cpu.py` (7 tes sintetis).

Implikasi (tanpa mengubah gate): DC-IQA-01 30× ≈ 15 menit; dengan 3–4 jeda > 150 ms per menit, 0/30 sangat
tidak mungkin di kelas ini. Ini bukti teknis, bukan hasil L8. Rekomendasi upgrade di §8 bergantung pada
konfirmasi ukuran bersih.

## 4. MT5 dan Drive (VPS-03, VPS-05)

- **MT5: BLOCKED.** Unduhan otomatis dari xm.com ditolak (HTTP 403); tidak dicoba diakali. Runbook §6 memasang
  MT5 sebagai user `quantlab` (S04), dan S04 tertahan stop-rule S02/S03. Konektivitas broker, metadata kontrak,
  latency, spread observasional, dan `GOLDmicro`: NOT RUN. Catatan: config memakai `GOLD`; bukti v1.74/v1.49
  mencatat `GOLDmicro` tidak ada di demo `XMGlobal-MT5 2`, jadi perlu diverifikasi ulang saat login.
- **Drive: NOT RUN.** OAuth VPS memerlukan K6 dan login/consent owner; HARI_PERTAMA tidak menjadwalkannya di
  hari pertama. B4/OA-NAT-03 tetap ACCEPTED WITH LIMITATIONS (sintetis 15 Des), N-C9 tetap terbatas fixture
  sintetis (v1.88). Tidak ada pengujian ulang, tidak ada penghapusan sumber.

## 5. Sumber daya dan operasional (VPS-07)

| Ukuran | Nilai |
|---|---|
| CPU | rata 16–30% dengan IDE+peramban+agen; puncak 77%; antrean maks 8 pada 2 vCPU |
| RAM | 3,3–3,6 GiB bebas dari 8; VS Code ±2,0 GB dan Edge ±1,0 GB adalah konsumen terbesar |
| Disk | C: terpakai 29,2 GB, bebas ±50 GB. Model staging 30 hari 93,7 GiB (runbook §10) **tidak muat** |
| Jaringan | HTTPS ke github.com, python.org, xm.com terjangkau; UDP 123 terjangkau |

Kecukupan: 8 GB RAM memadai untuk MT5 + collector bila IDE ditutup. 2 vCPU shared dan disk 80 GB tidak
memenuhi runbook. Prosedur disconnect RDP tanpa menghentikan aplikasi sudah ada di runbook §8.2 (tutup jendela
RDP/disconnect, **jangan sign out**). Rotasi log (`LogRotate`) dan monitoring (`Health`) tersedia di S15 tetapi
belum diterapkan. Tidak ada tugas terjadwal atau layanan QuantLab yang dibuat.

## 6. Status blocker dan progres

Tidak ada blocker tertutup. B22 NOT RUN di VPS (laptop FAIL tetap arsip). L8 NOT RUN (run terakhir FAIL 3/30).
B8/B13 PIA. B7 NOT ESTABLISHED. V0–V8: V0a gagal S02/S03, lainnya belum dijalankan.

| Progres | Status |
|---|---|
| 6 | 14/17, terbuka |
| 7 | 15/22 PASS; VPS menambah bukti diagnostik, tidak ada baris baru lulus |
| 8 | NO-GO: izin, L8, B8/B13, B22 belum terpenuhi; host kini juga gagal K1/S02/S03 |
| 9 | 0/16 VERIFIED |
| 10 | 0/11 READY |

Temuan baru: **VPS-K1-01** HIGH (instans di bawah kelas K1: S02/S03 GAGAL), **VPS-L8-01** HIGH (jeda CPU
hypervisor 218–331 ms, diagnostik), **VPS-CLK-01** MEDIUM (kebijakan NTP penyedia vs `Time.NtpServers`),
**VPS-SEC-01** MEDIUM (firewall Windows OFF di semua profil).

## 7. Tindakan owner (dikelompokkan)

1. **Login GitHub** di VPS (device flow `gh auth login`) agar branch ini bisa di-push dan PR dibuat.
2. **Ukur bersih VPS-L8-01** (±6 menit). Tutup VS Code, Claude, Edge, lalu di PowerShell:
   `C:\QuantLab\diag\venv-29c9f44cb7e5\Scripts\python.exe C:\QuantLab\dev\tools\owner\probe_jeda_cpu.py --detik 300 --prioritas-tinggi --json C:\QuantLab\evidence\probe-bersih.json`
3. **Keputusan K1-R** sesudah butir 2: upgrade/ganti ke ≥ 4 vCPU non-burstable + volume data ≥ 100 GiB, atau
   pertahankan VPS ini hanya untuk pekerjaan non-L8. Gate S02/S03 tidak dilonggarkan.
4. **VPS-SEC-01**: aktifkan firewall Windows dengan aturan RDP yang tetap mengizinkan akses owner, dan batasi
   RDP 3389 di firewall penyedia ke IP owner. Dikerjakan bersama owner agar tidak lockout.
5. **VPS-CLK-01**: pilih (a) atau (b) di §3.
6. Izin: zona waktu UTC (runbook §2), pemasangan 3 update + reboot pada jendela perawatan.
7. K2/K4: tinjauan independen dan merge #142, lalu patok SHA kandidat.
8. MT5: unduh installer dari xm.com lewat peramban sesudah K1-R; tanda tangan MetaQuotes diverifikasi agen.

## 8. Rencana berikutnya

1. Hasil ukur bersih → jika jeda > 150 ms tetap muncul, rekomendasikan upgrade dengan bukti ini; jika hilang,
   lanjut deploy hanya bila K1 dipenuhi atau diputuskan owner sesuai runbook.
2. Sesudah host memenuhi K1: dry-run → `-Apply` S01–S13 (dengan SHA kandidat K2) → MT5 → S14/S15 → seri jam
   26 jam dengan satu reboot (V1b) → V0–V2 → L8 resmi dengan K5 (tanpa agen) → `nilai_bukti_l8.py` → IQA.
3. V5 Drive (K6), V7 probe MT5 read-only dan V8 sesuai izin masing-masing.

## 9. Ronde 2 — keputusan owner 18 Des (siang)

Owner menyetujui: PR dari branch ini, aktivasi firewall dengan perlindungan lockout, UTC + Windows Update +
reboot terkontrol pada Sabtu, dan menolak upgrade VPS sebelum ukur bersih. Gate S02/S03 dan ambang L8 tetap.

### 9.1 VPS-SEC-01: firewall aktif (menunggu konfirmasi RDP baru)

- Cadangan `netsh advfirewall export` + `rollback.ps1` di `C:\QuantLab\state\firewall\` (di luar repo).
- Pengaman lockout: tugas SYSTEM sekali jalan `\QuantLab\FirewallDeadman` mematikan firewall 20 menit sesudah
  aktivasi, kecuali dibatalkan sesudah owner berhasil membuka koneksi RDP **baru**.
- Diterapkan: ketiga profil `Enabled`, inbound Block kecuali aturan allow, outbound Allow, log paket diblokir.
  Aturan bawaan RDP (TCP/UDP 3389, Any) tetap aktif; sesi RDP berjalan tidak putus; HTTPS dan NTP tetap
  terjangkau. Port yang kini tertutup dari publik: 445, 135, 139; WinRM 5985 hanya subnet lokal.
- RDP **tidak** dibatasi ke IP owner: jalur alternatif (konsol penyedia) belum diverifikasi.
  [Bukti](vps_deploy_20261218/firewall-sebelum-sesudah.txt).

### 9.2 VPS-CLK-01: config server penyedia valid tanpa menyentuh kebijakan

Salinan config diagnostik dengan `Time.NtpServers` = string kebijakan penyedia persis (tencentyun ×5, `0x1`) dan
`SpecialPollInterval = 300` (nilai kebijakan):

- S07/S07b dry-run **SESUAI**, sehingga S07b tidak menulis apa pun dan kebijakan penyedia tetap.
- `Measure-QuantLabClock` 3 sampel: `synced=True` (dibaca dari `w32tm`, sumber `time4.tencentyun.com`),
  offset 0,000050–0,000655 s ([CSV](vps_deploy_20261218/clock-series-diag.csv) asli tetap `False`;
  [CSV config penyedia](vps_deploy_20261218/clk01-config-penyedia.csv)).
- Sesuai runbook: template menandai NtpServers/SpecialPollInterval sebagai default usulan yang boleh diubah
  owner (bukan nilai "terverifikasi"); ambang 0,1 s dan logika V1b tidak berubah.
- **Batasan:** offset skrip diukur ke peer pertama (server penyedia, link-local), bukan referensi independen.
  Usul: lampirkan cek silang `w32tm /stripchart` ke time.windows.com di awal, tengah dan akhir seri sebagai
  bukti tambahan untuk IQA (pagi ini +0,000006…+0,000549 s). Penerapan ke config produksi menunggu
  konfirmasi owner atas opsi (a).

### 9.3 Dasar syarat 4 vCPU non-burstable (tanpa mengubah gate)

| Komponen | Dasar | Sifat |
|---|---|---|
| non-burstable / bukan shared | DC-IQA-01 gagal 10/10 saat CPU penuh (v1.49), 3/30 idle dengan peramban (v1.79); VPS-L8-01 hari ini: jeda hypervisor 218–331 ms > 150 ms pada vCPU shared | **terbukti teknis** (mekanisme kontensi/jeda) |
| angka 4 vCPU | DELIVERY_C §2: "vCPU cloud = hyperthread: 4 vCPU ≈ 2 core fisik (estimasi risiko)"; v1.74/v1.75: ruang untuk L8 + pytest + collector; burner L1/L2 = CPU logis/2 dan −1 | **kebijakan konservatif**: tidak ada uji yang menunjukkan 2 vCPU dedicated gagal |
| 8 GB | Windows Server ±2,5–3,5 GB, puncak transformasi tick 1,5 GiB RSS, suite | estimasi terukur sebagian (v1.75) |

Kesimpulan: gate S02 menggabungkan syarat teknis yang terbukti (tidak shared) dengan margin kebijakan (angka 4).
Mengubah angka 4 memerlukan bukti native di host dedicated 2 vCPU dan keputusan owner; tidak dilakukan.

### 9.4 Alternatif storage

| Opsi | Memenuhi S03? | Catatan |
|---|---|---|
| Disk data tambahan ≥ 100 GiB NTFS sebagai D: | **ya**, langsung | satu-satunya opsi yang lolos gate tanpa perubahan arsitektur. Harga Helipod belum diketahui (perlu dicek di panel); pembanding pasar Indonesia ±Rp1.500/GB/bulan → 100 GB ≈ Rp150.000/bulan |
| Data di C: (80 GB) | tidak | C: bebas ±50 GiB, gate sistem ≥ 40 GiB; staging 30 hari 93,7 GiB tidak muat |
| Google Drive sebagai pengganti staging | tidak | journal collector ditulis lokal dulu; eviction sumber lokal butuh B7 ESTABLISHED + izin eviction (N-C9 hanya fixture sintetis). Drive tetap storage utama untuk arsip/backup sesudah settle, bukan staging |
| Anggaran staging lebih kecil + Drive | belum | perubahan arsitektur `JournalBudgetMiB`/retensi perlu desain, IQA dan acceptance resmi; bukan sekarang |

### 9.5 Tinjauan PR #142 (bukan approval)

Sesi ini bukan penulis #142. Tes delta #142 dijalankan **native di VPS** pada head `87daeeb`:
174 passed, 5 skipped + 2 xfailed (7 kasus terdokumentasi: W-NAT-07 ×2, karakterisasi R3 ×5), worktree bersih
([ringkas](vps_deploy_20261218/pr142-native-ringkas.txt)). CI GitHub: 27 sukses, 3 skip, 1 job
`lain (windows-latest)` masih berjalan saat pemeriksaan; belum ada review. Ini bukti pendukung untuk reviewer
independen; K4 dan merge tetap keputusan owner. SHA kandidat (K2) baru dipatok sesudah merge #142.

### 9.6 Disiapkan untuk owner (di luar repo, `C:\QuantLab\tools\`)

- `UKUR CPU BERSIH.cmd` di desktop → `Ukur-CpuBersih.ps1`: menolak jalan bila Claude/VS Code/peramban/MT5/
  python terbuka, tunggu 30 dtk, probe 300 dtk prioritas High + counter CPU/DPC/interrupt, SHA256SUMS.
- `Pemeliharaan-Sabtu.ps1 -Tahap Sebelum|Reboot|Sesudah`: catat kondisi, `tzutil /s UTC`, pasang update tanpa
  reboot otomatis, reboot 60 dtk yang bisa dibatalkan, catat sesudah. Zona waktu tidak diubah hari ini karena
  pemicu pengaman firewall memakai jam lokal.

## Bukti

Folder [`vps_deploy_20261218/`](vps_deploy_20261218/) (sudah disanitasi: tanpa IP publik VPS, nama host, kredensial
atau token) dengan [SHA256SUMS](vps_deploy_20261218/SHA256SUMS.txt): dry-run, preflight, jam, probe penjadwalan,
counter DPC/CPU, ringkasan smoke, inventaris.

## 10. Ronde 3 — kualifikasi sumber daya final (18 Des, sore; log v1.94)

Fokus: menutup blocker dan delivery, bukan audit baru. Tanpa historical backtest, holdout, pilot, collector,
order, OAuth/transfer, upgrade/pembelian, perubahan gate atau ambang. Bukti: [`ronde3/`](vps_deploy_20261218/ronde3/).

### 10.1 VPS-SEC-01: firewall diaktifkan ulang dengan rollback otomatis

Pengaman ronde 2 bekerja sesuai rancangan: firewall aktif 12:19:48, owner disconnect 12:38:19, dead-man mematikan
ketiga profil 12:39:47 (event 2003), dan reconnect owner berikutnya (13:03, 13:07) terjadi saat firewall **OFF**.
Jadi ronde 2 tidak menghasilkan bukti RDP lewat firewall.

Ronde 3 ([`Aktifkan-Firewall.ps1`](vps_deploy_20261218/ronde3/Aktifkan-Firewall.ps1)): cadangan `netsh export` +
`rollback.ps1` baru di `C:\QuantLab\state\firewall\` (di luar repo), prasyarat aturan RDP bawaan TCP/UDP 3389
aktif, dead-man SYSTEM **30 menit** dipasang *sebelum* aktivasi (20 menit terbukti terlalu pendek), lalu ketiga
profil Enabled, inbound Block kecuali allow, outbound Allow, log paket diblokir. Aktif 13:10:09; HTTPS dan NTP
tetap terjangkau. [`Pantau-RdpFirewall.ps1`](vps_deploy_20261218/ronde3/Pantau-RdpFirewall.ps1) membatalkan
dead-man hanya bila event 1149 (autentikasi jaringan RDP) dan 21/25 (logon/reconnect) muncul sesudah aktivasi
**dan** ketiga profil masih Enabled pada saat itu.

**Hasil: TIDAK TERVERIFIKASI.** Tidak ada koneksi RDP baru selama 29 menit (pemantau 13:39:15, [bukti](vps_deploy_20261218/ronde3/firewall-verifikasi-rdp.txt)); dead-man berjalan 13:40 (exit 0) dan ketiga profil kembali OFF. Rollback otomatis terbukti dua kali; RDP lewat firewall belum terbukti. **VPS-SEC-01 tetap MEDIUM terbuka.** Ulangi dengan skrip yang sama saat owner siap disconnect/reconnect dalam jendela 30 menit.

RDP belum dibatasi ke IP owner (jalur konsol penyedia belum diverifikasi; IP owner dinamis).

### 10.2 VPS-CLK-01 opsi A diterapkan (keputusan owner)

- Config produksi `C:\QuantLab\config\vps.config.psd1` (cadangan di `state\`): `Time.NtpServers` = string
  kebijakan penyedia persis (tencentyun ×5, `0x1`), `SpecialPollInterval` 300. Kebijakan
  `HKLM\SOFTWARE\Policies\Microsoft\W32Time` **tidak disentuh**; ambang 0,1 s dan logika V1b tidak berubah.
- Dry-run resmi pada config produksi: **S07 dan S07b SESUAI** (S07b tidak menulis apa pun). Gagal tetap 3:
  S02, S03, S14 ([dry-run](vps_deploy_20261218/ronde3/dryrun-config-produksi-opsiA.txt)). Catatan: S11 sempat
  GAGAL karena PATH proses VS Code belum memuat Git; dengan PATH mesin, S11 SESUAI (2.56.1), bukan regresi.
- `Measure-QuantLabClock` 6 sampel/60 s (config salinan yang hanya beda folder bukti, agar seri V1b resmi tetap
  bersih): **6/6 `synced=True`**, offset −0,000036…+0,000444 s ([CSV](vps_deploy_20261218/ronde3/clk01a-seri-6menit.csv)).
- **Cek silang independen** (`w32tm /stripchart`, 5 sampel tiap server, 13:12):

| Server | Offset (s) | Catatan |
|---|---|---|
| time.windows.com | +0,000173…+0,000336 | |
| time.google.com | −0,000455…−0,000119 | |
| time.cloudflare.com | −0,000366…−0,000148 | |
| pool.ntp.org | −0,000600…−0,000566 | |
| time.nist.gov | −0,005588…−0,005082 | jalur AS panjang, asimetri rute |

Maksimum |offset| 0,0056 s = 5,6 % ambang 0,1 s. [Bukti](vps_deploy_20261218/ronde3/clk01a-cek-silang-independen.txt).
**B22 tetap NOT RUN formal**: syarat V1b adalah seri ≥ 24 jam dengan reboot di host yang sudah di-deploy; ini
bukti konfigurasi dan diagnostik, bukan penutupan.

### 10.3 Ukur CPU bersih (VPS-L8-01): belum ada hasil

Pencarian `probe-bersih-*` di seluruh C: kosong; `UKUR CPU BERSIH.cmd` belum dijalankan owner. Tidak ada data
bersih yang bisa dievaluasi, dan sesi agen ini **tidak** menjalankannya sendiri (agen/IDE terbuka justru variabel
yang hendak disingkirkan; menjalankannya ulang sampai "lulus" juga dilarang). VPS-L8-01 tetap HIGH-diagnostik
dengan batasan ronde 1. Aturan evaluasi yang dipatok sebelum hasil ada (bukan gate baru):
jeda > 150 ms masih muncul saat bersih → konsisten hypervisor, bukti untuk K1-R; nol jeda > 150 ms → beban guest
ikut berperan, tetapi host tetap gagal S02 (shared) dan L8 resmi tetap wajib.

### 10.4 Dedicated 2 vCPU vs 4 vCPU (bukti, tanpa mengubah gate)

| Aspek | 2 vCPU dedicated | 4 vCPU dedicated | Sifat bukti |
|---|---|---|---|
| Steal/kuota hypervisor (VPS-L8-01) | hilang bila benar dedicated | hilang | mekanisme: terbukti di shared; dedicated belum diuji |
| Profil uji L8 (runbook L8 §2) | L1 = CPU/2 = **1** burner, L2 = CPU−1 = **1** burner → L1 ≡ L2, uji kehilangan satu tingkat beban | L1 = 2, L2 = 3 → dua tingkat berbeda | aturan runbook (fakta) |
| CPU tersisa saat L2 untuk MT5 + worker + collector | 1 vCPU | 1 vCPU | sama; tetapi di 2 vCPU juga harus memikul OS + Defender |
| Hyperthread | 2 vCPU bisa = 1 core fisik: burner di sibling HT memotong throughput worker | ≈ 2 core | estimasi (DELIVERY_C §3) |
| Spawn worker | laptop 4C/8T 3,9–4,5 s vs batas 5 s (margin 10–22 %) | sama | diukur v1.49; 2 vCPU Xeon E5 v4 lebih lambat per thread → margin bisa habis (estimasi) |
| DC-IQA-01 terhadap kontensi | 10/10 gagal CPU penuh, 3/30 idle + peramban (laptop) | sama | diukur; menunjukkan kepekaan, bukan angka vCPU |
| Pekerjaan bersamaan (pytest, transformasi tick 1,5 GiB RSS, Defender) | bersaing langsung dengan collector | ada ruang | estimasi |

**Kesimpulan:** tidak ada uji yang membuktikan 2 vCPU *dedicated* gagal L8; angka 4 tetap margin kebijakan,
dengan satu alasan teknis tambahan yang terverifikasi dari runbook: pada 2 CPU, profil L1 dan L2 runtuh
menjadi satu. Menurunkan S02 ke 2 memerlukan run native di host dedicated 2 vCPU + keputusan owner + IQA; tidak
dilakukan. Tidak ada pembelian/upgrade.

### 10.5 Kebutuhan disk staging aktual

Volume collector **terukur: 0 B** (collector belum pernah jalan; dilarang). Maka kebutuhan dihitung dari model
Paket 3/7 (pertumbuhan harian 2,2·r = mentah + salinan staging penuh + temp 10 %; tetap = cadangan 20 GiB +
scratch restore 1 hari) dengan sensitivitas laju r:

- Kepadatan tick nyata (scan Dukascopy, broker berbeda): Mar 2026 **5,17 tick/s**, Nov 2026 **6,21 tick/s**
  rata-rata menit teramati. Encoding R5.2 sintetis: 4 tick/s 0,31–0,41 GiB/hari, 10 tick/s 0,58–0,60. Laju
  perencanaan 1,1 GiB/hari ≈ R5.2 pada 20 tick/s, yaitu ±3–4× kepadatan rata-rata: konservatif, belum terukur.
- Retensi lokal 30 hari tanpa eviction (B7 NOT ESTABLISHED, N-C9 hanya fixture sintetis).
- Ambang operasional config: `CritDataFreeGiB` 25, `WarnDataFreeGiB` 60, collector `MinFreeMiB` 20 GiB,
  `JournalBudgetMiB` 60 GiB.

| r (GiB/hari) | Tumbuh 30 hari | Model (+20 cadangan) | Tanpa Crit 25 | Tanpa Warn 60 | +20 % margin, tanpa Crit |
|---|---|---|---|---|---|
| 0,41 (R5.2, 4 tick/s) | 27,5 | 47,5 | 52,5 | 87,5 | 58,0 |
| 0,60 (R5.2, 10 tick/s) | 40,2 | 60,2 | 65,2 | 100,2 | 73,2 |
| **1,10 (perencanaan)** | **73,7** | **93,7** | **98,7** | 133,7 | 113,4 |

Pada D: 100 GiB dan r = 1,1: Warn mulai hari ke-16, Crit hari ke-30, `JournalBudget` 60 GiB habis hari ke-54.
Gate S03 100 GiB = model 93,7 + 6,3 GiB (≈ 2,6 hari), konsisten dengan "tidak Crit dalam 30 hari" dengan sisa
1,3 GiB. **S03 dipertahankan.** C: hanya punya 8,7 GiB di atas gate sistem 40 GiB, jadi staging di C: tidak
mungkin. Bila owner membeli disk, 120 GiB memberi margin 20 % pada laju perencanaan; 100 GiB adalah minimum
gate. Angka aktual baru bisa diganti sesudah pilot/collector mengukur journal nyata (mandat terpisah).

### 10.6 PR #142: rekonsiliasi (tanpa merge)

Head `87daeeb` tidak berubah sejak pagi. CI **lengkap: 28 success, 3 skipped, 0 gagal** (job `windows-latest`
yang tadi pagi berjalan sudah selesai). **Review: 0, komentar: 0.** Mergeable `clean`. Tidak ada berkas yang
disentuh #142 dan branch ini sekaligus; #142 tidak mengubah log (puncak v1.92), merge-tree branch ini × #142
tanpa konflik. Karena tinjauan independen belum ada, **#142 tidak di-merge dan SHA kandidat K2 tidak dipatok**.

### 10.7 Pekerjaan Progres 7–10 yang bisa dikerjakan di VPS ini tanpa melanggar gate

| Progres | Bisa sekarang | Syarat | Tidak bisa (gate) |
|---|---|---|---|
| 7 · B22 | seri jam ≥ 26 jam config opsi A + reboot Sabtu (sudah diizinkan) + cek silang awal/tengah/akhir | diagnostik VPS-native; berlaku formal hanya bila host dipertahankan sesudah K1-R | — |
| 7 · L8/B20 | ukur CPU bersih owner (±6 menit) | owner, tanpa agen | L8 resmi (S02, PF-02, K4/K5) |
| 7 · delta | suite sintetis main/#142 native (sudah: 92 + 174 lulus) | bukan approval | penerimaan independen |
| 7 · VPS-SEC-01 | firewall + pembatasan IP RDP sesudah konsol penyedia diverifikasi | owner | — |
| 8 · pilot | perbarui checklist | — | pilot (izin, L8, B8/B13, B22) |
| 9 · akuisisi | tinjauan dokumen PVA-01/manifest saja | — | unduh/akuisisi (mandat; C: 48,7 GiB < data historis ≤ 60 GB) |
| 10 · validasi | — | — | semua (data tahap 9, holdout tertutup) |

### 10.8 Status

Tidak ada blocker tertutup. VPS-K1-01 HIGH tetap (S02/S03). VPS-L8-01 HIGH, menunggu ukur bersih owner. VPS-CLK-01
**opsi A diterapkan** (konfigurasi SESUAI, cek silang ≤ 5,6 ms), B22 tetap NOT RUN formal. VPS-SEC-01: lihat
§10.1. Fase 6 14/17, Progres 7 15/22, Progres 8 NO-GO, Progres 9 0/16, Progres 10 0/11 READY. B7 NOT ESTABLISHED.

## 11. Ronde 4: penutupan kualifikasi native VPS (18 Des, 15:00–15:30 CST; log v1.96)

Mandat: menutup Fase 6 dan Progres 7 tanpa memperluas audit. Tetap dilarang: historical backtest, holdout,
collector nyata, pilot, eviction produksi, trading, upgrade/pembelian tanpa owner, dan perubahan gate atau ambang.
Bukti: [`ronde4/`](vps_deploy_20261218/ronde4/) dengan [SHA256SUMS](vps_deploy_20261218/ronde4/SHA256SUMS.txt).

**Ringkasnya: deployment resmi dihentikan.** Dry-run resmi pada SHA kandidat K2 tetap gagal S02 dan S03.
Kedua kegagalan ini bersifat struktural (jumlah vCPU dan tidak adanya volume D:), jadi tidak berubah walaupun
pengukuran CPU diulang. Konsekuensinya, B22 formal, V0–V8 dan L8 tidak bisa dimulai di host ini. Solusi dan
biaya minimum ada di §11.4.

### 11.1 Rekonsiliasi main dan PR #142–#145

| PR | Base ← head | Status (API publik, 15:10 CST) | Isi yang relevan untuk VPS |
|---|---|---|---|
| #142 | main ← `87daeeb` | **merged** 06:24 UTC, merge `857d4959c6e9a97628ab326a91edd2b1c68019bf` | MIG-E-01, S10b Node, `-Venv/-Node`, penilai bukti L8; 0 review formal |
| #143 | main ← `8c0b7de` | **merged** 06:24 UTC, main = `6dc1a6c` | pembaca log L8 streaming (`analisis_l8_log.py`), model staging gangguan Drive; 0 review |
| #144 | `codex/resource-optimization-l8` ← `f226540` | merged 06:55 UTC ke **branch #143**, bukan main (`abf8aa6`) | lifecycle sintetis, scan cache, gzip offline |
| #145 | main ← `abf8aa6` | **terbuka**, mergeable, tanpa konflik dengan main; CI 10 sukses, 1 skip, 2 masih berjalan; 0 review | membawa #144 ke main (7 berkas, +229/−5); mencadangkan v1.94 untuk laporan VPS |

Catatan: diff dua-titik `main..abf8aa6` tampak menghapus 1.542 baris (#142) karena `abf8aa6` belum memuat
#142. Diff PR yang sebenarnya (tiga-titik) hanya 7 berkas. Merge #145 aman: `merge-tree` main × `abf8aa6` bersih.

**Uji native delta #143 + #145 di VPS** (belum pernah dijalankan native; #142 sudah, ronde 2): pohon main +
#145 (merge sintetis lokal `3710a31`, tidak di-push), venv lock 44 paket, Python 3.12.10:
`tests/test_analisis_l8_log.py`, `scripts/low_storage/test_low_storage.py`, `tools/owner/tests`,
`deployment/vps/tests` → **145 passed, 0 failed, 0 skipped**, worktree bersih
([ringkas](vps_deploy_20261218/ronde4/delta143-145-native-ringkas.txt)). Ini bukti pendukung reviewer, bukan approval.

Branch ronde 1–3 (`claude/vps-deploy-20261218`) belum pernah ter-push karena `gh` belum login. Isinya kini
digabung dengan main di branch `claude/vps-ronde4-20261218`. Konflik hanya di Master Log/progres: ronde 1–3
memakai **v1.94** (sesuai cadangan #145), main v1.93 (Resource Optimization) tetap, #145 v1.95, dan ronde ini **v1.96**.

### 11.2 Verifikasi firewall, RDP, GitHub, dan CPU bersih

| Butir | Hasil ronde 4 | Status terukur |
|---|---|---|
| Firewall Windows | ketiga profil **OFF** (rollback dead-man ronde 3, 13:40:40, exit 0); tugas `FirewallDeadman` sisa (Ready, tanpa run berikutnya) | VPS-SEC-01 MEDIUM **terbuka** |
| RDP lewat firewall | belum ada koneksi RDP baru selama firewall aktif (2 percobaan, 2× rollback otomatis) | **TIDAK TERVERIFIKASI** |
| Pemicu otomatis | [`Saat-Disconnect.ps1`](vps_deploy_20261218/ronde4/Saat-Disconnect.ps1) dibuat: setiap disconnect RDP → firewall aktif + dead-man 30 menit + pemantau reconnect; probe CPU 300 dtk sekali saat sesi kosong. **Pendaftaran tugas SYSTEM-nya ditolak pengaman sesi agen**, jadi menunggu persetujuan owner. Belum aktif | — |
| Login GitHub | device flow `gh auth login --web` dimulai 15:05 CST; owner belum memasukkan kode | **belum**; push/PR tertahan |
| CPU bersih (VPS-L8-01) | tidak ada `probe-bersih-*` di C:; owner belum menjalankan `UKUR CPU BERSIH.cmd` | **NOT RUN**; tidak memengaruhi keputusan §11.3 |

### 11.3 Kelayakan VPS: hasil terukur

| Gate | Ukuran (dry-run 15:12 CST, SHA `857d495`) | Batas | Hasil |
|---|---|---|---|
| S01 OS | build 20348 | 20348/26100 | SESUAI |
| **S02** | **2 CPU logis**, RAM 8,0 GiB | ≥ 4 vCPU non-burstable, ≥ 7,5 GiB | **GAGAL** |
| **S03** | C: 48,5 GiB bebas; **D: tidak ada** (CD-ROM) | C ≥ 40, D ≥ 100 GiB NTFS | **GAGAL** |
| S07/S07b | config opsi A, kebijakan penyedia | — | SESUAI |
| S14 | MT5 belum terpasang | — | GAGAL (diharapkan) |

Ringkasan: **sesuai 8, rencana 21, diubah 0, gagal 3, exit 1** ([dry-run](vps_deploy_20261218/ronde4/dryrun-k2-857d495.txt)).
Jeda hypervisor 218–331 ms (VPS-L8-01, ronde 1) melebihi deadline 150 ms pada vCPU shared. Walaupun ukur bersih
nanti menunjukkan nol jeda, host tetap gagal S02/S03. **Keputusan teknis: host ini TIDAK LAYAK untuk deployment
resmi.** Sesuai stop-rule H1.5 dan mandat ronde ini, `-Apply` tidak dijalankan. Host tetap boleh dipakai untuk
pekerjaan sintetis/non-gate (tes, review, persiapan dokumen).

Catatan untuk pemilihan host baru: S02 hanya menghitung CPU logis. Sifat **non-burstable/dedicated** tidak
diperiksa skrip, jadi harus dijamin lewat jenis instans yang dipilih owner, lalu dibuktikan oleh V3/L8. VPS
murah berlabel "4 vCPU" pada umumnya vCPU shared: lolos S02, tetapi kemungkinan besar mengulang VPS-L8-01.

### 11.4 Solusi konkret dan biaya minimum (tanpa pembelian; keputusan owner K1-R)

| Opsi | Spesifikasi yang lolos S02/S03 | Biaya/bulan | Kepastian harga |
|---|---|---|---|
| **A. Tencent Cloud CVM Singapura** (keluarga image host sekarang) | Standard S5.LARGE8 / SA5.LARGE8: 4 vCPU non-burstable, 8 GB, Windows Server 2022; sistem 80 GB + **data 128 GB** | **± USD 90–110** (≈ Rp 1,7–2,0 juta) = komputasi ± USD 47 + lisensi Windows (wilayah luar Tiongkok: termasuk dalam tarif instans, contoh resmi USD 0,05/jam ≈ USD 36) + disk ± USD 10–20 + bandwidth | **indikatif, belum terverifikasi**: komputasi dari indeks pihak ketiga; owner wajib cek kalkulator resmi Tencent (region ap-singapore, Windows, bulanan) |
| B. Penyedia sekarang: ganti kelas ke 4 vCPU dedicated + tambah disk 128 GB sebagai D: | sama | tidak diketahui; disk ± Rp 150.000/bulan (pembanding pasar ronde 2) | cek panel penyedia; pastikan tertulis "dedicated/non-shared" |
| C. AWS Singapura c6i.xlarge Windows + gp3 180 GB | 4 vCPU non-burstable, 8 GB | **USD 300,33** on-demand (Rp 5,53 juta), USD 252,22 RI 1 tahun | **terverifikasi** (Price List API, Paket C 16 Des) |

**Biaya minimum yang terverifikasi: USD 300,33/bulan (AWS on-demand). Biaya minimum indikatif: ± USD 90–110/bulan
(Tencent CVM S5/SA5 Singapura).** Kurs Rp 18.417/USD (Paket C). Usul urutan: (1) owner cek opsi A di kalkulator
resmi dan opsi B di panel penyedia (±15 menit); (2) pilih instans termurah yang tertulis non-burstable/dedicated
dengan D: ≥ 100 GiB (128 GiB disarankan, §10.5); (3) dry-run resmi pertama harus SESUAI di S02/S03 sebelum ada
langkah lain. Tidak ada yang dibeli di ronde ini. Biaya ± USD 100 tetap ± 10 % modal per bulan untuk akun
USD 1.000 (Paket C §5).

### 11.5 Kandidat SHA (K2) dan prasyarat K1–K6

| # | Status ronde 4 | Bukti | Yang masih diperlukan |
|---|---|---|---|
| K1 | **GAGAL** di host ini | §11.3 | keputusan owner K1-R (§11.4) |
| K2 | **usulan: `857d4959c6e9a97628ab326a91edd2b1c68019bf`** (merge #142, definisi harfiah HARI_PERTAMA §0) | dry-run S12/S13 merencanakan worktree/venv `857d4959c6e9` dengan benar | patok tertulis owner. Alternatif: SHA main sesudah #145 di-merge, karena #143 memperbaiki memori `analisis_l8_log.py` yang dipakai `uji_l8_native.ps1` (V3). Delta `857d495..6dc1a6c` hanya 5 berkas (laporan, log, analisis log L8 + tesnya); deploy/lock tidak berubah. **Rekomendasi:** patok SHA main pasca-#145 tepat sebelum S12 di host baru, karena host baru belum ada, sehingga tidak ada biaya menunggu |
| K3 | belum diputuskan (default runbook ManualLogon) | runbook §8.2 | owner |
| K4 | bahan siap: MIG-E-01 dan #120 diterima sebagai engineering change oleh sesi Claude lain (bukan manusia); #142 di-merge owner | laporan acceptance delta §2–3 | pernyataan penerimaan tertulis owner (`OWN-…`); merge bukan penerimaan formal |
| K5 | tidak ada | — | izin L8 resmi; baru relevan sesudah K1 + V1b |
| K6 | tidak ada | — | hanya bila V5 dijadwalkan |
| Config | **temuan baru VPS-CFG-01 (LOW):** config produksi dibuat dari template `29c9f44` dan tidak memuat blok `Node` (S10b, #142). Dry-run di `857d495` berhenti di S10b (`Cannot bind argument to parameter 'Path'`). Dengan blok Node dari template main, dry-run selesai | [dry-run](vps_deploy_20261218/ronde4/dryrun-k2-857d495.txt) (salinan config diagnostik) | sinkronkan config produksi ke template main sebelum `-Apply` di host mana pun. Config produksi **tidak diubah** ronde ini |

### 11.6 B22, V0–V8, L8, B8/B13, B7

| Butir | Status | Alasan terukur | Langkah pertama sesudah host K1 tersedia |
|---|---|---|---|
| B22 (V1b ≥ 24 jam + reboot) | **NOT RUN formal** | syarat formal: host ter-deploy (S01–S13). S02/S03 gagal; menjalankan seri di host yang sudah diputuskan tidak layak tidak menghasilkan bukti penutupan | H1.10 di host baru: config opsi A atau NTP penyedia baru, seri ≥ 26 jam dengan satu reboot, cek silang awal/tengah/akhir |
| V0a | GAGAL (S02/S03) | §11.3 | dry-run baru |
| V0b–V8 | NOT RUN | bergantung V0a dan V1b | berurutan sesuai HARI_PERTAMA §2–3 |
| L8 / DC-IQA-01 | **NOT RUN** | S02 gagal, K5 tidak ada, PF-02 (agen aktif), V1b belum ada | V3 hanya dengan K4 + K5, tanpa agen |
| B8 / B13 | **PIA** (tidak berubah) | penerimaan bergantung pada V4 (sesudah V3/L8) | — |
| B7 | **NOT ESTABLISHED** | butuh restore independen lintas host (V6), receipt dan mandat; N-C9 hanya fixture sintetis; #145 menambah lifecycle sintetis (bukan bukti B7) | persiapan: host lama (VPS ini atau laptop) dapat menjadi host restore kedua untuk V6 sesudah K6. Tidak ada eviction atau penghapusan sumber |

### 11.7 Status

Tidak ada blocker tertutup, tidak ada gate atau ambang yang diubah. **Fase 6: 14/17 terbuka. Progres 7: 15/22
PASS** (tambahan bukti native delta #143/#145, tidak ada baris baru lulus). Progres 8 NO-GO, 9 0/16, 10 0/11.
Temuan: VPS-K1-01 HIGH (dikonfirmasi ulang di SHA K2; **deployment resmi dihentikan**), VPS-L8-01 HIGH (ukur bersih
NOT RUN), VPS-SEC-01 MEDIUM (firewall OFF, RDP belum terverifikasi), VPS-CLK-01 opsi A SESUAI, **VPS-CFG-01 LOW baru**.

### 11.8 Tindakan owner (urut, minimum)

1. **K1-R:** pilih opsi A/B/C di §11.4. Ini satu-satunya jalan untuk membuka B22, V0–V8 dan L8.
2. **GitHub:** `gh auth login` di VPS (device flow) agar branch `claude/vps-ronde4-20261218` bisa di-push dan PR dibuat.
3. **Firewall/RDP + CPU bersih:** setujui pendaftaran tugas `\QuantLab\SaatDisconnect`. Sesudah itu cukup disconnect
   dan reconnect RDP dalam 30 menit. Tutup VS Code/Claude/Edge sebelum disconnect agar probe masuk kelas
   `bersih`. Alternatif manual: `Aktifkan-Firewall.ps1` + reconnect, dan `UKUR CPU BERSIH.cmd`.
4. **K2/K4:** patok SHA (usulan §11.5) dan nyatakan penerimaan MIG-E-01/#120 secara tertulis; tinjau/merge #145.
5. Sinkronkan config produksi dengan template main (VPS-CFG-01) di host yang dipakai.

## 12. Ronde 5: penutupan VPS dan arsitektur ekonomis (18 Des, 15:55–16:30 CST; log v1.98)

Mandat: deployment produksi di VPS ini dihentikan karena S02/S03. Prioritas delivery, bukan audit baru.
Tetap dilarang: membeli layanan, historical backtest, holdout, pilot, trading. Gate, ambang dan syarat kualitas
tidak berubah. Benchmark hardware tidak diulang (tidak bisa mengubah verdict S02/S03).

### 12.1 GitHub, #145 dan K2

| Butir | Hasil | Status |
|---|---|---|
| Login `gh` | dua kode device flow kedaluwarsa (15:58, 16:13); kode ketiga 16:29 CST dimasukkan owner. Akun `2013tib-droid`, admin | **selesai**; branch ronde 4–5 di-push, PR #146 |
| CI #145 (head `abf8aa6`) | **12 sukses, 3 skip, 0 gagal** (API publik 15:55 CST). Skip sesuai desain: Pages `build`/`deploy` tidak jalan di PR, INT-CAL `regression` hanya push | lengkap |
| Review #145 | diff tiga-titik 7 berkas dibaca ulang. `cache_bytes` mempertahankan semantik lama (link/non-regular → `RemoteError`) dalam ruang konstan; `stage_gzip` membuat target eksklusif dan mengecek digest hasil dekompresi **dan** sumber; Python CI 3.12 (`hashlib.file_digest` ≥ 3.11). Tidak ada gate, ambang, protokol Drive produksi atau eviction yang berubah. Nit terdokumentasi: kegagalan `stage_gzip` dapat meninggalkan berkas tidak sah (docstring + laporan). Native VPS ronde 4: 145 PASS | **tidak ada temuan pemblokir**; peninjau sesi Claude, bukan manusia |
| Merge #145 | sudah di-merge akun owner 08:23:51 UTC (16:23 CST) sebelum panggilan merge sesi ini; review diposting sebagai komentar #145. Ruleset "Protect main": PR, 0 approval, check wajib `uji` | **merged**, merge `ba16a0a` |
| K2 | disetujui owner secara prinsip: SHA main sesudah #145 di-merge dan semua check wajib lulus. CI main `ba16a0a`: **12/12 sukses** termasuk `uji` (wajib), Pages build/deploy, Windows synthetic core | **K2 = `ba16a0ac5a84a590305cd4f7fc723da99b1a867f`** |

### 12.2 K4: pernyataan untuk ditandatangani owner

Teks lengkap ada di [`ronde5/K4_PERNYATAAN_OWNER.txt`](vps_deploy_20261218/ronde5/K4_PERNYATAAN_OWNER.txt).
Belum berlaku sebelum owner menyatakannya secara tertulis. Merge #142 bukan penerimaan formal.

### 12.3 VPS-CFG-01: ditutup lewat PR terpisah

Branch `claude/vps-cfg-01-20261218` (`77136f3`, dasar main `6dc1a6c`): `Deploy-QuantLabVps.ps1` membandingkan kunci
config dengan `vps.config.example.psd1` dari SHA yang sama sebelum langkah pertama dan berhenti dengan
`CONFIG_MISSING_KEYS <kunci>`. Hanya kunci yang dicek, kunci tambahan dibiarkan. 2 tes baru; `deployment/vps/tests`
**93 PASS** native VPS (pwsh 7, Python 3.12.10). Mutan tanpa pemeriksaan membuat kedua tes gagal. Config produksi
VPS ini ditolak sebelum disinkronkan (`CONFIG_MISSING_KEYS Node`), lalu disinkronkan: hanya blok `Node` (10 baris)
ditambah dari template, cadangan `C:\QuantLab\config\vps.config.psd1.pra-cfg01-20261218-160628.bak`, sesudahnya lolos.

### 12.4 Firewall dan RDP: prosedur interaktif owner (VPS-SEC-01)

Pendaftaran tugas SYSTEM `\QuantLab\SaatDisconnect` ditolak pengaman sesi agen pada ronde 4. Ronde ini **tidak**
mencoba lagi dan tidak mencari jalan lain. Prosedur di bawah dijalankan **owner sendiri** di sesi RDP-nya. Host ini
masih terbuka tanpa firewall selama belum dimatikan, jadi prosedur ini tetap relevan sampai sewa dihentikan.

1. Tutup VS Code/Claude/peramban. Buka PowerShell **Run as Administrator**.
2. `powershell -NoProfile -ExecutionPolicy Bypass -File C:\QuantLab\tools\Aktifkan-Firewall.ps1 -Menit 30`.
   Skrip mencadangkan kebijakan, memasang dead-man (`\QuantLab\FirewallDeadman`, mematikan firewall dalam 30 menit)
   **sebelum** mengaktifkan firewall, lalu mencetak `AKTIF … dead-man …`.
3. Tutup jendela RDP (disconnect, **bukan** sign out). Sambung ulang dalam 1–5 menit.
4. **Berhasil masuk:** RDP lewat firewall terbukti. Batalkan dead-man:
   `Unregister-ScheduledTask -TaskPath '\QuantLab\' -TaskName FirewallDeadman -Confirm:$false`, lalu simpan bukti:
   `Get-NetFirewallProfile | Select Name,Enabled,DefaultInboundAction | Out-File C:\QuantLab\state\firewall\verifikasi-owner.txt`
   dan `Get-WinEvent -LogName 'Microsoft-Windows-TerminalServices-RemoteConnectionManager/Operational' -MaxEvents 5 | Out-File -Append C:\QuantLab\state\firewall\verifikasi-owner.txt`.
5. **Gagal masuk:** tunggu ≤ 30 menit. Dead-man mematikan firewall dan RDP terbuka lagi. Laporkan. Jangan ulang tanpa
   memeriksa aturan RDP bawaan.
6. Langkah lanjut (sesudah 4): batasi aturan RDP ke IP owner. Ini terpisah dan juga dengan persetujuan owner.

Ukur CPU bersih (VPS-L8-01) **tidak dijalankan lagi**: hasilnya tidak bisa membalik verdict S02/S03.

### 12.5 Arsitektur ekonomis

Lihat [VPS_ARSITEKTUR_EKONOMIS_20261218.md](VPS_ARSITEKTUR_EKONOMIS_20261218.md). Ringkasnya: USD 10/20/30/50
**tidak feasible** untuk host collector yang lolos gate. USD 100 **feasible bersyarat**. Biaya minimum indikatif
± USD 60–75/bulan (Contabo Cloud VDS S Singapura, core dedicated, + lisensi Windows). D: sebagai partisi pada
disk 180 GB hanya lolos S03 secara tipis, jadi perlu keputusan owner. Tencent S5 (± USD 90–110) lolos S03 bersih.
Pemisahan komponen hanya menghemat riset dan dashboard statis, yang sudah USD 0. Drive tidak mengurangi D:
karena eviction mati. Semua harga indikatif dan perlu dicek di situs resmi.

### 12.6 Status dan tindakan owner

**K2 = `ba16a0ac5a84a590305cd4f7fc723da99b1a867f`** (main sesudah #145, CI 12/12 sukses). Tidak ada blocker operasional tertutup. VPS-CFG-01 ditutup (software). Fase 6 **14/17**, Progres 7 **15/22**, Progres 8
NO-GO, 9 0/16, 10 0/11. Tindakan owner: (1) review/merge PR #146 dan PR VPS-CFG-01; (2) tanda tangani K4 untuk SHA K2; (3) K1-R: pilih D atau
A sesudah cek harga resmi; (4) jalankan §12.4; (5) putuskan nasib sewa VPS sekarang.
