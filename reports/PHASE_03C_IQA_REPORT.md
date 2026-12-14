# Phase 03C-IQA — Final Research Infrastructure QA

Audit independen XAUUSD QuantLab, 3 Desember 2026 (Asia/Jakarta). Seluruh eksekusi memakai fixture sintetis atau in-memory. Tidak ada akses data holdout, backtest historis, optimasi parameter, atau merge.

| Keputusan | Verdict |
|---|---|
| ORIGINAL CANDIDATE | **FAIL** |
| REVISED EXECUTION ENGINEERING | **PASS** untuk kontrak replay tick dan M1 yang diaudit |
| REVISED PORTFOLIO ENGINEERING | **PASS** untuk actor in-memory, satu posisi XAUUSD |
| REVISED RESEARCH EVALUATION | **FAIL** untuk freeze karena integrasi akun test baru dan registry kandidat belum ditegakkan oleh walk-forward runner |
| HISTORICAL VALIDATION | **BLOCKED** |
| STRATEGY QUALIFICATION | **NO QUALIFIED STRATEGY** |
| PROFITABILITY | **NOT VERIFIED** |

## Identitas dan provenance

| Bukti | Identitas |
|---|---|
| Baseline yang disetujui | `e30c5b858e33864d0147e0abd68bfdbbdf36a53d` |
| Kandidat original | `a7c1fc92eabdd925cb9bd12310fe75ad92d3f7ae` |
| Revisi engineering | `529cbda3bad1b8c01f9c6e1821684097de294d2c` |
| Branch | `codex/phase-03c-iqa` |
| GitHub Actions original | [Run 47011517035](https://github.com/2013tib-droid/Xauusd/actions/runs/47011517035) |
| GitHub Actions revisi | [Run 47016516040](https://github.com/2013tib-droid/Xauusd/actions/runs/47016516040) |

## Ringkasan audit

| Area | Hasil |
|---|---|
| A. Qualification dan holdout | Kandidat original menerbitkan `QUALIFIED` dari angka buatan tanpa lineage maupun OOS. Revisi memisahkan perbandingan angka dan keputusan formal. Gate formal tertutup. Sumber non-sintetis, fold di luar delapan default, dan perpindahan batas awal holdout ditolak. |
| B. Execution | Perbaikan memastikan quote pembuka M1 yang konflik dan sequence malformed tidak mengubah state. Oracle first-touch, biaya, expiry, coverage, timeout, dan prefix replay lulus pada fixture yang diuji. |
| C. Portfolio | Perbaikan presisi membuat cap dan loss lock membandingkan angka finansial tepat pada representasi desimal yang diberikan. Batch deterministik, pending reservation, deduplikasi, dan batas harian/mingguan lulus. State masih in-memory. |
| D. Metrics | Input invalid, hasil non-finite, dan record trade duplikat ditolak. Registry melaporkan drawdown UTC daily dan observed intraday secara terpisah. |
| E. Walk-forward | Delapan jadwal, purge/embargo, availability, warmup dan seleksi dari argumen training lulus. Callback dapat memakai akun lama dan mengirim nama kandidat di luar registry. QA membuktikan kedua perilaku dengan fixture in-memory. |
| F. Statistics | Bootstrap dan CSCV sesuai oracle yang diuji. DSR mewajibkan skala trial. Cost stress berlabel fixed-fill sensitivity dan mengembalikan `NOT COMPUTABLE` jika komponen yang dibutuhkan tidak tersedia. |
| G. Reproducibility | 210 row original byte-identik dengan artefak. Dua generasi revisi byte-identik. Seluruh hasil eksperimen lama cocok pada tingkat field, termasuk 70 eksperimen legacy. Protected paths sesuai baseline. |

Verdict PASS untuk execution dan portfolio mencakup kontrak sintetis dan state actor yang didokumentasikan. Syarat formal untuk setiap qualification di masa depan adalah (1) dataset lineage yang terverifikasi melalui gate Phase 02B, (2) source SHA yang terverifikasi, (3) config hash, (4) experiment identity yang direkonsiliasi dengan registry, dan (5) bukti OOS yang terverifikasi serta terikat pada keempat identitas tersebut. Phase 03C belum memiliki jalur verifikasi gabungan ini dan tidak menerbitkan qualification.

## Deliverables

- [Test report](PHASE_03C_IQA_TEST_REPORT.md), [resolution report](PHASE_03C_IQA_RESOLUTION_REPORT.md), dan [limitations](PHASE_03C_IQA_LIMITATIONS.md).
- [Adversarial suite](../tests/test_phase_03c_iqa.py) dan [output reproduksi original](phase_03c_iqa/reproduction-original.log).
- [Registry original](phase_03c_iqa/experiment-registry-original.json), [registry revisi](phase_03c_iqa/experiment-registry-revised.json), dan [verifier](phase_03c_iqa/verify_registries.py).
- [Exact diff original ke revisi engineering](phase_03c_iqa/candidate-to-revised.diff), [checksum evidence](phase_03c_iqa/SHA256SUMS), dan [GitHub comparison](https://github.com/2013tib-droid/Xauusd/compare/a7c1fc92eabdd925cb9bd12310fe75ad92d3f7ae...529cbda3bad1b8c01f9c6e1821684097de294d2c).

Commit bukti berisi laporan dan keluaran sintetis. Source SHA registry revisi menunjuk commit engineering yang menghasilkan keluaran tersebut.
