# Bukti native owner — 11–12 Desember 2026, sesi malam

Bukti mentah untuk [laporan sesi malam](../XAUUSD_OWNER_EXECUTION_20261212_MALAM.md). Diambil di laptop owner
(Windows 11 x64) dalam sesi Claude Code lokal, ±23:20–00:30 WIB. Kelasnya *diamati di sesi ini pada laptop
owner*. Bukan CI hosted, bukan review independen.

Sudah disanitasi: tidak ada token, email, ID Drive, nomor akun MT5, nama komputer, atau nomor seri baterai.
Nama akun Windows di path log diganti `<USER>`. Log pytest asli (UTF-16 dari redirect PowerShell) dikonversi
ke UTF-8; aslinya tetap di `%LOCALAPPDATA%\QuantLab\dciqa-ab-20261212\`. `.gitattributes` mematikan konversi baris.

| Folder | Isi |
|---|---|
| `jam/` | W32Time, semua step jam ≥ 60 dtk sejak log tertua, urutan event 10→11 Des menurut RecordId, ringkasan sleep/resume/Kernel-Power 41, Fast Startup, status dan kapasitas baterai, keterangan owner |
| `dciqa_ab/` | A/B DC-IQA-01: `run_ab.ps1` (rancangan tetap), `ringkasan_kondisi.txt` (kondisi per run, CSV; nama asli `ringkasan.csv`, diganti agar tidak dianggap dataset), `analisa_ab.py` dan `hasil_ab.txt`, `runs/` (JUnit dan log per run) |
| `b19/` | Ringkasan dua screenshot owner: nilai Data Window dan SHA-256 PNG. PNG tidak di-commit |

Kode repo, timeout, dan assertion tidak diubah. Tidak ada MT5 di diagnostik, juga tidak ada order, backtest,
pilot, unduhan tick, perubahan setting, atau penghapusan data.
