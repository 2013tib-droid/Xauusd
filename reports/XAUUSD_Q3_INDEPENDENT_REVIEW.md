# Q3 — Review independen jembatan Phase 04, simulator USD 100, dan evaluator forward

**10 Desember 2026 · FAIL · bukti sintetis**

Phase 04 **BLOCKED / NOT AUTHORIZED**. Pilot realtime **NO-GO**. Status kualifikasi data historis tetap **NOT QUALIFIED**. Profitabilitas **UNKNOWN**. Sasaran win rate di atas 60% dengan expectancy positif adalah hipotesis penelitian. Risiko 5% dan 7% merupakan skenario penelitian agresif.

## 1. Provenance dan independensi

| Peran | SHA lengkap |
|---|---|
| Baseline `main` dan kode yang diuji | `6a11d6fb7f04372ccb764216a8506d1e171cadfb` |
| PR #51, merge C5 | `27e212f3d39ee30486472a856bf56945842468e7` |
| Commit implementasi C5, penulis Claude | `bcfc9b766719377bfb119fa6e6e18fea6a85c741` |
| Head PR #51, penambahan catatan pengujian | `72b3439500efc70e3a56d933f9bba095662a98f7` |

Reviewer Codex berada di sesi terpisah dari penulis C5 dan hanya menulis tes dan dokumentasi pada `codex/q3-independent-qa`. §2a v1.35 mencatat Q3 OPEN. Penerimaan ulang B16 pada PR #46 mencakup perbaikan yang diuji saat itu. Temuan baru Q3 dicatat terpisah.

Perbandingan merge C5 ke baseline menunjukkan 51 commit lanjutan. Tidak ada delta bersih pada `phase04/`, `smallcap/`, `forward.py` atau dependensi inti 03C. Delta bersih pada `run.py` mengubah contoh zona waktu. Dependensi yang diaudit meliputi Replay 03C dan kontrak data event/trade, konfigurasi strategi dan eksekusi, peta skip proposal, skema Unit, simulator B16, serta ringkasan `run --summary-json` dan CSV jurnal bagi evaluator forward. PR #64 sudah tercakup di baseline. PR #65, #66 dan #67 masih terbuka dan menyentuh ketiga dokumen status. Q3 mengambil v1.38, sesudah versi yang digunakan di PR tersebut, dengan delta khusus Q3. Jika salah satunya masuk terlebih dahulu, gabungkan perubahan per bagian pada baseline terbaru, pertahankan semua entri sejarah, dan jalankan kembali CI. Q3 tidak mengubah pekerjaan Q6-F1 atau C7.

## 2. Alur dan batas verifikasi

- **Jembatan.** Replay menyelesaikan akun dan mengeluarkan sinyal, ENTRY, EXIT, REJECTED, INCOMPLETE dan daftar trade. Konversi menggunakan quote entry yang tepat waktu dan rekonstruksi harga sisi exit dari `executable_gross / (lot × contract size)`. Simulator menghitung P&L bersih setelah sizing dan biaya berdasarkan spec tujuannya. P&L net 03C karenanya tidak digunakan sebagai P&L net akun baru. Quote setelah exit tidak memengaruhi unit pada kontrol independen. Harga quote exit dapat memakai quote sah terakhir. Rekonstruksi mark menggabungkan ekstrem dan spread terlebar selama posisi, sehingga drawdown merupakan pendekatan MTM konservatif.
- **Rekonsiliasi.** Peta proposal mengklasifikasikan penolakan sebagai BLACKOUT, EXPOSURE_CAP, MISSING_EVIDENCE atau pengecualian yang dibukukan. Posisi terbuka saat input berakhir dipetakan melalui INPUT_ENDED_OPEN. Fallback dan exit ambigu menandai trade sebagai censored. Simulator mengeksekusi harga model, menandai jalur, dan memberi batas probabilitas dengan seluruh jalur censored diasumsikan kena atau tidak kena. Laporan titik tetap dapat memuat P&L model. Fixture yang konsisten merekonsiliasi jumlah sinyal dengan trade, skip dan pengecualian. Cacat identitas pada F1 membatasi klaim tersebut.
- **Isolasi.** Jalur sintetis membangkitkan ulang unit untuk memeriksa digest. Validator menegakkan urutan dan satu posisi, serta segmen di dalam fold. Skor fold mereset akun, puncak, streak dan status ruin. Simulasi continuity membawa ekuitas antarfold untuk deskripsi terpisah. Penolakan historis 03C dan batas holdout diuji dengan sentinel dan metadata buatan. Tidak ada data holdout yang diakses. Konverter sendiri menerima label fold dari pemanggil, tanpa jadwal batas bertanda tangan. Penyambungan input historis tetap tertutup pada gerbang Phase 04.
- **Forward.** Jalur terpisah membaca ringkasan backtest dan jurnal manual. Ia tidak membaca feed harga atau memilih parameter. Ia mengaudit catatan dalam urutan entry, memberi hasil BELUM CUKUP DATA saat minimum 30 trade atau rentang demo satu bulan belum terpenuhi, dan memeriksa kepatuhan serta deviasi. Ringkasan dan jurnal belum diikat pada konfigurasi strategi, periode evaluasi, dan versi aturan yang dibekukan. Tanpa waktu exit, audit bisa menggunakan hasil posisi lama untuk equity, streak, dan limit harian sebelum posisi tersebut selesai. Tidak ada dasar untuk memberi status operasional dari keluaran sintetis.

