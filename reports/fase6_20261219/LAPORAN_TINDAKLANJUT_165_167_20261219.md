# Tindak lanjut #164–#168 di Helipod: dry-run K2 ambang 42, kesiapan `-Apply`, L8, reboot B22 — 19 Desember 2026

**Log v2.06 · NO-GO.** Pelaksana: sesi Claude native di Helipod. Basis main `cc1f5319537c94941e102dc71c170be97de298c3` (#164 merged), yang juga memuat #163, #165, #166 dan #167. Tidak ada `-Apply`, MT5, L8/V3, preflight, collector, koneksi broker, pilot, historical backtest atau trading. Tidak ada blocker yang ditutup atau diturunkan. K2 tetap `44b41c81c2172cb1db05a3d9117e4f86cee7ca30`. Kriteria L8 tetap: deadline 150 ms, idle 0/30, kontrol `060ab84` ≥ 1/10 gagal, dan preflight C: ≥ 40 GiB.

## 1. Rekonsiliasi PR

| PR | Status | Isi | Disposisi di Helipod |
|---|---|---|---|
| #163 | merged `5c73428` | Log v2.04: CPU bersih, probe, K2 `44b41c8`, K4/K5 | Dasar laporan ini |
| #164 | merged `cc1f531` | Log v2.05: ambang S03 profil volume tunggal 46 → 42 GiB | Nilai 42 dipakai di config uji (§2). Template tracked dan SHA K2 tidak diubah |
| #165 | merged `5caa6db` | [IQA delta #158/#163/#164](../IQA_DELTA_158_163_164_20261219.md): PASS WITH LIMITATIONS (statis) | Temuan ditindaklanjuti di §3 |
| #166 | merged `e6d1206` | [Runbook pendamping Progres 8 DEMO](../PROGRES8_PILOT_DEMO_HELIPOD_C_RUNBOOK_20261219.md) (draf, NO-GO) | Tidak dijalankan. Pemeriksaan offline §2-nya mengandaikan `vps.config.psd1` sudah berprofil C:/K2/42 (lihat keputusan O-2) |
| #167 | merged `b86258b` | [Paket analisis V3/L8](../V3_L8_HELIPOD_EVIDENCE_PACK_20261219.md) (PREPARED) | Checklist dipakai di §5 |
| #168 | OPEN, head `68559e9` | Branch lama #162 dengan dua commit lanjutan | **Sudah tergantikan.** `git cherry` menandai kedua commit (`20a978c`, `68559e9`) sudah ada di main dengan patch yang sama (`9bc5f12`, `0517a3c`, lewat #163). Tidak dipakai; usul: tutup tanpa merge |

## 2. Ambang 42 dan dry-run dengan K2

**Config uji** `C:\QuantLab\config\vps.config.volume-tunggal.psd1` ([salinan](bukti/vps.config.volume-tunggal-42.psd1)). `MinDataFreeGiB = 42` ternyata sudah tertulis pukul 07:18:44 UTC, sebelum sesi ini menyentuhnya (cadangan otomatis `…pra-s03-42-20261219-151844.bak` berisi nilai 46). Sesi ini menyamakan blok komentar dengan template `cc1f531`, lalu memeriksa perbedaannya dengan template. Hanya dua yang berbeda, dan keduanya sudah diputuskan owner: `Candidate.Sha` = K2 dan NTP Tencent (VPS-CLK-01 opsi A). Config produksi `vps.config.psd1` (profil D:, `29c9f44`) tidak diubah.

**Skrip** dari worktree terlepas `C:\QuantLab\wt-s03` pada K2 (bersih). Blob `Deploy-QuantLabVps.ps1` `59f5b5e…` dan `QuantLabVps.psm1` `ca0e1bf…` identik di K2 dan main `cc1f531`. Checkout `C:\QuantLab\bootstrap` masih di `29c9f44`, jadi **tidak** dipakai.

**Hasil** ([log](bukti/dryrun-k2-42-20261219-152947.txt), [plan](bukti/dryrun-k2-42-plan-20261219-152947.json)), 07:29:49 UTC, mode DRY-RUN, tanpa perubahan (C: sebelum dan sesudah 47,580 GiB):

| Langkah | Hasil |
|---|---|
| S01 OS | SESUAI (build 20348, AMD64, server) |
| S02 CPU/RAM | SESUAI (2 CPU = lantai 2, RAM 8,0 GiB) + INFO: L8/V3 150 ms dan 0/30 wajib lulus di host ini |
| **S03 ruang** | **SESUAI**: C:\QuantLab\data di volume sistem NTFS, bebas 47,6 GiB (min sistem 40, min data 42, tidak dijumlahkan) |
| S03b alarm | SESUAI (WARN 35 < 42; CRIT 25 < WARN; CRIT data > henti collector 20 ≥ CRIT sistem 20) |
| S04 / S04b | RENCANA buat user `quantlab` / SESUAI non-admin |
| S05 | RENCANA ACL privat 10 folder |
| S06 daya | SESUAI |
| S07 / S07b W32Time | SESUAI (Automatic; NTP Tencent, poll 300) + INFO VMICTimeProvider aktif |
| S08 Windows Update | RENCANA AUOptions 3, NoAutoReboot 1 (sekarang kosong) |
| S09 / S09b | SESUAI (NLA 1; tidak ada aturan 3000/8000) |
| S10 / S10b | RENCANA Python 3.12.10 / Node 22.24.0 (hash terpatok) |
| S11 Git | SESUAI 2.56.1 |
| S12 / S13 / S13b | RENCANA worktree, venv, penunjuk `44b41c81c217` |
| S14 MT5 | **GAGAL** missing: owner memasang dan login demo (runbook §6) |
| S15 tugas | RENCANA Health/LogRotate (aktif), Collector/MT5Terminal (nonaktif) |
| **Ringkasan** | **sesuai 11, rencana 21, gagal 1, exit 1** |

**Kesiapan `-Apply`: memenuhi syarat runbook.** S01–S03/S03b SESUAI, dan satu-satunya kegagalan adalah S14. Kegagalan itu diharapkan pada mesin baru ([INSTALL_RUNBOOK §4](../../deployment/vps/docs/INSTALL_RUNBOOK.md): "S14 akan gagal sampai MT5 dipasang. Hentikan jika ada kegagalan lain"). `-Apply` tetap menunggu persetujuan owner dan keputusan O-2 (path config).

## 3. Kapasitas disk aktual dan estimasi sesudah instalasi

C: bebas ([sampel](bukti/ruang-c-20261219-0731.txt)): **51.086.200.832 B = 47,578 GiB** pada 07:31 UTC. Pada 05:02 UTC nilainya 49,341 GiB dan pada 06:22 UTC 49,290 GiB.

**Penyebab turun 1,7 GiB:** ekstensi VS Code OpenAI ChatGPT/Codex memperbarui diri pukul 07:22 UTC (26.1215.40051 → 26.1215.41732). Versi lama (1,220 GiB) masih di disk dan sudah ditandai usang di `.obsolete`. Ditambah cache VSIX baru (0,444 GiB). Pola yang sama terjadi pagi ini pada D01–D03: VS Code menghapus versi usang sendiri saat dibuka ulang. Agen tidak menghapus apa pun.

Estimasi instalasi tetap 5,1–5,9 GiB (worktree+venv per SHA ±3 GB, MT5 0,3 + 2,3–2,8 GB, Python/Node ±0,2 GB; runbook §10, belum diukur di host ini):

| Skenario sebelum `-Apply` | C: awal | Sesudah instalasi | Margin S03 (42) | Margin preflight L8 (40) |
|---|---:|---:|---:|---:|
| Sekarang, tanpa pembersihan | 47,58 | 41,68–42,48 | **−0,32 s.d. +0,48** | +1,68 s.d. +2,48 |
| VS Code dibuka ulang (versi usang 1,22 GiB hilang otomatis) | ±48,80 | 42,90–43,70 | +0,90 s.d. +1,70 | +2,90 s.d. +3,70 |
| + D12 venv diagnostik (0,32) dan cache VSIX (0,44), bila owner setuju | ±49,56 | 43,66–44,46 | +1,66 s.d. +2,46 | +3,66 s.d. +4,46 |

Tanpa pembersihan otomatis, dry-run pasca-Apply bisa **gagal S03**. Restart host (opsi A di §6) dan membuka ulang VS Code mengembalikan sekitar 1,22 GiB tanpa tindakan agen. **Risiko berulang:** setiap pembaruan otomatis ekstensi Codex sementara memakan ±1,2–1,7 GiB sampai VS Code dibuka ulang. Ini bisa terjadi di antara `-Apply` dan dry-run, atau sebelum preflight L8 (keputusan O-4). C: diukur lagi tepat sebelum dan sesudah `-Apply`, sesudah MT5, dan pada dry-run pasca-Apply. Tidak ada berkas yang dihapus untuk mengejar gate.

## 4. Temuan IQA #165 yang menyangkut Helipod

| ID | Isi | Tindak lanjut |
|---|---|---|
| IQA-INT-01 (PENDING) | #163/#164 belum terlihat merged saat review | **Selesai dicek:** keduanya di main `cc1f531`; CI #164 pada head `b150bd7` semua pass/skip by design. Nilai 42 adalah keputusan yang berlaku |
| IQA-158/164-01 (PASS statis) | Margin pasca-instalasi kecil; ukur C: aktual, S14, dry-run ulang; jangan klaim dari simulasi | C: aktual diukur (§3). Margin ternyata lebih tipis dari perkiraan #164 karena pembaruan ekstensi. Pengukuran pasca-Apply menunggu owner |
| IQA §4 | Config produksi di luar worktree memakai 42, bukan edit template atau ganti SHA | Dipenuhi pada config uji. Promosi ke `vps.config.psd1` = keputusan O-2 |
| IQA-163-01 (LIMITATION) | Probe High bukan pengganti L8 Normal; hindari reconnect RDP dan aplikasi berat | Masuk checklist §5. Prioritas L8 tidak diubah |
| IQA-160-NOTE | Penilai `--vps` bukan penerimaan final | Exit 0 penilai hanya KANDIDAT_LULUS_MENUNGGU_IQA |
| IQA §5 | B22 belum 24 jam | Status di §6 |

## 5. Persiapan L8 memakai checklist #167

| Prasyarat #167 §A | Status di Helipod |
|---|---|
| `-Apply` disetujui, pasca-Apply dry-run exit 0, S03 ≥ 42 | Dry-run pra-Apply memenuhi syarat (§2); `-Apply` menunggu owner |
| V0b worktree K2 bersih, venv S13, Node S10b | Dibuat oleh `-Apply` (S10b/S12/S13) |
| B22 ≥ 24 jam dengan ≥ 1 reboot, gap ≤ 600 s | Berjalan 4,07 jam, belum ada reboot (§6) |
| IDE, agen, peramban, MT5 tertutup; RDP tidak disambung ulang | Prosedur di bawah |
| V2 preflight resmi exit 0 dengan default | Belum (butuh `-Apply`) |
| Kontrol `060ab84` A/B berselang-seling dipatok sebelum run | Belum disiapkan; butuh worktree/venv terpisah sesudah `-Apply` (ruang ±3 GB lagi harus masuk hitungan preflight 40) |

Hal khusus Helipod:
- **Serangan tebak sandi RDP masih berjalan:** 4.239 logon gagal (4625) dalam satu jam sampai sekitar 06:24 UTC. Tiap percobaan memakai CPU guest (lsass, Security log). Pembatasan RDP ditunda owner dengan risiko diterima, jadi beban ini akan ada selama L8 (keputusan O-5).
- **Jadwal Windows berikutnya:** Windows Update scan 19 Des 13:41 UTC; Defender Signature 16:00 UTC; USO_UxBroker 21:04 UTC; Defender Scheduled Scan 21:29 UTC. Jendela L8 dipilih di luar ±30 menit dari jadwal ini dan dicek ulang sebelum run. Defender dan firewall tidak dimatikan.
- **Proses yang boleh hidup:** dua `powershell.exe` seri B22. `l8_tanpa_agen.ps1` K2 menolak VS Code, Claude, peramban (msedgewebview2 dikecualikan dan dicatat), Python lain dan MT5. Ia memeriksa dua kali sebelum start, lalu memantau tiap 5 detik. Ia **tidak** mendeteksi reconnect RDP, jadi event RDP (4624/4778/4779, TerminalServices) diekspor sesudah run untuk IQA.
- **Ruang:** kontrol `060ab84` butuh worktree dan venv tambahan. Dengan margin preflight 40 di tabel §3, satu venv tambahan ±3 GB dapat menggagalkan preflight. Ruang kontrol harus dihitung sebelum memasangnya (keputusan O-3).

Urutan owner pada hari L8 (sesudah `-Apply`, S14, dry-run pasca-Apply exit 0 dan seri B22 lengkap):
1. Simpan pekerjaan. Tutup VS Code (termasuk Claude), Codex/agen lain, semua peramban, MT5 dan terminal Python/Node. Biarkan seri B22.
2. `Get-Process Code,claude,chrome,msedge,firefox,python,terminal64 -ea 0` harus kosong.
3. Preflight V2 resmi dengan default. Gagal = berhenti dan catat, tidak diulang sampai hijau.
4. Urutan A/B 10 kontrol berselang-seling dipatok dan dicatat sebelum eksekusi (#167 §A).
5. Jalankan perintah V3 kanonik #167 §A sekali, tanpa `-TanpaBeban`, `-TanpaSuitePenuh` atau `-Ulang` selain 30. Jangan disconnect, reconnect, logoff atau reboot sampai pembungkus selesai.
6. Sesudah selesai, buka lagi VS Code + Claude dan tulis "L8 selesai". Analisis offline dengan alat #160 dari checkout terpisah (#167 §C), format #167 §D.

## 6. Reboot B22: opsi A diprioritaskan

Seri berjalan sejak 03:23:58 UTC ([snapshot 07:28](bukti/b22-clock-series-0728.csv)): 50 sampel, semuanya sinkron `time5.tencentyun.com`, |offset| maks 0,65 ms, gap maks 313 s, belum ada reboot. Seri berhenti sendiri sekitar 20 Des 09:24 UTC.

Dua syarat AUTO-PASS V1b di `Test-QuantLabVpsAcceptance.ps1` menentukan prosedurnya:
- **Gap ≤ 600 s di sekitar reboot.** Seri tidak hidup sendiri sesudah boot, jadi owner harus login dan menjalankan `Mulai-SeriJam.ps1` paling lambat 10 menit sesudah sampel terakhir.
- **Setiap sampel sinkron dari peer config.** Sampel pertama diambil saat skrip dijalankan. Bila W32Time belum sinkron, satu `synced=False` membuat V1b AUTO-FAIL dan perlu disposisi IQA.

| Opsi | Waktu (UTC / WIB) | Syarat |
|---|---|---|
| **A. Gabung dengan restart sesudah `-Apply`** (diprioritaskan; masih realistis) | 19 Des, segera sesudah `-Apply` selesai, sebelum MT5 dan dry-run pasca-Apply; reboot paling lambat 13:30 UTC (20:30 WIB) | Owner menyetujui `-Apply` dan O-2 paling lambat ±12:30 UTC, sehingga ada ±1 jam untuk instalasi (S10–S13 mengunduh Python, Node dan paket lock). Dicatat sebagai **reboot terjadwal B22** |
| **B. Reboot terpisah** (cadangan) | Minggu 20 Des 01:00 UTC (08:00 WIB); paling lambat 06:00 UTC | Bila persetujuan belum ada sampai ±12:30 UTC |

Batas 13:30 UTC: sebelum `-Apply`, kebijakan Windows Update (S08) belum terpasang. UpdateOrchestrator memindai 13:41 UTC, dan restart otomatis di tengah seri menjadi reboot tak terjadwal dengan gap panjang. Opsi A juga membuat VS Code dibuka ulang, sehingga ±1,22 GiB versi ekstensi usang kembali sebelum dry-run pasca-Apply (§3). Sabtu dan Minggu pasar emas tutup, dan tidak ada L8 atau probe yang berjalan.

Prosedur (A dan B; tidak mengubah alat):
1. Pastikan tidak ada L8, probe atau `-Apply` yang masih berjalan. Ukur C: (bukti pasca-Apply).
2. Tunggu sampel baru di `C:\QuantLab\evidence\b22-20261219\clock-series-10_3_12_104.csv` (cadence 5 menit). Dalam 30 detik sesudahnya: `shutdown /r /t 60 /c "B22 reboot terjadwal"`. Catat jamnya (UTC).
3. Sesudah boot, login RDP dan buka PowerShell. Periksa tanpa mengubah: `w32tm /query /status`. Jangan `w32tm /resync`.
4. Begitu `Source` = peer Tencent dan Last Successful Sync sesudah boot, jalankan `powershell -NoProfile -ExecutionPolicy Bypass -File C:\QuantLab\tools\Mulai-SeriJam.ps1 -Hours 26`. Bila sampai 9 menit sesudah sampel terakhir belum sinkron, jalankan juga dan catat (keputusan O-6).
5. Beri tahu agen jam reboot. Analisis B22 dilakukan sesudah ≥ 24 jam dari titik awal (paling cepat 20 Des 03:24 UTC).

## 7. Keputusan owner yang dibutuhkan

- **O-1 `-Apply`:** setujui `Deploy-QuantLabVps.ps1 -Apply` dengan K2 dan profil volume tunggal 42. Dry-run memenuhi syarat runbook (§2); estimasi margin S03 pasca-instalasi ada di §3.
- **O-2 path config:** usul agen, salin config uji (K2, C:, 42, NTP Tencent) ke `C:\QuantLab\config\vps.config.psd1` sesudah cadangan berstempel waktu, lalu `-Apply` dengan path itu. Alasannya: S15 menanamkan `-ConfigPath` ke tugas Health/LogRotate/Collector. Runbook §3, #166 §2 dan #167 §A juga membaca `vps.config.psd1`. Alternatifnya, `-Apply` langsung dengan path config uji, tetapi tugas terjadwal lalu menunjuk berkas "uji".
- **O-3 ruang kontrol `060ab84`:** worktree/venv kontrol menambah ±3 GB sesudah `-Apply` dan dapat menjatuhkan preflight 40. Usul: hitung ulang sesudah `-Apply` dan pemasangan MT5 sebelum memasangnya.
- **O-4 pembaruan otomatis ekstensi VS Code:** setiap pembaruan Codex memakan ±1,2–1,7 GiB sampai VS Code dibuka ulang. Usul: matikan auto-update ekstensi (`extensions.autoUpdate: false`) sampai L8 selesai. Ini menyangkut lane GPT, jadi butuh persetujuan. D12 (venv diagnostik, 0,32 GiB) kini boleh dihapus menurut daftar disk bila disetujui.
- **O-5 RDP selama L8:** terima beban tebak sandi dan catat sebagai risiko kontaminasi, atau batasi RDP lewat firewall cloud khusus selama jendela L8.
- **O-6 aturan sesudah boot:** jalankan seri jam begitu W32Time sinkron, atau paling lambat 9 menit sesudah sampel terakhir walau belum sinkron (lalu disposisi IQA).
- **O-7 #168:** tutup tanpa merge (sudah tergantikan oleh #163).

## 8. Yang tidak dilakukan

`-Apply`, pemasangan MT5, preflight, L8/V3, kontrol, collector, koneksi broker, pilot, historical backtest, holdout, order dan trading tidak dijalankan. Config produksi tidak diubah. Template tracked dan SHA K2 tidak diubah. Tidak ada berkas pengguna atau bukti yang dihapus. Satu-satunya berkas yang dihapus adalah cadangan duplikat yang dibuat sesi ini (`…pra-42-20261219.bak`, isinya identik dengan config saat itu). `wt-s03` dipindah dari branch #164 yang sudah merged ke K2 terlepas (bersih) untuk menjalankan skrip. Pilot, historical backtest dan trading tetap **NO-GO**.
