# Amandemen 01 preregistrasi USD 100 — akun cent/micro, lalu tambah modal

**Tanggal:** 7 Desember 2026. **Status:** keputusan owner tercatat. Ambang pada bagian 3 masih **USULAN** dan perlu
konfirmasi owner. Amandemen ini dicatat sebelum ada data historis qualified, hasil OOS, atau holdout yang dilihat,
sesuai klausul amandemen di [preregistrasi](XAUUSD_SMALL_CAPITAL_PREREGISTRATION.md). Peninjauan tetap diperlukan.

## 1. Keputusan owner

> "Oke aman, pake akun cent kalo nanti gabisa apa ditambahkan modalnya" — owner, 7 Desember 2026.

Tafsiran yang dicatat:
1. **Varian utama:** modal USD 100 di akun **cent/micro**, yaitu kontrak emas yang lebih kecil dari 100 oz per lot.
2. **Cadangan:** kalau varian utama tidak bisa dipakai (definisi di bagian 3), **modal awal dinaikkan** menurut tangga
   tetap di bagian 4.

Preregistrasi sudah menyebut bahwa kontrak kecil atau akun cent "membutuhkan bukti broker dan sensitivitas
preregistrasi berlabel terpisah". Amandemen ini adalah catatan itu.

## 2. Kenapa ini perlu (fakta, bukan hasil backtest)

TRADING_PLAN §3.2 mencatat SL wajar XAUUSD M15 sekitar **USD 12–21/oz**. Tabel di bawah menunjukkan modal minimum
agar lot minimum 0,01 muat di anggaran risiko. Biaya pulang-pergi diasumsikan 0,30 USD/oz (asumsi tabel
preregistrasi). Rumusnya `(SL + biaya) × lot_min × oz_per_lot ÷ risiko`, dihitung dengan
`xauusd.smallcap.spec.required_equity`.

| Risiko | Standar (0,01 lot = 1 oz), SL 12 | Standar, SL 21 | Cent ilustratif (0,01 lot = 0,01 oz), SL 12 | Cent ilustratif, SL 21 |
|---|---|---|---|---|
| 0,5% | 2.460 | 4.260 | 24,60 | 42,60 |
| 1% | 1.230 | 2.130 | 12,30 | 21,30 |
| 2% | 615 | 1.065 | 6,15 | 10,65 |
| 3% | 410 | 710 | 4,10 | 7,10 |
| 5% | 246 | 426 | 2,46 | 4,26 |
| 7% | 176 | 304 | 1,76 | 3,04 |

Angka dalam USD. Di akun standar, **tidak satu pun** arm 0,5–7% bisa menjaga risikonya dengan modal USD 100 pada SL
wajar. Itu sebabnya varian cent dibutuhkan. Ukuran kontrak cent di kolom kanan hanya **ilustrasi**: rasio
sebenarnya harus diambil dari spesifikasi akun cent/micro XM lewat `tools/owner/export_mt5_symbol_spec.py`.

## 3. Kapan varian cent dinyatakan "tidak bisa" (USULAN, perlu konfirmasi owner)

Varian cent gugur kalau salah satu terjadi, dan diputuskan **hanya** dari spesifikasi broker dan distribusi jarak
stop di **periode development** (2020–2022 menurut protokol v2). OOS, validasi, holdout dan P&L tidak boleh dipakai.
1. Broker tidak menyediakan akun cent/micro untuk emas, atau tidak menyediakan akun demo-nya untuk dibuktikan.
2. Spesifikasi akun itu (kontrak, lot min, margin, stop-out, komisi, swap, spread tipikal) tidak bisa
   dikualifikasi dari bukti broker.
3. Pada arm risiko **1%**, lebih dari **20%** (usulan) peluang development ter-skip karena lot minimum.

## 4. Tangga modal cadangan (dibekukan sekarang)

USD **100 → 250 → 500 → 1.000 → 2.000**. Semua anak tangga dihitung dan dilaporkan; tidak ada yang disembunyikan.
Modal yang dipakai sebagai skenario utama adalah anak tangga **terkecil** yang lolos kriteria 3.3 dengan spesifikasi
broker yang qualified. Pemilihannya tidak pernah berdasarkan profit, win rate, drawdown, atau hasil OOS/holdout.
Simulator mendukung ini lewat `--initial-equity`. Ambang 50% capital loss dan "berakhir di atas modal awal" ikut
diskalakan ke modal awal.

## 5. Yang tidak berubah

- Semua kriteria penerimaan: win rate > 60% sebagai target, ekspektansi positif, floor 30 trade per arm, 300 trade OOS
  untuk kualifikasi strategi, DSR/PBO, stress, dan pelaporan censored.
- 12 arm (fixed/adaptive × 0,5–7%). Risiko 5–7% tetap skenario riset, bukan izin live.
- Arm USD 100 di akun standar **tetap dilaporkan**, walaupun hampir semua peluangnya ter-skip, supaya faktanya tidak
  hilang.
- Biaya akun cent bisa berbeda (spread, komisi, swap). Biaya itu wajib masuk spesifikasi dan stress yang sama.
- Gerbang: data qualified, kalender, otorisasi Phase 04, dan urutan TRADING_PLAN §8 (backtest → demo → live 0,25% →
  risiko penuh). Akun cent tidak mempercepat urutan ini.

## 6. Tindakan owner yang muncul dari amandemen ini

- **C2:** cek apakah XM menyediakan akun **Micro/cent** untuk GOLD. Kalau ada, buka **akun demo** jenis itu.
- **B4:** jalankan `export_mt5_symbol_spec.py` sekali lagi saat login ke akun demo cent/micro tersebut, dengan
  `--out` ke folder lain, lalu kirim kedua JSON (standar dan cent).
- **D6:** konfirmasi atau ubah ambang 20% di bagian 3 dan tangga modal di bagian 4.
