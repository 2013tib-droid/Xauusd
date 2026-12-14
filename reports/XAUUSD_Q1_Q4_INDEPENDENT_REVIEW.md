# Review independen Q1 dan Q4 — `cekdata` pasca-merge PR #52 dan verifikasi IQA-1209-01..05

> **Pembaruan v1.34 (C6).** Temuan Q1-F1, Q1-F2 dan Q1-F3 sudah diperbaiki di `xauusd/cekdata.py` (log v1.34). Tanda xfail di `tests/test_cekdata_q1_kontrol_negatif.py` sudah dihapus. Perbaikan itu ditulis oleh sesi yang sama dengan review ini, jadi perlu review independen terpisah (log §2a Q9). Isi laporan di bawah ini tetap seperti saat review, pada basis `5b784f1`.

**Tanggal:** 10 Desember 2026. **Basis:** `main` = `5b784f1` (PR #61, v1.32). **Branch review:** `claude/clever-ride-uoveh1`.
**Lingkup:** log §2a Q1 dan Q4. **Kode produksi tidak diubah.** Yang ditambahkan hanya laporan ini, satu berkas tes
(`tests/test_cekdata_q1_kontrol_negatif.py`), dan pembaruan catatan proyek (log v1.33, blocker matrix B18, `web/progres.html`).

**Independensi.** Peninjau adalah sesi Claude Code cloud yang terpisah. Sesi ini tidak menulis PR #52 (revisi owner di laptop,
dipandu sesi Claude lain) dan tidak menulis PR #53. Peninjau **bukan manusia** dan berasal dari keluarga model yang sama dengan
penulis, jadi independensinya hanya independensi sesi dan bukti. Semua data di sini **sintetis**. Data pasar owner tidak ada di
repo dan tidak dipakai. Angka owner tetap berstatus *owner-reported*.

Tidak ada backtest, pilot, akuisisi data, atau holdout yang dibuka. Review ini tidak mengotorisasi apa pun.

## 1. Ringkasan

| Item | Verdict |
|---|---|
| **Q1** — PR #52 | **DITERIMA DENGAN TEMUAN.** Penggantian heuristik tidak melemahkan pemilihan zona untuk export MT5 yang punya jeda harian. Pergeseran ±1 j dan +7 j **ditolak** di mode otomatis dan eksplisit, untuk server `NY+7` maupun `Europe/Athens`, karena keputusan bertumpu pada cek celah 17:00 NY, yang tidak diubah PR #52. Ada tiga temuan di jalur yang dipakai `xauusd.diagnostik` (Q1-F1..F3) dan satu karakterisasi (Q1-F4). |
| **Q4** — IQA-1209-01..05 | 01 **CONFIRMED** (dokumenter; volume NEEDS OWNER EVIDENCE) · 02 **CONFIRMED** (cacat kode) / atribusi native **NEEDS OWNER EVIDENCE** · 03 **CONFIRMED** · 04 **CONFIRMED** · 05 **NEEDS OWNER EVIDENCE** |
| D-TZ | Bukti owner yang ada **lebih mendukung `Europe/Athens`**, tetapi masih *owner-reported* dan belum diuji di data 2023–2026 dengan kandidat `NY+7`. Keputusan tetap milik owner (§7). |

Gerbang tidak berubah: Phase 04 **BLOCKED / NOT AUTHORIZED**, backtest diagnostik **BLOCKED** (D-TZ, L5), data historis
**NOT QUALIFIED**, pilot **NO-GO**, profitabilitas **UNKNOWN**. **BOLEH LANJUT dari `cekdata` tetap bukan berarti data qualified.**

## 2. Q1 — logika lama dan baru

Diff PR #52 (`git diff 0c36cda 5b27e83 -- xauusd/cekdata.py`) hanya mengganti **cek kedua**. Cek pertama, yaitu letak jeda
harian 17:00 New York (atau pembukaan Minggu 18:00 NY sebagai cadangan) dan hitungan minggu yang meleset, tidak berubah.

| | Lama (`0c36cda`) | Baru (`5b27e83`) |
|---|---|---|
| Cek kedua | Range rata-rata sesi Asia (07–12 WIB) < London dan < NY (sesi WIB, `add_session`) | Jam NY (Senin–Jumat) dengan range rata-rata terbesar jatuh di 08:00–10:59 |
| Pemakaian di `_skor` (mode otomatis) | elemen ke-2 tuple skor | elemen ke-2 tuple skor (sama) |
| Pemakaian di `temuan_zona` | STOP bila gagal | STOP bila gagal (sama) |
| Jalur "tidak ada celah" | `temuan_zona` kembali CATATAN **sebelum** cek kedua | sama, tidak berubah (lihat Q1-F1) |

