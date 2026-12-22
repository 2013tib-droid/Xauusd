# XAUUSD QuantLab

[English](README.md) · [Arsitektur](docs/oss/ARCHITECTURE.md) · [Batasan](docs/oss/LIMITATIONS.md)

QuantLab adalah kerangka riset kuantitatif untuk menguji aturan XAUUSD pada data M5 dan M15.
[Trading Plan](docs/TRADING_PLAN.md) tetap mengikat untuk M15. Belum ada strategi yang
lolos kualifikasi. Profitabilitas belum terbukti. Phase 04 belum diizinkan, pilot tetap
NO-GO, dan sinyal untuk ditindaklanjuti maupun trading live belum disetujui.

## Tujuan riset modal kecil

[Master Log §9](XAUUSD_MASTER_PROJECT_LOG.md) menetapkan modal awal **USD 100**.
Rencana riset membandingkan risiko fraksi tetap dan risiko adaptif berdasarkan ekuitas
pada 0,5%, 1%, 2%, 3%, 5%, dan 7% per transaksi. Target win rate **>60%** dan
ekspektasi positif belum terbukti. Risiko 5–7% hanya skenario riset. Seluruh ambang
dan izin tetap berlaku. Eksekusi riset ini masih diblokir.

Aturan M15 membatasi risiko penuh pada 1% ekuitas, satu posisi, batas harian −2R,
batas mingguan −4R, dan rasio imbalan terhadap risiko minimal 1,5. R adalah risiko
awal satu transaksi. Wajib tanpa posisi sejak 15 menit sebelum hingga 15 menit
sesudah berita berdampak tinggi (FOMC 30 menit sebelum hingga 60 menit sesudah).

## Isi

| Berkas | Isi |
|---|---|
| **[docs/TRADING_PLAN.md](docs/TRADING_PLAN.md)** | Rulebook lengkap: risk management, sesi, 3 strategi, kalender berita, aturan review. **Baca ini dulu.** |
| [docs/BRIEFING.md](docs/BRIEFING.md) | Briefing pra-entry: cara pakai, skor makro, format berkas berita |
| [docs/DATA.md](docs/DATA.md) | Cara export data M15 dari MT5, dan jebakan zona waktu server |
| [docs/MACRO_FED_WARSH.md](docs/MACRO_FED_WARSH.md) | Catatan latar era Fed Warsh — snapshot bertanggal, bukan patokan |
| `news/` | Brief makro mingguan hasil agen `gold-news` |
| [journal/template.csv](journal/template.csv) | Template jurnal trading |
| `xauusd/` | Backtester + briefing (Python, CLI) |
| `web/` | Backtester yang sama diport ke JavaScript, plus situsnya |
| `tests/` | Uji yang mengunci matematika sizing, asumsi eksekusi engine, dan aturan briefing |
| `web/tests/` | Uji paritas JavaScript ↔ Python |

## Mulai dengan data sintetis

[Instalasi](docs/oss/INSTALLATION.md) · [Contoh pertama](docs/oss/QUICKSTART.md) · [Reproduksi](docs/oss/REPRODUCIBLE_RESEARCH.md)

Periksa 321 candle M15 buatan di memori.

Di lingkungan virtual Python, jalankan dari direktori utama repositori.

```bash
python3 -m pip install -r requirements.txt
python3 -m pip check
python3 -m examples.oss.candles
```

Contoh ini hanya memeriksa perilaku perangkat lunak. Jangan membuka data privat
atau holdout. Filter tanggal tidak menjamin pemisahan fisik data.

### Menjalankan versi web secara lokal

```bash
bash web/build.sh
python3 -m http.server --bind 127.0.0.1 -d _site 8000   # lalu buka http://localhost:8000
```

Harus lewat HTTP, bukan `file://` — halamannya memakai modul ES dan `fetch()`
untuk memuat trading plan.

### Menjaga web dan CLI tetap sama

```bash
node web/tests/parity.mjs           # bandingkan hasil JS dengan hasil Python
python3 web/tests/make_fixture.py   # bangkitkan ulang fixture setelah engine Python berubah
```

Perubahan indikator, strategi, engine, atau metrik Python harus diikuti
pembaruan port web dan fixture sesuai [CLAUDE.md](CLAUDE.md).

## Briefing sebelum entry

Modul `xauusd.now` menyusun halaman HTML dari data harga, konteks makro dan
berita yang diberikan. Lihat [panduan briefing](docs/BRIEFING.md).
Briefing menggambarkan kondisi pada bar yang sudah ditutup. Hasilnya tidak
menggantikan checklist §5 atau memberi izin transaksi. Riset mingguan
`gold-news` terpisah dari briefing `/brief`.

