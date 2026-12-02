# Phase 02B-ALT2-Q · Pengujian

Suite regresi Phase 02B yang diwarisi memeriksa kesetaraan runtime historis, data commit guard, 161 tes Python, 68 kasus JavaScript, sembilan kasus parity Python/JS dengan 420 trade, 487 fill dan 30.000 bar sintetis, golden fixture regeneration byte-identical, static Pages build serta subset data pipeline dan QA. Suite ALT2 mencakup 15 tes, termasuk budget exhaustion, truncated body, interrupted read, partial response, validasi ETag dan Content-Range, checksum, cache, konflik serta alignment HTF. [Suite historis](../scripts/test_phase_02b_sq.sh) · [Kasus ALT2](../scripts/test_phase_02b_alt2.py)

Workflow qualification memverifikasi checkout terhadap `GITHUB_SHA`, menjalankan suite historis dan ALT2, kemudian memublikasikan arsip source-only, patch terhadap baseline dan checksum. [Workflow](../.github/workflows/phase-02b-alt2q.yml)

Replay lokal mengunduh ulang snapshot Sepaul lewat downloader, memverifikasi SHA-256, lalu mencocokkan tiga keluaran diagnostik byte-for-byte. Uji integrasi lokal dengan timeout yang disuntikkan setelah 65.536 byte menerima HTTP 206 untuk `bytes 65536-48425824/48425825` dari server publisher dengan ETag yang sama dan lolos SHA-256 dalam anggaran payload tepat 48.425.825 byte. [Checksum diagnostik](phase_02b_alt2q/SHA256SUMS)
