# Phase 02B-INT-CAL · Laporan mutation testing (IQA)

Kandidat: `e9b5ffb1b9b68fd96a0e67d9f8219fa092366ba9`. Harness: [`qa/phase02b_int_cal_iqa/mutate.py`](../qa/phase02b_int_cal_iqa/mutate.py). Hasil mentah: [`mutation_results.json`](../qa/phase02b_int_cal_iqa/evidence/mutation_results.json), [`mutation_log.txt`](../qa/phase02b_int_cal_iqa/evidence/mutation_log.txt).

## Metode

Setiap mutasi diterapkan pada worktree `git worktree add --detach` baru di SHA kandidat, bukan pada checkout yang diaudit. Pada mutan itu dijalankan dua suite: suite kandidat (`tests/phase02b_int_cal`, 32 tes) dan suite IQA (234 tes, `INTCAL_CANDIDATE_ROOT` menunjuk ke mutan). Setelah setiap mutasi, worktree dihapus paksa. Mutasi M06b mengubah salinan sementara runner JavaScript IQA, bukan kandidat. Satu mutan dianggap **killed** oleh sebuah suite bila minimal satu tes gagal atau error. Lingkungan: Python 3.12.3, paket `requirements-data.txt`, Node 22.23.5.

## Hasil

| ID | Mutasi | Berkas | Suite kandidat | Suite IQA |
|---|---|---|---|---|
| M01 | Accept unknown gaps (skip missing open minutes) | `tools/phase02b_int_cal/adapter.py` | **KILLED** (2 gagal) | **KILLED** (16 gagal) |
| M02a | Accept incomplete closure evidence (hole between spans) | `tools/phase02b_int_cal/calendar.py` | **KILLED** (1 gagal) | **KILLED** (1 gagal) |
| M02b | Accept incomplete closure evidence (partition ends early) | `tools/phase02b_int_cal/calendar.py` | **SURVIVED** (0 gagal) | **KILLED** (1 gagal) |
| M03 | Accept mismatched evidence identity | `tools/phase02b_int_cal/adapter.py` | **KILLED** (1 gagal) | **KILLED** (2 gagal) |
| M04a | Accept synthetic evidence in production mode | `tools/phase02b_int_cal/calendar.py` | **KILLED** (1 gagal) | **KILLED** (1 gagal) |
| M04b | Accept self-asserted 'verified' calendar status | `tools/phase02b_int_cal/calendar.py` | **KILLED** (1 gagal) | **KILLED** (2 gagal) |
| M04c | Accept non-synthetic / non-quarantine publication | `tools/phase02b_int_cal/adapter.py` | **SURVIVED** (0 gagal) | **KILLED** (1 gagal) |
| M05a | Permit internal partial frames | `tools/phase02b_int_cal/adapter.py` | **KILLED** (4 gagal) | **KILLED** (5 gagal) |
| M05b | Emit partial candles instead of omitting them | `tools/phase02b_int_cal/adapter.py` | **KILLED** (4 gagal) | **KILLED** (13 gagal) |
| M06a | Split continuous replay into separate sessions (candidate JS probe) | `tests/phase02b_int_cal/engine_probe.mjs` | **KILLED** (3 gagal) | n/a (mutasi harness pihak lain) |
| M06b | Split continuous replay into separate sessions (IQA JS runner) | `@iqa/js_replay.mjs` | n/a (mutasi harness pihak lain) | **KILLED** (86 gagal) |
| M07 | Accept observations inside a declared closure | `tools/phase02b_int_cal/adapter.py` | **KILLED** (1 gagal) | **KILLED** (6 gagal) |
| M08 | Accept calendar published after the window start | `tools/phase02b_int_cal/adapter.py` | **KILLED** (1 gagal) | **KILLED** (2 gagal) |
| M09 | Accept DST transitions that disagree with pinned rules | `tools/phase02b_int_cal/calendar.py` | **KILLED** (2 gagal) | **KILLED** (2 gagal) |
| M10 | Accept calendar evidence hash mismatch | `tools/phase02b_int_cal/calendar.py` | **KILLED** (1 gagal) | **KILLED** (7 gagal) |
| M11 | Accept calendar source bytes mismatch | `tools/phase02b_int_cal/calendar.py` | **KILLED** (1 gagal) | **KILLED** (2 gagal) |
| M12 | Aggregation: candle open taken from first minute's close | `tools/phase02b_int_cal/adapter.py` | **KILLED** (5 gagal) | **KILLED** (7 gagal) |
| M13 | Forward-fill missing open minutes with the previous price | `tools/phase02b_int_cal/adapter.py` | **KILLED** (2 gagal) | **KILLED** (11 gagal) |
| M14 | Remove duplicate-timestamp check | `tools/phase02b_int_cal/adapter.py` | **KILLED** (1 gagal) | **KILLED** (2 gagal) |
| M15 | Look-ahead: label candles one frame early | `tools/phase02b_int_cal/adapter.py` | **KILLED** (13 gagal) | **KILLED** (190 gagal) |
| M16 | Remove timestamp ordering check | `tools/phase02b_int_cal/adapter.py` | **KILLED** (1 gagal) | **KILLED** (1 gagal) |

