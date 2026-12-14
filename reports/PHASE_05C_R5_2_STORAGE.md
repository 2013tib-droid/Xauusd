# Phase 05C-R5.2 — Pertumbuhan storage journal tick (temuan A)

Basis: `5acf8ec` (kandidat R5.1). Ruang lingkup: hanya collector tick diagnostik
read-only (`xauusd/realtime/market_data/`). Tidak ada kode order, sinyal, strategi,
`engine.py`, atau `web/` yang disentuh.

> **Semua angka di laporan ini SINTETIS.** Diukur di Linux, dengan feed tiruan di dalam
> proses dan jam virtual, bukan di Windows dengan terminal MT5 dan akun demo sungguhan.
> Densitas tick XAUUSD asli, ukuran halaman dari `copy_ticks_from`, pola recovery, dan
> perilaku WAL di NTFS belum diukur. Angka di bawah adalah titik awal untuk sizing,
> bukan pengganti pengukuran di mesin pilot.

## 1. Baseline (direproduksi sebelum ada perubahan)

Probe auditor `qa/phase_05c_r5_1_iqa/measure_storage.py` (branch
`claude/phase-05c-r5-1-iqa-it81f4`) dijalankan apa adanya terhadap `5acf8ec`:

```
polls=1800  ticks=7376  db_bytes=25010176  bytes_per_poll=13895  projected_mib_per_24h=1144.9
```

Angka 13.895 B/poll (≈ 1,12 GiB/hari) terreproduksi persis. Rincian per tabel (`dbstat`):

| Objek | Byte | Porsi |
|---|---:|---:|
| `inputs` | 19.521.536 | 78,1% |
| `coverage_reads` + indeks PK | 3.297.280 | 13,2% |
| `ticks` + indeks PK | 1.961.984 | 7,8% |
| lain-lain | < 1% | |

Isi `inputs`: payload BATCH 15,2 MB (rata-rata 8.425 B per baris) dan payload RECOVERY
3,1 MB (5.172 baris, 595 B per baris).

Sumber redundansinya:
1. **Overlap 15 detik (`OVERLAP_MS`).** Tiap poll membaca ulang `[cursor − 15 s, now − 2 s)`,
   jadi setiap tick ikut tersimpan di sekitar 16 payload BATCH berturut-turut.
2. **JSON per tick yang bertele-tele.** Satu tick ≈ 105 B
   (`[{"ask":…,"bid":…,"event_ms":…,"flags":…,"last":…,"volume":…,"volume_real":…},1]`).
3. **Recovery tiga kali per interval.** Setiap rentang yang baru dibaca dicatat sebagai
   coverage UNVERIFIED lalu dibaca ulang sampai `RECOVERY_ATTEMPTS` = 3. Kira-kira ada 2,8
   payload RECOVERY per poll.
4. **Halaman satu detik di probe auditor.** Feed auditor memecah jendela jadi halaman 1 detik,
   sehingga ada sekitar 17 baris `coverage_reads` per poll. Adapter MT5 asli
   (`MT5TickBatchAdapter.pages`) mengembalikan **satu** halaman per jendela kecuali sedang
   jenuh. Karena itu profil `random` di bawah memakai satu halaman per jendela.

## 2. Perubahan

### 2.1 Kodek payload ringkas dan berversi (`tick_journal.py`)

- `store_payload(kind, payload)` mengganti `encode(payload)` saat menulis `inputs.payload`.
  Untuk BATCH, daftar halaman kanonik dikompres zlib (level 9) lalu di-base64:
  `{"pages_codec":"zlib-b64-json/1","pages_z":"…"}`. Untuk RECOVERY hanya field `pages`
  yang diganti; `interval` dan `failure` tetap berupa JSON polos.
- Kind lain (FAULT, RECONNECT, CLOCK_ATTESTED, NATIVE) **tidak berubah**: tetap JSON kanonik.
- Kompresi hanya dipakai kalau barisnya memang lebih kecil. Halaman recovery yang kecil
  tetap ditulis sebagai JSON polos, karena overhead base64 + pembungkus lebih besar dari
  hematnya.
