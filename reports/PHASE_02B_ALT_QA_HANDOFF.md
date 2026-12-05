# Phase 02B-ALT · Handoff untuk review GPT

**NO QUALIFIED PROVIDER.** Project XAUUSD ALT berhenti pada qualification, dengan delapan jendela yang dipraspesifikasi. Pilot pasar baru terhalang akses atau izin. Data HistData berasal dari Phase 02B-SQ untuk pembandingan. [Matriks](PHASE_02B_ALT_PROVIDER_MATRIX.md) · [Rekomendasi](PHASE_02B_ALT_RECOMMENDATION_REPORT.md) · [Pilot](PHASE_02B_ALT_PILOT_QUALITY_REPORT.md)

| Referensi | Nilai |
|---|---|
| Branch ALT | `codex/phase-02b-alt-source-qualification` |
| Baseline / reference report SHA | `f8198a93ab22b2105479dba2d63d60d597cd3c49` |
| Runtime reference candidate, ancestor baseline | `6410c619bb7219bf0172dfec108078dfc139a9c1` |
| ALT probe candidate SHA | `dfa8bb9201294e2cb73a289f10e2bdd167c71fa1` |
| ALT report SHA | Commit yang menambahkan file handoff ini. `git log -1 --format=%H -- reports/PHASE_02B_ALT_QA_HANDOFF.md` |
| GitHub Actions | Tidak ada workflow run untuk ALT. Verifikasi dilakukan secara lokal. |

## Verifikasi

- Probe Python lulus tes sintetis untuk batas interval eksklusif, output M1 dan tick, spread invalid/negatif, OHLC invalid, gap teramati ≥5 menit, empty/out-of-window dan SHA-256 deterministik. Runtime XM berstatus BLOCKED. [Panduan MT5](../docs/MT5_LOCAL_DATA_PROBE_RUNBOOK.md)
- JForex berhasil dikompilasi ke Java 17 menggunakan Eclipse ECJ 3.39.0 dan JForex API 2.13.99 resmi (SHA-256 SDK `bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2`). Runtime JForex berstatus BLOCKED. [Panduan JForex](../docs/JFOREX_LOCAL_DATA_PROBE_RUNBOOK.md) · [SDK resmi](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar)
- Regresi lokal lulus 161 tes Python, 68 tes JavaScript dan paritas 9 kasus (420 trade dan 30.000 bar). Suite Python melaporkan 127 warning deprecation Pandas.
- Verifikasi bukti terstruktur meliputi kesesuaian matriks/status pilot dan coverage, semua denominator aktif belum diketahui, bobot serta batas kategori, dan hitung ulang subtotal biaya serta konversi IDR. File hash prereg berasal dari serialisasi compact JSON untuk tiga field awal inventory dengan UTF-8 dan newline.
- `scripts/check_dataset_commit.py` diperbarui untuk mengizinkan tiga CSV ringkasan ALT melalui daftar path eksplisit. CSV tersebut memuat metrik coverage, score dan biaya. Revisi ini hanya menyentuh pemeriksa file yang dilacak Git.

## Syarat untuk menerima data

1. Verifikasi scope lisensi berdasarkan entitas dan sumber. Ambil metadata dari XM dan JForex hanya melalui akses yang sesuai. FXCM memerlukan sampel berizin atau account probe. S3 memerlukan persetujuan biaya sebelum listing/GET. [Hak penggunaan](PHASE_02B_ALT_LICENSE_REPORT.md)
2. Uji jendela yang telah dipraspesifikasi, minimal satu bulan penuh, dan jam sesi bertanggal. Simpan data privat, SHA-256, revisi dan provenance sebelum derivasi.
3. Review QA-SQ-02/03 pada raw dan revalidasi setelah kandidat SQ-R disetujui. Audit atribusi konflik, urutan, spread dan coverage dengan kalender feed sendiri.
4. Bandingkan dua feed independen pada basis bid yang kompatibel. Tahan acceptance, full backfill, merge dan Phase 02C sampai review GPT dan keputusan pengguna.

## Exact changed files

```text
docs/JFOREX_LOCAL_DATA_PROBE_RUNBOOK.md
docs/MT5_LOCAL_DATA_PROBE_RUNBOOK.md
reports/PHASE_02B_ALT_COST_REPORT.md
reports/PHASE_02B_ALT_DUKASCOPY_REPORT.md
reports/PHASE_02B_ALT_LICENSE_REPORT.md
reports/PHASE_02B_ALT_OTHER_PROVIDERS_REPORT.md
reports/PHASE_02B_ALT_PILOT_QUALITY_REPORT.md
reports/PHASE_02B_ALT_PROVIDER_MATRIX.md
reports/PHASE_02B_ALT_QA_HANDOFF.md
reports/PHASE_02B_ALT_RECOMMENDATION_REPORT.md
reports/PHASE_02B_ALT_XM_MT5_REPORT.md
reports/phase_02b_alt/cost_estimate.csv
reports/phase_02b_alt/coverage.csv
reports/phase_02b_alt/pilot_inventory.json
reports/phase_02b_alt/provider_matrix.json
reports/phase_02b_alt/provider_scoring.csv
reports/phase_02b_alt/source_evidence.json
scripts/JForexHistoryProbe.java
scripts/check_dataset_commit.py
scripts/probe_mt5_history.py
```
