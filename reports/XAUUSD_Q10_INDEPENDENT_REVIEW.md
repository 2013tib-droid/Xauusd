# Q10 — Review independen C7 dan kesiapan Phase 04

**Tanggal** 11 Desember 2026 · **Branch** `codex/q10-historical-validation`
**Baseline pengujian** `a2c1f48fbedab52a78e252d1a3b31f6b468ca140` (fetch `origin/main`).
**C7** PR #69 head `bab6b0e96f54f803fa46579f7ec59edbfd363bb9`, merge `a39cae6e7efeab1f2f6e75b5bd6d132ecd6a9232`, implementasi `7c5a2481d480498c9ca0a994ceae2c9eccfb52c9`. Ketiga file produksi `cekdata.py`, `data.py` dan `diagnostik.py` identik antara merge C7 dan baseline.

## Putusan Q10

C7 **DITERIMA DENGAN BATASAN** untuk kasus Q9-F1/F2 yang direproduksi. Pada data dengan bukti jeda, urutan adalah offset musiman, jumlah minggu meleset, lalu puncak. Puncak tetap menjadi syarat kelulusan. Peringkat teratas yang gagal tidak diganti. Pesan otomatis membedakan seri pada musim panas dari data tanpa celah. Ambiguitas eksplisit dan batas partisi masukan tetap memerlukan kontrol operasional di bawah. Review ini dilakukan sesi terpisah dari penulis C7. Perubahan Q10 hanya mencakup bukti uji dan dokumentasi.

| Probe independen | Bukti yang diperiksa |
|---|---|
| Athens / NY+7, 2021–2022 dan 2018 | Jadwal sintetis 17:00–18:00 NY dan pembukaan Minggu 18:00. Kedua tepi puncak (07 dan 11), dengan margin berbeda. Zona benar mempunyai nol minggu meleset dan mengungguli pasangan. Kedua zona STOP bila puncak zona benar gagal. |
| Kontrol pembeda Q9-F1 | Puncak sintetis dipusatkan di minggu DST AS–Eropa yang berbeda. Kandidat salah benar-benar mendapat puncak 08 atau 10 NY dan offset musiman modal nol. Tetap STOP karena minggu meleset. Jalur CLI diagnostik menghasilkan exit 1 dan `DITOLAK_CEKDATA`; sentinel melarang pemanggilan engine. |
| Kontrol positif dan negatif | Puncak 09 NY pada data sepanjang tahun menghasilkan zona benar di mode otomatis dan eksplisit. Pergeseran +1, −1 dan +7 jam serta kandidat UTC dan UTC+2/+3 tetap dihentikan. Uji jam DST yang hilang atau berulang memastikan konversi tidak menebak. |
| Seri | Musim panas menghasilkan seri Athens/NY+7 dengan celah. Pada data kontinu, mode otomatis berhenti dan menjelaskan tidak adanya acuan celah. Zona ekuivalen Helsinki tetap ambigu. Kontrol +7 jam tanpa gap masih dihentikan oleh puncak pada fixture ini. |

**Batasan Q10-L1 — CATATAN eksplisit diteruskan ke engine.** Untuk musim panas dan data tanpa gap, mode otomatis keluar 1. Mode eksplisit memberi `CATATAN` dan `diagnostik` tetap memanggil jalur strategi. Probe memakai stub kosong, tanpa menjalankan strategi. Ini sesuai kontrak saat ini yang hanya memblokir `STOP`. Exit 0 pada mode eksplisit saja tidak cukup untuk melepas gate. Tanpa jeda, pergeseran ±1 jam dapat berada dalam jendela puncak yang sama. Untuk D-TZ gunakan bukti eksternal, dan bila masih ambigu hentikan prosedur owner.