- **Verifikasi saat tulis (fail-closed).** Sebelum `INSERT`, baris ringkas didekode ulang
  dan harus menghasilkan teks kanonik yang sama persis. Kalau tidak, `append` melempar
  `JOURNAL_PAYLOAD_ROUNDTRIP` di dalam transaksi dan tidak ada yang di-commit.
  Pemanggilannya ada di titik yang sama dengan `encode(payload)` lama, jadi urutan
  pemeriksaan (deadline, `Concurrent batch collector`, epoch, `CLOCK_UNTRUSTED`) tidak
  berubah.
- `decode_payload(kind, text)` membaca kedua format, baris per baris:
  - Baris lama (BATCH berupa array JSON, RECOVERY dengan `pages`) dikembalikan apa adanya.
  - Baris ringkas hanya diterima kalau: kodeknya dikenal (`zlib-b64-json/1`); set key-nya
    persis; base64 ketat; stream zlib lengkap tanpa ekor; hasil ekspansi ≤ 64 MiB; ASCII;
    JSON berupa list; dan `encode(pages) == teks` (bentuk kanonik). Selain itu
    `ValueError("JOURNAL_PAYLOAD_CORRUPT" | "JOURNAL_PAYLOAD_CODEC_UNKNOWN")`.
  - Key cadangan (`pages_codec`, `pages_z`) ditolak di payload masukan, jadi tidak ada
    ambiguitas antara baris lama dan baru.
- Karena teks hasil dekode harus identik dengan `encode(payload)`, nilai yang diterima
  `_apply`/`_apply_recovery` saat replay sama persis dengan nilai yang akan dihasilkan
  `json.loads` dari journal format lama. Inilah dasar replay byte-identik.
- **Replay menyalin teks input sumber apa adanya** (`append(..., _stored=payload)`). Journal
  lama tetap berformat lama di hasil replay, dan isi `inputs` hasil replay identik dengan
  sumber, tanpa bergantung pada versi zlib mesin yang menjalankan replay. `_stored` hanya
  diterima bila `_replay=True` dan dekodenya cocok dengan payload yang di-replay.
- `_restore_coverage` (upgrade journal tanpa `coverage_schema`) sekarang memakai
  `decode_payload`.

Tidak ada perubahan skema, trigger, view, guard publikasi `capture_publication_pending`,
epoch writer, attestation, ataupun `StorageLimits.inspect`.

### 2.2 Sizing (`storage_limits.py`, `tick_capture.py`)

- `recommend_limits(bytes_per_poll, poll_seconds=, hours=, margin=2.0)`:
  - `journal_budget_mib = ceil((B/poll × poll × margin + WAL_ALLOWANCE 32 MiB + WRITE_RESERVE 128 MiB) / MiB)`
  - `min_free_mib = 2 × budget`, supaya replay pasca-pilot (`check_replay_space`: ruang
    kosong ≥ 2 × journal + 128 MiB) masih muat di volume yang sama walaupun journal
    berhenti tepat di batas budget.
  - `required_free_at_start_mib = min_free + 128 + budget`: ruang kosong yang harus ada
    saat collector mulai, agar pertumbuhan journal sendiri tidak memicu
    `STORAGE_FREE_SPACE`.
  - Margin minimum 1,5. Input tak hingga, NaN, atau di luar rentang ditolak.
- `measured_bytes_per_poll(path)` = (db + wal + shm) / jumlah input BATCH, dengan
  koneksi read-only. Perhitungan ini sengaja konservatif: overhead skema dan poll yang
  gagal ikut dibebankan.
- CLI offline:
  ```bash
  python -m xauusd.realtime.market_data.tick_capture sizing --from-journal <journal-demo.sqlite3> --hours 2
  python -m xauusd.realtime.market_data.tick_capture sizing --bytes-per-poll 5047 --hours 2 --margin 2
  ```

