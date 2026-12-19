# Helipod: `-Apply` S01–S13, reboot B22, MT5, S14/S15 (log v2.07)

**Log v2.07 · NO-GO.** Pelaksana: sesi Claude native di Helipod, bersama owner (reboot, MT5). Basis main `cc1f531`; PR #169 (lanjutan v2.06). K2 tetap `44b41c81c2172cb1db05a3d9117e4f86cee7ca30`. Kriteria L8 tetap: deadline 150 ms, idle 0/30, kontrol `060ab84` ≥ 1/10 gagal, preflight C: ≥ 40 GiB. Tidak ada blocker yang ditutup. Pilot, historical backtest dan trading tetap **NO-GO**.

Semua angka ruang dalam GiB (2^30 byte), sama dengan `(Get-PSDrive C).Free / 1GB` yang dipakai S03 dan preflight.

## 1. Urutan kejadian (UTC, 19 Des 2026)

| Waktu | Kejadian | Bukti |
|---|---|---|
| 07:45:38 | O-2: config uji ambang 42 disalin ke `C:\QuantLab\config\vps.config.psd1` sesudah cadangan `…pra-o2-volume-tunggal-20261219T074538Z.bak`. Dry-run produksi 07:45: hasil sama dengan dry-run uji | [dryrun-prod-20261219-154545.txt](bukti/dryrun-prod-20261219-154545.txt) |
| 07:58:03–08:06:11 | O-1: `Deploy-QuantLabVps.ps1 -Apply` S01–S13b dari worktree K2, config produksi. Sesuai 12, diubah 16, gagal 0, exit 0 | [apply-s01-s13](bukti/apply-20261219/apply-s01-s13-20261219-155802.txt), [deploy-history](bukti/apply-20261219/deploy-history-20261219-0806.jsonl), [current.json](bukti/apply-20261219/current.json) |
| 08:08:41.9 | Sampel seri jam terakhir sebelum reboot | [seri 09:35](bukti/b22-clock-series-0935.csv) |
| 08:08:58 | Reboot terjadwal B22, opsi A | [reboot.txt](bukti/apply-20261219/reboot.txt) |
| 08:10:17 | Boot | `LastBootUpTime` |
| 08:15:35 | Owner menjalankan `Mulai-SeriJam.ps1` (seri PID 7116, cek-silang PID 2156, rc 0) tanpa `w32tm /resync`. Sebelumnya `w32tm /query /status`: time5.tencentyun.com, stratum 3, root dispersion 8,01 s | [jalan.log](bukti/b22-jalan-0935.log) (UTF-16), laporan owner |
| ±08:21–08:57 | Owner, login sebagai `quantlab`: pasang MT5, salin ke `C:\QuantLab\mt5`, login demo, atur Options > Experts, tutup MT5 | §4 |
| 09:30:11 | Dry-run dari `wt-s03` (K2): S01–S14 SESUAI, hanya S15 RENCANA | [dryrun-20261219-093009.txt](bukti/s14-s15-20261219/dryrun-20261219-093009.txt) |
| 09:31:11 | `-Apply -Only S15` **GAGAL** di tugas pertama, Access is denied. Tidak ada tugas yang terdaftar | [apply-s15](bukti/s14-s15-20261219/apply-s15-20261219-093110.txt), [diagnosa](bukti/s14-s15-20261219/s15-s4u-diagnosa.txt) |

## 2. Apakah S04–S13 benar-benar terterapkan

Ya. Dry-run 09:30 menunjukkan semua langkah S04 sampai S13b `[SESUAI]`: user `quantlab` ada dan bukan Administrator (S04/S04b), sepuluh folder ACL privat (S05), Windows Update 3/1 (S08), Python 3.12.10 (S10), Node v22.24.0 (S10b), worktree terlepas `C:\QuantLab\wt\44b41c81c217` bersih (S12), venv dari lock dengan `pip check` bersih (S13) dan `current.json` = K2 (S13b). `deploy-history.jsonl` mencatat `step-applied` untuk setiap langkah itu dan `deploy-finished` dengan `failed 0`.