**Temuan kesiapan Q10-F1 — pembatas skor bukan pembatas akses berkas.** `diagnose()` memeriksa semua bar dengan `cekdata.periksa`, menghitung hash seluruh CSV, memuat ulang CSV, lalu menerapkan batas waktu pada frame sebelum strategi. Tes diagnostik lama sengaja memakai bar hingga Maret 2023. Pada probe tanpa engine, CSV development mencapai stub strategi hanya dengan bar sebelum 2023-01-01. Setelah ditambah bar sintetis dari Januari–Juni 2023, pemeriksaan jam puncak memblokir run dengan `DITOLAK_CEKDATA`. Dengan demikian data pasca-cut dapat memengaruhi verdict walaupun skor tetap dibatasi ke development. Eksekusi owner hanya boleh menerima ekspor fisik development yang terpisah. Jika perlu menerima ekspor campuran, buat perubahan engineering terpisah dengan tes batas akses sebelum tinjauan independen. Tidak ada perbaikan production atau sign-off atas perubahan sendiri di Q10.

**Q9-F2, ruang lingkup pesan.** Pada kasus yang diuji teks otomatis akurat. Kesamaan skor hanya menunjukkan seri di metrik agregat. Ia tidak membuktikan bahwa kedua kandidat punya daftar minggu meleset yang sama. Gunakan bukti D-TZ untuk atribusi kalender DST.

## Bukti dan rekonsiliasi

PR #62, #63, #64, #66, #69, #70 dan #71 sudah merged. Q12 (PR #72) memakai v1.42 dan B20 (PR #73) memakai v1.43. Q10 memakai v1.44 agar tidak mengambil versi keduanya. Bukti Q1/Q4, Q9 dan C6 yang sudah tercatat dipakai sebagai rujukan. Q6-F1, OA-NAT-01 dan Q12 berada di luar review ini. Status GitHub pada head terakhir #69 menunjukkan `uji` dan matriks Windows/Linux success, dengan 0 review GitHub pada #69. Bukti reviewer Q10 berasal dari fixture baru serta suite regresi, bukan dari check itu.

- Linux, Python 3.12.14, dependensi `requirements-data.txt`. Probe Q10 memakai `PYTHONTZPATH=""` agar memakai tzdata pin. **24 lulus** dalam 91,13 detik untuk suite Q10 lengkap.
- Kontrol mutasi in-memory: urutan C6 memilih kandidat salah pada **2/2** kasus pembeda. Pesan ambigu C6 yang selalu menyebut tanpa celah gagal pada **1/2** kontrol pesan. Kedua mutasi hanya berlaku di proses tes.
- Readiness CLI default menunjukkan P1–P6 BLOCKED dan P7 PASS. Tiga checksum paket re-freeze arsip cocok. Paritas JS/Python lulus 9 kasus / 420 trade, JS no-lookahead lulus 4.308 pemeriksaan.
- `Situs & Uji` baseline main sukses pada [run 48714290624](https://github.com/2013tib-droid/Xauusd/actions/runs/48714290624). Hasil CI perubahan Q10 dicatat di draft PR pada SHA head.

```bash
PYTHONTZPATH="" python -m pytest tests/test_cekdata_q10_independent.py -q
python -m pytest tests/test_cekdata.py tests/test_cekdata_q1_kontrol_negatif.py \
  tests/test_cekdata_q9_review.py tests/test_cekdata_c7.py tests/test_diagnostik.py \
  tests/test_no_lookahead.py tests/test_phase04_bridge.py tests/test_phase_03c_walk_forward.py -q
python -m xauusd.phase04 kesiapan
sha256sum -c reports/phase04_refreeze/SHA256SUMS
node web/tests/no_lookahead.mjs
node web/tests/parity.mjs
```

Baca [matriks dan prosedur eksekusi Q10](XAUUSD_Q10_PHASE04_READINESS.md).
Rujukan: [Q1/Q4](XAUUSD_Q1_Q4_INDEPENDENT_REVIEW.md) · [Q9](XAUUSD_Q9_C6_INDEPENDENT_REVIEW.md) · [provenance C6](XAUUSD_Q9_INDEPENDENT_REVIEW.md) · [C7](XAUUSD_Q6F1_C7_REMEDIATION.md).