**Daya beda kedua cek terhadap salah zona** (data tiruan 2025-01-06 → 2026-12-04, skrip eksperimen di §6):

| Data server `NY+7` digeser | Cek lama "Asia paling sepi" | Cek baru: jam puncak NY | Cek celah (tidak berubah) |
|---|---|---|---|
| 0 | lolos | 09 → lolos | offset 0 |
| +1 j | **lolos** | 10 → **lolos** | +1 → STOP |
| −1 j | **lolos** | 08 → **lolos** | −1 → STOP |
| +7 j | **lolos** | 16 → gagal | +7 → STOP |

Cek lama tidak membedakan pergeseran apa pun di data tiruan. Ia mengukur rezim pasar (apakah Asia sepi), bukan zona. Kegagalannya
di data asli owner karena itu **tidak bisa** dijadikan bukti bahwa zonanya salah, dan ini mendukung alasan PR #52. Cek baru
menangkap salah zona yang besar (+7 j) tetapi tidak ±1 j kalau puncak asli 09:00. Penolakan ±1 j sepenuhnya datang dari cek celah.

### 2.1 Risiko validasi post-hoc

- Heuristik baru dipilih **sesudah** heuristik lama menolak data owner 2023–2026, dan "bukti" BOLEH LANJUT di PR #52 berasal dari
  data yang sama (in-sample). Pusat jendela (09:00) sama dengan puncak yang teramati. Ini risiko post-hoc yang nyata.
- Dampaknya ke **pemilihan zona** kecil. Cek kedua lama maupun baru tidak ikut menentukan offset ±1 j. Yang menentukan adalah cek
  celah, dan cek itu tidak disentuh PR #52. Pada data dengan jeda harian, membuang cek kedua sama sekali pun tidak akan mengubah
  zona terpilih di kontrol negatif §3.
- Dampaknya ke **klaim kualitas data** lebih besar. Verdict BOLEH LANJUT di PR #52 bukan validasi independen. Klaim "sejak 2025 Asia
  lebih ramai dari London" juga belum dibuktikan dengan tabel per tahun (**NEEDS OWNER EVIDENCE**).
- Kontrol semi-out-of-sample yang sudah ada: owner menjalankan revisi pada data 2020–2022, yang tidak dipakai untuk merancang
  jendela, dan hasilnya BOLEH LANJUT. Jam puncak 2020–2022 tidak dilaporkan. **Minta owner mengirim baris "puncak HH:00 NY"
  dari tabel perbandingan 2020–2022.** Kalau jatuh di 08–10, jendela tervalidasi di luar sampel desainnya.

### 2.2 Perilaku DST (minggu transisi Maret/November)

Minggu ketika selisih Athens − New York **6 jam, bukan 7**, dihitung langsung dari tzdata (bukan dari `cekdata`):

| Tahun | AS maju | Eropa maju | Eropa mundur | AS mundur | Minggu ISO (Senin–Jumat) terdampak |
|---|---|---|---|---|---|
| 2020 | 8 Mar | 29 Mar | 25 Okt | 1 Nov | W11, W12, W13, W44 |
| 2021 | 14 Mar | 28 Mar | 31 Okt | 7 Nov | W11, W12, W44 |
| 2022 | 13 Mar | 27 Mar | 30 Okt | 6 Nov | W11, W12, W44 |
| 2023 | 12 Mar | 26 Mar | 29 Okt | 5 Nov | W11, W12, W44 |
| 2024 | 10 Mar | 31 Mar | 27 Okt | 3 Nov | W11, W12, W13, W44 |
| 2025 | 9 Mar | 30 Mar | 26 Okt | 2 Nov | W11, W12, W13, W44 |
| 2026 | 8 Mar | 29 Mar | 25 Okt | 1 Nov | W11, W12, W13, W44 |

2020–2022: **10 minggu**. Pada server tiruan Athens 2020–2022, `cekdata` memberi Athens 0 dan `NY+7` tepat 10 minggu ini, tidak
lebih dan tidak kurang (`test_minggu_transisi_maret_november_terhitung_tepat_2020_2022`). Pada server tiruan `NY+7` 2026, Athens
meleset tepat di W11–W13 dan W44 (`test_minggu_transisi_simetris_untuk_server_ny7`). Loader tidak membuang baris di sekitar
pergantian DST pada kedua zona (`dropped_dst_ambiguous_or_missing = 0`), karena pergantiannya jatuh saat pasar tutup.

