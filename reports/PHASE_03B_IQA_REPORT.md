# Phase 03B-IQA — Independent audit

| Provenance | Nilai |
| --- | --- |
| Baseline engineering disetujui | `41931c4adb58baa4f4113821d7865f4b6c14b573` |
| Kandidat asli yang diperiksa | `cc58fcf5732d23196eb13f0b31852509fc5683ef` |
| Branch revisi | `codex/phase-03b-iqa`, dibuat langsung dari kandidat asli |
| Bukti asli | Run 47002852903, artefak 15669129128. Registry hasil reproduksi identik byte demi byte. |
| Bukti revisi | Workflow IQA mengikat `candidate.sha`, `source_sha` registry, dan `candidate.diff` pada SHA run. |

[Run asli](https://github.com/2013tib-droid/Xauusd/actions/runs/47002852903) · [Workflow IQA](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-03b-iqa.yml)

## Kesimpulan audit

| ID | Klasifikasi | Rekonstruksi dan dampak |
| --- | --- | --- |
| IQA-01 | Defect kesiapan operasional | Dua minggu berisi jeda harian pukul 23:00–00:00 UTC, penutupan akhir pekan, dan satu hari libur rekaan. Kedua timeframe salah mengategorikan delapan gap dan tidak pernah mencapai satu H1 siap pakai. Kebijakan asli sesuai asumsi stream kontinu, tetapi tidak dapat mengoperasikan warmup default pada fixture sesi. |
| IQA-02 | Defect integritas keputusan | Snapshot sinyal frozen masih memuat dict mutable. Mutasi ATR dari keluaran audit mengubah bracket dan sizing pending entry. |
| IQA-03 | Defect urutan event | Quote off-grid menaikkan clock dan menghapus pending sebelum validasi gagal. Satu candle berstempel masa depan dengan waktu publikasi palsu juga bisa memajukan cursor bar serta membatalkan entry yang sah. |
| IQA-04 | Celah kontrak data | Timestamp quote tunggal tidak dapat membedakan kuotasi tepat waktu dengan kuotasi yang terlambat dipublikasikan tetapi diberi label waktu pasar yang sama. |
| IQA-05 | Defect risiko numerik | `2000.15 − 2000.00` tertolak pada spread/ATR yang secara desimal sama dengan 0,15. Dengan SL berjarak USD 1 dan equity USD 799,9999998, tolerance lot legacy membulatkan menjadi 0,02. Gate lalu menolak riwayat yang masih layak pada lot 0,01. |
| IQA-06 | Defect validasi numerik dan input | Jarak stop di bawah satu ULP dapat meloloskan bracket dengan SL/TP sama dengan harga entry. Bracket overflow salah dilabeli undersized. Candle finite yang ekstrem memicu overflow indikator. Quote integer besar dan OHLC malformed memicu exception. |
| IQA-07 | Batas desain eksekusi | M1 dan tick memilih sentuhan pertama jika urutannya diketahui. Dua stream dengan OHLC M5/M15 identik dapat menghasilkan exit tick berbeda. Prioritas SL pada candle ambigu sesuai kontrak. |
| IQA-08 | Batas desain risiko | Pada `max_positions=2`, dua posisi yang lulus batas masing-masing dapat melampaui 0,25% equity secara agregat. Penilaian floating PnL, komisi, spread, dan slippage sesuai kontrak per posisi. Cap portofolio merupakan keputusan riset tersendiri. |
| IQA-09 | False positive | Ketika quote open berikutnya sudah menyebabkan exit `DATA_GAP`, close lama yang baru tiba tidak membuat exit kedua atau mengganti fill. Paket tanpa berita sah benar-benar menghasilkan no-trade. |
| IQA-10 | False positive | H1 as-of tidak memakai bucket berikutnya. Ambang ADX, kontraksi, ekspansi, serta prioritas S05 lulus dengan nilai persis di batas dan float terdekat di sebelahnya. |

Revisi menangani IQA-01 sampai IQA-06 di lapisan research. Oracle Decimal menguji indikator dan sizing, oracle M1/tick mengisolasi efek resolusi, dan tes prefix memakai cutoff di close serta quote open. Golden regression tidak dipakai sebagai oracle untuk perilaku baru. [Resolusi](PHASE_03B_IQA_RESOLUTION_REPORT.md) · [Laporan tes](PHASE_03B_IQA_TEST_REPORT.md) · [Limitasi](PHASE_03B_IQA_LIMITATIONS.md)

- ORIGINAL CANDIDATE: FAIL.
- REVISED FRAMEWORK ENGINEERING: PASS pada kontrak sintetis dan batas resolusi yang dinyatakan.
- HISTORICAL STRATEGY VALIDATION: BLOCKED.
- PROFITABILITY: NOT VERIFIED.
