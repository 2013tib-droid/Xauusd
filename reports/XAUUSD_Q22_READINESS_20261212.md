# Q22 — Kelayakan USD 100 (aritmetika independen)

Basis main `2bfa0ab50f6c92a69da147da3788c9fc9997e91a`, 12 Des 2026. Audit dokumenter/statik, bukan eksekusi historis, native atau trading. Tidak ada data pasar/holdout dibuka.
Verdict: Standard MIN_LOT untuk 12/12 skenario bahkan sebelum biaya; Micro/Cent belum qualified. Baca spec draft owner GOLD pada main: kontrak 100 oz, min 0.01, step 0.001, max 50, leverage 1000, stop-out 20, komisi/slippage/financing null, qualified false. Template GOLDmicro seluruh field kunci null. Tidak ada pemilihan broker atau izin risiko 5–7%.

Oracle: exposure minimum = contract_size × min_lot = 1 oz; loss floor = exposure × stop; equity minimum = loss / rate. Dengan biaya nonnegatif, nilai ini batas bawah saja. Stress ilustratif biaya pulang-pergi 0.30 USD/oz (bukan tarif broker).

| Risiko | Anggaran USD | Equity min SL12 tanpa biaya | Equity min SL21 tanpa biaya | Equity min SL12 +0.30 | Equity min SL21 +0.30 |
|---|---:|---:|---:|---:|---:|---:|
| 0.5% | 0.50 | 2400.00 | 4200.00 | 2460.00 | 4260.00 |
| 1% | 1.00 | 1200.00 | 2100.00 | 1230.00 | 2130.00 |
| 2% | 2.00 | 600.00 | 1050.00 | 615.00 | 1065.00 |
| 3% | 3.00 | 400.00 | 700.00 | 410.00 | 710.00 |
| 5% | 5.00 | 240.00 | 420.00 | 246.00 | 426.00 |
| 7% | 7.00 | 171.43 | 300.00 | 175.71 | 304.29 |

Pada harga sintetis 4000 dan leverage 1000, margin indikatif min lot USD 4 (bukan hasil order_calc_margin, bukan bukti stop-out). Margin cukup tidak berarti risiko cukup. Micro ilustratif 1 oz/lot dan min 0.1 menghasilkan 0.1 oz, loss 1.2/2.1 USD sebelum biaya; ini hipotesis, bukan spec XM yang qualified. Pada 1% USD100 keduanya gagal. 5–7% hanya riset. Dilarang memaksa stop lebih pendek.

Temuan statik Q22-F1: kelayakan.py mengabaikan komisi null dalam lots_at/evaluate_profile dan menampilkan DIHITUNG serta unknown_fields; ini aritmetika indikatif yang sudah dilabeli, bukan keputusan kelayakan lengkap. Usulan: label eksplisit lower bound/conditional pada setiap baris yang memakai biaya tak diketahui, jangan gunakan output untuk kualifikasi. Q12-F1/F2 tetap membutuhkan review terpisah; audit ini tidak mengklaim reproduksi simulator atau perbaikan. Tidak menjalankan pytest; angka tabel dihitung dari rumus independen. B17 tetap terbuka.

Rekonsiliasi v1.48 — 24 nilai equity dan enam anggaran cocok dengan perhitungan desimal. Pembulatan tabel ke sen terdekat untuk ilustrasi. Tidak ada profil yang dikualifikasi.
