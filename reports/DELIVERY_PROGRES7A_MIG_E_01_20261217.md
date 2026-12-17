# Progres 7A · Remediasi lock VPS MIG-E-01 · 17 Desember 2026

Basis `be94aa3cd70bc5d05bf5d1777e92eaea295dcf47` (#133), 0 PR terbuka saat mulai. Lingkup: lock deployment Windows, cakupan requirements, uji impor verifier backup, dan CI hosted. Tidak mengubah pin requirements sumber, kode backup, collector, ambang L8/B22, konfigurasi owner, atau gate. Status **FIX IMPLEMENTED / PENDING HOSTED WINDOWS CI AND INDEPENDENT ACCEPTANCE**; S13 tetap ditahan.

## Delta lock

| Paket | Sebelum | Kandidat | Wheel Windows yang di-hash |
|---|---|---|---|
| cryptography | 51.0.1 | 50.0.0 | cryptography-50.0.0-cp311-abi3-win_amd64.whl |
| PyNaCl | tidak ada | 1.6.2 | pynacl-1.6.2-cp38-abi3-win_amd64.whl |
| google-auth | 2.63.5 | 2.63.6 | google_auth-2.63.6-py3-none-any.whl |

41 dari 43 pin lama identik termasuk SHA-256 wheel. Total 44 paket. `cryptography` dan `PyNaCl` mengikuti `requirements-low-storage-backup.txt`; `google-auth` mengikuti versi venv bukti Drive 15 Des sebagaimana #131, bukan bukti ulang lane. Cakupan empat requirements sumber kini lengkap. Hash lock Git LF: `9665a862a7fb83bb6c7614e575745d11d6f333b4bb4342507c99df14e9e5556b`.

## Reproduksi

Gunakan checkout kandidat; direktori kerja sementara kosong untuk wheel. Buat constraints dari setiap baris pin lock (abaikan komentar dan hash); pertahankan semua pin saat resolusi. Dalam regenerasi ini dua versi lama diganti sesuai tabel dan PyNaCl ditambahkan. Semua wheel diunduh ulang dari PyPI dengan verifikasi sertifikat TLS, lalu SHA-256 dihitung dari byte wheel yang diunduh, bukan disalin dari metadata tanpa mengambil artefak. Tidak ada wheel di-commit.

```sh
python -m pip download --only-binary=:all: --platform win_amd64 --python-version 3.12 \
  --implementation cp --abi cp312 -d wheelhouse -c constraints.txt \
  -r requirements-data.txt -r requirements-realtime.txt -r requirements-drive-oauth.txt \
  -r requirements-low-storage-backup.txt MetaTrader5==5.0.6231 pywin32==311 \
  colorama==0.4.6 google-auth==2.63.6
python -m pip install --dry-run --ignore-installed --no-index --find-links wheelhouse \
  --platform win_amd64 --python-version 3.12 --implementation cp --abi cp312 \
  --only-binary=:all: --require-hashes --no-deps \
  -r deployment/vps/pins/requirements-vps-win-py312.lock.txt
```

Marker target Windows eksplisit untuk pywin32/colorama karena resolver Linux mengevaluasi sebagian marker menggunakan platform host. Sesudah download, metadata `Requires-Dist` semua 44 wheel diperiksa dengan marker CPython 3.12.10 Windows AMD64 (47 dependency aktif, tanpa extra). Tidak ada pin atau hash tak cocok. CI baru `VPS Python lock (Windows)` menggunakan hosted Windows 2022, CPython 3.12.10 AMD64, venv bersih, install exact hashed lock, `pip check` dan regresi terarah. CI hosted **bukan** penerimaan VPS milik owner.

## Bukti lokal

| Pemeriksaan | Hasil |
|---|---|
| Resolusi 4 requirements + extras, 44 wheel, hash dari byte | PASS |
| 41 pin/hash tak berubah; 2 versi diganti; 1 paket ditambah | PASS |
| Closure metadata Windows: 47 persyaratan aktif | PASS |
| Dry-run offline target Windows, `--require-hashes --no-deps --ignore-installed` | PASS 44/44 |
| Venv Linux Python 3.12.16, ketiga paket delta, `pip check` | PASS |
| Suite deployment lokal | 6 PASS, 67 SKIP (pwsh tidak tersedia) |
| Tes terarah lock + impor dan signature verifier B7 | 2 PASS |
| Kontrol negatif lock lama pada tes baru | 1 FAIL (diharapkan; 43 bukan 44) |

Tes impor memanggil binding PyNaCl dan fungsi produksi `verify_receipt` dengan tanda tangan sintetis benar, lalu menolak signature rusak. Tidak ada akses S3/Drive. Tidak ada klaim backup yang sudah terbukti. Hasil Windows CI dan penerimaan independen harus dicatat sebelum S13, tidak dilakukan manual di VPS untuk mengakali kegagalan.

Tidak ada instalasi VPS, perubahan sistem Windows, MT5, data asli, holdout, backtest, pilot, atau trading. B7 NOT ESTABLISHED, B4/B22/L8 tetap terbuka, Fase 6 13/17 dan Progres 7 baseline 13/22 PASS; data 0/16, matriks 0/11, NO-GO tetap.