Angka ruang yang tampak janggal (48,396 sesudah reboot, lebih tinggi dari 47,578 sebelum `-Apply`) bukan tanda langkah terlewat. 47,578 adalah ukuran 07:31. Saat `-Apply` mulai, 07:58:03, C: sudah 48,834, karena versi lama ekstensi VS Code Codex sudah dibuang (v2.06 §3). Rinciannya:

| Titik | C: bebas | Selisih |
|---|---|---|
| 07:31 (v2.06) | 47,578 | |
| 07:58:03, sebelum `-Apply` | 48,834 | +1,256 (ekstensi Codex lama dibuang VS Code) |
| 08:06:11, sesudah `-Apply` S01–S13 | 48,146 | −0,688 |
| sesudah reboot, sebelum MT5 (owner) | 48,396 | +0,250 (berkas sementara/pagefile dilepas saat reboot) |
| sesudah MT5 (owner) | 46,868 | −1,528 |
| 09:31:16, sesudah S15 gagal | 46,866 | −0,002 |

Ukuran terpasang yang terukur: venv K2 0,319, Node 0,093, Python 0,040, worktree 0,018, repo bare 0,011, downloads 0,047. Estimasi v2.06 untuk instalasi (5,1–5,9 GiB) jauh terlalu tinggi: S10–S13 memakai 0,69 dan MT5 1,53, total ±2,2.

## 3. Seri jam di sekitar reboot (B22)

Snapshot [`b22-clock-series-0935.csv`](bukti/b22-clock-series-0935.csv) memuat 74 sampel (03:24:01 sampai 09:31:08). Pemeriksaan V1b menurut `ACCEPTANCE_CHECKLIST.md` §V1b:

| Syarat V1b | Hasil |
|---|---|
| Gap ≤ 600 s, termasuk reboot | Gap reboot **415,8 s** (08:08:41,9 → 08:15:37,7). Gap lain 232–313 s. **Lulus** |
| Timestamp naik ketat, boot tidak sesudah sampel | Lulus; boot 08:10:17,5 berada di antara dua sampel |
| Semua sampel sinkron dari peer config | 74/74 `synced=True`, sumber time1–time5.tencentyun.com. **Lulus** |
| Offset terukur, < 0,1 s | Sebelum reboot (58 sampel) maks \|offset\| 0,65 ms. Sesudah reboot (16) maks **28,8 ms**, di sampel pertama 08:15:37; sesudah itu ≤ 5,6 ms. **Lulus** |
| ≥ 1 reboot dalam seri | 1 reboot terjadwal. **Lulus** |
| ≥ 24 jam | Belum: titik awal 03:24 UTC, jadi paling cepat 20 Des 03:24 UTC. Seri `-Hours 26` berhenti sendiri ±20 Des 10:15 UTC |
| Tanpa resync manual | Tidak bisa dibuktikan dari CSV. Owner melaporkan tidak ada `/resync` |

Cek silang [`b22-clock-crosscheck-0935.csv`](bukti/b22-clock-crosscheck-0935.csv): sesudah reboot 31/32 terukur, maks \|offset\| 29,3 ms (time.windows.com) dan 28,2 ms (pool.ntp.org), keduanya di 08:15:37, sama dengan seri utama. Satu galat `0x800705B4` (timeout pool.ntp.org), jenis yang sama dengan 7 galat sebelum reboot. Pada 09:28 UTC: stratum 3, root dispersion 0,034 s, sumber time3.tencentyun.com.

**Catatan untuk IQA.** Saat seri dimulai, root dispersion W32Time masih 8,01 s, tetapi `synced=True` dan offset terukur 28,8 ms. Offset kecil yang terukur itu, bukan dispersion, yang dinilai V1b. Penilaian akhir B22 tetap sesudah 24 jam dan tidak otomatis lulus. AUTO-PASS bukan penerimaan native.

## 4. MT5 dan penyimpangan instalasi

Runbook §6 meminta MT5 *dipasang ke* `C:\QuantLab\mt5`. Installer XM tidak menawarkan pilihan folder dan memasang ke `C:\Program Files\MetaTrader 5`. Owner menyalin hasilnya dengan `robocopy /E` ke `C:\QuantLab\mt5`. **Penyimpangan ini dicatat:** S14 hanya memverifikasi tanda tangan `terminal64.exe` di `InstallDir`, dan itu lulus, tetapi asal salinan adalah folder instalasi lain, bukan instalasi langsung.

