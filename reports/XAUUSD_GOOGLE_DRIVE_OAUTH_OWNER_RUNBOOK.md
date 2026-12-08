# Panduan pemilik Google Drive di Windows

**OWNER_CONFIGURATION_BLOCKED. NATIVE_VERIFICATION_NOT_EXECUTED.** Jalankan persiapan lokal setelah peninjau menetapkan SHA kandidat. Konfigurasi Google Cloud, persetujuan OAuth, pembuatan folder dan transfer sintetis masing-masing memerlukan izin pemilik. Simpan konfigurasi klien, token, SID, ID Drive, jurnal dan bukti privat di komputer pemilik. Jangan mengirimkannya ke GitHub, ChatGPT, Claude atau Codex.

## 1. Siapkan Python dan folder privat

Gunakan Windows x64, Python 3.12 x64 dan PowerShell 7 dengan akun Windows pemilik. Dari repositori lokal, ambil cabang dan buat salinan kerja terpisah pada SHA kandidat yang ditetapkan dalam laporan pengujian.

```powershell
git fetch origin codex/phase-02b-google-drive-oauth
$pin = Read-Host 'Masukkan SHA kandidat yang telah disetujui'
$review = Join-Path $env:LOCALAPPDATA 'XAUUSD QuantLab\DriveOAuth-review'
git worktree add --detach "$review" $pin
if ($LASTEXITCODE -ne 0) { throw 'Pembuatan worktree gagal' }
Set-Location -LiteralPath "$review"
if ((git rev-parse HEAD) -ne $pin) { throw 'Revisi tidak cocok' }
py -3.12 -c "import platform,struct,sys; print(sys.version.split()[0],platform.machine(),struct.calcsize('P')*8)"
py -3.12 -m venv .venv
$python = Join-Path $review '.venv\Scripts\python.exe'
& $python -m pip install -r requirements-drive-oauth.txt
if ($LASTEXITCODE -ne 0) { throw 'Pemasangan dependensi gagal' }
& $python -m pip check
```

Harapkan Python `3.12.x` dan `64`, lalu `No broken requirements found.` Untuk instalasi luring, siapkan wheel Windows yang telah ditinjau terlebih dahulu dan tambahkan `--no-index --find-links "$wheelhouse"` pada perintah pemasangan.

```powershell
$priv = Join-Path $env:LOCALAPPDATA 'XAUUSD QuantLab\DriveOAuth'
if (Test-Path -LiteralPath $priv) { throw 'Folder sudah ada. Gunakan penyimpanan asli setelah memeriksa ACL.' }
New-Item -ItemType Directory -Path $priv -Force | Out-Null
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = [System.Security.AccessControl.DirectorySecurity]::new()
$acl.SetOwner($sid)
$acl.SetAccessRuleProtection($true, $false)
$inherit = [System.Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
$rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
    $sid, 'FullControl', $inherit, 'None', 'Allow')
$acl.AddAccessRule($rule)
Set-Acl -LiteralPath $priv -AclObject $acl -ErrorAction Stop
icacls "$priv"
& $python -m scripts.low_storage.drive_diagnostic preflight
```

Lakukan pembuatan folder sekali saja pada NTFS di luar folder sinkronisasi. Harapkan hanya pengguna Windows saat ini pada ACL, lalu `OFFLINE_PREFLIGHT_OK`. Pemeriksaan ini mengecek izin, keadaan lokal yang sudah ada dan cadangan volume sistem 20.000.000.000 byte. Jalankan kembali pada instalasi yang sudah ada tanpa membuat folder ulang atau mengganti ACL secara otomatis.

## 2. Konfigurasi Google satu kali setelah disetujui

Gunakan akun pribadi yang memiliki My Drive. Bila tersedia, pilih **Personal mode** hanya setelah memastikan akun pembuat adalah akun pemilik. Mode ini permanen dan hanya bisa dipakai akun pembuat. Buat klien **Desktop app**, aktifkan **Google Drive API v3** dan pilih hanya `https://www.googleapis.com/auth/drive.file` bila panel Data Access menyediakan pilihan tersebut. Unduh konfigurasi langsung ke folder privat sebagai `client.oauth.json`. Pertahankan klien asli. Biarkan Cloud Billing, service account dan lingkup tambahan tidak aktif.

