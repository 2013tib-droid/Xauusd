# XAUUSD · Audit Lookahead Backtester

- Basis: `c535063a082a8d15dcd19c6a7820b3660a48d748` (`main`)
- Branch: `claude/backtester-no-lookahead-tests-ulluqh`
- Cakupan: `xauusd/` (indikator, tiga strategi, engine) dan port `web/js/`

## Kesimpulan

**Tidak ditemukan kebocoran lookahead**, baik di engine Python maupun di port
JavaScript. Tidak ada kode produksi yang diubah. Fixture paritas dibangkitkan ulang
(`python3 web/tests/make_fixture.py`) dan hasilnya identik byte-per-byte dengan
yang sudah di-commit; `node web/tests/parity.mjs` tetap hijau.

Kesimpulan ini berlaku untuk jalur yang diuji di bawah, pada fixture sintetis 8.000
bar. Data sintetis bukan data pasar, tapi untuk pertanyaan *apakah kode membaca bar
masa depan* jenis datanya tidak relevan: yang diuji adalah alur informasi, bukan
profitabilitas.

## Yang ditambahkan

| Berkas | Isi |
|---|---|
| `tests/test_no_lookahead.py` | 37 tes pytest, ikut otomatis di `python -m pytest tests/ -q` |
| `web/tests/no_lookahead.mjs` | Padanan JS, 4.308 pemeriksaan, memakai `fixture.csv.gz` yang sudah ada |

Keduanya memakai 8.000 bar pertama fixture paritas, jadi Python dan JS diuji pada
data yang sama.

### Metode

1. **Pemotongan.** Hitung ulang dengan data yang berhenti di bar *t*. Nilai di bar
   0..*t* harus identik dengan hasil data penuh.
2. **Perturbasi masa depan.** Bar ≤ *t* dibiarkan, semua bar > *t* diganti OHLC acak
   (tiga mode bergantian: lompatan ±10% dengan volatilitas liar, tren kuat satu
   arah, dan pasar nyaris diam). Nilai di bar ≤ *t* tidak boleh berubah.

Perbandingannya **eksak** (bit-per-bit, NaN dianggap sama dengan NaN), bukan
toleransi. Indikator kausal menghitung prefiks yang sama dengan urutan operasi yang
sama, jadi tidak ada alasan selisih floating point sekecil apa pun.

Titik potong *t* dipilih campuran: acak, di sekitar batas periode H1 dan H4, di
sekitar pergantian hari WIB dan UTC (tempat `resample`/`groupby` paling mungkin
bocor), dan di sekitar bar sinyal (*s*−1 … *s*+2, karena pivot swing baru
terkonfirmasi 2 bar kemudian).

### Yang diuji

| Area | Pemeriksaan |
|---|---|
| Indikator | EMA20, EMA50, ATR14, ADX14, swing high/low, pool likuiditas SMC — pemotongan + perturbasi |
| Bias H4/H1 | Pemotongan + perturbasi; plus: bias di sepanjang periode HTF P identik walau P dan sesudahnya diacak, dan konstan di dalam P (periode yang belum tutup tidak ikut menentukan) |
| Strategi `trend`, `breakout`, `smc` | Kolom `side`, `sl`, `tp`, `inv_level` — pemotongan + perturbasi; `invalidate()` milik `trend` untuk bar *t*−8..*t* |
| Sinyal di bar terakhir | Untuk **setiap** bar sinyal *s*: sinyal yang terlihat saat data berhenti di *s* sama dengan yang tercatat di *s* pada data penuh (kasus briefing) |
| Engine | Untuk tiap strategi × 2 konfigurasi (default; `undersized=min` tanpa partial): trade yang sudah selesai sampai *t* dan kurva balance/equity sampai *t* tidak berubah saat bar > *t* diacak; versi potong cocok sampai *t*−1 (bar *t* ditutup paksa `end_of_data`) |
| Entry di open bar berikutnya | Tiap trade di ketiga strategi: sinyal ada di bar *i*−1, `entry_time` = bar *i*, harga = open bar *i* (+ spread untuk buy, + slippage searah), SL/TP = sinyal *i*−1. Plus kasus gap (close sinyal 4001, open berikutnya 4020 → entry 4020) dan sinyal di bar terakhir tidak pernah terisi |
| SL & TP di bar yang sama | Buy dan sell × 4 varian (polos; partial+BE+trail aktif; spread+komisi+slippage; bar entry itu sendiri yang menyentuh keduanya) → selalu `sl`, tanpa fill `tp`/`partial`, exit di SL − slippage, R negatif |

