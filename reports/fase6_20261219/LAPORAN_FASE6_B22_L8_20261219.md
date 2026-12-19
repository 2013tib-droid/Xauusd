# Fase 6 · B22, L8, B8/B13 di Helipod · 19 Des 2026 (log v2.03)

Pelaksana: sesi Claude native di VPS Helipod (Windows Server 2022 build 20348, 2 vCPU shared, RAM 8 GB, satu
disk C:). Waktu dalam UTC kecuali disebut waktu host (UTC+8). Laporan ini dibuat oleh agen, bukan penerimaan manusia
atau IQA. **Status: NO-GO. Tidak ada blocker yang ditutup.**

## 0. Ringkasan

| Langkah | Hasil |
|---|---|
| 1. Main dan PR #158 | **OK.** #158 merged 03:20:02 UTC, merge commit `44b41c81c2172cb1db05a3d9117e4f86cee7ca30` = `origin/main` saat kerja dimulai |
| 2. VPS-SEC-01 pembatasan RDP | **Disiapkan, menunggu owner.** Runbook owner §A. Aturan RDP masih Any; brute-force naik (§2) |
| 3. Dry-run volume tunggal | **Dijalankan dua kali, tanpa `-Apply`.** S03 berada **di ambang**: GAGAL 45,9 GiB (03:22), lalu SESUAI 46,009 GiB (03:28, margin 9 MiB). S14 GAGAL (MT5 belum dipasang owner) |
| 4. Ukur CPU bersih | **Disiapkan, menunggu owner.** Runbook owner §B. Belum ada hasil untuk dianalisis |
| 5. L8 | **NOT RUN.** K4 belum ditandatangani; K5, `-Apply` (S12/S13) dan ruang C: pasca-instalasi juga belum terpenuhi (§4) |
| 6. Seri jam B22 | **BERJALAN** sejak 2026-12-19 03:23:58 UTC; reboot belum dilakukan (runbook owner §C) |
| 7. PR laporan | PR ini: laporan, bukti, log v2.03, progres |

## 1. Basis

