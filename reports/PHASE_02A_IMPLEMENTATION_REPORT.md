# Phase 02A · Engine Correctness

- Baseline `6511205061b80957da9a57e21801b82508137689` dari `main`
- Candidate engine `89e771030daee622fa8e9a467afe89f7cc54de3e`
- Branch `feature/quantlab-phase-02a-engine`
- Draft [PR #6](https://github.com/2013tib-droid/Xauusd/pull/6)

Candidate SHA menunjuk commit kode dan tes yang diuji. Laporan ditambahkan melalui commit dokumentasi di atasnya.

## Root cause dan perubahan perilaku

| Area | Baseline dan root cause | Candidate |
|---|---|---|
| Entry-bar SL/TP | Loop menguji SL/TP posisi lama sebelum membuat posisi, sehingga posisi baru melewatkan seluruh range entry bar. | Admission diputuskan pada open sebelum range intrabar diproses. SL dan TP bisa terisi pada entry bar. SL mendapat prioritas ketika kedua level tercapai intrabar dan urutan ambigu. |
| Re-entry | Exit intrabar mengosongkan posisi sebelum loop mengeksekusi sinyal lama pada open yang sudah berlalu. | Jika posisi terbawa ke suatu open, posisi tersebut memakai slot open. Sinyal baru dari close setelah exit dapat masuk pada open berikutnya. |
| Spread | Entry BUY menambah spread, tetapi SELL menutup dan memicu bracket pada bid. | Bid OHLC menjadi input. Ask = bid + spread. BUY masuk ask dan keluar bid. SELL masuk bid dan keluar ask. SL/TP adalah level order absolut pada quote exit. |
| Gap dan slippage | Stop selalu diisi di level SL. Engine mengabaikan slippage. | Open diperiksa sebelum range. Gap stop diisi pada quote open dengan slippage. Stop intrabar diisi pada level dikurangi slippage dalam arah yang merugikan. TP dan partial diperlakukan sebagai limit pada levelnya tanpa perbaikan harga. |
| Timing close | Invalidasi dan time stop diputuskan sekaligus diisi pada close yang memicu keputusan. | Keputusan close menjadi market order pada open berikutnya. Bracket yang sudah aktif diproses lebih dulu pada quote open. Likuidasi akhir data adalah aturan terminal tersendiri. |
| Sizing | Denominator hanya memakai jarak harga × 100 oz. Lot cap bisa lepas dari grid. | Estimasi risiko per lot mencakup jarak harga dari fill entry, slippage stop, dan komisi round-turn. Lot dibulatkan turun, dibatasi grid, minimum, dan maksimum. Konfigurasi `min` tetap dapat melampaui anggaran risiko. Kedua sisi partial wajib memenuhi lot minimum. |
| Minimum RR | Strategi hanya memeriksa rasio pada close referensi, sehingga gap/spread dapat membuat fill melanggar ambang. | Engine memeriksa reward ke TP terhadap stop fill estimasian dari entry executable, sebelum komisi. Default memakai ambang strategi atau 1,5. Order yang gagal diperiksa dilewati. |
| Break-even | Kode menggeser stop dalam blok partial dan hanya memeriksa apakah threshold BE tersedia. | Threshold BE dipakai langsung dan independen dari partial. BE menutup komisi yang tersisa dan estimasi slippage stop pada fill tanpa gap. Amendemen BE/trailing efektif pada candle berikutnya. |
| Equity dan drawdown | Kurva bernama equity sebenarnya berisi balance, dan peak risiko diperbarui saat finalisasi trade. | Balance mencatat fill terealisasi. Equity akhir candle adalah balance + estimasi P/L likuidasi posisi tersisa pada bid/ask setelah komisi dan slippage exit. Peak dan drawdown memakai equity. |
| Rekonsiliasi dan metrik | Trade menyimpan net P/L tanpa biaya dan fill yang dapat diaudit. Sharpe memakai faktor M15 tetap. | Ledger menyimpan fill, gross P/L dan komisi. Profit factor historis tetap net. Gross profit factor dan gross P/L ditambahkan. Sharpe memakai timeframe M5 atau M15. |
| Validasi dan margin | Input numerik dan grid lot bisa invalid. Engine tidak punya pemeriksaan pendanaan margin. | Engine memvalidasi parameter angka dan lot. Margin opsional = notional / leverage. Kandidat yang tidak terdanai dilewati. Stop-out opsional berdasarkan persen equity terhadap margin memproses open dan close sesuai aturan timing. |

Satuan spread dan slippage adalah USD per oz. Kontrak existing 100 oz/lot dipertahankan. Gross P/L adalah P/L harga fill sebelum komisi, sehingga spread dan slippage sudah tercermin di dalamnya. Partial adalah order limit tetap yang ditentukan dari entry dan initial risk distance. Ketika full exit terpicu intrabar, engine menutup seluruh sisa posisi sebelum mempertimbangkan partial.

Time stop menghitung candle yang selesai sejak entry, termasuk candle entry. Default tetap 12 candle. Ambang kelulusan strategi tetap profit factor net ≥ 1,30, expectancy ≥ 0,15R, drawdown equity ≤ 15%, dan aturan jumlah sampel existing 100/200. Strategi dan parameter sinyal tidak diubah.

## Matriks temuan audit C01–C04 dan H01–H10

Definisi asli setiap ID belum tersedia dalam materi Phase 02A, riwayat repo, pencarian GitHub, atau diskusi PR #5 dan #6. Karena isi dan scope setiap temuan belum dapat ditetapkan, status per ID masih **BELUM TERVERIFIKASI**. Reviewer perlu mencocokkan daftar audit asli dengan perubahan dan bukti di bawah sebelum menetapkan **FIXED** atau **DEFERRED**.

| ID audit | Status | Bukti yang diperlukan |
|---|---|---|
| C01 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| C02 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| C03 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| C04 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H01 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H02 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H03 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H04 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H05 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H06 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H07 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H08 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H09 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |
| H10 | BELUM TERVERIFIKASI | Deskripsi asli temuan dan kriteria penerimaan |

### Cakupan dengan bukti yang dapat ditinjau

| Referensi prompt Phase 02A | Status | Bukti |
|---|---|---|
| A1–A2 dan A5, kronologi dan prioritas SL | IMPLEMENTED | Entry-bar SL, TP, sentuhan ganda, dan re-entry |
| A3–A4 dan A6–A7, harga fill dan timing | IMPLEMENTED | BUY/SELL spread, gap adverse, slippage, invalidasi dan time stop |
| B1–B4, kurva risiko, sizing dan RR | IMPLEMENTED | Floating drawdown, commission-aware sizing, entry RR |
| B5–B8, pengelolaan posisi dan konfigurasi | IMPLEMENTED | BE independen, perbedaan threshold, grid lot, validasi, margin dan stop-out |
| C1–C6, metrik dan rekonsiliasi | IMPLEMENTED | Annualization M5/M15, gross/net ledger, EOD, kriteria existing |
| Optimasi parameter dan strategi baru | DEFERRED | Prompt membatasi Phase 02A pada correctness engine existing |
| Kalibrasi spesifikasi broker dan simulasi tick | DEFERRED | Spesifikasi broker dan feed tick belum tersedia. Fase ini menyediakan model OHLC dan margin opsional. |
| Studi profitabilitas historis atau validasi live | DEFERRED | Data yang digunakan menguji mekanik engine. Validasi strategi memerlukan data pasar yang sesuai. |

Bukti sebelum/sesudah tersedia di [laporan tes](PHASE_02A_TEST_REPORT.md). Keputusan scope di tabel ini memakai item prompt yang dapat diidentifikasi. Kaitan dengan ID audit menunggu daftar asli.

## File berubah

Cakupan diff baseline ke branch QA mencakup 22 file. Verifikasi dari branch kandidat dengan `git diff --name-status 6511205061b80957da9a57e21801b82508137689..HEAD`.

- `xauusd/engine.py`, `web/js/engine.js` — eksekusi, posisi, risiko, fill dan kurva.
- `xauusd/metrics.py`, `web/js/metrics.js` — annualization dan gross/net metrics.
- `xauusd/run.py`, `web/index.html`, `web/js/app.js` — integrasi CLI/dashboard, pilihan timeframe dan parameter, kurva balance dan equity.
- `xauusd/brief.py`, `tests/test_brief.py` — sizing briefing memakai estimasi komisi default, tetap berdasarkan harga referensi briefing.
- `tests/test_engine.py` — memperjelas tes sizing tanpa komisi, test fill setelah invalidasi, dan harga TP yang memenuhi RR untuk tes waktu entry.
- `tests/test_phase_02a.py`, `web/tests/engine_cases.json`, `web/tests/engine_regression.mjs` — regresi dengan ekspektasi manual.
- `web/tests/make_fixture.py`, `web/tests/parity.mjs`, `web/tests/expected.json` — paritas waktu, fill, P/L, metrik dan sampel kurva. CSV fixture existing tetap sama.
- `README.md`, `docs/DATA.md` — cara penggunaan dan konvensi quote.
- `reports/PHASE_02A_IMPLEMENTATION_REPORT.md`, `reports/PHASE_02A_TEST_REPORT.md`, `reports/PHASE_02A_PARITY_REPORT.md`, `reports/PHASE_02A_KNOWN_LIMITATIONS.md` — bukti pengujian dan serah terima QA.

API utama Python dan JavaScript mempertahankan field lama. `equity_after` / `equityAfter` pada trade masih merepresentasikan nilai akun sesudah posisi sepenuhnya ditutup. `summarise` tetap bisa dipanggil dengan tiga argumen untuk M15. Workflow GitHub Pages tetap memakai entry point tes dan build yang sama. Lihat [hasil tes dan perintah reproduksi](PHASE_02A_TEST_REPORT.md), [paritas](PHASE_02A_PARITY_REPORT.md) dan [asumsi residual](PHASE_02A_KNOWN_LIMITATIONS.md).