### 2.3 Alat ukur (`scripts/measure_phase_05c_r5_2_storage.py`)

Collector operasional (`collect_synthetic`, jalur `SDKWorker`) dijalankan dengan jam
virtual. Ada dua profil:
- `iqa`: tick beraturan dengan halaman 1 detik. Pada density 4 + `--legacy-encoding`
  hasilnya persis 13.895 B/poll, sama dengan angka auditor.
- `random`: jumlah tick ~ Poisson(density), offset ms acak, harga random walk dua desimal,
  spread dan flags acak, satu halaman per jendela.

`--replay` memeriksa bahwa replay menghasilkan tabel turunan yang identik.

## 3. Hasil: baseline vs sesudah (1.800 poll, poll 1 detik, SINTETIS)

| Profil | Tick/s | R5.1 B/poll | R5.1 GiB/hari | R5.2 B/poll | R5.2 GiB/hari | Faktor | Replay identik |
|---|---:|---:|---:|---:|---:|---:|:--:|
| iqa | 1 | 7.619 | 0,613 | 3.668 | 0,295 | 2,1× | ya |
| iqa | **4** | **13.895** | **1,118** | **5.047** | **0,406** | **2,8×** | ya |
| iqa | 10 | 28.995 | 2,333 | 7.416 | 0,597 | 3,9× | ya |
| iqa | 20 | 56.106 | 4,515 | 11.553 | 0,930 | 4,9× | ya |
| random | 1 | 4.235 | 0,341 | 2.064 | 0,166 | 2,1× | ya |
| random | 4 | 11.899 | 0,957 | 3.832 | 0,308 | 3,1× | ya |
| random | 10 | 25.909 | 2,085 | 7.245 | 0,583 | 3,6× | ya |
| random | 20 | 51.839 | 4,171 | 13.813 | 1,111 | 3,8× | ya |

GiB/hari = B/poll × 86.400 / 2³⁰ (diasumsikan pasar buka 24 jam, tanpa jeda akhir pekan).

Komposisi sesudah perubahan (contoh iqa 4 tick/s, total 9,08 MB): `inputs` 3,60 MB (40%),
`coverage_reads` + indeks 3,30 MB (36%), `ticks` + indeks 1,96 MB (22%). Pada random 20
tick/s (24,9 MB): `inputs` 14,2 MB (57%), `ticks` + indeks 9,8 MB (39%). Jadi pada densitas
tinggi, sisa pertumbuhan terbesar berikutnya ada di tabel turunan `ticks`, bukan di log
input.

## 4. Tabel sizing pilot 2 jam (poll 1 detik, margin 2×)

B/poll diambil dari yang **terbesar** di antara dua profil pada densitas itu.

| Tick/s | B/poll R5.2 | Proyeksi journal | `--journal-budget-mib` | `--min-free-mib` | Ruang kosong minimum saat mulai |
|---:|---:|---:|---:|---:|---:|
| 1 | 3.668 | 25,2 MiB | 211 | 422 | 761 MiB |
| 4 | 5.047 | 34,7 MiB | 230 | 460 | 818 MiB |
| 10 | 7.416 | 50,9 MiB | 262 | 524 | 914 MiB |
| 20 | 13.813 | 94,8 MiB | 350 | 700 | 1.178 MiB |

Sebagai pembanding, pada 4 tick/s format R5.1 akan butuh budget 351 MiB dan ruang awal
1.181 MiB. Budget didominasi konstanta cadangan (128 MiB tulis + 32 MiB WAL), jadi untuk
pilot 2 jam pertumbuhan journal sendiri bukan lagi faktor penentu.

**Prosedur yang disarankan untuk owner sebelum pilot:**
1. Jalankan collector demo sebentar (mis. 10–15 menit, di jam likuid) di mesin Windows
   pilot dengan budget longgar. Hentikan collector.