## 3. Oracle USD 100

Asumsi Standard dilaporkan owner dan digunakan secara sintetis. Kontrak 100 oz/lot, lot minimum 0,01 = 1 oz, step 0,001 = 0,1 oz, leverage 1:1000. Harga mid USD 2.000 dipilih untuk uji margin. Margin minimum ilustratif USD 2. Biaya USD 0,30/oz dipecah secara sintetis menjadi spread USD 0,10, dua slippage USD 0,05, dan komisi USD 5/lot per sisi. Stop-out 20%, lot maksimum 1 dan pembiayaan nol adalah parameter fixture. Semua merupakan asumsi, bukan bukti broker berkualifikasi.

Untuk stop 12 dan 21 USD/oz, pendekatan konservatif yang membebankan biaya penuh membutuhkan USD 12,30 dan 21,30 pada lot minimum. Kode memakai stop di sisi eksekusi dan menyertakan setengah spread entry, dua slippage dan dua komisi saat sizing. Dengan konvensi ini kebutuhan kode USD 12,25 dan 21,25. Kedua konvensi melampaui semua anggaran yang diuji. Kolom lot di bawah menggunakan pendekatan biaya penuh, sebelum pembulatan. Semua ukuran dibulatkan ke bawah menurut step kemudian ditolak karena di bawah minimum. Adaptive mulai dengan pengali 1 pada ekuitas awal.

| Risiko | Anggaran USD | Lot teoritis SL 12 | Lot teoritis SL 21 | Hasil aktual SL 12 / SL 21 |
|---:|---:|---:|---:|---|
| 0,5% | 0,50 | 0,000407 | 0,000235 | MIN_LOT / MIN_LOT |
| 1% | 1,00 | 0,000813 | 0,000469 | MIN_LOT / MIN_LOT |
| 2% | 2,00 | 0,001626 | 0,000939 | MIN_LOT / MIN_LOT |
| 3% | 3,00 | 0,002439 | 0,001408 | MIN_LOT / MIN_LOT |
| 5% | 5,00 | 0,004065 | 0,002347 | MIN_LOT / MIN_LOT |
| 7% | 7,00 | 0,005691 | 0,003286 | MIN_LOT / MIN_LOT |

Ini matriks kelayakan sizing awal. Ke-12 kasus meninggalkan ekuitas USD 100 karena tidak ada posisi. Tidak ada hasil profitabilitas untuk disimpulkan.