Laporan owner untuk data asli 2020–2022: **Athens 1, `NY+7` 11.** Selisihnya 10, persis jumlah minggu ketidakcocokan. Satu minggu
tambahan yang meleset di kedua zona belum dijelaskan (mungkin libur atau jeda tak biasa) dan perlu daftar minggunya dari owner.

## 3. Q1 — kontrol negatif sintetis

Tes ada di `tests/test_cekdata_q1_kontrol_negatif.py`. Dua kebenaran dasar dipakai: server `NY+7` (seperti `mt5_palsu`) dan server
`Europe/Athens` dengan jadwal pasar tetap New York. Setiap kebenaran dibuat dalam versi digeser +1 j, −1 j, dan +7 j.

| Kontrol | Hasil | Tes |
|---|---|---|
| Digeser +1/−1/+7 j × kebenaran NY+7/Athens, mode otomatis | `pilih_zona` → `None`, CLI exit 1 (6/6) | `test_data_digeser_ditolak_di_kedua_zona_dan_mode_otomatis` |
| Sama, `--source-tz NY+7` dan `--source-tz Europe/Athens` | Zona waktu **STOP**, "bergeser ±N jam", CLI exit 1 (12/12) | idem |
| Jam puncak ikut bergeser; cek celah yang menolak | offset = pergeseran di kedua musim | `test_jam_puncak_ikut_bergeser_dan_cek_celah_yang_menolak` |
| Cek puncak sendirian vs ±1 j | Di mana pun puncak asli dalam jendela, minimal satu arah ±1 j lolos (puncak 09: dua arah) | `test_cek_jam_puncak_sendiri_tidak_membedakan_geser_satu_jam` |
| Pasangan Athens/NY+7, zona yang benar vs salah | benar **OK**; salah **CATATAN** dengan daftar minggu; otomatis memilih yang benar | `test_pasangan_athens_ny7_tidak_sama_sama_ok` |
| Data tanpa celah digeser +7 j, mode otomatis | ditolak (`None`) | `test_tanpa_celah_mode_otomatis_menolak_geser_tujuh_jam` |
| Data tanpa celah digeser +7 j, `--source-tz NY+7` | **CATATAN → BOLEH LANJUT** (seharusnya STOP) | xfail ketat, Q1-F1 |
| Server Athens, `--source-tz NY+7` | CATATAN dengan teks "Wajar untuk Europe/Athens" | xfail ketat ×2, Q1-F2 |
| Data tanpa celah, benar | 4 kandidat seri, `NY+7` dipilih karena urutan | xfail ketat, Q1-F3 |

Hasil: **17 passed, 4 xfailed** (`python3 -m pytest tests/test_cekdata_q1_kontrol_negatif.py -q -rx`, ±20 s). Tes xfail bertanda
`strict=True`. Kalau engineering memperbaiki cacatnya, tes itu jadi XPASS dan gagal, sehingga tandanya harus dihapus secara sadar.

Contoh keluaran CLI (data tiruan `NY+7` digeser +1 j, tanpa `--source-tz`):

```
  NY+7           panas +1 j, dingin +1 j      0 minggu meleset  puncak 10:00 NY
  Etc/GMT-3      panas +1 j, dingin +0 j     32 minggu meleset  puncak 10:00 NY
  Europe/Athens  panas +1 j, dingin +1 j      8 minggu meleset  puncak 11:00 NY TIDAK sesuai
  ...
✗ Tidak ada zona kandidat yang cocok. ...        (exit 1)
```

Server tiruan Athens dibaca dengan `--source-tz NY+7` (exit 0):

```
[!] Zona waktu
    Acuan: jeda harian 17:00 New York. Pergeseran terhadap acuan: panas +0 j, dingin +0 j.
    8 minggu (±4/tahun) bergeser 1 jam: 2025-W11, 2025-W12, 2025-W13, 2025-W44, 2026-W11, 2026-W12 ….
    Wajar untuk Europe/Athens: Eropa pindah DST di tanggal berbeda dari AS ...
VERDIKT DATA: BOLEH LANJUT — baca dan laporkan yang bertanda !.
```