2. Jalankan `tick_capture sizing --from-journal <file> --hours <durasi pilot>`.
3. Pakai `journal_budget_mib` dan `min_free_mib` dari keluarannya, lalu pastikan ruang
   kosong volume ≥ `required_free_at_start_mib` sebelum mulai.

## 5. Yang TIDAK dikerjakan, dan alasannya

- **Rotasi segmen journal: tidak dibuat.** `replay_ticks` adalah fold penuh dari input
  pertama. Segmen baru akan butuh snapshot state lintas segmen yang ikut diverifikasi:
  tick di jendela overlap dan menit yang belum disegel, `coverage_intervals`
  PENDING/DEFERRED yang bisa di-recover kapan saja (dan bisa menulis `corrections` ke
  candle lama), `clock_trust`, `pilot_utc_challenges`, epoch writer, dan guard publikasi
  yang semuanya per file. Membuktikan replay lintas segmen tetap byte-identik tanpa
  melemahkan guard itu terlalu berisiko untuk siklus ini. Sebagai gantinya: kodek ringkas,
  budget fail-stop yang sudah ada, sizing di depan, dan **satu file journal per sesi pilot**
  (file baru = origin baru). Batas ukuran untuk durasi tertentu kini bisa dihitung di depan.
- **Retensi/pemangkasan `inputs` dari journal aktif: tidak dilakukan.** Ini akan merusak
  replay.
- **Representasi kolumnar** (delta `event_ms`, kolom harga): diukur sekitar 25–35% lebih
  kecil dari zlib-JSON untuk payload BATCH, tapi decoder-nya lebih kompleks dan setelah
  zlib porsi BATCH sudah bukan penyumbang terbesar. Ditunda.
- **Referensi lintas baris** (tick overlap yang menunjuk ke BATCH sebelumnya): akan
  menghilangkan redundansi 16× secara penuh, tapi membuat dekode satu baris bergantung
  pada baris lain. Ditolak demi kesederhanaan dan isolasi kerusakan per baris.
- **Mengecilkan `OVERLAP_MS` atau `RECOVERY_ATTEMPTS`:** ini parameter keselamatan, bukan
  parameter storage. Tidak disentuh.
- **Tabel turunan `ticks` / `coverage_reads`** (mis. `ticks` WITHOUT ROWID untuk
  menghilangkan duplikasi fingerprint di indeks PK, kira-kira −20% total pada 20 tick/s):
  tidak dikerjakan karena mengubah tata letak fisik state turunan dan urutan baris journal
  lama vs hasil replay. Ini kandidat tuas berikutnya kalau densitas asli ternyata tinggi.
- Tidak ada perubahan pada `StorageLimits.inspect`, `WRITE_RESERVE`, maupun pemeriksaan
  free-space/budget.

## 6. Risiko sisa

- **Kompatibilitas ke bawah (downgrade).** Kode R5.1 tidak bisa me-replay journal yang
  ditulis R5.2. BATCH ringkas akan gagal keras di `_apply` (`KeyError`/`ValueError`), jadi
  tidak diam-diam salah. Jangan mencampur versi collector/replay pada satu journal.
  Journal R5.1 tetap bisa dibaca, di-replay, dan dilanjutkan oleh R5.2 (journal campuran
  sudah dites).
- **Kodek bukan segel integritas.** Baris yang diubah lalu dikodekan ulang secara sah akan
  di-replay apa adanya, sama seperti JSON polos di R5.1. Kerusakan acak atau bit-flip
  ditolak (`JOURNAL_PAYLOAD_CORRUPT`) dan replay berhenti tanpa menerbitkan output.
- **Biaya CPU di dalam transaksi tulis.** Kompres + dekode verifikasi berjalan saat lock
  tulis dipegang (sengaja di titik yang sama dengan `encode` lama). Pada payload 20 tick/s
  (~35 KB JSON) `store_payload` memakan sekitar 2,4 ms per BATCH di Linux (rata-rata 200
  payload, sudah termasuk `encode` kanonik yang memang ada di R5.1). Belum diukur di mesin
  Windows pilot terhadap deadline foreground.