## Tiga strategi

| Kode | Nama | Sesi | Ide inti |
|---|---|---|---|
| `breakout` | Breakout / Momentum | London & NY open | Konsolidasi sempit pecah dengan ekspansi range dan body kuat |
| `trend` | Trend Following | London, NY | H4+H1 searah, masuk di pullback ke pita EMA20–50 dengan candle rejeksi |
| `smc` | Smart Money / Liquidity | semua sesi | Sweep likuiditas → market structure shift → FVG |

Setiap strategi diberi SL struktural, TP dengan RR minimum 1,5, dan aturan invalidasi
sendiri. Detail lengkapnya di TRADING_PLAN §5.

## Cara engine ini menghitung (asumsi yang membuatnya konservatif)

- Input menggunakan **bid OHLC**. Ask dibentuk dari bid ditambah spread tetap.
  BUY masuk di ask dan keluar di bid. SELL masuk di bid dan keluar di ask.
- Sinyal masuk, invalidasi, dan time stop yang diputuskan pada close dieksekusi pada
  open berikutnya. SL dan TP aktif sejak candle entry. Jika urutan intrabar ambigu,
  SL didahulukan. Stop yang terlewati gap diisi pada quote open dengan slippage.
- Komisi round-turn dan estimasi slippage stop masuk ke anggaran risiko. Engine
  memeriksa ulang minimum risk-reward pada harga entry yang bisa dieksekusi.
- Partial limit yang lebih dekat dari TP diisi lebih dulu ketika jalur harga
  mencapai keduanya. Open diproses sebelum range, dan SL menang bila urutan
  intrabar ambigu.
- Amendemen break-even dan trailing berlaku pada open berikutnya jika level
  valid pada quote close dan posisi masih akan diteruskan. Margin dan stop-out
  opsional sesuai konfigurasi.
- Rem risiko mengalokasikan net realised R per fill ke hari dan minggu ISO WIB.
- Balance mencatat P/L terealisasi. Equity menambahkan nilai likuidasi posisi
  terbuka. Drawdown dan Sharpe memakai equity. Lihat [konvensi data](docs/DATA.md)
  dan [batasan Phase 02A](reports/PHASE_02A_KNOWN_LIMITATIONS.md).

## Kendala lot minimum

Jika ukuran yang sesuai anggaran risiko lebih kecil dari minimum broker, setup
dilewati. Jika minimum dan langkah lot sama-sama 0,01, posisi 0,01 lot tidak
bisa ditutup separuh. Lihat Trading Plan §3.2–3.3. Spesifikasi akun harus
diverifikasi sebelum menilai kelayakan modal USD 100.

## Tahapan validasi

[Trading Plan §8](docs/TRADING_PLAN.md) menetapkan urutan berikut.

1. Backtest tiap strategi secara terpisah, minimal 200 transaksi atau 12 bulan data M15.
   Profit factor ≥ 1,3, drawdown maksimum ≤ 15%, ekspektasi > 0,15R.
2. Demo minimal 1 bulan / 30 transaksi dengan jurnal lengkap, penyimpangan hasil
   maksimal 30% dari backtest dan kepatuhan checklist ≥ 90%.
3. Live dengan risiko 0,25% selama 30 transaksi, hanya setelah izin terpisah.
4. Risiko penuh 1% hanya setelah seluruh syarat dan izin terpenuhi.

Jika gagal, mundur satu tahap. [Evaluasi jurnal](docs/FORWARD_TEST.md) dan
verdikt CLI tidak memberi izin untuk maju. Kriteria [Phase 03C](configs/phase_03c.v2.json)
tetap berlaku secara terpisah. Ikuti [matriks kendala](reports/XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md)
dan Master Log. Jika bukti atau izin belum lengkap, hentikan proses.
Lisensi sumber terbuka belum disetujui.

## Kontribusi dan hak distribusi

Gunakan hanya contoh sintetis dalam cakupan yang disetujui. Laporkan masalah keamanan secara privat.
Akses publik bukan lisensi distribusi. Usulan lisensi dan publikasi masih tertahan.

- [Kontribusi](CONTRIBUTING.md)
- [Keamanan](SECURITY.md)
- [Lisensi](docs/oss/LEGAL_AND_LICENSING.md) · [Persiapan Apache-2.0, bukan pemberian lisensi (EN)](docs/oss/APACHE_2_READINESS.md)
- [Distribusi data](docs/oss/DATA_DISTRIBUTION_POLICY.md)
- [Paparan publik](docs/oss/PUBLIC_EXPOSURE_POLICY.md)
- [Kebijakan rilis](docs/oss/RELEASE_POLICY.md)