### 3.1 Temuan Q1

| ID | Tingkat | Temuan | Asal |
|---|---|---|---|
| **Q1-F1** | MEDIUM | Kalau tidak ada celah yang bisa dijadikan acuan, `temuan_zona` kembali CATATAN **sebelum** cek jam puncak. Di mode `--source-tz` eksplisit, yang juga dipakai `xauusd.diagnostik` (`diagnostik.py:166`), data yang tergeser +7 j lolos **BOLEH LANJUT**. Export MT5 asli selalu punya celah akhir pekan, jadi kemungkinannya di data owner rendah. Meski begitu, kontrol negatif gagal terbuka. | Sudah ada sebelum PR #52 |
| **Q1-F2** | MEDIUM | Mode eksplisit tidak membandingkan kandidat. Zona pasangan yang salah (Athens ↔ NY+7) hanya mendapat CATATAN, karena ±3–4 minggu/tahun di bawah ambang STOP > 8/tahun. Teks catatannya selalu "Wajar untuk Europe/Athens", termasuk saat zona yang dipakai `NY+7` dan Athens-lah yang cocok. Untuk data owner 2020–2022, salah pilih berarti ±10 minggu (≈6% minggu dagang) bar tergeser 1 j di filter sesi WIB, batas H4/H1, dan blackout berita, dengan verdict BOLEH LANJUT. Satu-satunya penjaganya keputusan D-TZ tertulis. | Sudah ada sejak v1.26 (`NY+7`), tidak diubah PR #52 |
| **Q1-F3** | LOW | Tanpa celah, `NY+7`, Athens, `Etc/GMT-2` dan `Etc/GMT-3` seri (puncak dalam jendela, 0 minggu meleset). `pilih_zona` memilih yang pertama di `KANDIDAT` tanpa peringatan ambigu. | Sudah ada sebelum PR #52 |
| **Q1-F4** | INFO | Mengonfirmasi pertanyaan peninjau di IQA-1209-04: cek jam puncak sendirian tidak membedakan salah zona ±1 j. Ini tidak masalah selama cek celah ada. Tanpa celah, ±1 j tidak tertangkap oleh alat apa pun (lihat Q1-F1/F3). | PR #52 |

Saran perbaikan untuk engineering. Peninjau tidak mengubah kode, dan **perubahan aturan zona tetap butuh keputusan owner.**
(a) Jalankan cek jam puncak juga saat tidak ada celah, atau jadikan "tidak ada celah" STOP. (b) Di mode eksplisit, bandingkan
dengan kandidat lain dan STOP atau beri peringatan tegas bila ada kandidat dengan minggu meleset lebih sedikit. Ganti teks "Wajar
untuk Europe/Athens" dengan teks yang menyebut zona yang dipakai. (c) Laporkan seri sebagai ambigu dan kembalikan `None`.
Perubahan di `cekdata` tidak menyentuh indikator, strategi, engine, atau metrik, jadi fixture parity tidak perlu dibangkitkan ulang.

## 4. Q4 — verifikasi IQA-1209-01..05