Kontrol USD 2/oz untuk menguji posisi yang terjangkau memakai anggaran USD 5 dan biaya sizing USD 2,25/oz. USD 5 / USD 0,225 per step menghasilkan 22 step, 0,022 lot, 2,2 oz, dan risiko rencana USD 4,95. Move mid +3 menghasilkan kenaikan bersih USD 5,94 dan ekuitas USD 105,94. Anggaran berikutnya USD 5,297 menghasilkan 23 step. Move mid −1,50 pada 2,3 oz menghasilkan rugi USD 4,14 dan ekuitas USD 101,80. Model Decimal membandingkan lot, ekuitas akhir dan maksimum drawdown berdasarkan puncak mark terbaik lalu lembah terburuk setiap trade. Perbandingan dilakukan pada 32 jalur × 18 peluang untuk masing-masing kebijakan, seed 713, termasuk rugi, untung dan flat. Posisi ditolak ketika margin melebihi ekuitas. Uji gap ekstrem menghasilkan ekuitas negatif dan mencegah entry berikutnya.

## 4. Temuan dan remediasi wajib

| ID | Tingkat | Bukti dan efek | Perbaikan yang perlu diuji ulang |
|---|---|---|---|
| Q3-F1 | HIGH | `units_from_account` memasukkan ENTRY dan EXIT ke dictionary sebelum menghitungnya. Salinan identik yang ditambahkan ke fixture diterima dan hilang dari ledger. Waktu EXIT dapat diganti menjadi waktu ENTRY tanpa penolakan. Pengaitan sinyal dan rejection juga dapat kehilangan identitas karena timestamp menjadi kunci. Unit akhir tidak membawa ID sumber. | Tolak duplikasi sebelum membuat indeks. Cocokkan ENTRY/EXIT/INCOMPLETE dengan trade dan sinyal melalui ID unik, arah dan timestamp UTC, ikat setiap unit atau pengecualian ke ID sumber serta batas fold. Karantina rekaman yang tidak dapat direkonsiliasi. |
| Q3-F2 | HIGH | `baca_acuan` mempercayai `data.synthetic` dan `tahap1_lolos`. Jurnal tiruan 44 baris dan JSON yang juga tiruan bertanda `synthetic:false`, `jendela:HOLDOUT` menghasilkan LOLOS/0 dan teks kemajuan tahap. Window tersebut hanya menambah catatan. Tidak ada data holdout dalam uji. | Tolak referensi tanpa bukti kualifikasi dan provenance terikat serta periode yang diizinkan. Bekukan strategi, risiko dan waktu pemilihan sebelum evaluasi. Pisahkan hasil penelitian dari kelayakan operasional. |
| Q3-F3 | HIGH | Jurnal menerima dua baris identik. Lot 0,01 pada stop USD 9 berarti risiko USD 9, tetapi deklarasi USD 1 pada ekuitas USD 100 hanya menambah catatan data, sehingga baris lolos batas 1%. Audit kedua menduplikasi daftar pelanggaran. Exit tidak bertimestamp, P&L diberikan dalam R, dan audit demo dapat berjalan tanpa ekuitas. | Gunakan ID dan waktu entry/exit, rekonsiliasi fill, biaya dan P&L, hitung risiko dari fakta transaksi dan gunakan equity yang diketahui saat entry. Buat audit idempoten dan tahan input tidak lengkap. |
| Q3-F4 | MEDIUM | `floor(ratio + 1e-9)` menaikkan ukuran tepat di bawah batas. Rate representabel satu langkah di bawah 2% pada USD 100 dan stop USD 2 tanpa biaya masih mengeksekusi 0,01 lot. Besar pelanggaran pada reproduksi ini sangat kecil. | Setelah pembulatan, cek biaya risiko terhadap anggaran dalam representasi angka yang konservatif. Tolak minimum bila anggaran kurang. |
| Q3-F5 | MEDIUM | Biaya pembiayaan didebit saat exit, di luar anggaran sizing. Untuk risiko 5%, satu malam dan biaya USD 10/lot/malam menghasilkan stop loss USD 5,17 pada lot 0,022 dengan risiko rencana USD 4,95. Tidak diperlukan gap untuk reproduksi ini. | Tetapkan allowance carry yang dapat diketahui sebelum entry atau tolak posisi dengan carry yang tak terbatasi. Pisahkan catatan realized overrun karena gap dari biaya yang diketahui. |

Reproduksi negatif dengan `python -m pytest -q --runxfail tests/test_q3_independent.py` menampilkan kegagalan yang ditandai. Mode `--runxfail` menghasilkan 36 lulus dan 9 gagal pada assertion yang dituju. Tes default menandainya strict xfail supaya perbaikan yang mulai lulus memicu peninjauan ulang.

