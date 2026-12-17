# Progres 7 finalisasi dan kesiapan Progres 8 · 17 Desember 2026 (log v1.90; semula v1.89 di PR #138, dinomori ulang saat rekonsiliasi dengan #137)

Dijalankan di laptop owner (Windows 11, Python 3.12.10 AMD64, PowerShell 5.1), 13.40–14.20 WIB, jaringan
hotspot ponsel (bukan Wi-Fi kantor GUEST). Kandidat kode = main `aa6aaa4de7a755a90c5037b359519aad55df3bf4`
(#134). Cabang ini ditumpuk di atas head #136 `139b06e` agar v1.86–v1.88 tidak dikerjakan ulang.

**Tidak dilakukan:** historical backtest, membuka holdout, ekspor data pasar, menyentuh MT5/broker, panggilan
Drive/OAuth, upload/restore, sinyal, trading, penghapusan data, resync jam, perubahan registry/layanan.
Drive A/B/C dan L8 15 Des tidak diulang.

## 0. Temuan integrasi: v1.86–v1.88 belum ada di main

#135 di-merge ke `codex/progres7a-mig-e-01-20261217` pada 06:55:29Z, 15 detik **sesudah** cabang itu masuk main
lewat #134 (06:55:14Z). Akibatnya main `aa6aaa4` masih log v1.85; isi #135 (`3b398a6`) dan #136 (`139b06e`,
draft, base cabang #135) belum di main. Hitungan 14/17 dan 15/22 dari v1.88 tetap **kandidat sesudah
integrasi**. Tindakan owner: arahkan ulang base #136 ke `main` lalu merge, kemudian PR ini (base juga bisa
diarahkan ke `main` sesudahnya).

## 1. Hasil terukur