| ID | Verdict | Bukti |
|---|---|---|
| **IQA-1209-01** MEDIUM | **CONFIRMED** (dokumenter); volume **NEEDS OWNER EVIDENCE** | Laporan owner sendiri (`reports/XAUUSD_OWNER_EXECUTION_20261209.md` §10–§11): K2 = "bar M1/M15 2020–2022, tanpa tick"; I2 = bar 2016–2019 ±69 MB; K2b diputuskan dengan informasi 0,66 MB. Ketidaksesuaian cakupan tercatat di dokumen yang sama. Koreksi kecil: I1 (tick ±1.337 MB) terjadi saat probe Tugas 4, **sebelum** K2, jadi I1 di luar izin mana pun dan ditangani K1, bukan "di luar cakupan K2". Ukuran dan isi cache tidak bisa diperiksa dari cloud. Penurunan disk ±15 GB tetap tidak terjelaskan. |
| **IQA-1209-02** HIGH | **CONFIRMED** (cacat kode di `0c36cda`); atribusi 13 vs 27, kegagalan ke-33, dan jam +0,93 s **NEEDS OWNER EVIDENCE** | `git show 0c36cda:xauusd/realtime/market_data/tick_journal.py` baris 842–843: `with staged.open("rb") as handle: os.fsync(handle.fileno())`. Di Linux, fsync pada handle `rb` diterima (`python3 -c "...open('f','rb'); os.fsync(...)"` → OK), yang menjelaskan kenapa CI Linux tidak pernah melihatnya. Di `main` sekarang: `tick_journal.py:946` → `durable.fsync_file`, yang membuka `O_RDWR` dan meneruskan exception, jadi durability dipertahankan (dibaca dari kode, tidak diuji di Windows). Koreksi hitungan: laporan owner mengklasifikasikan 18 dari 33 (13 fsync + 1 SIGKILL + 3 pola pesan + 1 IPC), sehingga yang belum terklasifikasi **15**, bukan 20. Jumlah per berkas di laporan owner = 33 (konsisten). |
| **IQA-1209-03** MEDIUM | **CONFIRMED** | `python3 -m xauusd.smallcap.kelayakan --profile configs/smallcap_profiles/xm_ultra_low_standard_gold_i.reported.json --equity 100 --stop 12 --stop 21 --round-trip-cost 0.30 --price 3809.13`: 12/12 baris **SKIP**. Modal minimum 2.460/1.230/615/410/246/175,71 (SL 12) dan 4.260/2.130/1.065/710/426/304,29 (SL 21), sama dengan tabel owner. Aritmetika independen `(SL+0,30)×0,01×100/risiko` memberi angka identik. Klaim "Micro tidak tersedia hanya di portal owner" sesuai teks laporan (§4 Tugas 6). Profil yang dipakai `GOLD.i#` *reported*; nilai kontrak, lot minimum, dan step sama dengan export `GOLD` menurut laporan owner. |
| **IQA-1209-04** MEDIUM | **CONFIRMED** | `gh api repos/2013tib-droid/Xauusd/pulls/52/reviews` → 0 review. Merge `5b27e83`, 9 Des 16:43 UTC. Pertanyaan peninjau (cek puncak tidak membedakan ±1 j) **terbukti** (Q1-F4). Review pasca-merge yang diminta adalah §2–§3 laporan ini. |
| **IQA-1209-05** LOW | **NEEDS OWNER EVIDENCE** | Konsistensi internal dicek: range 5386,58 − 5104,45 = 282,13; 17:15 server Athens (EET, Januari) = 15:15 UTC = 10:15 New York = 22:15 WIB, cocok dengan laporan. Di bulan Januari `NY+7` dan Athens memberi jam yang sama, jadi bar ini tidak dipengaruhi D-TZ. Screenshot chart dan sumber harga independen belum ada. Klaim "≈22× median" tidak bisa diperiksa tanpa data. Bar berada di holdout terkunci: jangan diubah atau dihapus. |

## 5. Tes dan bukti eksekusi (sesi ini, Linux, Python 3.13)

- `python3 -m pytest tests/test_cekdata_q1_kontrol_negatif.py -q -rx` → **17 passed, 4 xfailed**.
- `python3 -m pytest tests/test_cekdata.py -q` → 20 passed (tidak berubah).
- Suite penuh `python3 -m pytest tests/ -q` (dependensi `requirements*.txt` dipasang, dashboard dibangun dengan
  `npm ci && npm run build --prefix web/quantlab` seperti di CI): **1818 passed, 5 skipped, 8 xfailed**. Run pertama tanpa build
  dashboard: 4 tes API dashboard gagal karena `web/quantlab/dist` tidak ada. Keempatnya lulus sesudah build (masalah environment).
- `node web/tests/parity.mjs` → cocok, 9 kasus, 420 trade, 30000 bar. Diff ini tidak mengubah `xauusd/`, jadi fixture tidak dibangkitkan ulang.
- `python3 scripts/check_secrets_tracked.py` → `SECRET_TRACKED_OK`; `python3 scripts/check_dataset_commit.py` → exit 0.

## 6. Batasan

- Semua kontrol memakai data tiruan dengan pola volatilitas buatan (`mt5_palsu`). Jam puncak pada data asli bisa berbeda.
- Angka owner (Athens 1 / NY+7 11, Athens 0 di 2023–2026, puncak 09:00 NY) **tidak direproduksi**, karena data asli tidak ada di repo.
- Windows native, cache MT5, dan jam laptop tidak diperiksa.
- Skrip eksperimen tabel §2 (impor `cekdata` versi `0c36cda` lewat `git show`) dijalankan di scratchpad sesi dan tidak di-commit.
  Tabel itu bisa diulang dengan mengambil `xauusd/cekdata.py` dari `0c36cda` lalu memanggil `cek_zona` pada berkas dari `_tulis` di tes.