## 5. Statistik, hasil uji, dan verdict

| Komponen | Keputusan | Cakupan |
|---|---|---|
| Bridge dan rekonsiliasi | FAIL | Alur sintetis dan skip normal lolos. Integritas ledger dan waktu gagal pada F1. |
| Simulator sizing dan accounting | FAIL | Sizing Standard, biaya transaksi biasa, kebijakan fixed/adaptive, compounding, margin dan ruin lolos pada kasus yang diuji. F4 dan F5 melanggar batas risiko. |
| Statistik simulator | PASS WITH LIMITATIONS | Win rate = winner / trade dieksekusi dengan flat di penyebut. Expectancy USD dan win rate disajikan bila 30 trade tercapai. Ada MTM drawdown persentase/fraksi dan streak, tanpa drawdown maksimum USD, expectancy R atau profit factor dalam laporan smallcap. Ruin = stop-out atau ekuitas akhir ≤ 0, terpisah dari hit 50%. Ketidakmampuan berulang untuk mencapai lot minimum tidak dihitung sebagai ruin. |
| Monte Carlo | PASS WITH LIMITATIONS | PCG64 seed 20261207, blok melingkar 5 dalam segmen, hanya trade yang dieksekusi pada jalur awal. Sizing/skip diulang. Jalur di bawah minimum trade dilaporkan. Percentile dan Wilson 95% memberi ringkasan simulasi bersyarat, tanpa inferensi populasi, interval estimasi edge, atau agregasi probabilitas lintas fold. Kontrol seed dan batas censoring lulus. |
| Evaluator forward | FAIL | Win rate, expectancy R, profit factor dan total P&L USD ada. Expectancy USD per trade, drawdown maksimum, statistik streak, CI dan risk of ruin tidak dilaporkan. Profit factor pada semua menang adalah infinity (deviasi tidak dapat dihitung); pada semua flat atau nol trade bernilai 0 sebagai konvensi, sedangkan expectancy/win rate nol trade juga bernilai 0 di helper. Journal kosong ditolak. Contoh buatan 80% menang pada [1, 1, 1, 1, −10] menghasilkan expectancy −1,2R. |
| Gerbang Phase 04 | PASS WITH LIMITATIONS | Default BLOCKED/exit 3. Manifest dan otorisasi pengganti pada fixture tidak dapat membuka hard gate 03C. Gerbang evaluator forward gagal secara terpisah pada F2. |

Perintah regresi terfokus (hanya fixture buatan) dan paritas:

```sh
python -m pytest -q tests/test_q3_independent.py
python -m pytest -q tests/test_phase04_bridge.py tests/test_forward.py tests/test_smallcap.py tests/test_smallcap_kelayakan.py tests/test_phase_03c_walk_forward.py tests/test_no_lookahead.py
node web/tests/parity.mjs
node web/tests/no_lookahead.mjs
```

Lingkungan lokal Python 3.12.14, NumPy 2.3.5, pandas 2.2.3, pytest 9.2.0, Node 24.22.3. Tes independen **36 passed, 9 strict xfailed**. Regresi lama terfokus **193 passed** dalam dua proses yang mencakup seluruh koleksi (187 dan 6). Lima mutasi in-memory terdeteksi, mencakup ceil, komisi hilang, sizing tanpa compounding, drawdown tanpa maksimum, dan pemeriksaan overlap yang dihilangkan. Kode produksi tidak diubah. Paritas JS/Python lulus untuk 9 kasus, 420 trade, 30.000 bar fixture. JS tanpa lookahead lulus pada 4.308 pemeriksaan di 8.000 bar fixture.

**Q3 keseluruhan FAIL.** Remediasi F1–F5 perlu PR engineering terpisah dan verifikasi independen ulang. Validasi broker, data tick bid/ask, kalender point-in-time, persetujuan peta skip, keputusan D-B16-1..3, serta otorisasi Phase 04 tetap bergantung pada owner. Bukti Standard/Micro dan biaya belum qualified. Status kualifikasi dan keputusan pilot tidak berubah karena uji yang dilakukan di sini.
