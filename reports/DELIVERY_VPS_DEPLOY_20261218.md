# VPS deployment & native delivery · 18 Desember 2026 (log v1.93)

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

## Bukti

Folder [`vps_deploy_20261218/`](vps_deploy_20261218/) (sudah disanitasi: tanpa IP publik VPS, nama host, kredensial
atau token) dengan [SHA256SUMS](vps_deploy_20261218/SHA256SUMS.txt): dry-run, preflight, jam, probe penjadwalan,
counter DPC/CPU, ringkasan smoke, inventaris.
