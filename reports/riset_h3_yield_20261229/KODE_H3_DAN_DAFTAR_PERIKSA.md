# Kode H3 dan daftar periksa

> **30 Des 2026: H3 DITUTUP owner sebelum ada run** ([§8 rencana](RENCANA_RISET_H3.md#8-keputusan-owner)). Kode terkunci yang ada di `main`: `da8912850f8e4e20a115187ad4e2eb92b71a5998` ([izin](https://github.com/2013tib-droid/Xauusd/pull/238#issuecomment-8204411218)), tree `xauusd/` `dcefe42ad930bf997f7a5dbf7f6b8b75397097b4`, menggantikan `e81f9fb`. Berkas DFII10 asli ditolak karena T5, sedangkan bentuknya cocok (T6). Perbaikan T5 di [#240](https://github.com/2013tib-droid/Xauusd/pull/240) mendapat [review PASS](https://github.com/2013tib-droid/Xauusd/pull/240#issuecomment-8210371610), lalu [dikunci ulang owner](https://github.com/2013tib-droid/Xauusd/pull/240#issuecomment-8210519557) pada `8823c5a155a70bf59868a83ae39859fdac13cc71`. #240 kemudian ditutup tanpa merge karena H3 ditutup, jadi kode itu tidak pernah masuk `main` dan tidak pernah dipakai. Kode H3 di `main` disimpan sebagai arsip dan tidak boleh dijalankan. Teks di bawah adalah keadaan 29 Des.

29 Des 2026 · Status: **TERKUNCI pada `e81f9fbd171626c093809e989e6363100ac1c6e4`** ([izin owner](https://github.com/2013tib-droid/Xauusd/pull/235#issuecomment-8182093427)) · [Review pertama](https://github.com/2013tib-droid/Xauusd/pull/235#issuecomment-8181441006) PASS WITH CONDITIONS di `fe77dd9`, [pemeriksaan ulang](https://github.com/2013tib-droid/Xauusd/pull/235#issuecomment-8181519316) PASS di `e81f9fb` · Hanya diuji dengan data sintetis · Bukan izin merge, unduhan, run, demo atau live

**Run harus memakai checkout commit itu persis** (tree Git `xauusd/`: `d98715ee566b5d87327cfcb27501fe7bf4a901ed`). Perubahan kode apa pun butuh review dan penguncian ulang. Commit sesudahnya di PR ini hanya mencatat status.

Ini langkah 3 di [§9 rencana](RENCANA_RISET_H3.md#9-urutan-izin). Izin owner 29 Des 2026 di sesi kerja: "Izinkan tulis kode H3 setelah merge". [#234](https://github.com/2013tib-droid/Xauusd/pull/234) merged sebagai `289e4a6`, lalu kode ini ditulis dari `main`. Aturannya tetap yang dikunci owner pada `ace315d`. Bila ada yang berbeda, rencana yang benar dan kodenya yang harus diperbaiki.

**Perbaikan sesudah penguncian, belum direview dan belum dikunci:** jejak `MULAI` kini ditulis sebelum isi berkas harga dibaca, atas [temuan review tambahan](https://github.com/2013tib-droid/Xauusd/pull/235#issuecomment-8182243119) dan permintaan owner 29 Des 2026 ("perbaiki pencatatan run H3 sebelum validasi"). Aturan riset tidak berubah. Sampai ada izin penguncian baru, **yang terkunci tetap `e81f9fb`**, dan validasi tidak boleh dijalankan dengan kode lama itu.

**Yang masih menahan run:**

1. Izin mengunduh DFII10 2010–2019, lalu laporan ketersediaan. Di sini bentuk berkas ALFRED yang asli baru bisa dicocokkan (T6).
2. Izin run yang menyebut SHA dokumen, kode dan kedua data.

**Feature freeze (§2.4):** owner menulis "Kecualikan kode H3 dari feature freeze" di sesi kerja, 29 Des 2026, sebelum kode dikunci. Pengecualian itu hanya untuk kode riset H3.

## 1. Isi kode

| Berkas di `xauusd/riset_h3/` | Isi |
|---|---|
| `kalender.py` | Hari yang dilewati untuk 09.00–12.00 London, dari kalender U3 yang sama dengan H1. Juga pembaca libur federal dan jadwal H.15. |
| `dfii10.py` | Membaca berkas ALFRED, memilih angka pertama, menghitung waktu boleh pakai, laporan ketersediaan, dan arah H3-A serta H3-B |
| `libur_federal_2010_2026.json` | 176 hari libur federal AS, tanggal saja ([§1a](#1a-daftar-libur-federal-as)) |
| `strategi.py` | Sinyal di bar 08.45 London dan pembanding "selalu BUY" |
| `penilai.py` | Kriteria §4.1, LOLOS LEMAH, pemilihan calon dan urutan run |
| `jalankan.py` | Satu run, manifest, dan `--verify` |

**Yang tidak diubah:** `engine.py`, `metrics.py`, kode H1, strategi lama, TRADING_PLAN dan `web/js`. Engine sudah punya jam entry, jam tutup, batas gap dan swap, jadi fixture web tidak perlu dibuat ulang.

H3 tidak masuk daftar strategi biasa. Tes gagal bila modulnya dipakai briefing, `xauusd.run`, forward test, diagnostik atau situs.

### 1a. Daftar libur federal AS

Disusun atas izin owner 29 Des 2026 ("Izinkan PR dan daftar"), sesuai rencana §3.4. SHA-256 `fbe9d19ad8a02272bf3dcb50c8f4f65b47b09eebfbd3c2893cf1b4b422f0e4b9`.

- **Sumber:** 2011–2026 dari [halaman OPM](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/). OPM tidak lagi memuat 2010, jadi tahun itu dari [arsip halaman OPM](https://webarchive.library.unt.edu/web/20121007071618id_/http://www.opm.gov/Operating_Status_Schedules/fedhol/2010.asp) di University of North Texas.
- **Pemeriksaan kedua:** tes menghitung ulang semua tanggal dari aturan hari libur (Sabtu digeser ke Jumat, Minggu ke Senin, Juneteenth sejak 2021). Hasilnya sama persis, 176 dari 176. Aturan itu ditulis penyusun, karena teks undang-undangnya tidak bisa dibuka dari sesi ini.
- **Salah ketik OPM:** tabel 2011 menulis "Tuesday, December 26". Tanggal itu hari Senin, dan catatan kaki OPM juga menulis Senin.

## 2. Tafsir yang perlu diperiksa

| # | Hal | Yang dipakai kode | Alasan |
|---|---|---|---|
| **T1** | **Versi tertua arsip** | Versi tertua di berkas tahap itu, bukan versi tertua seluruh ALFRED | Berkas dibatasi per tahap, jadi versi sebelumnya tidak terlihat. Bacaan ini lebih ketat: angka yang sudah ada di versi pertama berkas tidak pernah dipakai. |
| **T2** | **Angka lama yang datang terlambat** | Hangus bila angka yang lebih baru sudah boleh dipakai lebih dulu | D adalah pengamatan **terbaru** yang boleh dipakai (§2.1) |
| **T3** | **Pembanding yang belum terbit** | Harinya tanpa trade. Kode mengetahui pengamatan itu ada dari versi yang terbit kemudian. | Bunyi §2.1: "bila ada satu yang belum, tidak ada trade". Yang diketahui lebih awal hanya bahwa tanggal itu punya angka, bukan angka atau arahnya. Akibatnya hanya mengurangi trade. |
| T4 | Angka kosong di semua versi satu tahap | Bukan pengamatan. Hari terakhir tahap biasanya termasuk, karena terbitnya sesudah tahap berakhir. | §2.1 |
| T5 | Angka yang muncul di tanggal pengamatannya sendiri | Berhenti dan lapor | Tidak mungkin menurut jadwal, jadi berkas atau formatnya salah |
| **T6** | **Bentuk berkas ALFRED** | CSV dengan kolom `observation_date` dan `DFII10_TTTTBBHH` | **Belum dicocokkan dengan berkas asli,** karena unduhan belum diizinkan. Bila bentuknya berbeda, kode menolak dan melapor tanpa menampilkan isinya. Kode lalu harus diperbaiki, direview dan dikunci lagi. |
| T7 | TP bila ada slippage | 1,5 × (jarak SL + slippage) dari entry | Rumus `plan_entry`, sama dengan H1. §2.3 menunjuk rumus itu. |
| T8 | Nama exit di 12.00 London | `time_stop` bila ke-12 bar lengkap, `jam_tutup` bila ada bar yang hilang | Batas 12 bar engine jatuh tepat di 12.00, jadi waktu dan harganya sama |
| T9 | Paruh periode tanpa trade | Dianggap gagal | "> 0R" tidak terpenuhi |
| T10 | `tutup_terlambat` yang terkena berita | Dihitung bila masih terbuka di jendela §7 mana pun sejak 12.00 London, termasuk acara mendadak | D4 meminta jumlahnya dilaporkan |
| T11 | Penjaga tahap | DFII10 ditolak bila ada tanggal pengamatan **atau versi** di luar tahap, atau berkas tidak menutup tahap (toleransi 7 hari) | §3 |
| T12 | Hari pelantikan presiden dan tutup mendadak | Tidak masuk daftar libur | Kantor Fed bisa tutup di hari itu: [pengumuman H.15](https://www.federalreserve.gov/feeds/h15.html) menyebut tutup pada 20 Jan 2009, dan menurut peninjau 20 Jan 2017 tidak punya versi ALFRED. Tidak ada kebocoran, karena tanggal versi ALFRED menahan angkanya (§2.2 butir 2). Akibatnya hanya satu angka terhitung terlambat. Di tahap yang diuji, hari pelantikan lain jatuh bersamaan dengan libur Martin Luther King. |

## 3. Yang ditolak kode

- SHA kode, harga atau DFII10 berbeda dari yang disebut, atau `xauusd/` punya perubahan lokal.
- Di penemuan, berkas harga yang bukan `81d3ece6…` (§3.1).
- Ketersediaan DFII10 di atas batas 10%. **Diperiksa sebelum berkas harga dibuka.**
- Kalender atau libur federal tidak ada atau tidak lengkap.
- Urutan §4.2 dilanggar, termasuk maju dengan LOLOS LEMAH, atau H3-A dan H3-B memakai kode atau data yang berbeda.
- Run kedua untuk strategi dan tahap yang sama. Run yang berhenti sebelum ada angka boleh diulang satu kali dengan SHA yang sama.
  - Jejaknya ditulis sesudah semua SHA dan ketersediaan DFII10 lolos, tepat **sebelum** isi berkas harga dibaca. Jadi run yang berhenti karena `cekdata`, bar di luar tahap, `--source-tz` yang salah atau proses mati juga tercatat dan memakai jatah itu.
  - Penolakan sebelum titik itu, misalnya SHA yang salah, tidak meninggalkan jejak dan tidak memakai jatah.
- `cekdata` memberi JANGAN LANJUT, atau ada bar di luar tahap.

**Yang tidak bisa diperiksa kode,** jadi tetap tugas pemberi izin: keabsahan izin owner, apakah H2 (#232) sudah memakai data tahap itu, dan sisa jatah ulangan karena bug. Tabel §9 rencana tetap catatan resminya.

## 4. Perintah

Belum boleh dijalankan dengan data asli, kecuali yang pertama.

```bash
# Jumlah hari yang dilewati, dari kalender saja
python -m xauusd.riset_h3.kalender

# Laporan ketersediaan DFII10: jumlah per tahun, tanpa angka atau arah
python -m xauusd.riset_h3.dfii10 --tahap penemuan --dfii10 <csv> --sha-dfii10 <64 hex>

# Satu run
python -m xauusd.riset_h3.jalankan --strategi h3-a --tahap penemuan --data <csv> --source-tz <zona> \
    --dfii10 <csv> --sha-dfii10 <64 hex> --izin <tautan izin owner> --sha-kode <40 hex> --sha-data <64 hex>

# Hitung ulang. Hanya menjawab COCOK atau TIDAK COCOK.
python -m xauusd.riset_h3.jalankan --verify <manifest.json> --data <csv> --dfii10 <csv>
```

## 5. Bukti

- `tests/test_riset_h3.py`: 119 tes dengan harga dan angka DFII10 buatan. Satu tes memeriksa daftar libur federal asli.
- Suite lengkap di `3a9cd08`: 3.056 lulus. Empat tes dashboard gagal karena situsnya belum dibangun di sesi itu, dan lulus sesudah dibangun seperti di CI. Paritas JS: 22 kasus cocok.
- 38 aturan sengaja dirusak satu per satu di salinan kode, dan semuanya membuat tes gagal. Putaran pertama 6 dari 30 lolos, dan peninjau menemukan 3 lagi (K1). Tesnya sudah diperbaiki.
- Hari yang dilewati menurut kalender asli sama dengan rencana §3.5: 204 dari 2.587, 33 dari 501, dan 29 dari 477.
- **Tidak ada harga atau angka DFII10 asli yang dibuka,** dan tidak ada backtest dengan data asli.
