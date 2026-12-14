# Phase 05A QA Handoff

**Branch** `codex/phase-05a-realtime-infrastructure`

**Baseline** `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120`

**Evidence IQA R1** `dfd230c56f276f0e1d335758caa75c49feedd6f5`

SHA kandidat yang diuji tercantum pada head run GitHub Actions dan file `phase-05a-candidate.sha` dalam artifact dengan nama `phase-05a-<SHA>`. Cocokkan dengan `git rev-parse HEAD` setelah checkout branch. Artifact juga memuat JUnit dan log pytest. [GitHub Actions Phase 05A](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05a.yml?query=branch%3Acodex%2Fphase-05a-realtime-infrastructure)

1. Verifikasi allowed changes, guard dataset dan parameter v1. Ikuti [laporan tes](PHASE_05A_TEST_REPORT.md) dan [engineering freeze](../docs/PHASE_03C_ENGINEERING_FREEZE.md).
2. Mulai [demo lokal](../docs/PHASE_05A_ARCHITECTURE.md#demo-lokal) dengan SQLite baru. Periksa `/openapi.json` dan bandingkan respons dengan [contoh API](../examples/phase_05a/api-responses.v1.json). Dengan clock nyata, data demo harus stale dan latest harus nonactionable.
3. Ulangi replay pada jurnal yang sama dan cek jumlah event tetap. Jalur tes juga menguji crash transaction, restart di tengah M1, prefix invariance dan rekonsiliasi internal SQLite.
4. Untuk penilaian Phase 05B, gunakan `experimental_status`, `historical_qualification`, readiness akun dan `actionable_now` sesuai [kontrak](../docs/PHASE_05A_API_SPEC.md).

| Pemeriksaan | Verdict |
| --- | --- |
| RESEARCH BASELINE PROTECTION | PASS |
| REALTIME INFRASTRUCTURE ENGINEERING | PASS untuk prototype sintetis |
| MOCK FEED INTEGRATION | PASS |
| LIVE BROKER CONNECTIVITY | NOT VERIFIED |
| RESTART RECOVERY | PASS |
| HISTORICAL VALIDATION | BLOCKED |
| STRATEGY QUALIFICATION | NO QUALIFIED STRATEGY |
| LIVE TRADING | DISABLED |
| PROFITABILITY | NOT VERIFIED |

MT5 hanya diuji dengan stub transport read-only. Integrasi nyata membutuhkan feed lengkap, metadata instrumen, kalender sesi dan coverage berita yang terverifikasi. Phase 05A tetap signal-only.