| # | Butir arahan | Hasil | Status |
|---|---|---|---|
| 1 | Sinkronisasi | main `aa6aaa4`; #134 dan #135 merged, #136 draft terbuka; log main v1.85, #136 v1.88 | selesai |
| 2 | B22 | Pembacaan tunak 5 j 45 m sesudah power-on (sinkron NTP terakhir 13:55): offset **+0,129…+0,141 s** di 3 server (time.google.com, time.windows.com, peer aktif), pool.ntp.org 6/6 timeout. `diagnosa_jam_boot.ps1`: maks 0,1312 s, **B22 TIDAK TERPENUHI**. Uji formal sesudah restart **tidak dijalankan** di sesi ini (lihat §2) | **FAIL** (tetap) |
| 3a | Preflight resmi pada `aa6aaa4` | 2 GAGAL: RAM bebas 0,79 GiB (< 2), CPU 29% (> 25%), karena VS Code, Claude, Chrome, Edge terbuka. 12 syarat lain OK (HEAD, worktree bersih, venv 3.12.10, pip check, disk 162,6 GiB, MT5 tertutup, charger, W32Time NTP, UDP 123) | FAIL informatif; preflight sah hanya pada prosedur tanpa agen |
| 3b | Review kandidat L8 | #120 (perbaikan DC-IQA-01) di main sejak 16 Des **tanpa review independen** dan tanpa A/B native | **BLOCKED** |
| 3c | Izin uji L8 | belum diminta: gate review dan B22 belum terpenuhi | — |
| 3d | L8/W-NAT resmi | **tidak dijalankan** (gate 3b, dan stop-rule B22) | NOT RUN |
| 3e | Runbook Paket B langkah 1 (log L8 15 Des, read-only) | Alat `analisis_l8_log.py` membaca **0 recovery** karena log PS 5.1 berformat UTF-16 LE (temuan **L8-ANL-01**, diperbaiki §3). Sesudah perbaikan: 6/6 `SDK_TIMEOUT` DC-IQA-01 (idle 21/23/24, L1 1/3, L2 1) = **ADMISSION menghabiskan slack** (admission 19,8–147,3 ms, slack 19,5–19,7 ms); eksekusi p99 130,6–130,9 ms | data diagnostik; konsisten dengan sasaran #120, bukan bukti perbaikan |
| 3f | Langkah 2 (tes skrip PS 5.1) | `uji_l8_proses.ps1` dan `uji_diagnosa_jam.ps1`: **Semua tes lulus**, exit 0 | PASS native |
| 3g | Langkah 4 (uji kering pembungkus, L8-WRAP-01) | `l8_tanpa_agen.ps1 -UjiKering`: DITOLAK agen (claude 3, code 14) **dan** peramban (chrome 18, msedge 5); msedgewebview2 dikecualikan; `exit_pembungkus=0`, L8 tidak dipanggil | **PASS native** |
| 4 | B8/B13 | Bukti recovery normal, watermark, liveness dan bridge berasal dari run L8; L8 tidak berjalan. Bukti fail-closed/0 yatim 15 Des tetap satu-satunya | **PIA** (tetap) |
| 5a | WIN-PIN-01 delta | Checkout standar `core.autocrlf=true` (gitconfig sistem). Kontrol `963f084`: hash 3 pin ≠ blob, `matriks` **exit 2** (pin ditolak). Kandidat `aa6aaa4`: hash 3/3 = blob (`6f470e18…`, `38b02609…`, `90a3d780…`), `matriks` **exit 3** (BLOCKED wajar, 0/11) | **PASS native** |
| 5b | HIST-EXP-01 + ekspor-dev (#117/#122) | `tests/test_delivery_d.py` + `tests/test_kualifikasi_ekspor_dev.py` pada `aa6aaa4`: **60 passed** (45,2 s), fixture sintetis, tanpa SDK/MT5/data | **PASS native** |
| 6 | OAuth (metadata) | Lihat §4. Grant asli diperkirakan berakhir **17 Des ±22:08 WIB** | dicatat |
| 7 | Checklist Progres 8 | §5 | disiapkan |
| 8 | Izin pilot | **Tidak diajukan**: gate belum terpenuhi | — |
| 9 | Stop-rule | B22 gagal ambang → berhenti, rekomendasi VPS (V1b); tidak ada pengulangan, ambang tidak diubah | diterapkan |

## 2. Keputusan berhenti B22

Arahan 9 meminta berhenti bila B22 kembali gagal, tanpa mengulang sampai hijau. Ambang B22 (|offset| < 0,1 s,
sinkron otomatis, tanpa resync) tidak terpenuhi bahkan dalam keadaan tunak hampir enam jam sesudah sinkron.
Ini memperkuat temuan 15 Des (−0,43 s, 45 menit) dan 17 Des pagi (0,15–0,74 s). Restart dari keadaan ini
tidak bisa memperbaiki slew yang sudah konvergen di atas ambang. Uji formal sesudah restart karena itu tidak
dijalankan, dan L8 tidak dilanjutkan. Bila owner tetap ingin pembacaan formal (misalnya sebagai bukti
penutup sebelum pindah ke VPS), berkas klik-ganda `Desktop\XAUUSD-langkah\B22_ukur_jam_sesudah_restart.cmd`
menjalankan `diagnosa_jam_boot.ps1` (read-only) tiga kali: segera, +22 dan +42 menit. Hasilnya dicatat apa
adanya dan tidak diulang.

Pembacaan ini dilakukan di hotspot ponsel. Asimetri latensi seluler dapat menambah bias stripchart, tetapi
tiga server berbeda memberi nilai yang konsisten (0,129–0,141 s), dan B22 menilai host apa adanya.

## 3. Perbaikan L8-ANL-01 (LOW, alat diagnostik)

`uji_l8_native.ps1` dan `ab_dciqa.ps1` menulis log lewat `*> $log`. Di Windows PowerShell 5.1 itu
menghasilkan UTF-16 LE ber-BOM. `analisis_l8_log.py` membaca UTF-8, sehingga semua baris tidak cocok dan
laporan berisi `log: 44`, statistik kosong, `SDK_TIMEOUT recovery: (tidak ada)`. Analisis yang ditulis
pembungkus ke `analisis_l8.txt` pada run native mana pun ikut kosong.

Perbaikan: `read_log()` mendeteksi BOM UTF-16 (LE/BE) dan UTF-8-sig. Tes regresi
`test_powershell51_utf16_log_is_read` **gagal** pada kode lama dan **lulus** sesudah perbaikan (5/5).
Tidak ada perubahan pada `xauusd/`, kontrak 150 ms, empat slot, atau ambang mana pun. Butuh review
independen seperti perubahan alat lainnya.

### Temuan sampingan A9-WIN-01 (LOW, tidak diperbaiki)

`tools/owner/tests/test_collect_drive_a9_evidence.py` (helper rehash A9 dari #135) di Windows 3.12.10: **2 failed, 2 passed, 1 skipped** (`test_match_without_writes`, `test_mismatch_not_pass` → `Refused: FILE_CHANGED`). Helper membandingkan `st_dev, st_ino, st_size, st_mtime_ns, st_ctime_ns` dari `lstat` dan `fstat`; probe sederhana tidak mereproduksi selisih, jadi penyebab pasti belum terkunci. Helper tidak dijalankan pada bukti asli dan tidak diperlukan lagi (A9 diterima dari log sesi, v1.87–v1.88). Jangan menjalankannya di Windows sebelum diperbaiki dan diuji di runner Windows.

## 4. OAuth Drive · metadata saja

Tidak ada dekripsi DPAPI, panggilan jaringan atau perintah Drive. Waktu dibaca dari stempel berkas
(`installation.locked` dibuat pada authorize pertama instalasi). Mode Testing Google: refresh token berlaku
7 hari sejak grant.

| Instalasi | Authorize (dari `installation.locked`) | Perkiraan kedaluwarsa | Catatan |
|---|---|---|---|
| `DriveOAuth` (asli) | 10 Des 22:08:28 WIB | **17 Des ±22:08 WIB** | `state.dpapi` terakhir ditulis 12 Des 11:41 (refresh tidak memperpanjang 7 hari) |
| `DriveOAuth-OA-NAT-03-a` | 14 Des 21:21:41 | ±21 Des 21:21 | bukti lane A |
| `DriveOAuth-OA-NAT-03-b` | 15 Des 22:59:45 | ±22 Des 22:59 | bukti lane B |
| `DriveOAuth-OA-NAT-03-c` | 15 Des 23:10:36 | ±22 Des 23:10 | bukti lane C |

Perkiraan, bukan konfirmasi: status sebenarnya hanya terbukti lewat perintah Drive, yang tidak dijalankan.
Pilot Progres 8 tidak memakai Drive. Rekomendasi sesuai MIG-E-06: biarkan grant laptop kedaluwarsa kecuali
owner memutuskan reauthorize; VPS memakai grant baru, tidak menyalin store.

## 5. Checklist Progres 8 (pilot diagnostik 2 jam)

Sumber aturan tetap [runbook pilot](../docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md) dan
[kesiapan 15 Des](native_delivery_20261215/KESIAPAN_PROGRES_8_PILOT.md). Kolom "17 Des" hanya memuat yang
dicek hari ini tanpa broker.

| # | Prasyarat | 15 Des | 17 Des | Status |
|---|---|---|---|---|
| 1 | Izin tertulis owner (akun, durasi, budget, abort) | belum | belum diajukan (gate 2–4 gagal) | **BLOCKED** |
| 2 | L8 native PASS (150 ms, 4 slot, recovery, fail-closed) | FAIL 3/30 | tidak dijalankan; #120 belum direview | **FAIL** |
| 3 | B8/B13 diterima IQA | PIA | tidak berubah | **PIA** |
| 4 | Jam: NTP, \|offset\| < 0,1 s | FAIL | FAIL 0,129–0,141 s tunak | **FAIL** |
| 5 | Akun DEMO, trading terkunci | PASS 14 Des | tidak disentuh (tanpa broker); verifikasi ulang di T−30 menit pilot | PASS (bukti 14 Des) |
| 6 | Konektivitas broker | PASS Wi-Fi rumah | hotspot ponsel belum diuji untuk MT5; NTP/HTTPS jalan | PASS rumah · hotspot belum |
| 7 | Satu checkout terpatok | `963f084` | worktree kandidat `aa6aaa4` bersih, HEAD = SHA (preflight OK) | PASS |
| 8 | Host: RAM ≥ 2 GiB, CPU ≤ 25%, charger | PASS sesudah browser ditutup | FAIL saat agen terbuka (0,79 GiB, 29%); charger OK, baterai 0% | ulang tanpa agen |
| 9 | Batasan terbuka diketahui (R51-IQA-03, containment) | INFO | tidak berubah | INFO |

Tambahan kesiapan:

- **Storage:** C: bebas 162,6 GiB; budget runbook 350/700 MiB di atas semua proyeksi sintetis 2 jam.
- **Konfigurasi collector:** `tick_capture mt5-batch --help` pada `aa6aaa4` memuat semua flag runbook
  (`--db --symbol --environment "DEMO LIVE" --min-free-mib --journal-budget-mib --poll-seconds
  --reattest-seconds --reconcile-bid`). Flag baru sejak R5.3: `--closures` (JSON interval penutupan) dan
  `--utc-provider` (default dua host HTTPS yang harus sepakat). Runbook tidak memakai keduanya; default
  dipertahankan. `--reconcile-bid` tetap tidak dipakai.
- **Terminal MT5:** `C:\Program Files\MetaTrader 5\terminal64.exe` 5.0.0.6380, tertutup selama sesi.
- **Emergency stop:** Ctrl+C sekali → tunggu `collector_stopped`; bila > 60 s, `Stop-Process -Id <pid
  collector>` saja; worker ikut mati lewat Job Object kill-on-close (`sdk_worker.py`, tes
  `test_phase_05c_r3_iqa_delta.py`); periksa 0 yatim; jangan hapus journal/`-wal`/`-shm`/log; tidak ada
  pengulangan pada sesi yang sama.
- **Batas yang tidak berubah:** tidak ada order, sinyal, LIVE, atau `--reconcile-bid`.

**Verdict Progres 8: NO-GO.** 4 dari 9 prasyarat tidak terpenuhi (1 izin, 2 L8, 3 B8/B13, 4 B22). Izin
tertulis pilot tidak diajukan karena syarat pengajuannya (gate terpenuhi dan bukti diterima reviewer) belum ada.

## 6. Hitungan

Tidak ada baris Progres 7 atau Fase 6 yang naik di PR ini. Hitungan kandidat v1.88 (15/22, 14/17) berlaku
sesudah #136 terintegrasi. Baris 21 Progres 7 ("FAIL checkout standar") kini punya bukti native PASS pada
`aa6aaa4`, sudah dihitung PASS sejak 15 Des, jadi hitungan tidak berubah. Penerimaan independen bukti hari ini
belum ada; penulis laporan ini tidak menilai dirinya sendiri.

## 7. Blocker tersisa dan jalur rekomendasi

1. **B22 (laptop):** FAIL struktural. Selesaikan di VPS (V1b, jam pusat data) sesuai #121/#131; ambang tetap.
2. **Review independen #120** (DC-IQA-01) dan L8-ANL-01, lalu A/B native (OWN-20261216-01) dan run L8 resmi
   baru dengan izin tertulis, di host yang lolos B22 (VPS).
3. **B8/B13:** mengikuti L8 + IQA.
4. **Integrasi #136 ke main** (temuan §0), lalu PR ini.
5. **MIG-E-01:** CI Windows hosted + penerimaan independen sebelum S13 (tidak berubah).
6. **B7/C1-25:** NOT ESTABLISHED (tidak berubah).
7. **Keputusan owner:** grant OAuth laptop (biarkan kedaluwarsa atau reauthorize), sewa/provision VPS,
   pembacaan B22 formal opsional.

## 8. Bukti

[`progres7_final_20261217/`](progres7_final_20261217/): 16 berkas tersamar (LF, `* -text`) + `SHA256SUMS.txt`.
Asli tetap di `%USERPROFILE%\xauusd_evidence\p7final_20261217\`, `…\l8run_20261217-140855-aab847\` dan
`…\clk_20261217-141100-f605d3\`. Worktree `%LOCALAPPDATA%\QuantLab\winpin-cand-aa6aaa4` dan
`winpin-ctl-963f084` dipertahankan untuk pemeriksaan ulang.
