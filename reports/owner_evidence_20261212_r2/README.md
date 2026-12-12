# Bukti native ronde 2 — 12 Des 2026

Laporan: [`../XAUUSD_NATIVE_EXECUTION_20261212_R2.md`](../XAUUSD_NATIVE_EXECUTION_20261212_R2.md). `.gitattributes` `* -text`
menjaga byte agar SHA-256 tetap sah. Tidak ada token, client ID/secret, email, nomor akun MT5, ID Drive, URL sesi, atau
baris harga. Nomor akun di jurnal MT5 diganti `<ACCT>`; kecocokan akun antar-hari dibuktikan dengan prefiks hash.

| Folder | Isi |
|---|---|
| `net/` | diagnosa koneksi: egress, DNS, jam, klasifikasi penyebab MT5 |
| `mt5/` | skrip probe read-only, hasil probe (IPC timeout), jurnal 9–12 Des disamarkan, ukuran cache sebelum/sesudah |
| `data/` | audit metadata data lokal, SHA-256, encoding, header |
| `backup/` | skrip dan manifest perencanaan B7 (lokal, tanpa upload) |
| `storage/` | rekonsiliasi kapasitas 54 vs 137 hari dan proyeksi |
| `temp/` | audit folder temp KEEP / CANDIDATE / UNKNOWN |
| `oauth/` | transkrip `drive_diagnostic` read-only |
| `env/` | inventaris Python/PowerShell/venv/daya, skrip preflight, contoh hasil preflight |