Verifikasi agen 09:34 UTC ([mt5-config-verifikasi.txt](bukti/s14-s15-20261219/mt5-config-verifikasi.txt)):
- `C:\QuantLab\mt5\terminal64.exe`: Authenticode Valid, CN=MetaQuotes Ltd., penerbit Sectigo Public Code Signing CA E36, thumbprint `5A64A7AED24C33DED342D01D01FA5286F06DA6DC`, versi 5.0.0.6415, SHA-256 `4E2D3CD1…E5B3DDF3`.
- `mt5setup.exe` (Downloads `quantlab`): Valid, thumbprint sama, versi 5.0.0.6380. Terminal memperbarui diri ke 6415 sesudah instalasi, sesuai catatan config bahwa build tidak bisa dipatok.
- **Salinan di Program Files:** di laporan owner isian [SUDAH/BELUM] masih kosong. Kondisi host: tidak ada entri uninstall MetaQuotes (HKLM, WOW6432Node, HKU `quantlab`), tidak ada pintasan, dan folder hanya berisi `terminal64.exe` (0,158 GiB; hash sama dengan salinan). Kesimpulan sementara: tampaknya sudah di-uninstall dengan satu berkas tersisa. **Owner perlu mengonfirmasi.** Sisa berkas itu belum dihapus.
- Laporan owner, tidak diverifikasi agen: build 5.00 build 6415 (18 Des 2026); dijalankan `/portable`; login demo XMGlobal-MT5 2; Options > Experts: Allow algorithmic trading **OFF**, "Disable algorithmic trading via external Python API" tercentang, daftar DLL imports dan WebRequest kosong; MT5 ditutup (09:34: tidak ada proses `terminal64`).
- Sesi `quantlab` masih *disconnected* (belum sign out) sejak 08:21. Sebelum L8, sesi ini perlu di-sign out supaya tidak ada proses pengguna lain di host.

## 5. S14 dan S15

**Dry-run 09:30 (K2, config produksi; SHA-256 config sama dengan `bukti/vps.config.volume-tunggal-42.psd1`):** sesuai 29, rencana 4, gagal 0, exit 10. S03 SESUAI dengan 46,9 GiB. S14 SESUAI (Valid, MetaQuotes, 5.0.0.6415). Empat baris S15 RENCANA: Health dan LogRotate aktif; Collector dan MT5Terminal nonaktif (`Collector.Enabled = $false`, `Mt5.AutoStart = $false`). Ini syarat runbook §6 langkah 7 untuk menerapkan S15.

**`-Apply -Only S15` 09:31 gagal fail-closed** pada tugas pertama (`\QuantLab\Health`, logon S4U): *Access is denied*, lalu `DEPLOY_STOPPED_BEFORE_S15`. Tidak ada tugas yang terdaftar, tidak ada entri baru di `deploy-history.jsonl`, dan ruang tidak berubah.

**Penyebab** ([diagnosa](bukti/s14-s15-20261219/s15-s4u-diagnosa.txt)):
- Sesi agen elevated (Administrator, High Mandatory Level).
- Uji dengan tugas dummy nonaktif, yang langsung dihapus lagi: Administrator/Interactive berhasil, `quantlab`/S4U ditolak dengan galat yang sama.
- `SeBatchLogonRight` ("Log on as a batch job") di host hanya dimiliki Administrators, Backup Operators dan Performance Log Users. `quantlab` tidak memilikinya. Tugas S4U membutuhkan hak ini.
- Di K2 tidak ada langkah yang memberikan hak itu: S04 membuat user, S15 mendaftarkan tugas S4U.

Ini **cacat K2 (temuan DEPLOY-S15-01)**: di Windows Server dengan kebijakan bawaan, S15 tidak bisa diterapkan. Akibatnya V0a (dry-run exit 0, S01–S15 SESUAI) dan runbook §7 (Health aktif) terhambat. L8 sendiri tidak membutuhkan tugas S15. Agen tidak mengubah kebijakan keamanan host dan tidak mengubah kode K2; lihat keputusan O-8.

## 6. Ruang untuk kontrol `060ab84` (O-3)

