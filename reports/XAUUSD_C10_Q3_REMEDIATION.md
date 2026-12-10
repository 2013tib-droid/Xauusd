# C10 — Remediasi engineering Q3-F1–F5

Phase 04 **BLOCKED**. Pilot realtime **NO-GO**. Data historis **NOT QUALIFIED**. Profitabilitas **UNKNOWN**. Bukti engineering hanya dari data sintetis. Q12 menunggu QA independen.

## Provenance dan integrasi

- Baseline review Q3: `6a11d6fbf04372ccb764216a8506d1e171cadfb`. Bukti dan tes dari draft #68 pada `5d316887427553fe26e962736ed242903fe957ee` dipertahankan. Verdict independen baseline tetap FAIL.
- Basis engineering: `808c9b3feb00790fdf632f3b53744b4ba551c1a2`, merge #65 (Q7). Cabang `codex/c10-q3-remediation` membawa #68. C10/Q12 dan log v1.40 memakai nomor setelah reservasi C8 (#65), C9/Q11 (#67) dan v1.39 (#69).
- #69 (`3a08afd3b4c572fa030dabceaf4d0ff02351c882`) membawa #66 serta remediasi Q6-F1 dan C7. #67 dan #69 tetap paralel. Perubahan status keduanya dicatat sebagai bukti di cabang masing-masing. Jika owner mengubah urutan merge, rekonsiliasi log/papan kerja, matriks dan dashboard per bagian lalu jalankan ulang uji pada head baru. Jika C10 digabung dengan ancestry #68, disposisi #68 perlu diselaraskan oleh owner. Persetujuan owner diperlukan sebelum merge.

## Perubahan

| Temuan | Implementasi |
|---|---|
| Q3-F1 | ENTRY, EXIT, INCOMPLETE dan ledger trade ber-ID diperiksa sebelum indeks menerima entri kedua. Set identitas terminal harus menyamai ENTRY. Timestamp observasi UTC direkonsiliasi dengan waktu buka/tutup dan arah trade dengan sinyal. Setiap sinyal ber-entry hanya boleh dikonsumsi sekali. Unit memakai `source_id` dan ledger mencatat juga skip/pengecualian. Generator sintetis memeriksa batas fold dan regenerasi ledger bersama digest unit. Akun yang gagal rekonsiliasi ditolak secara atomik. |
| Q3-F2 | Pembaca acuan dan API evaluasi operasional menolak acuan sintetis, jendela di luar DEVELOPMENT, gerbang 03C tertutup, atau bukti independen yang belum tersedia. Flag dan hash dari pengirim acuan tidak membuktikan kelayakan. Bahkan bila gerbang 03C dibuka sendiri, evaluasi tetap BLOCKED sampai tersedia mekanisme verifikasi independen. Perbandingan fixture tetap tersedia melalui `analisis_sintetis`, dengan status operasional BLOCKED dan tanpa rekomendasi naik tahap. |
| Q3-F3 | Duplikasi waktu entry pada akun satu posisi atau pengulangan `trade_id` ditolak. Untuk jurnal fill, risiko, P&L net dan R dihitung terpisah dari angka yang dilaporkan. Risiko anggaran memakai maksimum antara risiko hasil rekonsiliasi dan risiko deklarasi. Akuntansi memakai hasil yang sudah ditutup sebelum entry berikutnya. Batas rugi harian/mingguan dan jeda setelah loss memakai waktu selesai. Audit ulang meregenerasi pelanggaran. |
| Q3-F4 | Floor pada grid lot tanpa epsilon promosi. Kasus dekat batas diperiksa kembali secara rasional dari anggaran dan komponen biaya asli. Batas lot broker ikut dibulatkan secara konservatif. Kalkulator kelayakan memakai grid rasional untuk semua baris. |
| Q3-F5 | Carry positif masuk ke risiko rencana berdasarkan allowance rollover. Bridge 03C mendasarkan allowance pada batas waktu strategi yang sudah ada, dari waktu entry dan jadwal rollover yang dipasok. Simulator membebankan carry aktual pada P&L. Rollover berbiaya yang melebihi allowance menandai jalur censored. Kredit swap tidak menambah anggaran. Kalkulator menerima `--nights` dan menolak menghitung carry positif yang tarifnya tidak tersedia. |

Untuk format fill, gunakan kolom jurnal lama ditambah `trade_id`, `exit_time_wib` (ISO lokal WIB tanpa offset), `exit_fill` (USD/oz), `commission_usd` dan `financing_usd` (biaya aktual USD per trade, swap negatif adalah kredit), `planned_execution_cost_usd` dan `planned_financing_usd` (allowance biaya USD total per trade sebelum entry). Harga `entry` adalah fill, sehingga spread/slippage yang sudah ada dalam harga fill tidak dibebankan ulang. Risiko dihitung dari jarak entry ke SL pada harga eksekusi, kuantitas, dan kedua allowance; biaya aktual dikurangkan dari P&L berbasis dua fill. Selisih deklarasi R di atas 0,01 R menandai pelanggaran. Jurnal legacy masih dapat dibaca untuk diagnostik; proyeksi P&L legacy berasal dari deklarasi yang tidak dapat direkonsiliasi. Perbandingan diagnostik mewajibkan ekuitas awal.

