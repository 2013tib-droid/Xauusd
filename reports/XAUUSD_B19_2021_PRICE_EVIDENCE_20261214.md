# PAKET-13B-20261214 — B19-2021, bukti harga historis independen

14 Desember 2026. Basis main `b35164f` (merge #100, log v1.67). PR #95–#101 sudah merge saat diperiksa; PR #102
(DQA-R-01) terbuka dan memakai nomor log 1.68 dan PR #103 (P7-01) memakai 1.69, jadi paket ini memakai **v1.70**. Lanjutan dari
[PAKET-13 / PR #99](XAUUSD_B19_2021_CORROBORATION_20261214.md) (merge `2074f07`). Bukti berita di sana tidak diulang.

**Status: B19-2021 tetap EVENT CORROBORATED / PENDING.** Tidak ada feed bid/ask independen yang diambil. Tidak ada
pembandingan harga. Tidak ada gate berubah. Candle XM tidak disentuh.

## 1. Scope yang dipegang

| Pokok | Nilai |
|---|---|
| Instrumen | XAU/USD, periode development |
| Bar target | `[2021-08-08 22:45, 23:00)` UTC = 01:45 server XM (Athens dan NY+7 sama-sama UTC+3) |
| Jendela banding | `[22:15, 23:30)` UTC (target ± dua bar, Paket 2 §6) |
| Jendela akuisisi maksimum | `[2021-08-08 22:00, 2021-08-09 00:00)` UTC |
| Tidak disentuh | B19-2026, holdout, berkas campuran `df7bcb69…`, data owner, pembelian data, backtest, pilot, trading |

## 2. Hasil pemeriksaan sumber (14 Des 2026, cloud Linux)

| Sumber | Akses dari sesi ini | Hak penggunaan | Coverage bar target | Status |
|---|---|---|---|---|
| **Dukascopy JForex `IHistory`** (tick/bar bid dan ask, sumber resmi) | Butuh login akun (demo pun akun). Runbook dan exporter sudah ada: [`docs/JFOREX_LOCAL_DATA_PROBE_RUNBOOK.md`](../docs/JFOREX_LOCAL_DATA_PROBE_RUNBOOK.md), `scripts/JForexHistoryExport.java`. | Ketentuan akun/platform belum dibaca dalam sesi ini; TCU situs tidak berlaku otomatis untuk feed platform. | Belum diverifikasi | **BERHENTI — butuh akun.** Didokumentasikan, tidak dibuat. |
| **Dukascopy Historical Data Export** (widget web) | `www.dukascopy.com` mengalihkan ke `widgets.dukascopy.com`, yang **ditolak proxy** sesi ini. Kebutuhan login widget tidak terverifikasi. | TCU situs (lihat §3): unduhan hanya untuk penggunaan pribadi non-komersial; scraper/bot dilarang tanpa izin tertulis. | Belum diverifikasi | **TIDAK TERSEDIA dari cloud.** Kandidat jalur manual owner. |
| **Dukascopy datafeed** (`datafeed.dukascopy.com`, `jetta.dukascopy.com`) | Ditolak proxy. | TCU melarang akses otomatis tanpa persetujuan tertulis. Paket alat pihak ketiga (dukascopy-node) tidak memberi hak data. | — | **TIDAK SAH untuk diotomasi** tanpa izin tertulis Dukascopy. Tidak dicoba lebih jauh. |
| **Market Data Lab** (kevingtlin, GitHub, turunan Dukascopy via dukascopy-node menurut penerbit) | GitHub terbuka. Hanya metadata pohon Git yang dibaca (clone `--filter=blob:none`, tanpa blob data). | **Tidak ada LICENSE** di pohon `9d19afba`. Penerbit tidak menunjukkan izin redistribusi dari Dukascopy. Verdict ALT2 tetap **UNRESOLVED**. | Katalog memuat `xauusd/bid/m1/xauusd_bid_m1_2021_08.csv` (blob `194a2839…`, 2.231.587 byte) dan `xauusd/ask/m1/xauusd_ask_m1_2021_08.csv` (blob `4cfa3492…`, 2.231.507 byte), sama di `9d19afba` dan HEAD. Isi tidak dibaca. | **CATALOG AVAILABLE, RIGHTS UNRESOLVED.** Tidak diunduh. |
| **Sepaul Research** (GitHub, CC BY 4.0 dari penerbit) | Arsip pernah diunduh privat pada Phase 02B-ALT2 (`ef24df72…`, 48.425.825 byte); tidak ada di container ini. | Lisensi penerbit CC BY 4.0, tetapi upstream "anonymized ECN/STP CFD broker". Hak penerbit atas data broker belum terbukti. | ALT2 mencatat bid M1 Agustus 2021 (30.413 baris, 2021-08-01 22:05 s.d. 08-31 23:59 UTC). Kelengkapan bar target tidak diperiksa. Ask terpisah tidak tercatat. | **TIDAK MEMENUHI SYARAT INDEPENDEN.** Broker hulu anonim, jadi independensi dari XM tidak dapat dibuktikan. |
| **EV Trading Labs** (turunan Dukascopy menurut penerbit) | M1 butuh akun gratis (ALT2). | UNRESOLVED. | — | **BERHENTI — butuh akun.** |
| **HistData** (bid M1, tick bid/ask) | Host ditolak proxy (Paket 2). | UNRESOLVED; pertanyaan tertulis sudah disusun di [laporan lisensi HistData](PHASE_02B_HISTDATA_LICENSE_REPORT.md). | Tidak diperiksa | **TIDAK TERSEDIA dari cloud.** |

Bukti mentah pemeriksaan ada di scratchpad sesi dan tidak di-commit. Halaman TCU diambil pukul 07:54 UTC, SHA-256 HTML
`64e1afc5a65a62bafaca06f599f1e404eb96ea854368a6d0f5a82f3a7b628f18`. Halaman ini dinamis, jadi hash hanya mengikat salinan
yang dibaca, bukan versi kanonik.

## 3. Hak penggunaan, yang terverifikasi dan yang belum

Terverifikasi dari [TCU Dukascopy](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/) (dibaca 14 Des 2026):

- Unduhan dari situs dilisensikan **hanya untuk penggunaan pribadi non-komersial** dan notices wajib dipertahankan.
- Situs **tidak boleh dipakai untuk membangun basis data** atau disimpan di basis data untuk diakses pihak ketiga.
- **Scraper, bot, atau alat otomatis** untuk mengakses atau menyalin data situs dilarang tanpa persetujuan tertulis.
- Analisis dan presentasi situs tidak boleh diedarkan ulang tanpa izin tertulis.

Akibatnya untuk B19-2021:

1. Pengambilan otomatis dari cloud tidak sah tanpa izin tertulis Dukascopy. Ini berlaku walau proxy dibuka.
2. Unduhan manual satu jendela dua jam oleh owner untuk riset pribadi **mungkin** masuk penggunaan pribadi
   non-komersial. Ini interpretasi, bukan kepastian hukum. Owner perlu memutuskannya secara tertulis.
3. Raw tidak boleh di-commit atau dibagikan ke reviewer. Repo hanya menerima SHA, parameter, selisih dan disposisi.
   Ini sudah sesuai Paket 2 §6 langkah 6.
4. Mirror pihak ketiga (Market Data Lab, EV) tidak membawa hak lebih dari sumber aslinya.

Belum terverifikasi: ketentuan akun JForex/demo untuk ekspor `IHistory`, apakah widget Historical Data Export
mewajibkan login, dan hak retensi jangka panjang. Semua butuh pembacaan dokumen oleh owner atau jawaban tertulis
Dukascopy.

## 4. Status akuisisi

**NOT ACQUIRED.** Alasannya berlapis:

- Jalur resmi (JForex) butuh akun, sehingga paket berhenti sesuai larangan.
- Jalur web resmi ditolak proxy cloud, dan otomasinya dilarang TCU.
- Mirror yang terjangkau (Market Data Lab) tidak punya lisensi yang dapat diverifikasi.
- Protokol pembandingan belum disetujui owner. Paket 2 §6 langkah 4 mewajibkan toleransi ditetapkan **sebelum**
  langkah 3 (akuisisi). Mengambil feed sebelum itu melanggar urutan.

Tidak ada permintaan pelebaran jaringan atau kredensial yang diajukan. Membuka host tidak menyelesaikan masalah hak
dan protokol.

## 5. Metode pembandingan yang disiapkan

### 5.1 Protokol beku (usulan)

[`configs/b19_2021_comparison_protocol.json`](../configs/b19_2021_comparison_protocol.json), status **PROPOSED**,
`keputusan_owner_ref: null`. Isinya:

- jendela akuisisi, jendela banding dan bar target dalam UTC;
- zona XM `Europe/Athens`, sisi BID untuk XM dan pembanding (MT5 berbasis bid), ASK hanya konteks;
- kriteria Paket 2 §6 apa adanya, **belum disetujui**: ambang 1700, waktu ±1 menit, low ±USD 5, range ±15%;
- definisi tiap metrik (menit tembus, low target, low per menit, range target, menit pulih), aturan disposisi
  KONSISTEN / BERBEDA / TIDAK_DAPAT_DIBANDINGKAN;
- **pengungkapan bukti berita**: angka WGC, Reuters dan FOREX.com dari PAKET-13 sudah diketahui sebelum pembekuan.
  Owner perlu memperhitungkannya saat menetapkan toleransi, karena toleransi yang dipilih sesudah melihat angka
  berita bisa bias ke arah lolos.

### 5.2 Alat pembanding

[`scripts/b19_2021/banding.py`](../scripts/b19_2021/banding.py) memakai `xauusd.kualifikasi` (pembaca MT5, agregasi
M1→M15 dengan status LENGKAP/PARSIAL/TERPOTONG, cek provenance, SHA-256, versi tzdata). Gerbangnya fail-closed dan
berurutan:

1. **Protokol harus APPROVED** (dengan `disetujui_oleh`, `keputusan_owner_ref`, `disetujui_utc`) **dan ter-commit
   bersih di git.** Bila tidak, alat hanya mencatat SHA-256 dan ukuran berkas, tidak membaca harga, dan keluar 4.
   Dengan begitu aturan terbukti beku pada satu commit sebelum feed dianalisis.
2. Setiap baris pembanding harus di dalam jendela akuisisi. Bila tidak, hasilnya TIDAK_DAPAT_DIBANDINGKAN (keluar 3).
   Kustodian memotong berkas bulanan secara privat dan mencatat SHA asli di `sha256_sumber_asli`.
3. Provenance pembanding harus lengkap (15 field wajib `manifest.PROVENANCE_WAJIB`, reviewer ≠ penulis), sisi harga
   memuat BID, dan `sha256` provenance sama dengan berkas bid yang dibandingkan.
4. Bar target harus LENGKAP di XM dan pembanding.

Keluaran publik berisi digest protokol, commit, SHA-256 dan ukuran tiap berkas, kelengkapan per bar M15, selisih per
kriteria, cek D-02 (agregasi M1 XM vs M15 XM yang dilaporkan), jumlah menit ask < bid, dan **usulan** disposisi.
Keluaran ini tidak memuat harga absolut feed pembanding. OHLC agregat hanya ditulis ke `--keluar-privat`, yang tidak
boleh di-commit.

Tes sintetis: `tests/test_b19_2021_banding.py`, 9 tes. Isinya: protokol repo masih PROPOSED dan ditolak; harga tidak
dibaca saat protokol belum beku; protokol APPROVED yang belum di-commit ditolak; kasus KONSISTEN; kasus BERBEDA (low
geser USD 8, di luar ±5); baris di luar jendela ditolak; bar target PARSIAL; provenance kurang dan SHA tidak cocok;
berkas yang tidak ter-track tidak dianggap beku.

### 5.3 Perintah kustodian (setelah protokol disetujui)

```bash
python3 scripts/b19_2021/banding.py \
    --protokol configs/b19_2021_comparison_protocol.json \
    --xm-m1 <potongan M1 XM 01:00–03:00 server, privat> \
    --pembanding-bid <CSV M1 bid jendela, privat> --pembanding-ask <CSV M1 ask jendela, privat> \
    --provenance <provenance.json, privat> \
    --keluar reports/b19_2021_banding_ringkasan.json --keluar-privat <di luar repo>
```

Format CSV pembanding: `timestamp,open,high,low,close`, timestamp epoch milidetik UTC atau ISO-8601 berzona. Ekspor
JForex dan dukascopy-node dapat dipetakan ke format ini tanpa mengubah angka.

## 6. Handoff kustodian

Urutan yang tidak boleh dibalik:

1. **Owner menyetujui protokol.** Tetapkan toleransi (boleh berbeda dari usulan), isi `status: APPROVED`,
   `disetujui_oleh`, `keputusan_owner_ref`, `disetujui_utc`, lalu commit. Tuliskan bahwa bukti berita PAKET-13 sudah
   diketahui saat menetapkan toleransi.
2. **Owner memilih sumber dan memutuskan hak secara tertulis.** Rekomendasi: Dukascopy resmi (JForex demo
   `IHistory` atau Historical Data Export manual), karena hanya jalur ini yang identitas sumbernya jelas. Butuh akun,
   jadi keputusan ada di owner. Bila akun tidak diizinkan, B19-2021 tetap PENDING. Mirror tanpa lisensi tidak
   direkomendasikan.
3. **Kustodian mengambil satu jendela saja**, `[2021-08-08 22:00, 2021-08-09 00:00)` UTC, bid dan ask, di laptop
   owner. Jangan mengulang akuisisi besar. Simpan raw privat, catat SHA-256, versi SDK/alat, waktu ekspor UTC, sisi
   harga, zona, dan akun tanpa nomor.
4. **Jalankan alat** (§5.3) pada commit protokol yang disetujui.
5. **Disposisi tertulis kustodian** sesuai Paket 2 §6 langkah 5. KONSISTEN berarti REPORTED, lalu VERIFIED sesudah
   review independen. BERBEDA berarti bar dipertahankan, ditandai, dan dibahas sebagai risiko data sebelum L5.
   TIDAK DAPAT DIBANDINGKAN berarti tetap PENDING. Candle XM tidak diubah atau dihapus dalam semua kasus.
6. **Ke repo hanya ringkasan publik** dari alat dan disposisi.

## 7. Remaining evidence

| Bukti | Pemilik | Status |
|---|---|---|
| Persetujuan protokol dan toleransi | Owner | PENDING |
| Keputusan tertulis sumber dan hak (akun demo / unduhan manual pribadi) | Owner | PENDING |
| Raw bid/ask independen jendela 2 jam dengan provenance | Kustodian | NOT ACQUIRED |
| Potongan M1 XM jendela dari `a5d935ee…` (D-02 M1 vs M15) | Kustodian | PENDING |
| Ringkasan alat dan disposisi kustodian | Kustodian | PENDING |
| Review independen alat `banding.py` dan disposisi | Bukan penulis | PENDING; alat same-author |

B19-2026 tetap BLOCKED (holdout, tersegel). L5 tetap BLOCKED dan ditunda owner (Paket 8 C). Kebijakan B19-2021
tertulis tetap salah satu syarat L5. Data historis tetap NOT QUALIFIED, Phase 04 tetap BLOCKED.

## 8. Batasan paket ini

- Kesesuaian berita (PAKET-13) **bukan** dasar penutupan B19-2021. Paket ini tidak menambah bukti harga.
- Metadata pohon Git Market Data Lab hanya membuktikan berkas tercantum di katalog. Isi, kelengkapan dan kebenaran
  harga tidak diketahui.
- Alat pembanding hanya diuji dengan data sintetis dan ditulis oleh sesi yang sama yang menyiapkan protokol.
