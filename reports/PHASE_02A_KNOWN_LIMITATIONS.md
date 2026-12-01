# Phase 02A · Batasan dan Handoff QA

- Baseline `6511205061b80957da9a57e21801b82508137689`
- Candidate engine `89e771030daee622fa8e9a467afe89f7cc54de3e`
- Draft [PR #6](https://github.com/2013tib-droid/Xauusd/pull/6)

## Asumsi dan risiko residual

- Input adalah bid OHLC dengan timestamp open. Spread tetap mentranslasikan seluruh candle menjadi ask. Data mid atau feed yang tidak memenuhi konvensi bid memerlukan konversi sebelum dipakai. Model tidak mencakup spread aktual, biaya swap, tick size broker, requote, latensi, atau kedalaman pasar.
- Ketika open melewati stop, fill memakai open executable ditambah slippage buruk dengan ukuran penuh. Loss dapat melebihi anggaran sizing. Limit TP dan partial diasumsikan dapat diisi penuh pada level meskipun open lebih menguntungkan. Entry ditolak bila bracket sudah tidak valid pada open. Satu posisi yang terbawa memakai slot open tersebut, termasuk ketika posisi itu ditutup pada open.
- OHLC tidak menunjukkan urutan tick. Setelah memeriksa open, engine memilih SL sebelum TP, dan full exit sebelum partial intrabar. Perubahan stop akibat BE/trailing berlaku pada candle selanjutnya. Pengaturan ini dapat menghasilkan hasil berbeda dari broker yang mengamendemen stop secara intrabar.
- Time stop menghitung candle yang sudah selesai, termasuk candle entry, lalu mengirim market exit untuk open berikutnya. Invalidasi menggunakan close bid dan market exit juga pada open berikutnya. Jika data berakhir tanpa open berikutnya, likuidasi terminal memakai bid/ask close terakhir dengan biaya estimasian. Timestamp fill intrabar menandai candle tempat fill terjadi.
- Equity adalah net liquidation mark pada close, termasuk komisi tersisa dan slippage exit. Drawdown dapat melewatkan adverse excursion intrabar, termasuk sebelum exit yang untung pada candle yang sama. Gross P/L sudah memuat efek spread dan slippage.
- Minimum RR memakai executable entry dan estimasi harga stop setelah slippage, sebelum komisi. Commission-aware sizing terpisah. `undersized_policy=min` dapat melampaui risiko target. Briefing memakai harga referensi close dan estimasi komisi default, sehingga lot aktual dapat berubah pada open.
- Margin dan stop-out opsional dan dinonaktifkan secara default. Model hanya memakai notional USD / leverage dan pemeriksaan equity / margin di open dan close. Stop-out yang diputuskan pada close menjadi order open. Engine tidak memodelkan stop-out intrabar, margin tier, margin hedging, likuidasi parsial atau perlindungan saldo negatif. Sesuaikan pengaturan dengan spesifikasi broker yang sudah diverifikasi.
- Annualization tetap estimasi dengan 252 hari × 24 jam dan interval yang dipilih. Kurva return berbasis candle yang tersedia, termasuk gap antar candle. Engine tidak mendeteksi timeframe CSV. Indikator, sesi dan parameter strategi existing dipertahankan. Pada M5, window berbasis jumlah candle mencakup durasi yang lebih pendek. Briefing tetap ditujukan untuk M15.
- Paritas M15 diuji secara luas dengan fixture lama. Dukungan M5 pada fase ini diverifikasi dengan skenario eksekusi dan metrik deterministik. Fixture sintetis dan candle buatan tidak dipakai untuk menyimpulkan profitabilitas.

## Handoff untuk GPT Independent Quantitative QA

Gunakan SHA kandidat engine untuk baseline comparison dan branch PR untuk empat laporan. Status per ID C01–C04 dan H01–H10 masih terbuka karena daftar asli tidak tersedia. Jika daftar tersebut ditemukan saat review, terapkan matriks pada [laporan implementasi](PHASE_02A_IMPLEMENTATION_REPORT.md) dan sertakan alasan untuk tiap temuan di luar scope.

Tinjau perubahan dari baseline ke candidate engine dan jalankan ulang perintah dalam [laporan pengujian](PHASE_02A_TEST_REPORT.md). Verifikasi secara independen urutan fill saat gap bertabrakan dengan pending market exit, perlakuan quote SELL, break-even setelah biaya, rekonsiliasi saat partial, dan margin level saat kandidat dibuka atau stop-out dijadwalkan. Audit juga sensitivitas keputusan pass/fail terhadap equity mark dan annualization. Catat temuan berdasarkan severity, expected versus actual, serta candle minimal yang mereproduksinya. Hasil QA belum tersedia. PR tetap draft untuk review.