## 7. Yang perlu diputuskan owner untuk D-TZ

Pertanyaannya: stempel waktu export XM (`GOLD`, server XMGlobal-MT5 2) dibaca sebagai `Europe/Athens` (DST tanggal Eropa) atau
`NY+7` (DST tanggal AS)? Kedua zona sama sepanjang tahun **kecuali** ±3–4 minggu per tahun (tabel §2.2). Di minggu-minggu itu,
zona yang salah menggeser semua bar 1 jam di UTC. Akibatnya filter sesi WIB, batas candle H4/H1, dan jendela blackout berita (§7
TRADING_PLAN) ikut bergeser, sementara `cekdata` tetap memberi BOLEH LANJUT (Q1-F2).

**Bukti yang mendukung `Europe/Athens`**
1. Data asli 2020–2022 (*owner-reported*, revisi `cekdata` yang sudah punya kandidat `NY+7`): Athens **1** minggu meleset, `NY+7`
   **11**. Selisih 10 sama persis dengan jumlah minggu ketidakcocokan AS/Eropa 2020–2022 yang dihitung independen dari tzdata.
2. Pola itu direproduksi tepat oleh server tiruan Athens (Athens 0, `NY+7` = 10 minggu yang sama). Server tiruan `NY+7` memberi
   pola **sebaliknya** (`NY+7` 0, Athens ±4/tahun). Data owner tidak cocok dengan pola `NY+7`.
3. Data asli 2023–2026 (*owner-reported*, sebelum kandidat `NY+7` ada): Athens 0 minggu meleset.
4. Contoh perintah yang sudah ada di `CLAUDE.md` dan `docs/` memakai `Europe/Athens`. Ini kebiasaan, **bukan** keputusan D-TZ (log
   §2a L2), dan bukan bukti.

**Bukti yang mendukung `NY+7` atau melemahkan Athens**
1. Semua angka di atas *owner-reported*. Tidak ada yang direproduksi dari data mentah, dan run 2023–2026 belum diulang dengan kandidat
   `NY+7`.
2. Cek celah mengasumsikan jeda harian broker mengikuti jam New York (CME). Broker yang jam servernya `NY+7` tetapi jedanya mengikuti
   jam Eropa akan menghasilkan pola yang sama dengan Athens. Kemungkinannya kecil, tetapi tes `cekdata` tidak bisa menyingkirkannya.
3. Banyak broker "GMT+2/+3" memakai konvensi NY close (`NY+7`). Ini pengetahuan umum industri, **bukan** bukti untuk XM, dan tidak
   cocok dengan data owner.
4. Satu minggu meleset tambahan di kedua zona (2020–2022) belum dijelaskan.

**Bukti yang bisa menutup pertanyaan ini sebelum keputusan** (tanpa backtest, tanpa membuka holdout; semua tanggal di jendela
development 2020–2022). Buka chart GOLD M15 di MT5 dan lihat candle jam server mana yang memuat lonjakan pengumuman yang jamnya pasti:

| Peristiwa (jam New York) | Minggu ketidakcocokan? | Jam server bila Athens | Jam server bila `NY+7` |
|---|---|---|---|
| FOMC 17 Mar 2021, 14:00 | ya | 20:00 | 21:00 |
| FOMC 16 Mar 2022, 14:00 | ya | 20:00 | 21:00 |
| FOMC 3 Nov 2021, 14:00 | ya | 20:00 | 21:00 |
| NFP 5 Nov 2021, 08:30 | ya | 14:30 (bar 14:30) | 15:30 (bar 15:30) |

Ini hanya cek penjajaran waktu, bukan pembacaan arah pasar. Kalau lonjakan konsisten di kolom Athens, Athens terbukti lewat jalur
yang independen dari cek celah. Kirim juga (a) daftar minggu meleset Athens dan `NY+7` dari run 2020–2022, (b) tabel perbandingan
`cekdata` tanpa `--source-tz` untuk export 2023–2026 di `main` sekarang, dan (c) baris jam puncak 2020–2022 (§2.1).

**Keputusan yang diminta (tertulis):** `--source-tz` untuk semua export XM `GOLD` = `Europe/Athens` atau `NY+7`. Sertakan bukti
yang dipakai. Sampai keputusan itu ada, L5 (backtest diagnostik) tetap BLOCKED. Peninjau tidak membuat keputusan ini.
