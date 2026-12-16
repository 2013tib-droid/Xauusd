# OAuth Google Drive di VPS, restore lintas mesin, verifikasi manifest

Paket C **tidak** memindahkan token owner ke VPS dan tidak membuat grant apa pun. Semua langkah di bawah
dikerjakan owner secara interaktif, masing-masing dengan izin tertulis tersendiri. Pipeline Drive yang
dipakai adalah yang sudah ada (`scripts/low_storage/drive_diagnostic.py`, `drive_reliability.py`,
`archive.py`); tidak ada klien Drive baru di paket ini.

## 1. Mengapa token tidak bisa dipindah

| Artefak | Terikat pada | Di VPS |
|---|---|---|
| `state.dpapi` | user Windows + mesin (DPAPI `CryptProtectData` cakupan user) | **tidak bisa didekripsi**, dan tidak boleh disalin. Grant baru |
| `client.oauth.json` | proyek Google Cloud owner (rahasia klien Desktop) | pilih satu: (a) owner mengunduh ulang langsung di VPS; (b) **klien Desktop baru khusus VPS** (disarankan: bisa dicabut terpisah); (c) tanpa Drive di VPS |
| Login MT5 | profil terminal | diketik ulang owner |

Apa pun pilihan (a)/(b), berkas diunduh **langsung di VPS** lewat peramban sesi RDP. Tidak lewat chat,
repo, e-mail, atau salinan dari laptop.

## 2. Grant baru di VPS (owner, sesi RDP sebagai `quantlab`)

Grant harus dibuat oleh user Windows yang nanti menjalankan Drive, karena DPAPI terikat user. Store asli
berada di `%LOCALAPPDATA%\XAUUSD QuantLab\DriveOAuth` profil `quantlab`, di luar `C:\QuantLab`.

```powershell
$sha12 = '<sha12>'
$wt = "C:\QuantLab\wt\$sha12"; $py = "C:\QuantLab\venv\$sha12\Scripts\python.exe"
Set-Location $wt
# 1. Folder privat sekali saja, blok ACL dari reports/XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md §1
# 2. Taruh client.oauth.json (pilihan a/b) ke folder privat itu, diunduh di VPS
& $py -m scripts.low_storage.drive_diagnostic preflight     # OFFLINE_PREFLIGHT_OK
& $py -m scripts.low_storage.drive_diagnostic authorize     # TTY + peramban; email diketik owner
& $py -m scripts.low_storage.drive_diagnostic inspect       # READ_ONLY_OK ...
```

- `authorize` menolak tanpa terminal interaktif. Jalankan dari PowerShell yang dibuka owner, **bukan** dari
  tugas terjadwal atau agen.
- Status aplikasi OAuth **Testing**: refresh token Drive umumnya kedaluwarsa 7 hari sesudah grant. Di VPS
  berarti RDP mingguan untuk `reauthorize` (prosedur v1.75 §6). Production/verifikasi adalah keputusan
  owner; apakah `drive.file` butuh verifikasi dicek owner di Console, bukan diasumsikan.
- Kedaluwarsa terdeteksi sebagai exit 2 `AUTHORIZATION_REQUIRED_OR_REFUSED`; tidak ada tulisan Drive.
  `reauthorize` hanya sesudah `inspect` mengonfirmasi kedaluwarsa.

Lane sintetis OA-NAT-03 (V5) memakai `drive_reliability --lane a|b|c` dengan store lane sendiri dan grant
per lane, persis seperti runbook laptop 15 Des. Tidak ada lane yang memakai store `DriveOAuth` utama.

## 3. Restore lintas mesin

Tujuan: membuktikan data yang dibuat di satu mesin bisa dipulihkan **utuh** di mesin lain (syarat bagian
B7/C1-25). Drive di VPS tetap **bukan** backup independen: akun, kredensial dan domain kegagalan sama.

### 3.1 Di mesin asal

```powershell
$s = 'C:\QuantLab\wt\<sha12>\deployment\vps\scripts'
powershell -NoProfile -File "$s\New-QuantLabManifest.ps1" -Root <folder sumber> -Output <di luar folder>\asal.SHA256SUMS
# Keluaran: MANIFEST_WRITTEN files=N excluded=M manifest_sha256=<hash>
```

Catat `manifest_sha256` di **kanal terpisah** dari data (catatan owner). Manifest mengecualikan otomatis
`*.dpapi`, `client*.json`, `token*.json`, `*.journal.json`, `.env`, `*-wal`, `*-shm`. Journal SQLite yang
sedang dipakai harus di-backup dengan SQLite backup atau sesudah collector berhenti (dokumen 05C), bukan
disalin mentah.

### 3.2 Transfer

Lewat Drive pipeline yang ada (`drive_diagnostic restore --approve RESTORE_SYNTHETIC --target <folder baru>`
untuk fixture sintetis), atau kanal lain yang disetujui owner untuk data nyata. Transfer data nyata
**tidak** termasuk Paket C dan butuh mandat tersendiri. Pipeline produksi untuk arsip tick nyata belum ada
sebagai CLI (lihat laporan §8, DEP-C-03).

### 3.3 Di mesin tujuan

```powershell
powershell -NoProfile -File "$s\Test-QuantLabManifest.ps1" -Root <folder hasil restore> -Manifest asal.SHA256SUMS -ExpectedManifestSha256 <hash dari 3.1>
```

| Keluaran | Arti |
|---|---|
| `RESTORE_MANIFEST_VERIFIED files=N extra=0` (exit 0) | semua berkas ada, hash sama, tanpa berkas asing |
| `MANIFEST_REFUSED` (exit 2) | hash manifest tidak cocok, CRLF, path tidak aman, entri ganda: berhenti sebelum membaca data |
| `RESTORE_MANIFEST_FAILED` (exit 1) | ada `MISSING`, `MISMATCH` atau `EXTRA`; restore tidak diterima |

Manifest kompatibel `sha256sum -c` di Linux (format `<hex>  <path>`, LF), sehingga restore ke host hybrid
Linux bisa diverifikasi dengan alat standar.

## 4. Pencabutan

- VPS dihentikan atau dicurigai bocor: cabut grant di Google Account → Security → Third-party access;
  hapus klien OAuth khusus VPS (pilihan b) di Console.
- Hapus store `DriveOAuth*` di profil `quantlab` hanya sesudah grant dicabut dan bukti yang dibutuhkan
  sudah disalin (lihat [ROLLBACK_DECOMMISSION.md](ROLLBACK_DECOMMISSION.md)).