Jika Personal mode tidak tersedia, tinjau **External Testing** secara terpisah. Tambahkan akun pemilik sebagai satu-satunya pengguna uji. Pada mode Testing, refresh token dengan lingkup Drive umumnya kedaluwarsa setelah tujuh hari. Perubahan status publikasi membutuhkan persetujuan terpisah. [Langkah Console terperinci](https://github.com/2013tib-droid/Xauusd/blob/b2ed86ee857ec06d75381639fb314e9387e14037/reports/XAUUSD_GOOGLE_DRIVE_OWNER_WINDOWS_RUNBOOK.md) · [Google Auth Platform](https://support.google.com/cloud/answer/15544987)

## 3. Otorisasi lalu periksa

Sesudah izin OAuth diberikan, jalankan perintah pertama dari terminal interaktif. Masukkan alamat akun pemilik pada prompt lokal. Tinjau akun dan lingkup di peramban sistem. Tekan **Ctrl+C** untuk membatalkan penantian.

```powershell
& $python -m scripts.low_storage.drive_diagnostic authorize
& $python -m scripts.low_storage.drive_diagnostic inspect
```

Harapkan `AUTHORIZATION_BOUND`, lalu `READ_ONLY_OK free_bytes=… folder=pending` pada instalasi baru atau `folder=verified` setelah folder dipasang. `inspect` adalah perintah rutin. Perintah ini dapat menyegarkan token tanpa membuka peramban. Cadangan Drive minimal 50.000.000.000 byte sesudah klaim sintetis.

## 4. Folder dan transfer sintetis setelah disetujui terpisah

```powershell
& $python -m scripts.low_storage.drive_diagnostic provision --approve CREATE_PRIVATE_ROOT
& $python -m scripts.low_storage.drive_diagnostic inspect
```

Harapkan `PRIVATE_ROOT_PINNED` dan `folder=verified`. Di Drive, periksa **Share → General access → Restricted**, dengan satu pemilik. Pertahankan folder asli. Untuk satu jendela uji, pilih salah satu jalur berikut.

```powershell
# Jalur langsung
& $python -m scripts.low_storage.drive_diagnostic upload --approve WRITE_SYNTHETIC

# ATAU jalur uji interupsi pada jendela yang belum dimulai
& $python -m scripts.low_storage.drive_diagnostic interrupt --approve INTERRUPT_SYNTHETIC
& $python -m scripts.low_storage.drive_diagnostic resume --approve RESUME_SYNTHETIC
```

Jalur interupsi menghasilkan `SYNTHETIC_INTERRUPTED_RUN_RESUME` dan kode keluar 3 sesudah satu bagian 8 MiB terkonfirmasi. Jalur langsung atau resume yang selesai menghasilkan `SYNTHETIC_SHA256_VERIFIED`. Alat mengunggah objek kosong, satu byte dan 25 MiB beserta reservasi dan publikasi, lalu menghitung SHA-256 dari seluruh pembacaan Drive. Gunakan folder ini hanya untuk diagnostik. Simpan artefak dan ID asli.

## 5. Penyegaran dan pemulihan

```powershell
& $python -m scripts.low_storage.drive_diagnostic refresh
& $python -m scripts.low_storage.drive_diagnostic reconcile

# Hanya dengan persetujuan OAuth ulang
& $python -m scripts.low_storage.drive_diagnostic reauthorize
& $python -m scripts.low_storage.drive_diagnostic reconcile
```

Harapkan `REFRESH_VERIFIED`, `READ_ONLY_RECONCILED` atau `REAUTHORIZED_RECONCILED`. Gunakan akun, proyek dan klien asli. Jika perintah tulis berhenti karena 401, tinjau status, jalankan `refresh` atau otorisasi ulang sesuai penyebab, lalu ulangi pemeriksaan baca sebelum memberikan izin resume.

| Keluaran atau gejala | Tindakan |
|---|---|
| `TOKEN_ENDPOINT_UNAVAILABLE_RETRY` (kode keluar 4) | Endpoint token Google sedang tidak bisa dijangkau atau sementara gagal (timeout, koneksi putus, HTTP 408/429/5xx). State dan grant tersimpan tidak diubah. Jangan otorisasi ulang. Tunggu koneksi stabil, jalankan `refresh` sampai `REFRESH_VERIFIED`, lalu ulangi perintah. Bila yang terputus adalah perintah tulis, jalankan `reconcile` dulu dan lanjutkan dengan `resume` (izin terpisah) bila jendela sintetis sudah dimulai. Bila terus berulang selama berjam-jam, periksa jaringan, proxy dan status layanan Google sebelum eskalasi. |
| `AUTHORIZATION_REQUIRED_OR_REFUSED` | Grant ditolak secara definitif: `invalid_grant` (token dicabut, kedaluwarsa pada mode Testing, kata sandi diganti), penolakan lain dari endpoint token, atau persetujuan dibatalkan. Periksa pilihan akun, status Testing, pencabutan izin dan callback localhost. Jalankan otorisasi ulang hanya dengan persetujuan dan klien asli. |
| `CREDENTIAL_PROTECTION_REFUSED` | Periksa pemilik dan ACL NTFS, lokasi dan kondisi state DPAPI. Pulihkan state asli lewat prosedur privat. Bila muncul sejak `authorize` pertama yang terputus, ikuti bagian 6. |
| `DIAGNOSTIC_REFUSED_CHECK_CAPACITY_BINDING_AND_LOCAL_STATE` | Periksa cadangan kedua volume, folder, izin owner-only dan akses ke ID yang sudah dicatat. Simpan state. Eskalasikan ID hilang, duplikasi atau ketidakcocokan hash ke peninjau. |
| Peramban tidak terbuka atau kembali | Gunakan peramban default pada komputer yang menjalankan perintah, pastikan klien bertipe Desktop dan callback 127.0.0.1 diizinkan. |

Kode keluar: `0` berhasil, `2` ditolak (fail-closed, lihat keluaran di atas), `3` interupsi sintetis yang disengaja (`SYNTHETIC_INTERRUPTED_RUN_RESUME`), `4` endpoint token sementara tidak tersedia (`TOKEN_ENDPOINT_UNAVAILABLE_RETRY`). Hanya `AUTHORIZATION_REQUIRED_OR_REFUSED` yang dapat berujung pada otorisasi ulang.

## 6. Reset manual: crash saat instalasi pertama (OA-IQA-03)

Penyimpanan menulis penanda `installation.locked` lebih dulu, baru `state.dpapi`. Bila `authorize` pertama terputus tepat di antara kedua penulisan itu (listrik padam, proses dihentikan paksa, sistem crash), folder privat berisi penanda tanpa state. **Kasus ini tidak dipulihkan otomatis.** Kode sengaja menolak setiap perintah, termasuk `preflight` dan `authorize`, dengan `CREDENTIAL_PROTECTION_REFUSED`, karena dari isi folder saja alat tidak dapat membedakan crash instalasi pertama dari state asli yang hilang atau dihapus. Reset hanya sah bila semua syarat di bawah terpenuhi.

**Syarat (semua harus benar):**

1. `authorize` pada instalasi ini belum pernah mencetak `AUTHORIZATION_BOUND`. Jika keluaran itu pernah muncul, state asli pernah tersimpan. Jangan reset. Eskalasikan ke peninjau.
2. `provision`, `upload`, `interrupt` atau `resume` belum pernah dijalankan pada instalasi ini.
3. `preflight` sekarang menghasilkan `CREDENTIAL_PROTECTION_REFUSED`.
4. `installation.locked` ada, `state.dpapi` tidak ada, dan folder hanya berisi `client.oauth.json`, `installation.guard`, `installation.locked` serta sisa tulis atomik `.state.dpapi.<32 heksa>.part` atau `.installation.locked.<32 heksa>.part`.

Syarat ini aman karena state pertama hanya ditulis di akhir `authorize`, setelah persetujuan dan pertukaran token. Sebelum titik itu alat hanya membaca identitas akun dari Drive. Belum ada folder, reservasi atau objek Drive yang perlu direkonsiliasi.

Jalankan dari terminal tempat `$python` sudah diset seperti pada bagian 1. Pastikan tidak ada jendela lain yang sedang menjalankan diagnostik.

```powershell
$priv = Join-Path $env:LOCALAPPDATA 'XAUUSD QuantLab\DriveOAuth'
& $python -m scripts.low_storage.drive_diagnostic preflight   # harapkan CREDENTIAL_PROTECTION_REFUSED
$items = Get-ChildItem -LiteralPath $priv -Force
if ($items | Where-Object { ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $_.PSIsContainer }) {
    throw 'Ada link atau subfolder. Jangan reset; eskalasikan ke peninjau.' }
if (Test-Path -LiteralPath (Join-Path $priv 'state.dpapi')) { throw 'state.dpapi ada. Ini bukan kasus OA-IQA-03.' }
$marker = Join-Path $priv 'installation.locked'
if (-not (Test-Path -LiteralPath $marker)) { throw 'Penanda tidak ada. Ini bukan kasus OA-IQA-03.' }
if ((Get-Content -LiteralPath $marker -Raw) -cne "XAUUSD Drive diagnostic installation`n") {
    throw 'Isi penanda tidak dikenal. Jangan reset; eskalasikan ke peninjau.' }
