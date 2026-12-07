# Panduan pemilik XAUUSD QuantLab untuk Google Drive di Windows

**Status OWNER_CONFIGURATION_BLOCKED.** Pemeriksaan lokal dapat dilakukan. Pembuatan proyek, pengunduhan konfigurasi klien, pemberian akses OAuth dan pengujian tulis membutuhkan izin masing-masing seperti tercantum di bawah. Program pada revisi pemeriksaan belum memiliki penyimpanan token terlindungi atau perintah OAuth.

Sediakan sekitar **45–75 menit** untuk pemeriksaan lokal, konfigurasi satu kali dan pemeriksaan baca setelah prasyarat tersedia. Uji tulis sintetis serta pemulihan memerlukan sesi terpisah sekitar **30–60 menit**, di luar waktu menunggu persetujuan, kedaluwarsa token atau sesi unggah. Gunakan akun Google pribadi pemilik Google One. Jangan menempelkan konfigurasi klien, kode persetujuan atau token ke percakapan AI, surel, tangkapan layar atau repositori.

## 1. Periksa Windows tanpa menghubungi Google — 10–20 menit

Buka **Start → PowerShell** dengan akun Windows biasa. Gunakan salinan repositori yang sudah ada dan sudah memuat revisi berikut. Jalankan dari direktori repositori. Jika revisi belum ada, hentikan pemeriksaan luring dan siapkan salinan GitHub secara terpisah. Jangan mengganti cabang kerja yang memiliki perubahan.

```powershell
$pin = '00f5b015f7d9eee7529f46463f2db29b8bf3524a'
git status --short
git cat-file -t $pin
py -3.12 -c "import platform,struct,sys; print(sys.version.split()[0],platform.machine(),struct.calcsize('P')*8)"
Get-PSDrive -Name ($env:SystemDrive.TrimEnd(':')) | Select-Object Name,Free
```

Git harus menampilkan `commit`. Python menampilkan `3.12.x AMD64 64` atau padanan `x86_64`. Kolom `Free` memakai byte. Untuk volume sistem, sisakan minimal 20.000.000.000 byte setelah memperhitungkan seluruh kebutuhan kerja yang berada pada volume yang sama. Ruang bebas 50–100 GB adalah perkiraan awal. Jika direktori kerja atau tembolok berada pada volume berbeda, ukur keduanya juga. Pemeriksaan akhir perlu identitas volume aktual sebagaimana diperiksa `storage.volume`; huruf drive saja belum cukup.

Gunakan direktori kerja baru yang belum ada. Perintah berikut membuat salinan kerja terpisah tanpa koneksi jaringan.

```powershell
$review = Join-Path $env:LOCALAPPDATA 'XAUUSD QuantLab\low-storage-oauth-review'
git worktree add --detach "$review" $pin
Set-Location -LiteralPath "$review"
if ((git rev-parse HEAD) -ne $pin) { throw 'Revisi tidak cocok' }
git status --short
py -3.12 -m pip check
py -3.12 -c "from importlib.metadata import version; print({n:version(n) for n in ('numpy','pandas','pytest','pyarrow','duckdb','PyYAML','tzdata')})"
```

Keluaran Git terakhir harus kosong. `pip check` diharapkan menampilkan `No broken requirements found.` Paket pengujian pada konfigurasi CI untuk revisi ini memakai NumPy 2.3.5, pandas 2.2.3, pytest 8.4.2, PyArrow 21.0.0, DuckDB 1.4.3, PyYAML 6.0.3 dan tzdata 2026.6. Gunakan lingkungan Python proyek atau paket roda yang telah disiapkan dan ditinjau. Hentikan jika paket tidak ada. Jangan mengunduh paket pada pemeriksaan luring.

Perintah yang tersedia pada revisi ini dapat menampilkan bantuan tanpa memulai pekerjaan historis.

```powershell
py -3.12 -m scripts.low_storage.prepare --help
py -3.12 -m scripts.low_storage.convert_day --help
py -3.12 -m scripts.replay_historical_pilot --help
```

Keluaran yang diharapkan adalah `usage:` beserta opsi. Pengujian lokal opsional berikut memakai pengganti Drive tanpa koneksi jaringan. Jalankan hanya setelah paket tersedia.

