# Bukti native owner — 11 Desember 2026, sesi lanjutan

Bukti mentah untuk [laporan eksekusi lanjutan](../XAUUSD_OWNER_EXECUTION_20261211_LANJUTAN.md). Diambil di laptop
owner (Windows 11 x64, Python 3.12.10) dalam sesi Claude Code lokal, ±22:40–23:15 WIB. Kelasnya *diamati di sesi
ini pada laptop owner*. Bukan CI hosted, bukan review independen.

Sudah disanitasi: tidak ada token, client secret, email, ID Drive, URL sesi upload, atau nomor akun MT5.
`.gitattributes` mematikan konversi baris.

| Folder | Isi |
|---|---|
| `wnat_diag/` | Diagnostik DC-IQA-01 dan worker SDK. `diag_worker_latency.py` (sintetis, tanpa pytest/MT5) dan hasilnya `hasil_run1.json`. `diagplug.py` adalah plugin pytest pasif yang mencatat waktu QPC per `SDKWorker.request`, waktu tiba balasan, `_failed`, `close`, dan jeda GC. `runs/` berisi 10 run tes DC-IQA-01 (JSON catatan dan log DEBUG). Juga `analisa_batch*.txt`, `galat_monotonic_vs_qpc.txt`, dan `kondisi.txt` (RAM, CPU, proses sebelum tiap run; baris pertama adalah percobaan yang gagal import, sebelum skrip diperbaiki) |
| `jam/` | Status W32Time, konfigurasi startup dan trigger, `stripchart` dua server, dan ringkasan Event Log 3 hari (step jam ±22 jam) |
| `drive/` | Kode keluaran `preflight`, `inspect`, dan `reconcile` (baca saja) |
| `dtz/` | Skrip dan hasil penjajaran lonjakan FOMC/NFP di bar M1 (development 2020–2022, SHA-256 sumber dicatat; CSV tidak di-commit) |
| `mt5/` | Rekonsiliasi enum spec GOLD dari ekspor 11 Des (tanpa koneksi baru) |
| `pilot/` | Kesiapan laptop (daya/sleep, baterai, Windows Update, clone pilot, disk, cache MT5, jaringan) |

Kode repo, timeout, dan assertion tidak diubah. Tidak ada MT5 di diagnostik. Tidak ada order, backtest,
holdout, pilot, atau penghapusan data.