| Ringkasan | Suite kandidat | Suite IQA |
|---|---|---|
| Mutan yang relevan untuk suite | 20 (tanpa M06b) | 20 (tanpa M06a) |
| Killed | 18 | 20 |
| Survived | **2**: M02b, M04c | 0 |

M06a dan M06b adalah mutasi harness replay: masing-masing hanya bermakna bagi suite pemilik harness itu, sehingga ditandai n/a untuk suite lain. Keduanya mensimulasikan "replay per sesi lalu digabung" di sisi JavaScript. Sisi Python tidak dimutasi karena itu berarti mengubah kode tes, bukan safeguard.

## Mutan yang lolos dari suite kandidat

- **M02b** — partisi kalender boleh berakhir sebelum `coverage.end`. Tes kandidat `test_missing_and_expired` memendekkan span terakhir dan `coverage.end` bersamaan, jadi hanya menguji cakupan kedaluwarsa, bukan partisi yang berhenti di tengah cakupan yang dideklarasikan. Dampak langsung kecil karena `_assemble` tetap menolak jendela di luar span terakhir, tetapi kontrak "complete ordered partition" tidak terkunci tes. Dibunuh oleh `test_iqa_calendar_evidence.py::test_incomplete_partition_rejected`.
- **M04c** — publikasi INT non-sintetis atau di luar research quarantine diterima. Tidak ada tes kandidat yang membangun publikasi `synthetic=False`. Safeguard ini adalah satu-satunya hal di adapter yang mencegah data riil yang belum terkualifikasi lewat jalur INT-CAL. Dibunuh oleh `test_iqa_calendar_evidence.py::test_non_synthetic_publication_rejected`.

Keduanya masuk IQA-F08. Remediasi: tambahkan tes setara ke `tests/phase02b_int_cal`.

## Catatan kekuatan deteksi

- M02a, M04a, M16 hanya dibunuh oleh satu tes IQA dan satu tes kandidat. Deteksinya nyata tetapi tipis.
- M15 (look-ahead label) memicu kegagalan luas di kedua suite, termasuk error fixture modul di suite IQA. Itu tetap terhitung killed.
- M13 (forward-fill) dan M01 (lewati menit hilang) dibunuh oleh 11 dan 16 tes IQA, termasuk kasus menit hilang di tepi jendela dan sesudah reopen.

## Pemulihan kandidat

Setelah kampanye: `git -C <kandidat> rev-parse HEAD` = `e9b5ffb1b9b68fd96a0e67d9f8219fa092366ba9`, `git status --porcelain` kosong, `git worktree list` tidak memuat worktree mutan. Suite IQA lengkap dijalankan ulang pada kandidat asli: **234 passed**.