- `json_extract(payload, '$.pages')` pada BATCH/RECOVERY ringkas tidak lagi mengembalikan
  halaman. `$.failure`, `$.interval` (RECOVERY) dan `$.reason` (FAULT) tetap berfungsi.
  Tidak ada kode atau tes di repo yang membaca halaman lewat SQL.
- **Semua angka sintetis** (lihat peringatan di atas). Densitas asli, ukuran halaman MT5,
  frekuensi FAULT/RECONNECT, dan WAL di Windows bisa menggeser B/poll ke dua arah.
  Sizing harus diulang dari journal demo asli.
- `WAL_ALLOWANCE` 32 MiB adalah asumsi (autocheckpoint SQLite default ≈ 4 MiB). Pembaca
  yang memegang snapshot lama bisa membuat WAL tumbuh melebihinya. Budget fail-stop tetap
  menghitung WAL, jadi akibatnya berhenti lebih awal, bukan melampaui disk.

## 7. Verifikasi

- `tests/realtime/test_phase_05c_r5_2_storage.py` (baru, 38 tes):
  - workload collector dengan BATCH, RECOVERY sukses/gagal, FAULT dengan jendela;
  - state turunan journal ringkas byte-identik dengan journal format lama untuk input yang
    sama;
  - replay identik untuk journal ringkas, lama, dan campuran, dengan teks `inputs`
    tersalin verbatim;
  - `_restore_coverage` pada baris ringkas;
  - `json_extract` `$.failure`/`$.interval`/`$.reason` tetap sama;
  - penolakan 13 bentuk payload rusak atau kodek tak dikenal, batas ekspansi, dan replay
    yang menolak baris yang dirusak tanpa menerbitkan output;
  - tulis gagal tertutup bila roundtrip tidak cocok, tanpa perubahan checkpoint;
  - `_stored` palsu ditolak;
  - formula sizing konsisten dengan `StorageLimits`/`check_replay_space`, input invalid
    ditolak, CLI `sizing --from-journal`.
- `python3 -m pytest tests/realtime -q -k 05c`: 205 lulus, 5 skip, 4 gagal. Baseline R5.1
  adalah 167/5/4; selisihnya +38 tes baru. Keempat kegagalan sama persis dengan baseline,
  yaitu tes dashboard yang butuh `web/quantlab/dist` (belum di-build di lingkungan ini).
- `python3 -m pytest tests/ -q`: 877 lulus, 5 skip, 4 gagal (empat kegagalan lingkungan
  yang sama).
- Probe auditor R5.1 (`qa/phase_05c_r5_1_iqa/test_iqa_*.py`) dan
  `qa/phase_05c_r5/test_independent.py`: 6 gagal / 69 lulus / 1 skip, identik sebelum dan
  sesudah perubahan. Kegagalannya adalah tes berbasis path, karena berkas dijalankan dari
  luar repo, dan variasi R5 yang memang diharapkan gagal.
- CI `.github/workflows/phase-05c-r5-1.yml` **tidak diubah**. Workflow itu tidak akan lulus
  pada commit ini, dan memang tidak dirancang untuk itu: ia hanya terpicu di branch
  `codex/phase-05c-r5-1-atomic-publication`, mensyaratkan `HEAD^` = `4bd6979`, dan
  `check_phase_05c_r5_1_evidence.py identities` menolak file berubah di luar daftar
  `ALLOWED`. File baru (`tests/realtime/test_phase_05c_r5_2_storage.py`,
  `scripts/measure_phase_05c_r5_2_storage.py`, laporan ini, `storage_limits.py`) ada di
  luar daftar itu. Pemeriksaan retensi identitas (887 identitas R5 ⊆ kandidat) dan
  pemeriksaan skip (tes baru tidak ada yang skip) secara isi tetap terpenuhi. R5.2 butuh
  workflow/evidence checker sendiri.
