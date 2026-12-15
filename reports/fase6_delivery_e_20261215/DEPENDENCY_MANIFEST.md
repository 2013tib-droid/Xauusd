# Manifest dependensi RC `5f17bab` (Paket E, 15 Des 2026)

Sumber kebenaran adalah berkas requirements di repo. Daftar versi terpasang di bawah adalah **hasil
pengamatan** pada kontainer Linux cloud (CPython 3.12.3, Node v22.23.5), bukan pin baru. Windows native
memakai CPython **3.12.10 AMD64** sesuai L8 runbook dan belum diverifikasi oleh Paket E.

## Berkas requirements (SHA-256 pada RC)

| Berkas | Untuk | SHA-256 |
|---|---|---|
| `requirements.txt` | Jalur README/OSS (versi minimum) | `9ae27bf1865c00813000123de68f5bba1c465f4778ab776e130c17c53dd8ad85` |
| `requirements-data.txt` | Jalur CI `uji`, data, riset (pin tepat) | `efd0dc2cc9cc9b6c3fe40ec8c0a5d52387c673c1db4698187e7c4ec0ee50b2e6` |
| `requirements-realtime.txt` | Realtime 05A/05C, dashboard (pin tepat, termasuk `httpx`) | `5d3ebe01158b40577300815abb2fe03904e488350d7d1e230dd04c657775068c` |
| `requirements-drive-oauth.txt` | Drive OAuth, `pywin32` hanya Windows | `1d92e1a7c3c784d30ff7e25d4d9e64baaf0a7fba6477cc9fa41f7942f890fc0b` |
| `requirements-low-storage-backup.txt` | Backup S3/kripto low-storage | `6be8da340ecbb4c80c434ab3f75669a503564d3f0c9d977b686a47183e43794c` |
| `web/quantlab/package-lock.json` | Build dashboard (`npm ci`) | `7b9d037d9eea94b65c6230ef93960eef6b8d6d023da8e39292c6a4ec3a743014` |

Tambahan di luar berkas, dipasang oleh workflow `Situs & Uji`: `jsonschema==4.26.0`, `httpx==0.28.1`.

## Kombinasi yang diperiksa

| Jalur | Perintah instalasi | `pip check` | Daftar terpasang |
|---|---|---|---|
| README/OSS | `pip install -r requirements.txt` | No broken requirements | [pip_freeze_readme_py312.txt](bukti/pip_freeze_readme_py312.txt) |
| CI `uji` | `requirements-data.txt jsonschema==4.26.0` + `requirements-realtime.txt httpx==0.28.1` | No broken requirements | [pip_freeze_ci_py312.txt](bukti/pip_freeze_ci_py312.txt) (34 paket) |
| Low-storage + Drive | data + drive-oauth + low-storage-backup + realtime + jsonschema | No broken requirements | tidak disimpan (dipakai hanya untuk uji regresi) |

Catatan: `requirements.txt` hanya memberi batas bawah, jadi resolusinya bergantung waktu. Pada 15 Des ia
menghasilkan NumPy 2.5.5, pandas 3.1.2 dan pytest 9.2.0, sama dengan pin `requirements-data.txt`.

## Yang tidak termasuk

- Paket terminal MetaTrader 5 (sengaja terpisah, tidak dipasang, tidak dipakai).
- `pwsh` 7. Windows PowerShell 5.1 dipakai lewat `XAUUSD_TEST_POWERSHELL` (ENV-PWSH-01).
- Kredensial, token OAuth, data pasar, holdout. Semuanya di luar repo dan di luar rilis.