## Bukti dan batasan

- Baseline #68, `--runxfail`: **36 lulus, 9 gagal** pada assertion yang dimaksud.
- C10: **45/45** tes independen lulus. Perubahan pada tes Q3 asli sebatas melepas delapan dekorator strict xfail yang mencakup sembilan kasus. **14/14** probe engineering tambahan lulus. Empat mutasi akuntansi (ceil, komisi, compounding, drawdown) dan satu mutasi overlap kembali terdeteksi.
- Paritas JS/Python: 9 kasus, 420 trade, 30.000 bar sintetis; 4.308 cek JS tanpa lookahead pada 8.000 bar; 48 kasus eksekusi, 14 konfigurasi tidak sah, 2 annualisasi, 4 batas presisi, dan fixture regenerasi cocok.
- Matriks [QA §3](XAUUSD_Q3_INDEPENDENT_REVIEW.md#3-oracle-usd-100) mempertahankan 12 keputusan MIN_LOT pada SL USD 12/21 per oz dan risiko 0,5/1/2/3/5/7%. Standard 100 oz/lot, minimum 0,01, step 0,001, leverage 1:1000, mid ilustratif USD 2.000, biaya pulang-pergi USD 0,30/oz dan carry nol pada fixture dasar. Seluruh saldo tetap USD 100. Aturan strategi dan jarak stop acuan tetap.
- Input pasar, backtest historis dan holdout berada di luar cakupan. Tidak ada optimasi parameter, akuisisi data pasar, MT5, pilot atau trading.
- Unknown financing, perubahan tarif, gap, harga fill dan slippage di luar model tetap dapat menghasilkan rugi lebih besar. Carry `nights` pada fixture lama tanpa allowance diperlakukan sebagai asumsi skenario, sehingga hasilnya bersyarat. Input CSV qualified lama dengan debit carry memerlukan `carry_nights` yang terikat digest. Fold sintetis diperiksa terhadap jadwal generator; jalur historis memerlukan batas fold dari sumber independen. Model jurnal memakai satu posisi, USD dan ukuran kontrak engine. CSV manual tidak membuktikan kebenaran fill atau biaya dari sumber eksternal.
- Forward tetap terkunci sampai ada sumber tepercaya yang mengikat digest acuan, bukti dan keputusan kualifikasi dari pihak independen, strategi/versi aturan, risiko yang dibekukan dan waktu pemilihan sebelum evaluasi, serta jendela DEVELOPMENT yang diizinkan. Belum ada acuan berkualifikasi atau trust root yang disetujui.

## Handoff QA independen

Untuk sesi Codex terpisah dari penulis C10. Ambil head draft dan catat SHA. Cek bahwa bukti #68 dan semua assertion tetap ada. Jalankan baseline `5d31688` dengan `python -m pytest -q --runxfail tests/test_q3_independent.py`, lalu ulangi pada head tanpa `--runxfail` bersama `tests/test_q3_remediation.py`. Bangkitkan probe baru secara independen:

1. Gandakan atau swap event/trade/sinyal, uji offset UTC ekuivalen, terminal salah, rentang fold pada dua batas, ledger yang dimodifikasi, dan akun yang memiliki pengamatan quote setelah exit.
2. Coba klaim DEVELOPMENT dan HOLDOUT, hash buatan, metadata yang hilang, dan pemanggilan API langsung. Verifikasi bahwa membuka satu gerbang tetap tidak memberi kelayakan.
3. Cocokkan P&L dan risiko dengan oracle terpisah pada long/short, loss lintas hari/minggu, overlap, fill yang hilang, duplikasi ID, pengulangan audit dan ekuitas berjalan.
4. Bandingkan step di bawah, tepat dan di atas ambang dengan oracle rasional. Ulangi kondisi stressed, maksimum lot, compounding fixed/adaptive dan 12 baris matriks USD 100.
5. Uji debit carry, kredit, triple rollover, allowance terlampaui, biaya tidak tersedia dan gap. Verifikasi bahwa gap dapat menghasilkan loss di atas anggaran dan tetap dicatat sebagai risiko eksekusi.
6. Ulangi mutasi, regresi Python, paritas JS/Python dan cek workflow exact-head. Catat verdict Q12 terpisah. Pertahankan gerbang dan ajukan hasil ke owner untuk keputusan.