- `origin/main` = `44b41c8` (#158 merged di atas `53ae69f`). Branch kerja `claude/fase6-b22-l8-20261219` dibuat
  dari main (worktree `C:\QuantLab\wt-fase6`).
- CI #158 pada head `a8b5c6d`: semua check sukses; check build/deploy/regression berstatus skip karena kondisional.
- Diff kode non-dokumen K2 `ba16a0a` → `44b41c8`: deploy VPS (S02/S03/S03b, config), `probe_jeda_cpu.py`, B3 Dev,
  handoff riset, mock receipt. **Jalur L8** (`sdk_worker`, skrip L8 owner, tes L8) **tidak berubah**, jadi teks K4
  untuk K2 masih mengenai kode L8 yang sama.

## 2. VPS-SEC-01: keadaan RDP (read-only) dan persiapan

`Verifikasi-Rdp.ps1 -Menit 60` (03:25 UTC, keluaran tersanitasi, [bukti](bukti/verifikasi-rdp-20261219-112517.txt)):

| Butir | Nilai |
|---|---|
| Profil firewall | Domain/Private/Public True/Block, LogBlocked True |
| Aturan RDP (UserMode TCP/UDP, Shadow) | Enabled, **Remote ANY** |
| Allow lain yang mencakup 3389 dari Any | 0 |
| 4625 per 10 menit (waktu host) | 10:50 853 · 11:00 880 · 11:10 895 (18 Des: ±370–400) |
| 4625 total / sumber berbeda | 3.419 / 4. `0xc000006a` (sandi salah, akun admin bawaan) **2.214**; `0xc0000064` 1.205 |
| 4624 jarak jauh / 1149 | 1 / 1 pada 11:18:35 host, akun Administrator |
| Retensi Security | 20 MB circular, event tertua 10:47 (< 40 menit) |

Skrip menulis "PERINGATAN: logon sukses dari luar daftar izin". Itu terjadi karena skrip dijalankan tanpa daftar izin.
Pemeriksaan tambahan tanpa mencetak IP menunjukkan bahwa logon 11:18:35 adalah reconnect (LSM 25, 11:18:37) ke sesi 2
Administrator, yaitu sesi yang menjalankan VS Code, dan sesi itu disconnect pukul 11:25:20 (LSM 24). Sumbernya bukan
sumber 4625 dan cocok dengan 1149. Polanya sama dengan 10:42/10:43. **Konsisten dengan owner, belum terbukti;**
owner diminta mengonfirmasi. IP itu tidak ada di berkas bukti owner 18 Des, tetapi berkas tersebut memang tidak memuat
IP (format tabel terpotong), jadi ini bukan bukti sebaliknya.

Persiapan: skrip #155 di `C:\QuantLab\tools` cocok hash dengan repo. Prosedur untuk owner ada di
[runbook owner §A](OWNER_RUNBOOK_20261219.md). Agen **tidak** menjalankan `-Terapkan`, tidak membuat tugas
terjadwal/SYSTEM, dan tidak mengubah firewall cloud.

## 3. Dry-run `Deploy-QuantLabVps.ps1` profil volume tunggal

Config dibangun dari `vps.config.volume-tunggal.example.psd1` (main `44b41c8`) dengan dua perubahan yang sudah
diputuskan owner sebelumnya: NTP Tencent (VPS-CLK-01 opsi A, sama dengan config produksi) dan `Candidate.Sha`.
Config produksi `C:\QuantLab\config\vps.config.psd1` (profil D:, SHA lama `29c9f44`) **tidak diubah**. Config uji:
[`vps.config.volume-tunggal.psd1`](bukti/vps.config.volume-tunggal.psd1) (Sha `44b41c8`) dan
[`.k2.psd1`](bukti/vps.config.volume-tunggal.k2.psd1) (Sha K2 `ba16a0a`).

| Langkah | Run 1 · 03:22 UTC · Sha 44b41c8 ([log](bukti/dryrun-20261219-112215.txt), [plan](bukti/dryrun-plan-20261219-112215.json)) | Run 2 · 03:28 UTC · Sha K2 ([log](bukti/dryrun-k2-20261219-112853.txt)) |
|---|---|---|
| S01 OS | SESUAI (20348, AMD64, server) | SESUAI |
| S02 CPU/RAM | SESUAI (2 CPU = lantai 2, RAM 8,0 GiB) + INFO: L8/V3 wajib lulus | SESUAI |
| S03 ruang | **GAGAL** 45,9 GiB < 46 | **SESUAI** 46,0 GiB |
| S03b alarm | SESUAI (35 < 46; 25 < 35; 25 > 20 ≥ 20) | SESUAI |
| S04 / S04b user `quantlab` | RENCANA buat / SESUAI non-admin | sama |
| S05 folder + ACL privat | RENCANA (10 folder) | sama |
| S06 daya | SESUAI | sama |
| S07 / S07b W32Time | SESUAI (Automatic; NTP Tencent, poll 300) + INFO VMICTimeProvider aktif | sama |
| S08 Windows Update | RENCANA (AUOptions 3, NoAutoReboot 1) | sama |
| S09 / S09b | SESUAI (NLA 1; tidak ada aturan 3000/8000) | sama |
| S10 / S10b | RENCANA Python 3.12.10 / Node 22.24.0 (hash terpatok) | sama |
| S11 Git | SESUAI 2.56.1 | sama |
| S12 / S13 / S13b | RENCANA worktree/venv/pointer `44b41c81c217` | RENCANA `ba16a0ac5a84` |
| S14 MT5 | **GAGAL** missing (owner memasang dan login demo) | **GAGAL** |
| S15 tugas | RENCANA Health/LogRotate (enabled), Collector/MT5Terminal (disabled) | sama |
| Ringkasan | sesuai 10, rencana 21, gagal 2, exit 1 | sesuai 11, rencana 21, gagal 1, exit 1 |

**Ruang C: secara rinci** ([sampel](bukti/ruang-c-20261219-112916.txt)): 49.401.700.352 B = 46,009 GiB pada 03:29–03:30,
yaitu **9 MiB** di atas ambang 46 GiB. Run 1 membaca ±45,88 GiB. Ruang bebas naik-turun ±130 MB akibat aktivitas
Windows/IDE, jadi S03 **tidak lulus secara stabil**. Angka v2.02 "49,9 GiB bebas" tidak terulang. 49,4 GB desimal
≈ 46,0 GiB, jadi kemungkinan angka lama tercampur antara GB dan GiB; hal ini belum dibuktikan.

**Masalah sesudah `-Apply` (estimasi, belum diukur di host ini):** runbook §10 mencatat worktree+venv per SHA ±3 GB
dan MT5 0,3 + 2,3–2,8 GB, ditambah Python/Node ±0,2 GB. Totalnya ±5,5–6,3 GB (5,1–5,9 GiB). Sesudah instalasi C: diperkirakan
tinggal **±40,1–40,9 GiB**. Akibatnya:
- S03 (≥ 46) akan **GAGAL** pada dry-run ulang pasca-Apply yang diwajibkan runbook §5;
- preflight L8 (≥ 40 GiB) hanya lolos dengan margin < 1 GiB; satu SHA tambahan atau cache pip sudah cukup
  untuk menggagalkannya.

Ruang yang terlihat bisa dibebaskan tanpa pembelian (read-only, **tidak** dihapus agen):
`C:\Users\Administrator\.vscode` 3,08 GiB, `C:\QuantLab\diag` 0,75 GiB (venv diagnostik 29c9f44), worktree agen lama
(`dev-cfg01`, `wt-gate-rdp`, `diag\wt-pr142`) ±0,05 GiB, `SoftwareDistribution\Download` 0,24 GiB. Totalnya ±4 GiB,
masih **belum cukup** untuk menutup kekurangan ±6 GiB pasca-instalasi. Pilihan owner ada di §7.

**Kesimpulan langkah 3:** tidak ada `-Apply`. Dry-run tidak memenuhi syarat "S01–S03/S03b SESUAI" secara stabil, dan
S14 memerlukan tindakan owner.

## 4. L8 (DC-IQA-01): NOT RUN

Prasyarat dan statusnya:

| Prasyarat | Status |
|---|---|
| K4 ditandatangani untuk SHA K2 | **BELUM** (teks di `reports/vps_deploy_20261218/ronde5/K4_PERNYATAAN_OWNER.txt`, kolom tanggal/owner kosong) |
| K5 izin L8 resmi | BELUM |
| `-Apply` (S10–S13: Python, venv, worktree kandidat) | BELUM (menunggu persetujuan owner dan keputusan ruang) |
| V2 preflight: C: ≥ 40 GiB | sekarang 46,0 GiB; sesudah instalasi diperkirakan ±40–41 GiB (§3) |
| Collector belum mengisi C: | terpenuhi (collector tidak ada/disabled) |
| Kriteria | tetap: deadline 150 ms, idle 1c **0/30**. Tidak dilonggarkan |

L8 tidak dijalankan. B8/B13 mengikuti L8 dan tetap **PIA**.

## 5. Ukur CPU bersih (VPS-L8-01): disiapkan

`Ukur-CpuBersih.ps1` (sha256 `eff7a8e9…`) menolak jalan bila ada proses Code/claude/peramban/MT5/python/node.
Skrip menunggu 30 detik, lalu menjalankan `probe_jeda_cpu.py --detik 300 --prioritas-tinggi` (sha256 `6b402afa…`,
sama dengan repo) bersama counter CPU/DPC/interrupt/antrean tiap 2 detik, dan menulis SHA256SUMS. Owner menjalankannya
dengan IDE dan agen tertutup ([runbook owner §B](OWNER_RUNBOOK_20261219.md)). Seri jam B22 tetap jalan selama probe;
bebannya satu `w32tm` per 5 menit dan akan terlihat di counter. **Belum ada hasil, jadi belum ada analisis.**
Rencana analisis: jumlah celah > 150 ms per menit, maksimum, dan apakah celah besar berkorelasi dengan lonjakan
DPC/interrupt (kontensi guest) atau tidak (steal hypervisor). Diagnostik 18 Des yang dijalankan dengan IDE terbuka
mencatat 218–331 ms. Probe adalah karakterisasi dan **tidak** pernah menghasilkan PASS L8.

## 6. Seri jam B22: berjalan

- `Measure-QuantLabClock.ps1` (main `44b41c8`) dengan config [`vps.config.b22.psd1`](bukti/vps.config.b22.psd1)
  (sama dengan profil volume tunggal, hanya `Paths.Evidence = C:\QuantLab\evidence\b22-20261219` supaya tidak tercampur
  dengan seri diagnostik 18 Des). Interval 300 detik, 30 jam, read-only.
- Cek silang independen `Cek-SilangJam.ps1` (sha256 `af350d1d…`) ke time.windows.com dan pool.ntp.org. Skrip ini perlu
  karena offset utama diukur terhadap time1.tencentyun.com, yang juga sumber sinkron (pengukuran melingkar).
- Peluncuran `Mulai-SeriJam.ps1` (sha256 `5c351f2c…`) memakai `Win32_Process.Create`, sehingga proses tidak ikut mati
  saat VS Code ditutup untuk langkah 4. Ini bukan tugas terjadwal dan bukan SYSTEM. Peluncuran pertama
  (03:23:58, anak VS Code) dihentikan agen dan diluncurkan ulang 03:27:51; CSV append, tanpa sampel hilang
  ([jalan.log](bukti/b22-jalan.log)).
- Sampel awal: offset +0,000542 s dan +0,000364 s, synced True, sumber time5.tencentyun.com. Cek silang
  time.windows.com −0,000049 / −0,000052 s; pool.ntp.org timeout (0x800705B4) lalu −0,000424 s
  ([seri](bukti/b22-clock-series-awal.csv), [silang](bukti/b22-clock-crosscheck-awal.csv)). Boot terakhir
  2026-12-18 03:06:53 UTC.
- **Belum ada reboot dalam seri.** V1 menuntut ≥ 24 jam termasuk satu reboot terjadwal dan sinkron otomatis
  sesudah boot. Owner yang memilih waktu reboot ([runbook §C](OWNER_RUNBOOK_20261219.md)). B22 tetap **NOT RUN
  (formal)** sampai seri lengkap dianalisis.

## 7. Blocker tersisa dan keputusan owner

| Butir | Status | Keputusan atau tindakan owner |
|---|---|---|
| VPS-SEC-01 RDP Any | Terbuka; brute-force ±880/10 menit, 2.214 tebakan sandi admin dalam < 1 jam | Jalankan runbook §A; lalu putuskan rotasi sandi, lockout, ukuran log Security |
| Logon 11:18:35 host | Konsisten dengan sesi owner | Konfirmasi: apakah owner reconnect ±11:18 dan disconnect ±11:25 waktu host? |
| VPS-K1-01 S03 volume tunggal | Di ambang (±9 MiB); pasca-Apply diperkirakan ±40 GiB | Pilih: (a) bebaskan ruang (VS Code 3,1 GiB, diag 0,75 GiB, dll., ±4 GiB) **dan** perluas disk Lighthouse; (b) perluas disk saja (pembelian, perlu keputusan); (c) revisi n/ambang data (perubahan gate, perlu PR dan persetujuan) |
| S14 MT5 | GAGAL | Pasang MT5 dan login demo sebagai `quantlab` sesudah `-Apply` (runbook instalasi §6) |
| `-Apply` | Tidak dijalankan | Persetujuan tertulis sesudah S03 stabil |
| Kandidat SHA | Dry-run dengan 44b41c8 dan K2 | Pilih: K2 `ba16a0a` tetap kandidat (K4 seperti teks; skrip deploy dari main) **disarankan**, atau patok K2 baru dan ubah K4 |
| K4 | Belum ditandatangani | "Saya menyetujui OWN-20261218-K4 untuk SHA ba16a0ac5a84a590305cd4f7fc723da99b1a867f" |
| K5 / L8 | NOT RUN | Izin L8 sesudah K4, `-Apply` dan preflight |
| VPS-L8-01 | Terbuka | Jalankan runbook §B |
| B22 | Seri berjalan, belum ada reboot | Reboot terjadwal (runbook §C), lalu lanjutkan seri |
| B8/B13 | PIA | Mengikuti L8 |
| B7 | NOT ESTABLISHED | Tidak tersentuh |

Fase 6 **14/17**, Progres 7 **15/22**, Progres 8 **NO-GO**, Progres 9 **0/16 VERIFIED**, Progres 10 **0/11 READY**.

## 8. Batas

Agen tidak menjalankan `-Apply`, L8, collector, reboot, perubahan firewall atau RDP, tugas terjadwal, penghapusan
berkas, pembelian, atau login cloud/OAuth. Config produksi tidak diubah. Tidak ada gate atau ambang yang diubah.
Historical backtest, pilot, holdout, order dan trading tetap **NO-GO**.

## 9. Berkas

| Berkas | Isi |
|---|---|
| [OWNER_RUNBOOK_20261219.md](OWNER_RUNBOOK_20261219.md) | Langkah owner: A RDP, B CPU, C reboot B22 || [K4_PERNYATAAN_OWNER_44b41c8.txt](K4_PERNYATAAN_OWNER_44b41c8.txt) | Usulan K2 `44b41c8` dan teks K4 baru (draf) |
| [DAFTAR_DISK_20261219.md](DAFTAR_DISK_20261219.md) | Daftar ruang yang bisa dibebaskan, per item |
| [K2_K4_PERNYATAAN_OWNER_20261219.txt](K2_K4_PERNYATAAN_OWNER_20261219.txt) | Kutipan pernyataan owner K2/K4 dan statusnya |

| `Ukur-CpuBersih.ps1`, `Mulai-SeriJam.ps1`, `Cek-SilangJam.ps1` | Salinan skrip aktif di `C:\QuantLab\tools` |
| `bukti/` | Log dry-run, plan JSON, verifikasi RDP tersanitasi, sampel ruang C:, config uji, CSV awal B22 |
## 10. Addendum: keputusan owner 19 Des 2026 (chat, sesudah PR dibuka)

1. **Logon 11:18 dan 11:25 waktu host** dikonfirmasi owner sebagai sesi owner sendiri. Tidak ada indikasi intrusi
   dari peristiwa itu. Hal ini tetap bukan bukti bahwa host bersih (retensi log Security < 40 menit).
2. **VPS-SEC-01 pembatasan RDP: DITUNDA atas keputusan owner, risiko diterima.** Owner menunda pembatasan sampai
   saldo akun trading besar. **Blocker tetap TERBUKA.** Risiko yang diterima: RDP terbuka untuk semua alamat,
   tebakan sandi akun Administrator bawaan sekitar 2.000 per jam tanpa lockout, dan retensi log Security di bawah 1 jam.
   Runbook owner §A tetap tersedia. Catatan agen: rotasi sandi dan lockout tidak termasuk penundaan ini dan dapat
   diputuskan terpisah. Usulan ini bukan syarat apa pun.
3. **K2: ba16a0a ditolak owner** karena belum memuat #158. **Usulan K2 baru = `44b41c81c2172cb1db05a3d9117e4f86cee7ca30`**:
   - check wajib ruleset "Protect main" (`uji`) SUKSES pada push main (selesai 2026-12-19T03:52:32Z); build dan deploy
     situs juga sukses;
   - tree identik dengan head #158 `a8b5c6d` (0 berkas berbeda); di sana 7 check sukses dan 3 dilewati by design
     (uji, delta, boot-probe, emergency-stop, lock-and-import, INT-CAL provenance, Main INT-CAL provenance);
   - berkas yang dicakup K4 (lock Python, `requirements-drive-oauth.txt`, `sdk_worker.py`, tes L8 lifecycle, skrip
     L8/preflight owner) tidak berubah dibanding ba16a0a (59 commit);
   - dry-run dengan Sha ini sudah dijalankan (§3, run 1): S02 SESUAI; S03 ditentukan ruang disk, bukan SHA.
   PR ini (#162) hanya mengubah laporan, log, progres dan daftar izin penjaga dataset. Bila #162 di-merge, main bergerak
   tetapi K2 tetap terpatok ke `44b41c8`.
   Teks K4 baru: [K4_PERNYATAAN_OWNER_44b41c8.txt](K4_PERNYATAAN_OWNER_44b41c8.txt) (OWN-20261219-K4, menggantikan draf
   OWN-20261218-K4 yang tidak pernah ditandatangani). Belum berlaku sampai owner menyatakannya.
4. **Disk:** daftar per item dengan path, byte dan dampak ada di [DAFTAR_DISK_20261219.md](DAFTAR_DISK_20261219.md).
   Dampak rendah ≈ 3,24 GiB (D01–D11); ditahan atau berdampak sedang D12 0,32 (sesudah §B), D14 1,22 (ekstensi
   Codex aktif); D15 DISM hasilnya tidak pasti. Bahkan dengan semua item, S03 sesudah `-Apply` diperkirakan ±44,9–45,7
   GiB, masih < 46. **Tidak ada yang dihapus**; owner menyetujui per item.
5. **§B ukur CPU bersih** akan dijalankan owner. Analisis menyusul sesudah "probe bersih selesai".

**Pemantauan B22 (sampai 03:52:55 UTC):** 7 sampel tiap 5 menit, semuanya synced, sumber berganti di antara
time1/2/5.tencentyun.com. Offset −0,000343 sampai +0,000542 s (maks |offset| 0,54 ms, target < 100 ms). Cek silang
independen: time.windows.com −0,32 sampai +2,02 ms; pool.ntp.org −1,64 sampai −0,42 ms, dengan 2 dari 7 sampel
timeout. Proses seri (PID 5284) dan cek silang (PID 8636) berjalan. Belum ada reboot.
## 11. Ukur CPU bersih (VPS-L8-01): hasil dan analisis

Dijalankan owner pukul 12:13:06 waktu host, dengan IDE dan agen tertutup. Probe berjalan 04:13:38–04:18:38 UTC (300 s).
Bukti di [bukti/probe-bersih-20261219-121306/](bukti/probe-bersih-20261219-121306/); SHA256SUMS bawaan skrip diverifikasi
ulang oleh agen dan keempat berkas cocok.

**Hasil mentah** (`probe.json`): 29 celah > 20 ms, 9 > 50 ms, 4 > 100 ms, **2 > 150 ms** (157,2 dan 259,3 ms),
0,4 per menit, maks 259,3 ms. CPU guest rata-rata 54,0% (busy loop satu thread ≈ 50% dari 2 vCPU), DPC maks 0,78%,
interrupt maks 0,39%.

**Temuan 1: probe berjalan di prioritas Normal, bukan High.** `prioritas_tinggi: false`. Penyebabnya bug di
`probe_jeda_cpu.py`: `SetPriorityClass` dipanggil lewat ctypes tanpa tipe, sehingga pseudo-handle `GetCurrentProcess`
(−1) terpotong ke int 32-bit di Python 64-bit dan panggilan gagal diam-diam. Reproduksi di host: tanpa tipe return 0;
dengan `HANDLE/DWORD/BOOL` return 1 dan kelas menjadi 0x80. Bug diperbaiki di PR ini, dengan tes regresi Windows dan tes
non-Windows. Suite `tools/owner/tests/test_probe_jeda_cpu.py` 9 lulus di host. Mutan (kode lama) menggagalkan tepat tes
regresi itu. Salinan aktif `C:\QuantLab\tools\probe_jeda_cpu.py` diganti dengan versi perbaikan (sha256 `2969c2aa…`,
sebelumnya `6b402afa…`). Untuk L8 hal ini justru relevan: proses L8 juga berjalan di prioritas Normal.

**Temuan 2: kedua jeda > 150 ms jatuh dalam satu ledakan 16 detik saat sesi RDP disconnect/reconnect.**

| Waktu host | Peristiwa |
|---|---|
| 12:14:06.9 / 12:14:08.1 | LSM 40 (reason 0) / 24: sesi 2 disconnect |
| 12:14:11.99 / 12:14:12.57 | LSM 40 (reason 5, koneksi digantikan koneksi lain) / 25: sesi 2 reconnect |
| 12:14:15.6 | System 7036: layanan Device Setup Manager start |
| 12:14:16.6 | Defender 5007: konfigurasi berubah |
| Counter 12:14:08–12:14:18 | CPU guest 81–100%, antrean prosesor 10–40, DPC/interrupt ≤ 0,39% |
| Probe t = 34,3–38,7 s (12:14:12–12:14:16) | 105,7 · 57,2 · 53,9 · **157,2** · **259,3** · 116,0 · 54,6 ms |

| Jendela | Durasi | > 50 ms | > 100 ms | > 150 ms | Maks |
|---|---:|---:|---:|---:|---:|
| Reconnect RDP (12:14:06–12:14:22) | 16 s | 7 | 4 | **2** | 259,3 ms |
| Di luar jendela | 284 s | 2 | **0** | **0** | 66,8 ms |
| Pembanding 18 Des, IDE/agen terbuka (`gap-probe-180s-high.json`) | 180 s | 18 | 10 | 10 | 331,3 ms |

**Interpretasi (karakterisasi, bukan L8):**
- Jeda besar hari ini muncul saat CPU guest penuh dan antrean proses panjang, tanpa lonjakan DPC/interrupt. Itu pola
  **kontensi di dalam guest** yang dipicu reconnect sesi, bukan CPU yang diambil hypervisor dari guest yang sepi.
- Saat host sepi (284 s), tidak ada jeda > 100 ms. Ini konsisten dengan dugaan bahwa jeda 218–331 ms pada 18 Des
  terutama berasal dari beban guest (IDE/agen), bukan steal hypervisor. **Belum terbukti**, karena sampel hanya satu
  jendela 5 menit pada vCPU shared yang bebannya bergantung pada tetangga, dan probe tidak berjalan di prioritas High.
- **Implikasi untuk L8/V3:** reconnect RDP, dan kemungkinan juga aktivitas Defender, sanggup memberi jeda > 150 ms pada
  proses prioritas Normal di host 2 vCPU ini. Saat V3 berjalan, jangan connect atau reconnect RDP, dan tutup IDE,
  agen dan peramban seperti di PF-02. Kriteria L8 (150 ms, 0/30) tidak berubah.
- VPS-L8-01 **tetap terbuka**. Ukuran ini tidak meluluskan atau menggagalkan host. Hanya L8/V3 yang memutuskan.

**Opsional (keputusan owner):** ulangi probe 10 menit dengan skrip yang sudah diperbaiki (prioritas High) tanpa menyentuh
RDP sampai muncul `SELESAI`. Hasil itu memisahkan steal hypervisor dari kontensi guest. Probe Normal hari ini sudah
mewakili kondisi L8.

**Pemantauan B22 (sampai 04:27:58 UTC):** 14 sampel, 0 tidak sinkron, offset −0,343 sampai +0,542 ms. Cek silang:
time.windows.com 14/14 terukur, maks |offset| 2,01 ms; pool.ntp.org 12/14 terukur, maks 6,07 ms. Kedua proses berjalan
(PID 5284, 8636), termasuk selama probe. Belum ada reboot.

## 12. Probe kedua (prioritas High) dan pernyataan K2/K4

### 12.1 Ukur CPU bersih run 2

Dijalankan owner dengan skrip yang sudah diperbaiki (sha256 `2969c2aa…`). Probe berjalan 04:37:37–04:42:37 UTC
(12:37:37–12:42:37 waktu host). Bukti di [bukti/probe-bersih-20261219-123706/](bukti/probe-bersih-20261219-123706/);
SHA256SUMS bawaan diverifikasi ulang dan keempat berkas cocok.

| Ukuran | Run 1 (Normal, §11) | **Run 2 (High)** |
|---|---:|---:|
| `prioritas_tinggi` | false (bug) | **true** |
| Celah > 20 / > 50 / > 100 / > 150 ms | 29 / 9 / 4 / 2 | **0 / 0 / 0 / 0** |
| Maks | 259,3 ms | **< 20 ms** (ambang catat) |
| CPU guest rata / maks | 54,0 / 100% | 53,4 / 86,0% |
| Antrean prosesor maks | 40 | 22 |
| DPC / interrupt maks | 0,78 / 0,39% | 1,55 / 0,78% |
| Event RDP (LSM), Defender, System dalam jendela | reconnect 12:14 | **tidak ada** |

Puncak CPU 86% (12:37:59) dan antrean 21–22 (12:40:20) terjadi tanpa celah. Puncak 12:37:59 bertepatan dengan sampel seri
jam B22 (04:37:59 UTC).

**Interpretasi (karakterisasi, bukan L8):**
- Pada prioritas High tidak ada satu pun celah ≥ 20 ms dalam 300 s, walaupun guest sedang sibuk. Dalam jendela ini
  **tidak terlihat CPU diambil hypervisor (steal) ≥ 20 ms**. Gabungan run 1 dan 2 menunjukkan bahwa jeda > 100 ms yang
  pernah terukur berasal dari kontensi di dalam guest (IDE/agen pada 18 Des, reconnect RDP pada run 1), yang menimpa
  proses berprioritas Normal.
- Proses L8 berjalan di prioritas Normal, jadi risiko kontensi guest tetap ada. Syarat V3: tutup IDE, agen dan peramban,
  jangan connect atau reconnect RDP selama run, dan pertimbangkan jendela tanpa pemindaian Defender terjadwal.
- Batas: dua jendela 5 menit pada vCPU shared. Beban tetangga bisa berubah sesuai jam dan hari. **VPS-L8-01 tetap
  terbuka**; hanya L8/V3 (150 ms, 0/30) yang memutuskan.

### 12.2 Pernyataan owner K2/K4

Kutipan dan status dicatat di [K2_K4_PERNYATAAN_OWNER_20261219.txt](K2_K4_PERNYATAAN_OWNER_20261219.txt).
- **K2 DITETAPKAN = `44b41c81c2172cb1db05a3d9117e4f86cee7ca30`.**
- **K4: disetujui untuk SHA itu, menunggu konfirmasi nomor.** Owner menyebut OWN-20261218-K4, padahal draf bernomor itu
  di butir 5 berlaku untuk `ba16a0a`; teks untuk `44b41c8` adalah OWN-20261219-K4. Isi butir 1–4 sama. Konfirmasi satu
  kalimat dari owner akan mengubah status menjadi DITERIMA.
- Masih dibutuhkan sebelum L8: K5 (izin L8 resmi), keputusan ruang disk, persetujuan `-Apply` dan S03 yang stabil,
  serta MT5 (S14) sesudah Apply.

**B22 sampai 04:42:59 UTC:** 17 sampel, semuanya synced; offset tiga sampel terakhir −0,051 / +0,289 / +0,325 ms. Kedua
proses masih berjalan. Belum ada reboot.

### 12.3 Konfirmasi K4, K5, dan ukur ulang disk (sekitar 04:58 UTC)

- **K4 = OWN-20261219-K4 DITERIMA** owner untuk SHA `44b41c8`. Catatan nomor di §12.2 selesai.
- **K5 (izin L8 resmi) DIBERIKAN** owner untuk SHA `44b41c8`, dengan kriteria 150 ms dan 0/30 tidak berubah. K5 bukan izin
  `-Apply`. L8/V3 masih menunggu persetujuan `-Apply`, dry-run ulang pasca-Apply, preflight V2 (C: ≥ 40 GiB) dan syarat
  run (IDE/agen/peramban/MT5 tertutup, tanpa reconnect RDP).
- **Disk:** C: bebas 47,8 GiB. Item D01–D03 (±1,67 GiB, versi lama ekstensi Codex/ChatGPT dan cache VSIX-nya) sudah
  **dihapus otomatis oleh VS Code** saat dibuka ulang sesudah probe, bukan oleh agen. D11 Temp turun ke 0,018 GiB. Daftar
  per ID diperbarui di [DAFTAR_DISK_20261219.md](DAFTAR_DISK_20261219.md) §E. Tidak ada yang dihapus agen.
