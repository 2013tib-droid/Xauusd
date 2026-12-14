# Kesiapan validasi historis — matriks, pembagian kerja, dan prosedur backtest diagnostik

**Tanggal:** 9 Desember 2026 (log master v1.25). **Basis:** `main` `d274123`.

> **Pembaruan 11 Desember 2026:** gunakan [matriks dan prosedur Q10](XAUUSD_Q10_PHASE04_READINESS.md) untuk status saat ini. Tabel di bawah merekam kondisi 9 Desember.

Dokumen ini hanya **persiapan**. Dokumen ini tidak mengotorisasi akuisisi historis, Phase 04 formal, optimasi
parameter, pilot realtime, paper trading, atau live trading. Semua gerbang fail-closed tetap berlaku. Urutan
TRADING_PLAN §8 juga tetap berlaku: backtest → demo → live 0,25% → risiko penuh.

## 1. Matriks kesiapan data historis

Kolom "Status" memakai bukti yang ada di repo per 9 Desember 2026. "Siapa" menunjukkan siapa yang bisa
menggerakkan butir itu.

| # | Komponen | Dibutuhkan untuk | Status | Bukti / celah | Siapa |
|---|---|---|---|---|---|
| H1 | Tick bid/ask berkualifikasi, Jan 2020 – Nov 2026 (B2) | Phase 04 formal, RQ-01 | **BLOCKED** | Belum ada akuisisi. Hak pakai, akses, kedalaman, dan semantik UTC provider belum terverifikasi. XM dan Dukascopy menolak akses dari cloud (v1.24). | Owner (laptop + broker), lalu IQA |
| H2 | Export M15 MT5 milik owner (bid OHLC) | Backtest **diagnostik** v1 saja | **PEMERIKSAAN AWAL SAJA** | Owner melaporkan `cekdata`: BOLEH LANJUT, zona `Europe/Athens`. Revisi heuristik sesi (puncak NY) yang dipakai owner **belum ada di GitHub**: `main` masih memakai cek "Asia paling sepi" (lihat §4). Candle 29 Jan 2026 17:15 server, range ≈ USD 282, belum diverifikasi. | Owner |
| H3 | Kalender berita point-in-time (B3) | Blackout §7 di Phase 04 | PROPOSED, UNQUALIFIED | [Rekomendasi kalender](XAUUSD_HISTORICAL_NEWS_CALENDAR_RECOMMENDATION.md). Sumber, lisensi, dan cakupan belum disetujui. | Owner (D3) |
| H4 | Spec broker qualified, standar dan cent/micro (B17) | Simulator RQ-01 jalur non-sintetis | NOT STARTED | Exporter baca-saja siap (`tools/owner/export_mt5_symbol_spec.py`). C1–C3 belum terjawab. | Owner (B4/B4b, C1–C2) |
| H5 | Engine riset 03B/03C di `main` (B15) | Phase 04 | ON MAIN; konfirmasi D5 menunggu | PR #31 membawa `9eb3ec4`. | Owner (D5) |
| H6 | CR-IQA-01 / bukti stop (B1) | Phase 04 | **CLOSED WITH LIMITATIONS** (v1.27) | F0 diterima owner (D1) dan direview independen ([review ulang](XAUUSD_B1_F0_B16_REREVIEW.md), PR #46). F1/F2 tercatat sebagai keterbatasan: P&L DATA_GAP cenderung optimistis. Catatan re-freeze untuk perubahan `replay.py` (F0) belum ada di `reports/phase04_refreeze/`. | Engineering (re-freeze) |
| H7 | Simulator akun kecil (B16) | RQ-01 | **KODE DITERIMA** (review ulang independen, PR #46) | [Review ulang](XAUUSD_B1_F0_B16_REREVIEW.md): 21 probe, 8/8 mutan peninjau terbunuh. Keputusan D-B16-1..3 masih terbuka. | Owner (D-B16-1..3) |
| H8 | Protokol walk-forward, holdout, embargo | Phase 04 | BEKU (protokol v2) | [Re-freeze](XAUUSD_PHASE04_PROTOCOL_REFREEZE.md). Development 2020–2023, validasi bergulir 2023–2025, **holdout terkunci 2025-01-01 – 2026-12-01**. | — |
| H9 | Biaya transaksi berkualifikasi (spread, komisi, slippage, swap) | Phase 04, RQ-01 | NOT STARTED | Bergantung pada H1 (spread dari tick) dan H4 (komisi, swap). | Owner |
| H10 | Penyimpanan arsip tick (Google Drive, backup independen) | Akuisisi penuh | B4: READY TO START; B7: NOT ESTABLISHED | Native OAuth belum dijalankan. Backup N6 hanya menghalangi penghapusan data sumber. | Owner |
| H11 | Otorisasi tertulis pilot historis dan Phase 04 (B5) | Semua eksekusi historis | **NOT GIVEN** | — | Owner |
| H12 | No-lookahead dan paritas | Semua backtest | HIJAU | `tests/test_no_lookahead.py`, `web/tests/no_lookahead.mjs` (kini juga dijalankan CI `uji`, v1.25), paritas 9 kasus / 420 trade. | — |

**Verdict kualifikasi data historis: BLOCKED.** H2 hanya pemeriksaan awal terhadap export M15. Itu bukan
kualifikasi historis penuh, karena H1, H3, H4, H9, dan H11 belum terpenuhi.

## 2. Pembagian kerja

### Bisa dikerjakan tanpa laptop owner (cloud/engineering)

| Pekerjaan | Gerbang | Catatan |
|---|---|---|
| Review ulang B16 oleh sesi peninjau | Tidak ada | Pakai [laporan penyelesaian](XAUUSD_B16_FIX_COMPLETION.md). Peninjau bukan sesi engineering ini. |
| Perbaikan F0 (B1), **setelah** owner memilih opsi "perbaiki" | Keputusan owner D-F0 | Perubahan kecil di `xauusd/research/replay.py` yang meniru jalur M1. Karena `source_tree` registry re-freeze berubah, butuh catatan re-freeze. |
| Menyambungkan simulator RQ-01 ke keluaran trade Phase 04 (format unit dengan `fold` dan `skip_reason`) | Tidak ada untuk kode; **tidak ada hasil** sebelum B5 | Butuh pemetaan alasan penolakan 03C (keputusan D-B16-2). |
| Fixture sintetis multi-fold untuk RQ-01 | Tidak ada | Generator sudah punya parameter `folds`. |
| Menegakkan `--until` sebagai default (fail-closed), bila owner memilihnya | Keputusan owner D-H1 | Lihat §3. |

### Benar-benar butuh owner

| Pekerjaan | Kenapa owner | Perkiraan waktu |
|---|---|---|
| Push revisi lokal `cekdata.py`, `test_cekdata.py`, `DATA.md`, `mt5_palsu.py` | Berkasnya hanya ada di mesin owner | 5–10 menit |
| Verifikasi manual candle 29 Jan 2026 17:15 (range ≈ USD 282) | Butuh terminal MT5 dan sumber pembanding | 10–15 menit |
| Export spec GOLD standar dan cent/micro (B4, B4b) | Akun MT5 owner | 15 menit |
| Pertanyaan ke support XM (C1–C3) | Akun dan identitas owner | 10 menit kirim, lalu menunggu |
| Keputusan tertulis D1, D5, D6, D-F0, D-B16-1..3, D-H1 | Wewenang owner | 1 pesan |
| Google OAuth native, N1, N4–N5 | Laptop Windows owner | ± 1 jam |
| Otorisasi tertulis B5 | Wewenang owner | — |

## 3. Prosedur backtest diagnostik (terpisah dari Phase 04 formal)

Backtest diagnostik memakai CLI v1 (`python -m xauusd.run`) pada export M15 MT5. Tujuannya hanya memeriksa
alur data, kelayakan lot minimum (§3.2), dan perilaku engine pada data nyata. Hasilnya **bukan** bukti edge,
**tidak boleh** dipakai memilih strategi atau mengubah parameter, dan tidak menggantikan Phase 04.

**Aturan yang dipegang:**

1. **Hanya jendela development.** Gunakan `--until 2023-01-01`. Jendela 2023–2025 adalah validasi bergulir dan
   2025-01-01 – 2026-12-01 adalah holdout terkunci. Melihat hasil di sana mengontaminasinya. Sejak v1.25, CLI
   mencetak peringatan bila data melewati batas itu, dan `cekdata` menyarankan `--until 2023-01-01`.
2. **Parameter bawaan, tidak dicari.** Tidak ada percobaan berulang dengan parameter berbeda. Satu run per
   strategi, dengan perintah yang dicatat sebelum hasilnya dilihat.
3. **Biaya konservatif.** Spread, komisi, dan slippage bawaan CLI berlaku sampai spec broker qualified.
   Lot minimum 0,01 tetap dipakai (`--undersized skip`), dan jumlah setup yang dilewati dilaporkan.
4. **Tanpa lookahead.** Sinyal dikonfirmasi di close bar dan dieksekusi di open bar berikutnya. Dikunci
   `tests/test_no_lookahead.py` dan `web/tests/no_lookahead.mjs` (keduanya dijalankan CI `uji`).
5. **Provenance.** Simpan `data/cek_data.txt`, `data/hasil_backtest.txt`, dan SHA-256 berkas export
   (`Get-FileHash data\XAUUSD_M15.csv`). Data pasar tidak di-commit.
6. **Laporkan apa adanya.** Kalau strategi BELUM LOLOS, itu hasilnya. Win rate > 60% adalah target riset,
   bukan alasan mengubah apa pun.

**Kalau export MT5 tidak punya bar sebelum 2023-01-01** (MT5 sering menyimpan histori M15 terbatas), backtest
diagnostik yang bersih tidak bisa dijalankan. `xauusd.run --until 2023-01-01` akan menolak berjalan. Pilihan untuk
owner ada di keputusan D-H1, laporan konsolidasi v1.25.

**Perintah Windows (PowerShell, dari folder repo):**

```powershell
python -m xauusd.cekdata --data data/XAUUSD_M15.csv --source-tz Europe/Athens | Tee-Object data/cek_data.txt
Get-FileHash data\XAUUSD_M15.csv -Algorithm SHA256 | Tee-Object data/hash_export.txt
python -m xauusd.run --data data/XAUUSD_M15.csv --source-tz Europe/Athens --strategy all --until 2023-01-01 --export data/hasil_trade.csv | Tee-Object data/hasil_backtest.txt
```

## 4. Hasil pemeriksaan data MT5 owner — rekonsiliasi

| Klaim owner | Yang ada di GitHub | Status |
|---|---|---|
| VERDIKT DATA: BOLEH LANJUT | Tidak ada keluaran yang di-commit (memang tidak boleh). | Dilaporkan owner, belum bisa direproduksi dari repo |
| Zona `Europe/Athens` (Market Watch 17:34 vs HP 22:34 WIB, selisih 5 jam = UTC+2 musim dingin) | `KANDIDAT` di `cekdata.py` memuat `Europe/Athens`. Tabel tugas 3 di `tugas.html` memetakan selisih 5 jam ke `Europe/Athens`. | Konsisten |
| Cek jeda harian mendukung Athens | Ada di `main` (`cek_zona`, jadwal New York 17:00) | Konsisten |
| Heuristik "Asia paling sepi" diganti "puncak aktivitas sesi New York" | **Tidak ada.** `main` (`4186bd8`, satu-satunya commit `cekdata.py`) masih memakai `_asia_sepi`, dan hasilnya **STOP** bila Asia bukan sesi paling sepi. Tidak ada cabang di GitHub yang memuat revisi itu. | **BELUM DIPUBLIKASIKAN** |
| Candle 29 Jan 2026 17:15 server, range ≈ USD 282 | `cek_lonjakan` menandai bar > 15× median range sebagai catatan. Datanya tidak ada di repo. | Perlu verifikasi manual owner. Jangan dihapus atau dikoreksi tanpa bukti. |

Akibatnya: hasil BOLEH LANJUT owner belum bisa direproduksi dari repo. Kalau owner menjalankan `cekdata` dari
`main`, verdiktnya bisa berbeda. Revisi heuristik juga mengubah gerbang STOP, sehingga perlu ditinjau sebelum
dipakai. Engineering tidak menulis ulang revisi itu dari deskripsi, karena hasilnya bisa menyimpang dari yang
dijalankan owner.

**Cara memverifikasi candle ekstrem (tanpa mengubah data):**
1. Di MT5, buka chart XAUUSD M15, tekan F2 (History Center) atau gulir ke 29 Jan 2026 17:15 jam server.
2. Catat O/H/L/C bar itu dan dua bar di kiri-kanannya. Ambil tangkapan layar.
3. Bandingkan dengan M1 di jam yang sama: kalau range M1 menyusun lonjakan yang sama, kemungkinan besar
   volatilitas nyata. Kalau hanya satu tick tunggal yang jauh (spike tanpa M1 pendukung), itu kandidat bad tick.
4. Cocokkan dengan kalender berita hari itu. Konversinya: 17:15 server (UTC+2 di Januari) = 15:15 UTC =
   22:15 WIB = 10:15 New York. Rilis yang jatuh di jam itu mendukung volatilitas nyata, tetapi tidak
   membuktikannya.
5. Kirim catatan dan tangkapan layar. Disposisinya dicatat di laporan; data sumber tidak diubah.