Dasar: C: bebas **46,866 GiB** (09:31:16 UTC, sesudah MT5). Kontrol membutuhkan worktree `060ab84` dari repo bare `C:\QuantLab\repo` (commit ada; leluhur K2) dan venv Python 3.12.10 terpisah dengan paket setara kandidat (runbook L8 §3). `060ab84` tidak punya lock VPS sendiri, jadi venv dipasang dari lock K2 supaya `pip freeze` sama.

| Komponen | Dasar ukuran | GiB |
|---|---|---|
| worktree `060ab84` | tree 13,0 MB; worktree K2 terukur 0,018 | 0,02 |
| venv kontrol | venv K2 terukur 0,319 (lock sama) | 0,32 |
| cache pip tambahan | cache Administrator sudah 0,082; paket sama | 0–0,08 |
| basetemp dan bukti 10 run | perkiraan | ≤ 0,10 |
| **Jumlah** | | **0,34–0,52** |

| Skenario | Sisa C: | Margin preflight 40 | Margin S03 data 42 |
|---|---|---|---|
| Sesudah kontrol, perkiraan terukur | 46,35–46,53 | +6,3 s.d. +6,5 | +4,3 s.d. +4,5 |
| Konservatif: jumlah × 2 (1,04) | 45,83 | +5,8 | +3,8 |
| Konservatif + pembaruan ekstensi Codex (−1,7) | 44,13 | +4,1 | +2,1 |
| Perkiraan lama v2.06 (±3 GB) | 43,87 | +3,9 | +1,9 |

Kesimpulan: kontrol `060ab84` muat di semua skenario, termasuk perkiraan lama ±3 GB, dan tidak menjatuhkan preflight 40 maupun S03 42. **Belum dihitung:** `npm install`/build dist untuk suite penuh L8 langkah 3 di worktree kandidat (belum diukur), dan pertumbuhan data history MT5 portable. Sisa `terminal64.exe` di Program Files (0,158) dan D12 (venv diagnostik 0,320) bisa membebaskan 0,48 bila disetujui. Kontrol belum dipasang; pemasangannya tetap menunggu izin owner (O-3).

## 7. Keputusan owner

- **O-3 kontrol `060ab84`:** ruang cukup (§6). Setujui pemasangan worktree dan venv kontrol, sebelum jendela L8.
- **O-8 baru, S15 / DEPLOY-S15-01.** Pilihan:
  - (a) Beri `quantlab` hak "Log on as a batch job" secara manual (`secpol.msc` > User Rights Assignment, atau `secedit`). Catat sebagai perubahan host di luar K2, lalu `-Apply -Only S15` dan dry-run ulang exit 0. Cepat; hak ini hanya mengizinkan logon batch, tidak menambah keanggotaan grup.
  - (b) Perbaiki di kode: langkah S04c yang memberi hak itu secara idempoten, lewat PR, tes dan review. Butuh SHA baru dan K2 baru.
  - (c) Tunda S15 sampai sesudah L8. L8 tidak membutuhkan tugas Health/LogRotate, dan tanpa tugas tiap 5 menit host lebih tenang selama L8. V0a tetap terbuka.
  - Usul agen: (c) untuk jendela L8, lalu (b), karena (a) membuat host berbeda dari K2 tanpa jejak di kode. (a) bisa dipakai bila owner ingin V0a segera.
- **O-9 MT5 di Program Files:** konfirmasi status uninstall, dan apakah sisa `C:\Program Files\MetaTrader 5\terminal64.exe` boleh dihapus.
- **O-10 sesi `quantlab`:** sign out sebelum L8.
- Tetap terbuka dari v2.06: O-4 (auto-update ekstensi VS Code), O-5 (RDP selama L8), O-6 (sudah dipakai: seri dimulai saat W32Time melapor sinkron), O-7 (#168).

## 8. Yang tidak dilakukan

L8/V3, preflight, kontrol `060ab84`, collector, koneksi broker oleh agen, pilot, historical backtest, holdout, order dan trading tidak dijalankan. Agen tidak mengubah kebijakan keamanan host, kode atau SHA K2, maupun config produksi. Tidak ada berkas pengguna atau bukti yang dihapus. Yang dibuat lalu dihapus lagi hanya dua tugas uji nonaktif dan folder `\QuantLabUji\`. Pilot, historical backtest dan trading tetap **NO-GO**.