```powershell
py -3.12 -m pytest -q scripts/low_storage/test_low_storage.py
```

Keluaran yang diharapkan adalah ringkasan `passed` tanpa kegagalan. Kelulusan hanya membuktikan perilaku dengan data sintetis. Jangan menjalankan perintah persiapan, konversi atau pemutaran ulang dengan data historis. Jangan menggunakan opsi `--retrieve`.

## 2. Siapkan direktori privat — 5–10 menit

Gunakan lokasi di luar repositori dan sinkronisasi OneDrive. Perintah berikut ditujukan untuk direktori baru pada NTFS dan memberi akses penuh hanya kepada SID pengguna Windows saat ini. Bila direktori telah ada, jangan reset izinnya secara otomatis. Periksa tab **Properties → Security → Advanced** dengan pemilik.

```powershell
$priv = Join-Path $env:LOCALAPPDATA 'XAUUSD QuantLab\DriveOAuth'
if (Test-Path -LiteralPath $priv) { throw 'Direktori sudah ada, periksa izin terlebih dahulu' }
New-Item -ItemType Directory -Path $priv -Force | Out-Null
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
icacls "$priv" /inheritance:r /grant:r "*${sid}:(OI)(CI)F"
if ($LASTEXITCODE -ne 0) { throw 'Pengaturan izin gagal' }
Get-Item -LiteralPath $priv | Select-Object Attributes,LinkType
icacls "$priv"
```

Hasil yang diharapkan adalah satu direktori berhasil diproses, tanpa atribut `ReparsePoint`, tanpa jenis tautan, dengan izin penuh pengguna yang sedang masuk. Periksa juga bahwa induknya tidak dialihkan atau disinkronkan. Seandainya izin tidak dapat dipastikan, hentikan. Penyimpanan token tetap menunggu integrasi DPAPI yang hanya bisa dibuka pengguna Windows pemilik.

**BERHENTI — jangan membuat proyek atau mengunduh kredensial sekarang.** Minta persetujuan terpisah untuk implementasi minimal OAuth dan pemeriksaan, lalu persetujuan konfigurasi proyek. Langkah berikut adalah panduan setelah kedua prasyarat tersebut terpenuhi.

## 3. Konfigurasi proyek dan klien satu kali — 15–25 menit

### Pilihan utama untuk satu pemilik

