# Bukti Cloud 2 — OA-NAT-03 dan transfer terputus (12 Des 2026)

Kontainer Linux cloud, Python 3.13, dependensi sesuai workflow `phase-02b-low-storage.yml`. Sintetis,
satu penulis, bukan review independen, bukan native. Tidak ada token nyata atau akses Google Drive.

| Berkas | Isi |
|---|---|
| `suite.txt` | Suite Drive (empat berkas tes), `test_low_storage.py`, IQA + reverify |
| `kontrol_kode_lama.txt` | Tes baru terhadap `drive.py` di `3cbd8a6`: 5 gagal; jejak model versi asinkron = transkrip native 10:26 |
| `mutasi_n.py` / `mutasi_n.txt` | Mutasi terarah pada kode baru (N1–N8, N10, N11): 10/10 terbunuh. Jalankan dari root repo |
| `iqa_mutate_C.txt` | Mutan grup C harness IQA (`scripts/low_storage_iqa/mutate.py`) terhadap kandidat, lewat filter daftar mutan karena anchor C10/C11 hilang sejak sebelum perubahan ini |

Perintah yang dipakai ada di [laporan](../XAUUSD_OA_NAT_03_TRANSFER_RECOVERY_20261212.md) §5.3.
