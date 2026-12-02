# Phase 02B-ALT2-IQA · Independent technical QA

**ENGINEERING (kandidat asli): FAIL. ENGINEERING (revisi IQA): PASS pada pengujian independen.**

**DATA QUALIFICATION: NO QUALIFIED PROVIDER.**

Kandidat `2868bc091c6c9d9bf7a82a168cdc6db26abcb91a` adalah head cabang `codex/phase-02b-alt2-qualification` saat audit dimulai. Baseline `620f63a08ea554b792a1bfc385974dab0cccd05c` adalah leluhur kandidat. Selisih exact mencakup 18 berkas, 2.195 penambahan dan 29 penghapusan. SHA-256 diff `f81e90ddeb80489d3cd1c6ec7868843fa35c85d879cec64f97c35e9a03b0dc8b`. [Exact diff](https://github.com/2013tib-droid/Xauusd/compare/620f63a08ea554b792a1bfc385974dab0cccd05c..2868bc091c6c9d9bf7a82a168cdc6db26abcb91a.diff)

Workflow `Phase 02B-ALT2-Q` menyelesaikan job regresi pada kandidat. Artefak aktual `15583745069` berhasil diunduh. Tiga entri di dalam manifest SHA-256 lolos, dan `candidate.sha` serta `candidate.diff` cocok byte demi byte dengan hasil Git independen. Arsip Git lokal dan CI berbeda pada byte ZIP. Semua 207 entri punya nama, atribut eksternal dan isi identik. Komentar ZIP mencantumkan SHA kandidat yang sama. Pemeriksaan dataset commit guard dan isi artefak mencakup pohon sumber, fixture pengujian dan diagnostik yang dilacak. Repo dan artefak yang diaudit tidak memuat raw dataset provider atau accepted dataset. [Actions run](https://github.com/2013tib-droid/Xauusd/actions/runs/46838518115) · [Artefak sumber](https://github.com/2013tib-droid/Xauusd/actions/runs/46838518115/artifacts/15583745069)

## Reproduksi Sepaul

Arsip publik v1.0.0 diambil secara privat di luar repo untuk reproduksi diagnostik sesuai lisensi publik yang dinyatakan publisher. SHA-256 `ef24df726a5bf132f2e481bbb2b68a0a2fc446399a4129607ada50f1252dc2c8` cocok dengan manifest dan checksum publisher. Ketiga keluaran diagnostik cocok byte demi byte sebelum dan sesudah patch. Snapshot berisi 2.032.041 candle M1, 46 candle datar, nol kandidat carry-forward, dan 1.608 gap dengan klasifikasi UNKNOWN. Peristiwa ekstrem mempunyai kecocokan OHLC dan tick volume dengan native M5. Waktu UTC mengikuti deklarasi publisher. Otorisasi broker hulu tetap NOT VERIFIED. [Register bukti](phase_02b_alt2q/evidence.md) · [Ringkasan](phase_02b_alt2q/diagnostic_summary.json)

## Blocker tersisa

| Gate | Bukti yang masih diperlukan |
|---|---|
| Cakupan Januari 2020–November 2026 dan missing ratio bulanan serta keseluruhan ≤0,5% | Snapshot Sepaul terbatas pada 3 Januari 2021–1 Oktober 2026. EV belum memiliki pilot M1 yang dapat digunakan. Kalender feed diperlukan untuk menentukan denominator dan mengklasifikasi gap. |
| Zero synthetic candles | Aturan transformasi, penanganan menit tanpa tick dan bukti quote sumber dari provider. |
| Zero unresolved critical structural errors | Hasil diagnostik snapshot tidak mencakup seluruh target. Perlu audit seluruh target pada feed yang memenuhi gate. |
| Zero lookahead leakage | Regresi point-in-time lulus pada fixture. Accepted dataset target dan validasi empirisnya masih NOT VERIFIED. |
| Provenance, hak pakai dan rebuild deterministik | Identitas feed/broker, otorisasi upstream, kalender historis dan proses rebuild untuk accepted dataset penuh masih NOT VERIFIED. |

Tidak ada merge atau pekerjaan Phase 03.