1. Buka [Penyiapan Personal mode](https://console.cloud.google.com/auth/overview/personal). Di pemilih akun, periksa bahwa akun aktif sama dengan pemilik Google One dan My Drive. Pilih **Create a new project** jika daftar proyek Personal sudah ada. Jika belum ada, Google dapat membuat proyek otomatis bernama `personal-mode-app`. Jika nama dapat diisi, gunakan `XAUUSD QuantLab Archive`. Untuk formulir proyek yang muncul, terima ID unik dari Console dan gunakan **No organization** bila tersedia.
2. Pilih **Application type → Desktop app**. Jika ada kolom **Name**, gunakan `XAUUSD QuantLab Windows`. Tidak perlu URL pengalihan web yang diisi manual. Biarkan **Use this client for an AI-powered agent** kosong untuk aplikasi diagnostik lokal yang dijalankan pemilik. Baca dan centang persetujuan layanan bila setuju, lalu pilih **Continue**.
3. Pada dialog **OAuth client created**, pilih **Download JSON** sebelum menutup dialog. Jika peramban tidak menawarkan dialog lokasi, atur agar menanyakan lokasi unduhan sebelum mengunduh. Simpan langsung sebagai `client.oauth.json` pada lokasi privat tahap 2. Periksa nama dan lokasi saja. Jangan membuka isi berkas untuk disalin. Bila unduhan masuk ke lokasi tersinkron atau sudah tersebar, hentikan dan tangani paparannya sebelum digunakan.
4. Pilih proyek yang baru dibuat pada pemilih proyek di bagian atas [Google Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com). Klik **Enable** atau periksa **Manage** bila sudah aktif. Buka [Data Access](https://console.cloud.google.com/auth/scopes) di proyek yang sama. Jika tersedia, pilih **Add or Remove Scopes**, cari atau masukkan `https://www.googleapis.com/auth/drive.file`, centang izin tersebut saja, lalu **Update → Save**. Program tetap harus meminta dan memeriksa lingkup yang sama. Jika tampilan Personal tidak meminta deklarasi scope, jangan beralih mode. Konfirmasikan lingkup saat pemeriksaan OAuth.
5. Di [Google Workspace Dashboard](https://console.cloud.google.com/workspace-api/dashboard) atau [kuota Drive API](https://console.cloud.google.com/apis/api/drive.googleapis.com/quotas), pilih proyek dan periksa **Standard** serta batas yang ditampilkan. Jangan klik **Enable billing**, **Link billing account** atau peningkatan tier. Hentikan bila penyiapan meminta penagihan.

Personal mode hanya untuk akun pembuat, tidak membutuhkan daftar pengguna uji, dan tidak memiliki kedaluwarsa pengujian tujuh hari. Pemilihan ini permanen untuk proyek tersebut. Pertahankan proyek dan klien yang sama untuk pemulihan akses. [Petunjuk resmi Personal mode](https://support.google.com/cloud/answer/15544987) · [Lingkup Drive](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)

### Pilihan cadangan bila Personal mode tidak tersedia

Gunakan jalur ini hanya setelah pemilik menyetujui pilihan **External**. Untuk proyek yang sudah ada, periksa proyek, klien dan arsip asal sebelum membuat pengganti.

1. Buka [New Project](https://console.cloud.google.com/projectcreate), isi **Project name** dengan `XAUUSD QuantLab Archive`, terima **Project ID** unik yang disarankan, pilih **No organization** jika tersedia, lalu **Create**. Pilih proyek baru di bagian atas. Buka [Google Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com) dan pilih **Enable**.
2. Buka [Branding](https://console.cloud.google.com/auth/branding). Jika belum disiapkan, klik **Get Started**. Isi **App name** dengan `XAUUSD QuantLab Archive` dan **User support email** dengan akun yang dikendalikan pemilik. Pilih **Next → External → Next**. Isi **Contact Information** dengan alamat pemilik yang aktif, pilih **Next**, baca dan centang persetujuan bila setuju, lalu **Continue → Create**. Biarkan kolom opsional kosong jika tidak dibutuhkan.
3. Buka [Audience](https://console.cloud.google.com/auth/audience), pilih **Test users → Add users**, masukkan akun Google One pemilik saja, lalu **Save**. Pada [Data Access](https://console.cloud.google.com/auth/scopes), pilih **Add or Remove Scopes**, pilih hanya `https://www.googleapis.com/auth/drive.file`, lalu **Update → Save**.
4. Buka [Clients](https://console.cloud.google.com/auth/clients), klik **Create client → Desktop app**, isi **Name** dengan `XAUUSD QuantLab Windows`, lalu **Create → Download JSON**. Simpan seperti langkah utama. Periksa kuota dan penagihan seperti langkah utama.
5. Biarkan **Testing** untuk diagnosis singkat. Izin dan token penyegaran dengan lingkup Drive ini dapat kedaluwarsa dalam tujuh hari. Untuk pemakaian berkelanjutan, setelah persetujuan terpisah, buka **Audience → Publish app** dan ikuti konfirmasi jika konfigurasi Google mengizinkan. **In production** memperluas kelayakan persetujuan akun, sehingga pemeriksaan akun pemilik di aplikasi tetap wajib. Bila Console meminta verifikasi, hentikan untuk meninjau persyaratan. Jangan memperluas lingkup. [Penyiapan persetujuan](https://developers.google.com/workspace/guides/configure-oauth-consent) · [Masa berlaku token](https://developers.google.com/identity/protocols/oauth2#expiration)

## 4. Persetujuan OAuth dan pemeriksaan baca — 15–20 menit

**BERHENTI — minta izin pemilik sebelum membuka persetujuan OAuth.** Pada revisi saat ini belum ada perintah PowerShell untuk langkah ini. Setelah versi alat yang disetujui tersedia, gunakan petunjuk perintah pada versi tersebut. Aplikasi akan membuka peramban biasa, pemilik memilih akun yang benar dan meninjau akses `drive.file`. Hasil yang diharapkan adalah akun serta lingkup cocok, token tersimpan dengan DPAPI, dan penyegaran berhasil. Jangan memberi persetujuan bila akun atau akses yang diminta berbeda.

**BERHENTI — mulai pemeriksaan Drive hanya setelah izin untuk pemeriksaan baca.** Harapkan aplikasi melaporkan kecocokan akun, ruang bebas aktual, cadangan cloud minimal 50.000.000.000 byte setelah rencana pengujian, serta kecocokan folder dan izin. Folder yang sudah ditetapkan harus bisa diverifikasi melalui API. Untuk proyek baru, catat pemeriksaan folder sebagai tertunda. Folder akan dibuat oleh aplikasi pada tahap tulis yang telah disetujui. Bila folder terlihat di Drive, periksa **Share → General access → Restricted** dan hanya pemilik pada daftar akses. Jangan mengaktifkan berbagi melalui tautan atau publik.

## 5. Uji sintetis dan pemulihan — sesi terpisah, 30–60 menit

**BERHENTI — perlu izin terpisah untuk membuat folder, mengunggah dan mengunduh objek sintetis.** Jangan memasukkan data pasar. Gunakan alat yang telah ditinjau untuk menguji objek kecil dan berkas sintetis 25 MiB, penghentian proses, kelanjutan transfer, pencegahan duplikasi dan rekonsiliasi menurut rencana pengujian. Untuk salinan uji yang sudah disimpan oleh alat, PowerShell dapat menghitung SHA-256 secara lokal.

```powershell
$fixture = Read-Host 'Masukkan jalur lokal berkas uji sintetis yang sudah diunduh'
Get-FileHash -LiteralPath "$fixture" -Algorithm SHA256
```

Bandingkan hash penuh dengan nilai dari berkas uji asli. Pengujian pencabutan izin memerlukan persetujuan khusus pada akun/klien uji. Simpan bukti privat. `BACKUP_NOT_ESTABLISHED` tetap berlaku sampai pemulihan independen terverifikasi. Penghapusan sumber otomatis dilarang dan pilot historis `HISTORICAL_PILOT_NO_GO`.

## Bila muncul kendala

| Gejala | Tindakan |
|---|---|
| `py` tidak dikenal, versi salah atau paket tidak cocok | Periksa pemasangan peluncur Python dan lingkungan Python 3.12 x64. Gunakan paket yang telah ditinjau sebelum mengulang. |
| `access_denied`, `client_user_mismatch` atau akun berbeda | Hentikan. Gunakan akun pembuat pada Personal mode. Untuk External Testing, periksa akun pada daftar **Test users**. Jangan mengganti identitas arsip. |
| `redirect_uri_mismatch` atau peramban gagal kembali | Pastikan jenis klien **Desktop app** dan konfigurasi berasal dari proyek yang sama. Periksa kebijakan jaringan lokal dengan pengelola perangkat. Jangan menggunakan salin-tempel kode atau membuka port publik. |
| `invalid_grant` atau 401 berulang | Hentikan penulisan. Periksa masa Testing atau pencabutan izin. Hanya setelah izin diberikan, ulangi persetujuan dengan akun, klien dan folder yang sama. Pertahankan jurnal dan ID asli. |
| 403 atau 404 pada folder/objek | Periksa API aktif, akun, lingkup, ID folder dan akses aplikasi yang membuat berkas. Jangan membuat folder atau reservasi pengganti untuk mengatasi objek yang tidak terlihat. |
| 429, kuota habis atau ruang bebas kurang | Hentikan dan periksa metrik Console dan cadangan lokal/cloud. Lanjutkan hanya setelah penyebab teridentifikasi dan batas terpenuhi. |
| Hash berbeda atau duplikasi terdeteksi | Hentikan, simpan artefak dan jurnal. Jangan hapus sumber atau objek. Lakukan rekonsiliasi terpisah. |

Tindakan pemilik sekarang adalah menyetujui pekerjaan implementasi diagnostik OAuth dan DPAPI pada cabang terpisah, atau menjalankan pemeriksaan luring tahap 1 sambil menunggu. Konfigurasi Google dan semua operasi Drive tetap tertunda.
