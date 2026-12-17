# Bukti pelengkap Progres 7B · A9 dan N-C8 B/C · dikumpulkan 17 Desember 2026

Ekstrak tersamar dari **rekaman asli sesi 15 Desember 2026**, bukan hasil eksekusi baru. Tidak ada
upload, restore, `status`, OAuth, pilot, backtest atau trading yang dijalankan untuk mengumpulkan
berkas ini. Helper `tools/owner/collect_drive_a9_evidence.py` **tidak dijalankan**, karena keluaran
`Get-FileHash` asli ditemukan.

## Sumber

| Sumber | SHA-256 | Keterangan |
|---|---|---|
| Log sesi Claude Code 15 Des (`6bb23c8b-….jsonl`, 3.047.245 byte, 1.320 baris) | `6060f9144dc8b95cfc00bc2d55a3b1b2d9f6d312e77318caafe36d1c9acc89b6` | Disimpan di laptop owner, tidak di-commit karena memuat seluruh sesi. Setiap record yang dikutip mencantumkan nomor baris, uuid, timestamp record dan SHA-256 baris mentahnya |
| Arsip `%USERPROFILE%\xauusd_evidence\final-963f084…\drive_a9_restore.txt` | `8f25008e2e48e3f91f11029dde63365ebcfa9270ac3e484dcd511143519d08fd` | Hanya agregat (`files=4 bytes=26215254`); tidak memuat hash per file |
| Arsip `drive_b_status_10mnt.txt` / `drive_c2_status.txt` / `drive_c_status_10mnt.txt` | `bbe054e25daecfcf17cdff5f75695c7ba3d19ea4df9192d088eb550d9a7874f6` (ketiganya identik) | Tanpa timestamp di isi; tidak dipakai sebagai sumber waktu |

`timestamp_record` adalah waktu jam host saat klien Claude Code mencatat pesan, yaitu jam Windows yang
sama dengan `Get-Date` di PowerShell. B22 (akurasi jam) tetap FAIL; semua waktu di sini adalah jam
host yang belum terverifikasi.

## Berkas

- `a9_getfilehash_asli_20261215.txt`: perintah dan keluaran asli `Get-ChildItem | Get-FileHash` atas
  `restore-mas-a-a`, dicatat 2026-12-15T16:08:56.824Z, 9 detik sesudah A9 selesai.
- `nc8_bc_status_waktu_20261215.txt`: perintah dan keluaran asli untuk publikasi B4, status B segera,
  status B +10 menit, C1/C2, dan status C +10 menit.
- `SHA256SUMS.txt`: checksum berkas di folder ini (LF; `.gitattributes` menahan konversi baris).

Penyamaran: path pengguna diganti `%USERPROFILE%`/`%LOCALAPPDATA%`; baris `Shell cwd was reset` dan
notifikasi background klien dibuang. Selebihnya verbatim, sehingga SHA-256 baris mentah hanya bisa
dicocokkan terhadap log asli di laptop owner, bukan terhadap ekstrak ini.
