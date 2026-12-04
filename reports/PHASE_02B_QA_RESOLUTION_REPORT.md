# Phase 02B · Independent QA Resolution

| Identitas | Nilai |
|---|---|
| Candidate lama | `46444ee36e05b630dedeea3fc158b972adfa3fe9` |
| Handoff awal dengan manifest pilot | `370fb58caba9cf6f01c60d85545bca2813fe4749` |
| Candidate revisi kode dan tes | `6410c619bb7219bf0172dfec108078dfc139a9c1` |
| PR dan branch | [Draft PR #7](https://github.com/2013tib-droid/Xauusd/pull/7) · `codex/phase-02b-historical-data` |
| CI candidate revisi | [GitHub Actions 46775618574](https://github.com/2013tib-droid/Xauusd/actions/runs/46775618574) |
| Pipeline implementation | **REVISION REQUIRED** sampai kualifikasi kritis selesai. Revisi kode lulus regresi lokal dan CI |
| Historical dataset acceptance | **NOT VERIFIED** |
| Merge recommendation dan research readiness | **HOLD** · **NOT READY** |

## Resolusi per temuan

| Finding | Bukti dan hasil |
|---|---|
| QA-02B-01 · CRITICAL | **OPEN.** Halaman dan iframe resmi berhasil dimuat, tetapi widget tetap menampilkan pesan unavailable sesudah reload. Validasi scaling, decoder BI5 terhadap tick nyata, timestamp, dan cakupan Dukascopy tertahan. HistData dievaluasi sebagai alternatif dengan kalender dan hak penggunaan yang masih terbuka. Dukascopy tetap primer. [Bukti sumber](PHASE_02B_SOURCE_REQUALIFICATION_REPORT.md) |
| QA-02B-02 · CRITICAL | **OPEN.** Dokumen resmi mendukung aturan sesi reguler dan DST Dukascopy. Bukti kalender per-feed tidak cukup untuk acceptance. Untuk pilot dan sebulan penuh HistData, observasi dapat dihitung dan missing ratio tetap null. Absennya quote tidak dipakai menetapkan closure. [Bukti kalender](PHASE_02B_SOURCE_REQUALIFICATION_REPORT.md) |
| QA-02B-03 · HIGH | **FIXED, siap Delta QA.** Kandidat lama menulis CSV accepted untuk `NOT VERIFIED`, `REJECTED`, dan `PARTIALLY ACCEPTED`. Gerbang revisi membutuhkan verdict `ACCEPTED`, laporan untuk rilis yang sama, dan candle lengkap yang tersedia saat cutoff. Diagnostic export perlu operasi eksplisit, berupa JSONL dengan nama dan metadata berbeda. |
| QA-02B-04 · HIGH | **FIXED pada ekspor dan preflight pipeline, siap Delta QA.** Uji Python mereproduksi perubahan EMA, eksekusi, SL/TP, holding period, dan perilaku pengurutan loader. Ekspor accepted menolak interval aktif yang hilang dan jadwal yang belum terverifikasi, bahkan jika agregat M1 di bawah toleransi. Closure terverifikasi dan boundary cutoff ditandai secara berbeda. `preflight-export` memeriksa checksum, identitas, verdict, urutan dan klasifikasi gap. CSV generik dapat dimuat langsung oleh loader lama. Operator perlu menjalankan preflight saat memakai keluaran pipeline. |
| QA-02B-05 · MEDIUM | **VERIFIED lokal untuk lima pilot HistData.** Dua clean rebuild selesai, dengan checksum mentah, rekonsiliasi record, isi kanonis, dan urutan candle yang cocok. Lihat hasil, ruang lingkup, checksum, perbandingan isi, dan instruksi reproduksi di [laporan replay](PHASE_02B_REPLAY_VERIFICATION_REPORT.md). |
| QA-02B-06 · MEDIUM | **FIXED, siap Delta QA.** Kalender cocok persis pada provider, instrumen, dan `feed_id` MT5 yang mewakili broker/server. Kandidat lama mewarisi closure asing dari server, broker, atau instrumen lain. Revisi mengembalikan `unknown_missing_data` pada ketiganya. Entri yang berlaku dengan scope ambigu ditolak. |

Eksekusi Phase 02A tetap memakai perilaku yang direproduksi. Perubahan hanya
pada pipeline, pemeriksaan sebelum memakai CSV pipeline, dan tes. Gap tidak
diisi. Kriteria penerimaan coverage bulanan tetap 0,5%.

## File berubah

Delta kode dari SHA handoff awal ke candidate revisi:

```text
.gitignore
docs/DATA_PIPELINE_RUNBOOK.md
scripts/replay_historical_pilot.py
tests/data_pipeline/test_pipeline.py
tests/data_pipeline/test_qa_resolution.py
xauusd/data_pipeline/calendar.py
xauusd/data_pipeline/cli.py
xauusd/data_pipeline/export.py
xauusd/data_pipeline/ingest.py
```

Delta evidence sesudah candidate revisi:

```text
reports/PHASE_02B_QA_RESOLUTION_REPORT.md
reports/PHASE_02B_DELTA_TEST_REPORT.md
reports/PHASE_02B_SOURCE_REQUALIFICATION_REPORT.md
reports/PHASE_02B_REPLAY_VERIFICATION_REPORT.md
```

Verifikasi versi dan output pengujian tersedia di [delta test report](PHASE_02B_DELTA_TEST_REPORT.md).
Reviewer independen dapat memakai SHA kandidat untuk tes dan head PR untuk
keempat laporan. PR #7 tetap draft dengan rekomendasi **HOLD**.
