# Phase 03C Engineering Freeze

| Referensi | SHA |
| --- | --- |
| Baseline engineering yang disetujui | `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120` |
| Commit bukti IQA R1 | `dfd230c56f276f0e1d335758caa75c49feedd6f5` |
| SHA-256 parameter strategi v1 | `6779bd7d4fefd41ed345f353bce7e1ab512c00783c73e7515e2435714eac6ad2` |

Branch `codex/phase-05a-realtime-infrastructure` berawal dari baseline engineering. Commit IQA R1 merupakan keturunannya dan hanya menambah laporan dan artefak bukti di `reports/`. Ruang lingkup persetujuan baseline adalah engineering dengan fixture sintetis.

## Path yang dilindungi

Seluruh file yang dilacak pada baseline dilindungi. Pemeriksaan CI membatasi diff ke file tambahan dalam daftar Phase 05A dan menolak perubahan, penghapusan, atau pemindahan file baseline. Peta area yang dilindungi:

| Area | Path baseline |
| --- | --- |
| S01–S05, feature engine, risk, replay, registry dan split | `xauusd/research/**`, `configs/phase_03b.v1.json`, `configs/phase_03c.v1.json`, `schemas/phase_03b_signal.v1.schema.json`, `schemas/phase_03c_walk_forward_manifest.v1.schema.json` |
| Gates Phase 02B dan larangan commit dataset | `xauusd/data_pipeline/**`, `configs/historical_data.yaml`, `data/**`, `scripts/**`, `tests/data_pipeline/**`, `.github/workflows/phase-02b*.yml`, `.gitignore` |
| Implementasi legacy dan parity | Seluruh file baseline di `xauusd/**`, `web/**`, `tests/**` dan `.github/workflows/**` |
| Konfigurasi, pedoman, dokumentasi dan bukti baseline | Seluruh file baseline di `configs/**`, `schemas/**`, `docs/**`, `reports/**`, `news/**`, `journal/**`, `.claude/**`, `CLAUDE.md`, `README.md` dan `requirements*.txt` |

Baseline mencakup kriteria Phase 02B untuk provenance dan izin penggunaan, cakupan, normalisasi waktu, kalender, gap, kualitas, konsistensi resampling, dan persyaratan bukti sumber. Realtime membawa status `NOT_QUALIFIED` dan tidak memiliki jalur untuk mengaktifkan kualifikasi historis. Lock pada final holdout tetap aktif dari 2025-01-01 UTC sesuai protokol penelitian. Tanggal pada fixture dihasilkan oleh kode dan tidak berasal dari dataset holdout.

```bash
python scripts/check_phase_05a_freeze.py
python scripts/check_dataset_commit.py
git diff --stat 4d0b52b1ef15fcc23638f6d2339f77d75a3d2120 HEAD
```

[Bukti IQA R1](https://github.com/2013tib-droid/Xauusd/blob/dfd230c56f276f0e1d335758caa75c49feedd6f5/reports/PHASE_03C_IQA_R1_RESOLUTION_REPORT.md) · [Kualifikasi sumber](DATA_SOURCE_QUALIFICATION.md) · [Protokol validasi](PHASE_03C_VALIDATION_PROTOCOL.md)
