# Phase 05A Independent QA

Audit XAUUSD QuantLab pada 3 Desember 2026 menggunakan fixture sintetis. Approved research baseline adalah 4d0b52b1ef15fcc23638f6d2339f77d75a3d2120. Kandidat asli adalah 683fff5f110711e3f5650255bc272f48b9320c80, dengan revisi di codex/phase-05a-iqa. [Kandidat asli](https://github.com/2013tib-droid/Xauusd/commit/683fff5f110711e3f5650255bc272f48b9320c80) · [CI kandidat asli](https://github.com/2013tib-droid/Xauusd/actions/runs/47022093925)

## Verdict

| Gate | Hasil | Dasar |
| --- | --- | --- |
| ORIGINAL CANDIDATE | **FAIL** | 434 regresi lama lulus, 31 reproduksi baru gagal. |
| REVISED REALTIME ENGINEERING | **PASS** | Suite sintetis, strict entry boundary v1, dan guard regresi. |
| SIGNAL VALIDITY | **PASS** | Bracket, spread, quote entry, invalidasi persisten, expiry dan supersession diuji. |
| DATA INTEGRITY | **PASS** | Oracle bid/ask semua timeframe, urutan sequence, watermark, closure, fault, dan gate stream terverifikasi. |
| RESTART RECOVERY | **PASS** | Crash proses sebelum dan sesudah commit, retry, writer tertinggal, dan rekonsiliasi deterministik di SQLite lokal. |
| DASHBOARD INTEGRATION READINESS | **BLOCKED** | Kontrak publikasi dan entry dengan latency perlu keputusan desain sebelum konsumsi sinyal realtime. Keutuhan feed dan integrasi broker juga belum dibuktikan. |
| LIVE BROKER CONNECTIVITY | **NOT VERIFIED** | Adapter diuji dengan stub. |
| HISTORICAL VALIDATION | **BLOCKED** | Audit memakai fixture sintetis. |
| STRATEGY QUALIFICATION | **NO QUALIFIED STRATEGY** | Semua keputusan berstatus EXPERIMENTAL dan NOT_QUALIFIED. |
| LIVE TRADING | **DISABLED** | API dan adapter memakai jalur signal-only/read-only. |
| PROFITABILITY | **NOT VERIFIED** | Bukti terbatas pada rekayasa. |

## Temuan audit

- Kandidat asli mempertahankan actionable_now pada quote yang melebar, bergeser, atau mencapai bracket. Revisi memeriksa quote aktual di boundary dan membuat invalidasi melekat pada signal ID. API tetap menyajikan arah dan risk plan publikasi sebagai rekaman historis.
- Urutan sequence desimal ASCII kini mengikuti nilai numerik. Oracle mengonfirmasi bid dan ask secara terpisah, dari M1 hingga H1. Sesi yang dibuka kembali memerlukan quote open-session. Fault membuat quote sebelumnya tidak usable.
- Database hilang atau rusak dan respons yang gagal validasi menghasilkan 503 pada route data. Snapshot mencakup satu transaksi SQLite. Keanggotaan baris halaman lanjutan mengikuti snapshot awal. Eligibility memakai kondisi saat request.
- S01–S05 diuji pada M5/M15 terhadap strategi v1. Fixture konflik memublikasikan BUY dan SELL secara simultan pada series dan akun eksperimen terpisah.
- Dua setup v1 yang sudah warm menghasilkan 24 dari 24 penolakan pada variasi latency positif, dari 1 µs hingga 5 s. Heartbeat tepat boundary bisa menghasilkan arah historis tanpa eligibility.

[Laporan tes](PHASE_05A_IQA_TEST_REPORT.md) · [Resolusi](PHASE_05A_IQA_RESOLUTION_REPORT.md) · [Batasan](PHASE_05A_IQA_LIMITATIONS.md) · [Perbandingan original ke revisi](https://github.com/2013tib-droid/Xauusd/compare/683fff5f110711e3f5650255bc272f48b9320c80...codex/phase-05a-iqa) · [Actions branch IQA](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05a.yml?query=branch%3Acodex%2Fphase-05a-iqa)
