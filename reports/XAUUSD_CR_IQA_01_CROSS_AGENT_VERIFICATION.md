# CR-IQA-01 — verifikasi teknis lintas-agen (7 Desember 2026)

**Status independensi.** Verifikasi ini dikerjakan Claude, bukan penulis kandidat (Codex). Namun pada saat yang
sama Claude memegang engineering sementara proyek ini. Karena itu laporan ini **bukan** QA independen dan tidak
menutup CR-IQA-01 sendirian. Laporan ini berfungsi sebagai bukti reproduksi dan handoff. Penutupan butuh peninjau
yang tidak memegang engineering, atau keputusan owner yang tercatat untuk menerima verifikasi ini.

## Objek

| Item | Nilai |
|---|---|
| Kandidat riset | `ed4bcbe36c27e6f7d57ff1c0f466ed41afa8289f` (`codex/xauusd-cr-iqa-01`) |
| Baseline yang cacat | `829528b5afb49cf329c2c74c704bdc330cfb5ad0` |
| Blob 03B `xauusd/research/replay.py` | `46cbba111be7c538ef7a845c1c57a246c6251234` (cocok dengan klaim) |
| Blob M1 `xauusd/research/phase03c/execution.py` | `8541e82398ba1317e5f4de7b6bebeb7691520877` (cocok) |
| Probe QA referensi | blob `205d6563…` identik dengan `1f04100b13d0946c5969476ad4bcb4a4f45f6009` |
| Diff engine baseline→kandidat | 2 file, +24/−7 baris; diff berada di dua file eksekusi saja |

## Reproduksi (Linux, Python 3.12, lokal di container cloud)

| Langkah | Hasil | Klaim kandidat |
|---|---|---|
| `pytest tests/` di kandidat | **550 passed, 3 xfailed** | 550 + 3 xfail ✔ |
| Probe konsekutif + `test_stop_coverage.py` | **278 passed** | — |
| `--dense scripts/coordinated_delta_iqa/research` | **46 passed** (11 m 35 d) | 278 + 46 = 324 ✔ |
| Kontrol baseline: 6 probe tak berubah di `829528b` | **6/6 FAILED** | 6/6 gagal ✔ |
| Mutasi S19 (03B) dan S20 (M1) | keduanya **KILLED** oleh suite implementer dan independen | ✔ |

## Probe tambahan yang tidak ditulis penulis kandidat

`scripts/takeover_qa/test_cr_iqa_01_fuzz.py` (commit `88ab68a`): 400 skenario acak. Tiap skenario berisi rantai 1–8
bar sesudah entry, berupa open hilang/telat, bar tidak lengkap, bar terlambat tersedia, dan tumpang-tindih penutupan
pasar. OHLC diacak pada grid 0,1 sehingga sentuhan tepat di SL dan open yang menembus SL ikut muncul. Kedua engine
(M1 03C dan 15 menit 03B) dibandingkan dengan oracle yang dirumuskan dari spesifikasi DQA-R-01, bukan dari kode
kandidat:

- selama bukti kontinu, bar pertama yang menyentuh SL menghasilkan tepat satu STOP, pada `available_at` bar itu,
  di harga open (jika open sudah menembus SL) atau SL, dikurangi slippage;
- bar tanpa open tepat waktu tidak pernah memberi TARGET;
- setelah bukti putus, tidak ada fill dari bar basi, dan quote valid berikutnya menutup posisi sebagai DATA_GAP di
  harga quote itu;
- P&L M1 dan 15 menit sama.

| Checkout | Hasil |
|---|---|
| Kandidat `ed4bcbe` | **400/400 passed** (144 skenario berakhir STOP, 126 di antaranya pada rantai yang memuat ≥ 2 open tidak tepat waktu; 256 DATA_GAP) |
| Baseline `829528b` | **41/400 failed** — probe ini diskriminatif terhadap cacat CR-IQA-01 |

Catatan harness: putaran pertama gagal 73/400 dengan `events must increase by availability…`. Penyebabnya generator
saya, yang menaruh quote batas sesudah bar M1 yang terlambat tersedia. Itu urutan event yang memang ditolak engine.
Generator sudah diperbaiki dan kandidat tidak diubah.

## Tinjauan kode (ringkas)

- Kursor `stop_covered_until` dipisah dari `covered_until`. Bukti stop maju di bar yang lengkap, tepat waktu tersedia,
  dan tidak tumpang-tindih penutupan, walaupun open-nya tidak terkonfirmasi. Bukti target tetap butuh open tepat waktu.
  Ini sesuai dengan maksud DQA-R-01.
- Asumsi konservatif tetap dipertahankan: stop diperiksa sebelum target, open yang menembus SL diisi di open,
  dan TARGET dari rentang tanpa open terkonfirmasi tidak diberikan.
- Sesudah satu open tidak tepat waktu, posisi kehilangan kelayakan TARGET sampai keluar lewat DATA_GAP di quote valid
  berikutnya. Ini konservatif dan sudah terdokumentasi di kandidat. Konsekuensi terhadap distribusi hasil, yaitu lebih
  banyak exit DATA_GAP, harus terlihat di diagnostik Phase 04.

## Disposisi yang diusulkan

**CR-IQA-01: REPRODUCED AND VERIFIED (cross-agent, synthetic, Linux).** Tidak ditemukan cacat baru. Penutupan
formal menunggu peninjau independen, atau penerimaan tertulis owner atas laporan ini. Kode riset 03B/03C, termasuk
perbaikan ini, **belum ada di `main`**. Semuanya masih hidup di `codex/xauusd-cr-iqa-01` dan
`codex/xauusd-release-integration` (`c9d2540`). Integrasi ke `main` adalah gerbang tersendiri.

Phase 04 tetap **NOT AUTHORIZED**: data tick, kalender, preregistrasi RQ-01 dan otorisasi tertulis masih terbuka.
