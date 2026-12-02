# Phase 02B-ALT2-IQA · Resolusi

| Temuan yang direproduksi di kandidat | Patch dan hasil |
|---|---|
| Lima belas kombinasi auxiliary M1 yang hilang, malformed atau non-finite tidak ditolak secara eksplisit. Nilai tersebut dapat menghasilkan ringkasan menyesatkan atau error tipe saat menghitung diagnostik. | Normalisasi numerik dan tolak nilai hilang atau non-finite per kolom sebelum menghitung diagnostik. Kelima belas kasus lulus. |
| Enam fixture native M5 invalid dapat melewati audit ketika tidak ada event ekstrem pada M1. Native M5 digunakan sebagai pembanding tanpa audit struktur pada kandidat. | Terapkan audit struktur native M5 dengan grid lima menit serta validasi auxiliary yang sama sebelum menghasilkan berkas diagnostik. Keenam kasus lulus dan tidak membuat keluaran diagnostik. |

Kasus carry-forward dan downloader tambahan lulus pada kandidat. Patch produksi hanya menyentuh auditor Sepaul. Ketiga keluaran diagnostik Sepaul dari arsip pinned tetap identik. Tidak ada perubahan pada pipeline strategi, resampling, parameter kualifikasi, downloader, workflow atau artefak diagnostik referensi.

## Traceability

- Kandidat `2868bc091c6c9d9bf7a82a168cdc6db26abcb91a`.
- Revisi IQA adalah commit anak kandidat pada cabang yang sama dan memuat laporan ini.
- [Actions kandidat asli](https://github.com/2013tib-droid/Xauusd/actions/runs/46838518115).
- [Daftar workflow Phase 02B-ALT2-Q](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-02b-alt2q.yml).
