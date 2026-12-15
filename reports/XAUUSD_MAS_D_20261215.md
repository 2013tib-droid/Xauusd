# MAS-D · Kesiapan riset historis XAUUSD M5/M15 (15 Des 2026)

Pelaksana: Claude Cloud, peran Quantitative Research Engineer (**penulis kode**, bukan review
independen). Lingkungan: kontainer Linux cloud, Python 3.13. Tidak ada akses MT5, laptop owner,
Google Drive, data harga historis, holdout, broker, atau order. **Tidak ada backtest historis yang
dijalankan** dan tidak ada data yang diunduh. Semua angka eksekusi di laporan ini berasal dari
fixture sintetis dan **bukan** hasil investasi.

Branch `claude/mas-d-research-20261215`, basis main `60e6bd9` (#108 MAS-A). Kode kandidat: lihat §9.

## 1. Ringkasan

| Butir | Hasil |
|---|---|
| Sel riset yang READY | **0/11.** Historical research tetap BLOCKED |
| Gate akar yang belum lulus | 24 (16 item checklist, 6 prasyarat Phase 04, mandat + kode holdout) |
| Celah arsitektur yang ditemukan | (1) tidak ada adaptor dari dataset ternormalisasi ke input walk-forward 03C; (2) dua pemeriksa gate terpisah tanpa urutan riset; (3) belum ada matriks eksekusi beku |
| Diperbaiki (sintetis) | adaptor `xauusd/riset/masukan.py`, matriks `configs/research_execution_matrix.json`, entrypoint `python -m xauusd.riset` |
| Tes baru | 54 lulus; mutasi terarah 14/14 terbunuh |
| Regresi `tests/` | 2391 passed; 4 gagal pra-ada (dashboard belum di-build, sama di main) |
| Blocker yang ditutup | **tidak ada** |
| Threshold, strategi, engine, sizing | **tidak diubah** (dipin dan dikunci validasi matriks) |

Inti temuan: setelah gate data dan otorisasi terpenuhi, penghalang engineering yang tersisa kecil dan
sudah terpetakan. Yang menentukan jadwal adalah keputusan owner dan sumber data, bukan kode.

## 2. Rekonsiliasi

Sumber yang dibaca: Master Log v1.73 (main), blocker matrix, `configs/historical_readiness.json`,
laporan Paket 2/4/8, Q25, preregistrasi USD 100 + amandemen 01, MAS-A, dan kode `xauusd/kualifikasi`,
`xauusd/research/phase03c`, `xauusd/phase04`, `xauusd/smallcap`, `xauusd/data_pipeline`. Saat mulai
tidak ada PR terbuka. Branch `codex/mas-b-integration-20261215` (#109) memakai log **v1.76**; branch
native tanpa PR memakai v1.74/v1.75. Usulan versi sesi ini **v1.77**.

Komponen yang **sudah selesai dan tidak diaudit ulang** (hanya dirujuk):

| Komponen | Bukti di repo | Status yang dipakai |
|---|---|---|
| Pencegahan lookahead backtester M15 | `reports/XAUUSD_LOOKAHEAD_AUDIT.md`, `tests/test_no_lookahead.py` | tidak ada kebocoran |
| Walk-forward 03C, embargo, purging, holdout lock | `xauusd/research/phase03c/protocol.py`, `walk_forward.py`, `tests/test_phase_03c_walk_forward.py` | IMPLEMENTED (sintetis) |
| DSR/PBO, keluarga 10 kandidat, ambang acceptance | `configs/phase_03c.v2.json` (re-freeze Phase 04) | beku |
| Biaya transaksi: spread lewat bid/ask, komisi, slippage, swap, stress 1,5×/2×/1,5×/0,5× | `xauusd/smallcap/spec.py`, `simulate.py`, preregistrasi | IMPLEMENTED (sintetis) |
| Sizing modal kecil: lot min, lot step, margin, stop-out, 12 arm, tangga modal | `xauusd/smallcap/`, Paket 4, amendemen 01 | selesai; USD 100 **tidak layak** di produk terverifikasi |
| Integritas data: zona, celah, duplikat, bar anomali, agregasi M1→M5/M15 | `xauusd/cekdata.py`, `xauusd/kualifikasi/bar.py` | alat siap; data NOT QUALIFIED |
| Kontrak dataset, manifest provenance, karantina | `xauusd/kualifikasi/manifest.py` (`PROVENANCE_WAJIB`), `kalender.py` (karantina), `data_pipeline` | alat siap; Q25 review ulang OPEN |
| Pemisahan validasi/holdout | `xauusd/kualifikasi/pisah.py` | alat siap; eksekusi butuh mandat (D-01) |
| Jembatan 03C → simulator USD 100 | `xauusd/phase04/` | IMPLEMENTED — AWAITING VALIDATION |

## 3. Blocker yang masih menghalangi (keluaran `python -m xauusd.riset matriks`, 15 Des)

Gate akar, diurutkan menurut jumlah sel yang ditahan (transitif). Status dari checklist dan
`python -m xauusd.phase04 kesiapan` pada main.

| Gate | Sel tertahan | Status sekarang | Pemilik tindakan |
|---|---|---|---|
| K:B18-M1 | 9 | REPORTED (perlu reproduksi independen 4/4 FOMC/NFP) | IQA |
| K:B18-M15 | 9 | PENDING (D-TZ tertulis untuk `335d2db9…`) | owner |
| K:B19-2021 | 9 | PENDING (pembanding OHLC independen; protokol menunggu persetujuan) | owner + kustodian |
| K:B3 | 9 | NOT_QUALIFIED (kalender point-in-time 83 bulan) | owner + engineering + IQA |
| K:D-02 | 9 | PENDING (normalisasi pada partisi berizin) | engineering + IQA |
| K:L5 | 9 | BLOCKED (izin diagnostik, penundaan Paket 8 C) | owner |
| K:PROV | 9 | NOT_QUALIFIED (lisensi, hak simpan, reviewer) | owner + engineering |
| P:P6 | 9 | BLOCKED by design (gerbang kode 03C) | engineering, sesudah otorisasi |
| K:M15-DEV | 8 | REPORTED | kustodian (dihasilkan R0-M15) |
| K:M5 | 8 | NOT_QUALIFIED (tidak ada ekspor M5; agregasi dari M1 qualified) | owner + engineering |
| K:B2 | 7 | BLOCKED (tick bid/ask Jan 2020–Nov 2026 berizin) | owner, lalu IQA |
| K:B17 | 7 | PENDING (jawaban tertulis XM: komisi/slippage) | owner |
| K:B18-2023 | 7 | PENDING | owner |
| K:B5 | 7 | BLOCKED (otorisasi Phase 04 + re-freeze) | owner |
| K:D-01 | 7 | PENDING (pemisahan fisik validasi/holdout) | owner (mandat) + Claude Laptop |
| K:XSRC | 7 | NOT_QUALIFIED (sumber independen kedua) | owner + IQA |
| P:P1 | 7 | BLOCKED (berkas otorisasi tidak ada) | owner |
| P:P2 | 7 | BLOCKED (manifest data tick tidak ada) | owner + IQA |
| P:P3 | 7 | BLOCKED (manifest kalender tidak ada) | owner + IQA |
| P:P4 | 7 | BLOCKED (peta skip belum disetujui, D-B16-2) | owner |
| P:P5 | 7 | BLOCKED (spec broker tidak qualified) | owner |
| K:B19-2026, H:MANDAT, C:HOLDOUT | 1 | BLOCKED (holdout) | owner (mandat) + perubahan kode terpisah |

16 dari 16 item checklist belum VERIFIED. Hanya P7 (holdout terkunci) yang PASS.

## 4. Pemeriksaan tugas 3–7 (yang baru diperiksa sesi ini)

**Ingestion → walk-forward (tugas 3, 6).** `data_pipeline` menghasilkan tabel `TICK` dan `CANDLE`
(UTC, Decimal 8 digit, flag kualitas, `is_complete`). Walk-forward 03C hanya menerima
`Input(Candle|Quote, outcome_end)`. **Tidak ada kode yang menghubungkan keduanya**: satu-satunya
pembuat `Input` adalah generator sintetis. Artinya, begitu data qualified, R1/R2 tetap tidak bisa
dimulai tanpa menulis jalur input baru, yaitu titik paling rawan lookahead dan kontaminasi holdout.
Diperbaiki di §5.1.

**Kontrak, manifest, karantina (tugas 4).** Kontrak dan manifest provenance ada di
`kualifikasi/manifest.py` dan `phase04.check_manifest` (berkas terikat SHA-256). Yang kurang adalah
pengikat antara artefak riset per tahap dan matriks yang dipakai. Diperbaiki di §5.2 (manifest sel
wajib `matriks_sha256`; artefak SYNTHETIC ditolak; `digest_masukan` untuk input).

**Lookahead, leakage, holdout, overfitting (tugas 5).** Mekanisme sudah ada: `partition` dengan
embargo dan purging `outcome_end`, `HOLDOUT_START` 2025-01-01, `qualification_gate`, keluarga 10
kandidat untuk DSR/PBO. Celahnya ada di luar kode 03C: belum ada daftar tahap riset beku, sehingga
penambahan kandidat, arm, atau anak tangga modal pasca-hasil tidak terdeteksi otomatis. Matriks di §5.2
mengunci hal ini. Adaptor menolak (bukan menyaring) baris holdout.

**Sizing USD 100 (tugas 7).** Sudah diselesaikan Paket 4 dan tidak diulang. Gladi sintetis sesi ini
konsisten dengan temuan itu: dengan spec ilustratif standar (1 oz minimum), arm 1% pada USD 100
melewatkan 12/12 peluang sintetis karena MIN_LOT. Pada USD 250/500 6/12, USD 1.000 2/12, dan USD 2.000
0/12. Angka ini mekanika aritmetika lot, bukan performa.

## 5. Implementasi

### 5.1 Adaptor input `xauusd/riset/masukan.py`

`ke_input(lilin, tick, tf, jendela=None)` mengubah baris skema `CANDLE`/`TICK` menjadi `Input`
terurut kausal. Aturannya: stempel wajib UTC eksplisit; harga positif berhingga; bid ≤ ask; OHLC
konsisten; sisi ask wajib; `complete=False` bila `is_complete` bukan `True` atau ada flag
`calendar_unverified`/`partial_candle`/`partial_cutoff`; tick dengan stempel sama diurutkan menurut
`source_sequence`; identitas ganda ditolak; baris ≥ 2025-01-01 memicu `Blocked("FINAL_HOLDOUT_LOCKED")`;
`outcome_end` = waktu tersedia. `digest_masukan` memberi SHA-256 kanonik input. Paritas: input sintetis
yang diserialisasi ke skema pipeline dan dibaca ulang identik dengan aslinya (M5/M15 × tick/M1 × dua
skenario), dan replay 03C menghasilkan trade serta event yang sama.

### 5.2 Matriks beku `configs/research_execution_matrix.json` + `xauusd/riset/matriks.py`

11 sel: R0 (integritas M5/M15), R1 (diagnostik development M5/M15), R2 (walk-forward keluarga),
R3 (lima anak tangga modal × 12 arm × 6 stress), R4 (holdout sekali jalan). Validasi menolak: pin
SHA-256 `phase_03c.v2.json`/`phase_03b.v1.json` berubah; keluarga ≠ `selection.family_size`; skor
seleksi bukan expectancy; target win rate dijadikan kriteria seleksi atau diubah dari 0,6; risiko,
kebijakan, stress, seed, blok, jalur, atau tangga modal berbeda dari preregistrasi; anak tangga
dihapus; sel holdout tanpa `H:MANDAT`/`C:HOLDOUT`/`A:R2`; sel backtest tanpa P6; rujukan artefak
maju; id ganda; NaN. Gate dievaluasi dengan memanggil pemeriksa yang sudah ada (checklist kualifikasi
dan `phase04.readiness`), tidak disalin.

### 5.3 Entrypoint `python -m xauusd.riset`

`matriks` (status + gate akar transitif, exit 3 bila ada BLOCKED), `jalankan --sel` (preflight;
BLOCKED exit 3; READY hanya menulis `pra_jalan.json`, tidak menjalankan backtest), `sintetis` (gladi
R2→R3 M5+M15 untuk lima anak tangga, manifest reproduksi berisi SHA matriks, pin, `git_head`, versi
Python/NumPy, seed, digest unit dan laporan). Runbook: [`docs/HISTORICAL_RESEARCH_RUNBOOK.md`](../docs/HISTORICAL_RESEARCH_RUNBOOK.md).

Fail-closed dibuktikan tes: walaupun seluruh checklist dibuat VERIFIED, semua sel selain R0 tetap
BLOCKED karena P6, dan R4 karena `C:HOLDOUT`.

## 6. Research readiness matrix

| Area | Siap pakai? | Bukti | Sisa |
|---|---|---|---|
| Ingestion + normalisasi (tick/M1 → CANDLE) | Alat ya | `data_pipeline` | D-02 pada partisi berizin, IQA |
| Zona waktu | Alat ya | `cekdata`, `kualifikasi/waktu.py` | D-TZ per SHA (B18-*) |
| Missing/duplicate/anomali candle | Alat ya | `kualifikasi/bar.py`, `cekdata` | dijalankan di R0 setelah D-TZ |
| Provenance + kontrak dataset | Alat ya | `PROVENANCE_WAJIB`, `check_manifest` | lisensi, hak simpan, reviewer (PROV) |
| Karantina | Ya | `kalender.py`, `data_pipeline` | — |
| Input walk-forward dari data nyata | **Ya (baru)** | `riset/masukan.py` + paritas | uji pada Parquet nyata di R1 |
| Lookahead / leakage / embargo | Ya | 03C protocol, audit lookahead | — |
| Holdout contamination | Ya | `HOLDOUT_START`, adaptor menolak, R4 terkunci | mandat owner |
| Overfitting (keluarga, DSR/PBO, pin ambang) | **Ya (diperkuat)** | phase_03c.v2 + validasi matriks | — |
| Walk-forward + OOS | Ya (sintetis) | `walk_forward.py` | P6 + dispatch runner |
| Biaya transaksi + stress | Ya (sintetis) | `smallcap/spec.py` | spec qualified (B17/P5) |
| Sizing USD 100 + tangga modal | Ya | Paket 4, amendemen 01 | produk ≤ 0,01 oz belum terbukti |
| Urutan + entrypoint fail-closed | **Ya (baru)** | `python -m xauusd.riset` | — |
| Reproducibility manifest | **Ya (baru)** | manifest gladi + `digest_masukan` | runner sel menulis manifest SELESAI |

## 7. Verifikasi (sintetis, Linux)

| Perintah | Hasil |
|---|---|
| `python3 -m pytest tests/test_riset_matriks.py tests/test_riset_masukan.py -q` | 54 passed |
| Mutasi terarah (14 mutan: batas holdout, ask<bid, flag lengkap, jendela, urutan tick, pin, VERIFIED, artefak SYNTHETIC, P6, target win rate, status READY, propagasi akar, exit code) | 14/14 terbunuh |
| `python3 -m pytest tests/ -q` (Python 3.13, deps `requirements*.txt` + realtime) | 2391 passed, 5 skipped, 4 xfailed, **4 failed**. Keempatnya tes API dashboard (`test_dashboard_api_opt_in_and_execution_isolation` ×3, `test_batch_db_cannot_feed_dashboard_or_execution_api`) dengan `RuntimeError: Directory 'web/quantlab/dist' does not exist`. Kegagalan yang sama terulang pada `origin/main` `60e6bd9` tanpa perubahan sesi ini, jadi ini lingkungan (dashboard belum di-build), bukan regresi |
| `python3 -m xauusd.riset matriks` | 0/11 READY, exit 3 |
| `python3 -m xauusd.riset sintetis --out … --jalur 50` dua kali | `timeframe` manifest identik (digest unit M5 `11c10d07…`, M15 `4b7c2aae…`) |

Fixture sintetis 03C menutup semua posisi lewat `DATA_GAP` (censored), sehingga gladi R3 hanya
membuktikan mekanika rantai, bukan statistik.

## 8. Estimasi menuju historical backtest

Berdasarkan bukti di repo, bukan perkiraan performa.

**Engineering yang tersisa sesudah gate lulus** (semua kecil karena arsitektur sudah lengkap):

1. Perubahan kode P6: buka `qualification_gate` untuk sumber historis yang terikat manifest
   qualified, plus dispatch `jalankan` untuk R1/R2 memakai `masukan.baca_parquet` → `run_fold` dan
   menulis manifest SELESAI. Sekitar satu sesi engineering ditambah satu review independen. Baru boleh
   dibuat sesudah P1 (otorisasi).
2. Runner R2 → unit OOS beku untuk R3. Jembatan dan simulator sudah ada, tinggal pengikatan manifest.
   Masuk butir 1.
3. Komputasi bukan penghalang. Simulator mengukur sekitar 0,005 detik per jalur bootstrap untuk 300
   unit di seluruh 12 arm × 6 stress, jadi 10.000 jalur ≈ 1 menit per anak tangga pada ukuran itu.

**Jalur kritis non-engineering** (sudah tercatat sejak Paket 2/Q10; tidak ada yang berubah hari ini):

- **B2 tick bid/ask 83 bulan** adalah penghalang terberat. Status BLOCKED, tanpa sumber berizin yang
  dipilih (HDR2). Tanpa B2, R2 tidak bisa jalan karena eksekusi protokol memakai resolusi tick.
- B3 kalender, XSRC sumber independen, PROV lisensi, dan B17 jawaban XM bergantung pada pihak luar
  atau keputusan owner.
- R0 dan R1 bisa dimulai lebih dulu bila owner memberi D-TZ, L5, dan kebijakan B19-2021. Itu memberi
  bukti integritas dan diagnostik development tanpa menunggu B2. R1 tetap butuh perubahan P6.

Jadi estimasi waktu ditentukan oleh keputusan owner dan akuisisi data. Dari sisi kode, R0 bisa jalan
begitu D-TZ tercatat VERIFIED (keputusan owner + verifikator independen), dan R1/R2 sekitar satu siklus sesi + review setelah otorisasi. Tanggal kalender
tidak bisa diestimasi jujur selama sumber B2 belum dipilih.

## 9. Commit dan residual risk

Kode kandidat: `326e34268786bd33af26a26f63a1e4ff8f022250` (`326e342`). Berkas baru: `xauusd/riset/{__init__,__main__,cli,matriks,masukan,sintetis}.py`,
`configs/research_execution_matrix.json`, `tests/test_riset_{matriks,masukan}.py`,
`docs/HISTORICAL_RESEARCH_RUNBOOK.md`, laporan ini. Tidak ada berkas yang sudah ada diubah.

Residual risk:

- Penulis = pelaksana. Perlu review independen.
- Adaptor diuji pada bentuk baris skema pipeline yang diserialisasi dari fixture sintetis, belum pada
  Parquet nyata. Perilaku tz pyarrow dicek lewat aturan "UTC eksplisit", belum pada berkas asli.
- Matriks adalah **usulan beku**. Isinya (khususnya gate per sel) perlu persetujuan owner sebelum
  menjadi acuan.
- `xauusd/riset/` sengaja di luar `xauusd/research/`, supaya digest `source_tree` registry
  walk-forward dan baseline CI yang dibekukan tidak berubah.

## 10. Blok siap pakai untuk Codex

Sesi ini **tidak** mengubah `XAUUSD_MASTER_PROJECT_LOG.md`, `web/progres.html` atau blocker matrix,
mengikuti pola MAS-A atas permintaan user agar Codex yang memasukkannya. Ini menyimpang dari aturan
CLAUDE.md "catatan proyek ikut di PR yang sama". Nomor usulan **v1.77**: main v1.73, native v1.74/v1.75,
MAS-A mengusulkan v1.76, dan #109 MAS-B memakai v1.76. Periksa ulang PR terbuka sebelum memakai nomor.

### 10.1 Master Log §2 (paragraf baru, paling atas)

> **MAS-D-20261215 · v1.77 · kesiapan riset historis.** Branch `claude/mas-d-research-20261215`, basis
> main `60e6bd9` (#108); kode kandidat `326e34268786bd33af26a26f63a1e4ff8f022250` (`326e342`). Temuan: tidak ada jalur dari dataset ternormalisasi
> (`data_pipeline` TICK/CANDLE) ke input walk-forward 03C, dan tidak ada matriks tahap riset beku.
> Ditambahkan adaptor `xauusd/riset/masukan.py` (UTC eksplisit, bid ≤ ask, holdout ditolak
> `FINAL_HOLDOUT_LOCKED`, paritas dengan input sintetis dan replay 03C), matriks
> `configs/research_execution_matrix.json` (11 sel R0–R4; pin SHA phase_03c.v2/phase_03b.v1; keluarga =
> family_size; win rate bukan kriteria seleksi; 12 arm, 6 stress, tangga 100→2.000 dikunci), dan entrypoint
> `python -m xauusd.riset {matriks,jalankan,sintetis}` yang fail-closed. Hasil: **0/11 sel READY**, 24 gate
> akar; walaupun checklist penuh VERIFIED, P6 dan kode holdout tetap menahan. 54 tes baru lulus, mutasi
> 14/14. Sintetis saja, tanpa data, backtest historis, atau perubahan threshold/engine/sizing. Tidak ada
> blocker ditutup. [Laporan](reports/XAUUSD_MAS_D_20261215.md) · [Runbook](docs/HISTORICAL_RESEARCH_RUNBOOK.md)

### 10.2 Master Log §5 (next actions, butir baru)

> **v1.77 (MAS-D)** Owner: tinjau dan setujui `configs/research_execution_matrix.json` (gate per sel).
> D-TZ tertulis untuk `335d2db9…` membuka R0-M15 tanpa menunggu B2. Reviewer independen: review
> `xauusd/riset/`, terutama aturan holdout dan paritas adaptor. Engineering, hanya sesudah P1: perubahan
> kode P6 + dispatch R1/R2 lewat `masukan.baca_parquet`.

### 10.3 Riwayat versi

`| 1.77 | 2026-12-15 | MAS-D: adaptor input historis → walk-forward, matriks eksekusi riset beku (11 sel), entrypoint fail-closed python -m xauusd.riset; 0/11 READY; sintetis, review independen pending; tidak ada blocker ditutup. |`

### 10.4 Blocker matrix (baris baru di bawah Q25)

> | MAS-D | Entrypoint + matriks riset historis | **IMPLEMENTED (synthetic) / PENDING INDEPENDENT REVIEW + OWNER APPROVAL MATRIKS (v1.77).** 0/11 sel READY; gate akar teratas: B18-M1/M15, B19-2021, B3, D-02, L5, PROV, P6 (masing-masing 9 sel). [Laporan](XAUUSD_MAS_D_20261215.md) |

### 10.5 `web/progres.html` (paragraf ringkasan baru, paling atas)

```html
<p class="hint"><strong>15 Des · v1.77 · MAS-D — siap riset historis begitu data lolos.</strong> Sekarang ada satu perintah, <code>python -m xauusd.riset matriks</code>, yang menunjukkan tahap riset mana yang sudah boleh jalan dan apa yang menghalangi sisanya. Hasil hari ini: 0 dari 11 tahap siap. Penghalang terbesar tetap data tick 2020–2026 yang berizin, kalender berita, keputusan zona waktu, dan izin backtest. Sesi ini juga menambah jembatan yang tadinya tidak ada, dari data yang sudah dibersihkan ke mesin walk-forward. Jembatan itu menolak data holdout (2025 ke atas) dan diuji sama persis dengan data sintetis. Ambang lolos, strategi dan sizing tidak diubah. Semua diuji di cloud dengan data sintetis, belum direview sesi lain, dan bukan hasil trading. <a href="https://github.com/2013tib-droid/Xauusd/blob/claude/mas-d-research-20261215/reports/XAUUSD_MAS_D_20261215.md">Laporan</a></p>
```

Ganti juga versi di catatan "Batas halaman ini" menjadi versi yang dipakai.
