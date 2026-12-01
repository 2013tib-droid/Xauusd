# Phase 02A · Resolusi Independent Quantitative QA

- Baseline Phase 02A `6511205061b80957da9a57e21801b82508137689`
- Kandidat yang diaudit `89e771030daee622fa8e9a467afe89f7cc54de3e`
- Kandidat engine revisi `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b`
- Branch `feature/quantlab-phase-02a-engine` · [Draft PR #6](https://github.com/2013tib-droid/Xauusd/pull/6)

SHA revisi menunjuk kode, tes, dan fixture yang diverifikasi. Tiga laporan delta ditambahkan melalui commit dokumentasi di atasnya. Keempat temuan terkonfirmasi secara independen pada kandidat yang diaudit.

| Temuan | Root cause dan hasil sebelum patch | Perilaku revisi dan bukti lokal |
|---|---|---|
| QA-01 · HIGH | Cabang full TP keluar sebelum mengevaluasi partial. Contoh BUY 2650 × 0,50 lot ditutup seluruhnya pada 2654 untuk +USD 200. | Partial limit 2652 mengisi 0,25 lot untuk +USD 50. Residual 0,25 lot di 2654 menghasilkan +USD 100. Total +USD 150. SELL cermin juga +USD 150. |
| QA-02 · HIGH | Excursion mengaktifkan BE walau level stop sudah berada di sisi yang salah terhadap quote close. Amendemen juga dapat mengambil alih exit yang baru dijadwalkan. | Stop baru harus lebih ketat dan tetap berada di sisi protektif quote close. BUY dengan close 99,5 melewatkan BE 100 dan berhenti pada SL awal 98, sehingga P/L berubah dari −50 ke −100. Sinyal market exit mencegah amendemen baru pada close yang sama. |
| QA-03 · HIGH | Daily/weekly R hanya menerima total trade saat final exit. Partial +0,5R sebelum pergantian periode membuat residual −0,5R periode baru terlihat sebagai 0R. | Setiap fill menambah net realised R pada hari WIB dan minggu ISO WIB fill, dibagi initial trade risk USD. Pada limit 0,5R entry berikutnya diblokir. Rekonsiliasi trade tetap menjumlahkan seluruh fill dan finalisasi tidak membukukan total R kembali. |
| QA-04 · MEDIUM | `summarise` membulatkan nilai sebelum `passes` membandingkan ambang. PF 1,2996, DD 15,004%, dan expectancy 0,14996R masing-masing keliru lulus. | Summary menyimpan nilai mentah. Ketiga contoh gagal dan nilai tepat 1,3, 15%, 0,15R lulus dengan sampel 200. Format CLI/dashboard menangani pembulatan tampilan. |

## Urutan fill dan amendemen

1. Evaluasi SL dari quote open. Gap stop diisi pada quote open dengan slippage adverse.
2. Jika SL belum terpicu, proses partial limit yang sudah marketable di open, lalu full TP yang sudah marketable. Kedua limit diisi pada level order. Partial hanya berlaku jika letaknya benar-benar lebih dekat dari full TP dan kedua bagian memenuhi minimum lot.
3. Exit market yang telah dijadwalkan dan stop-out open diproses sebelum range intrabar. Stop-out open memperhitungkan ukuran posisi tersisa setelah fill limit pada open. Stop lama yang sudah aktif tetap dapat terpicu di open.
4. Jika posisi bertahan ke intrabar, SL yang tersentuh didahulukan saat urutan ambigu. Jika SL tidak tersentuh, partial limit yang tercapai dieksekusi sebelum residual TP. Partial yang sudah terisi pada open tetap sah meskipun SL tersentuh sesudahnya.
5. Pada close, prioritaskan keputusan stop-out, invalidasi, dan time stop untuk open berikutnya. Hanya posisi yang berlanjut dapat mengamendemen BE/trailing. Untuk BE, level = entry + arah × (komisi per lot / ukuran kontrak + slippage stop). BUY memeriksa close bid di atas BE. SELL memeriksa close ask di bawah BE. Level yang ditolak dapat diajukan lagi jika candle kemudian memenuhi excursion dan validitas. Amendemen berlaku mulai quote open berikutnya. EOD memakai aturan likuidasi terminal.

## Perubahan kode

- `xauusd/engine.py` dan `web/js/engine.js` menyelaraskan partial limit, validasi stop, dan pembukuan fill.
- `xauusd/metrics.py` dan `web/js/metrics.js` mengembalikan summary mentah dan memakai penjumlahan yang lebih stabil untuk batas verdict. CLI Python membulatkan di format laporan. Dashboard sudah memformat nilai tampilan.
- `tests/test_phase_02a.py`, `web/tests/engine_cases.json`, dan `web/tests/engine_regression.mjs` memuat 22 skenario order/risiko baru serta 4 uji ambang per runtime.
- `web/tests/make_fixture.py`, `web/tests/expected.json`, dan `web/tests/parity.mjs` memperbarui golden output dan menambahkan perbandingan verdict.
- `README.md` menjelaskan kebijakan patch. Laporan Phase 02A sebelumnya merekam kandidat yang diaudit. Bagian ini menjelaskan perilaku revisi.

## Risiko residual

OHLC masih tidak menunjukkan urutan tick, kedalaman pasar, atau antrean order. Limit mengasumsikan ukuran order bisa diisi pada level dan tanpa price improvement; rasional gap ini konservatif tetapi bukan model mikrostruktur. BE mengompensasi biaya estimasian untuk lot tersisa pada fill tanpa gap. Gap dan perubahan biaya dapat membuat hasil negatif. Hari dan minggu memakai stempel candle fill dalam WIB. Untuk fill intrabar pada candle yang tidak sejajar batas kalender, waktu fill aktual tidak tersedia. Verdict memakai nilai floating-point hasil perhitungan, sehingga data dalam beberapa ULP dari threshold masih sensitif terhadap representasi angka.

Lihat [delta test](PHASE_02A_DELTA_TEST_REPORT.md) dan [delta parity](PHASE_02A_DELTA_PARITY_REPORT.md). Review delta independen masih menunggu.