## Bukti bahwa tesnya bisa menangkap kebocoran

Tes yang selalu hijau tidak membuktikan apa-apa. Karena itu kebocoran disisipkan
sementara satu per satu ke kode produksi, tesnya dijalankan, lalu kodenya
dikembalikan (`git checkout`). Semua mutasi tertangkap:

| # | Mutasi (sementara, tidak di-commit) | Python | JS |
|---|---|---|---|
| 1 | `htf_bias` tanpa `shift(1)` — bias periode yang sedang berjalan | merah | merah (`biasH4 perturbasi@355`) |
| 2 | Swing high tanpa `shift(right)` — pivot dipakai sebelum terkonfirmasi | merah | merah (`swingHigh potong@628`) |
| 3 | SMC: high/low **hari ini** alih-alih hari sebelumnya | merah | — |
| 4 | Breakout: range konsolidasi `shift(-1)` (melihat 1 bar ke depan) | merah | merah (`breakout.side potong@3318`) |
| 5 | Engine mengeksekusi sinyal di bar yang sama (`sides[i]`) | merah | merah |
| 6 | Engine mengabaikan SL intrabar | merah | merah (`SL+TP satu bar`) |
| 7 | Engine memeriksa TP sebelum SL | merah | — |

## Catatan yang bukan kebocoran (tidak diubah)

Ditemukan saat membaca kode. Tidak ada yang membaca masa depan, jadi sesuai
instruksi tidak disentuh — dicatat supaya bisa diputuskan terpisah.

1. **Pool Asia di SMC ikut memuat bar saat ini selama sesi Asia.**
   `asia_high` adalah `cummax` yang menyertakan high bar itu sendiri, sehingga
   selama sesi Asia `high > pool_high` tidak pernah benar untuk pool Asia — sweep
   terhadap Asia high/low hanya mungkin setelah sesi Asia tutup (sesuai docstring
   "setelah sesi Asia tutup", tapi lewat efek samping, bukan aturan eksplisit).
   Pool hari sebelumnya tetap bisa di-sweep kapan saja.
2. **`pool_high = max(asia_high, prev_high)` memilih pool yang lebih jauh**, padahal
   komentarnya berkata "yang terdekat". Ini soal definisi strategi, bukan lookahead.
3. **Breakout memakai tanggal UTC** untuk high/low harian (`df.index.date`),
   sementara sesi dan SMC memakai tanggal WIB. Kausal, hanya beda konvensi; port JS
   mengikutinya (`utcDay`).
4. **`Trade.sl` mencatat SL terakhir** setelah digeser BE/trailing, bukan SL awal
   dari sinyal. Tes entry karenanya mematikan BE/trailing saat membandingkan SL.
5. **Bias HTF bersifat konservatif**: bar M15 pertama di periode H1/H4 baru memakai
   bias periode yang baru saja tutup — tidak ada jeda tambahan, tidak ada bocoran.

## Yang perlu dilakukan di luar PR ini

- **Daftarkan `node web/tests/no_lookahead.mjs` di CI.** Tes Python ikut otomatis
  lewat `python -m pytest tests/ -q`, tapi script JS tidak. `.github/` sedang
  disentuh PR lain sehingga tidak diedit di sini. Usulan: tambahkan satu langkah
  tepat setelah `node web/tests/parity.mjs` di `.github/workflows/pages.yml`
  (baris 57) dan `.github/workflows/phase02b-int-cal.yml` (baris 51):

  ```yaml
  - run: node web/tests/no_lookahead.mjs
  ```

- `CLAUDE.md` masih menyebut "55 tes"; jumlahnya sudah jauh lebih besar. Tidak
  diubah di sini karena di luar cakupan.

## Eksekusi

Lingkungan lokal: Python 3.13.18, pandas 3.1.2, NumPy 2.5.5, Node v22.23.5.

| Perintah | Hasil |
|---|---|
| `python3 -m pytest tests/test_no_lookahead.py -q` | 37 lulus (~38 detik) |
| `python3 -m pytest tests/ -q` | 445 lulus, 3 xfail |
| `node web/tests/no_lookahead.mjs` | ✓ 4.308 pemeriksaan (~7 detik) |
| `python3 web/tests/make_fixture.py` | fixture dan `expected.json` identik dengan yang di-commit |
| `node web/tests/parity.mjs` | ✓ 9 kasus, 420 trade, 30.000 bar |