$allowed = 'client.oauth.json', 'installation.guard', 'installation.locked'
$other = $items | Where-Object { $_.Name -cnotin $allowed -and
    $_.Name -cnotmatch '^\.(state\.dpapi|installation\.locked)\.[0-9a-f]{32}\.part$' }
if ($other) { throw 'Ada file lain. Bukan crash instalasi pertama. Jangan reset; eskalasikan ke peninjau.' }
$items | Where-Object Name -cmatch '\.part$' | Remove-Item -Force
Remove-Item -LiteralPath $marker -Force
```

Yang dihapus hanya penanda dan sisa `.part`. Sisa `.state.dpapi.*.part` bisa berisi token terenkripsi DPAPI yang tidak lengkap, jadi ikut dihapus. Jangan hapus atau ganti `client.oauth.json`, `installation.guard`, folder privat atau ACL-nya. Jangan buat folder ulang. Jangan menyalin daftar file atau isinya ke mana pun.

Refresh token dari percobaan yang terputus sudah diterbitkan Google tetapi tidak pernah tersimpan. Bila ingin membersihkannya, cabut akses aplikasi ini di **Akun Google → Keamanan → Koneksi pihak ketiga** *sebelum* otorisasi ulang. Pencabutan itu berlaku untuk semua token klien ini, jadi jangan lakukan setelah `authorize` berikutnya berhasil.

**Verifikasi:**

```powershell
icacls "$priv"
& $python -m scripts.low_storage.drive_diagnostic preflight
& $python -m scripts.low_storage.drive_diagnostic authorize
& $python -m scripts.low_storage.drive_diagnostic inspect
Test-Path -LiteralPath (Join-Path $priv 'state.dpapi'), (Join-Path $priv 'installation.locked')
```

Harapkan ACL tetap hanya pengguna Windows saat ini, lalu `OFFLINE_PREFLIGHT_OK`, `AUTHORIZATION_BOUND`, `READ_ONLY_OK free_bytes=… folder=pending`, dan `True` dua kali. Jika salah satu langkah gagal, berhenti dan eskalasikan ke peninjau hanya dengan kode keluaran.

`BACKUP_NOT_ESTABLISHED` dan `HISTORICAL_PILOT_NO_GO` tetap berlaku. Pemeriksaan Windows CI memakai data sintetis. Pengujian akun, perangkat pemilik, transfer native dan pemulihan independen mengikuti gerbang terpisah.
