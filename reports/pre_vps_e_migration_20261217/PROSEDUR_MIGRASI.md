# Prosedur migrasi laptop → Windows VPS: MT5, Python, konfigurasi collector, Google Drive

Pelengkap sisi laptop untuk [`deployment/vps/docs/INSTALL_RUNBOOK.md`](../../deployment/vps/docs/INSTALL_RUNBOOK.md).
Runbook itu tetap menjadi sumber langkah VPS. Dokumen ini memetakan keadaan laptop (inventaris
[README §3](README.md#3-inventaris-laptop-butir-1)) ke tindakan di VPS, dan menegaskan apa yang **tidak** disalin.

Semua langkah dijalankan owner. Masing-masing butuh izin tertulis tersendiri: sewa VPS, mandat transfer bukti,
grant OAuth, probe MT5, mandat collector. Dokumen ini tidak memberi izin apa pun.

## 0. Prinsip

1. **Bangun ulang, jangan salin.** Kode berasal dari GitHub pada SHA terpatok, Python dari NuGet PSF terpatok,
   paket dari lock ber-hash, dan MT5 dari installer broker. Login diketik owner, grant OAuth dibuat baru.
2. **Laptop tetap utuh sebagai cadangan.** Tidak ada penghapusan, termasuk lane `DriveOAuth-OA-NAT-03-*`, folder
   `restore-*`, worktree lama, instalasi MT5 dan basetemp. Pembersihan adalah keputusan owner yang terpisah.
3. **Tidak ada rahasia yang bergerak** lewat repo, chat, e-mail, USB, Drive atau salinan berkas. Itu mencakup
   `client.oauth.json`, `state.dpapi`, login atau password MT5, `accounts.dat`, nomor akun dan ID Drive.
4. **Data pasar tidak bermigrasi lewat salinan.** Akuisisi di VPS memakai pipeline dengan batas holdout di kode
   (#122) dan mandat data sendiri.
5. **Jam laptop dicek dulu.** Sebelum membuat cap waktu, manifest atau transfer dari laptop, pastikan
   `w32tm /query /status` menunjukkan `Last Successful Sync Time` sesudah waktu menyala (CLK-BOOT-01, README §6).

## 1. MT5

| Di laptop | Tindakan VPS | Jangan |
|---|---|---|
| Dua instalasi: `Program Files\MetaTrader 5` (build 6380) dan `Program Files\XM Global MT5` (build 6230) | Satu instalasi baru dari situs broker ke `C:\QuantLab\mt5`, `/portable`, tanda tangan MetaQuotes `Valid` (runbook §6.1–6.2, gate S14) | menyalin folder instalasi |
| `config\accounts.dat`, `common.ini`, `servers.dat`, `terminal.ini` | owner login **demo** `XMGlobal-MT5 2` dengan mengetik sendiri di sesi RDP sebagai `quantlab` (runbook §6.3) | menyalin `config\`, menempel login lewat chat atau berkas |
| `bases\XMGlobal-MT5 2\ticks\GOLD`, `history\GOLD` | biarkan terminal VPS mengunduh riwayat sendiri. Data riset diambil lewat `ekspor-dev` dengan mandat | menyalin `bases` (mencakup tanggal holdout) |
| `trades\<akun>` | tidak ada padanan, dibuat terminal | menyalin |
| EA non-bawaan di `MQL5\Experts` instalasi XM | tidak ada. VPS: Algo Trading OFF | memasang EA apa pun |
| Opsi: Algo Trading OFF, *Disable automatic trading via external Python API*, GOLD di Market Watch | atur ulang manual (runbook §6.4), verifikasi lewat probe V7 dengan izin | menganggap pengaturan laptop terbawa |
| Build 6380 | catat build VPS (Help → About) ke bukti. Beda build dicatat, bukan gate | mematok build |

Urutan:

1. Laptop: tutup MT5. Tidak ada langkah lain di laptop, dan tidak ada yang disalin.
2. VPS: runbook §6 langkah 1–7 sebagai `quantlab`, lalu dry-run Deploy sampai S01–S14 `[SESUAI]`.
3. Jangan menjalankan collector atau probe di dua mesin sekaligus pada akun dan simbol yang sama. Laptop
   tidak punya collector terpasang (README §3.1), jadi risiko ini baru muncul bila owner memulainya.
4. V7 (probe read-only) hanya dengan izin probe tersendiri. Bandingkan spec `GOLD` dengan ekspor 11 dan 14 Des,
   bukan dengan berkas yang disalin.

## 2. Python

| Di laptop | Tindakan VPS |
|---|---|
| Python 3.12.10 dan 3.13.2 per-user (`py` launcher) | hanya 3.12.10 x64 dari paket NuGet PSF, SHA-256 `0eb85c2d…` (S10). 3.13 tidak dipasang (hanya untuk diagnosis laptop) |
| 10 venv di worktree (path absolut tertanam di `pyvenv.cfg` dan `Scripts\`) | venv baru per SHA di `C:\QuantLab\venv\<sha12>` dari lock (S13). Venv **tidak** dipindah |
| `pip freeze` venv kandidat `final-963f084` dan venv pilot | bandingkan `pip freeze` VPS (disimpan S13 di Evidence) dengan [`bukti/dependensi_laptop_vs_lock_vps.txt`](bukti/dependensi_laptop_vs_lock_vps.txt). Setiap selisih dicatat di bukti V0 |
| git 2.56, `core.autocrlf=true` (penyebab WIN-PIN-01) | git ≥ 2.45, clone dengan `core.autocrlf=false` (S12) |
| Node 22.23.4 | tidak diperlukan di VPS (hanya parity web) |
| PowerShell 5.1, tanpa `pwsh` | PS 5.1 bawaan Server (ENV-PWSH-01 lulus di 5.1) |

**Gate sebelum S13: MIG-E-01.** Lock VPS tidak mencakup `requirements-low-storage-backup.txt`. Sampai lock dibuat
ulang dan direview:

- `scripts/low_storage/backup.py` (`PyNaCl`) tidak akan terimpor di VPS, sehingga jalur receipt B7/V6 belum siap.
- V5 di VPS akan berjalan dengan `cryptography 51.0.1` / `google-auth 2.63.5`, berbeda dari venv tempat lane A/B/C
  laptop lulus (`50.0.0` / `2.63.6`). Hasil V5 tetap kelas bukti VPS-native, tetapi selisih ini wajib disebut.

Jangan memperbaiki lock dengan `pip install` manual di VPS. Lock dibuat ulang di repo, ditinjau, lalu SHA baru
dipatok.

## 3. Konfigurasi collector

Keadaan laptop: **tidak ada** konfigurasi collector, tugas terjadwal maupun journal nyata. Collector hanya pernah
berjalan di dalam tes (basetemp). Jadi tidak ada konfigurasi yang dipindah. Konfigurasi VPS dibuat dari template repo.

| Nilai di `C:\QuantLab\config\vps.config.psd1` | Isi | Sumber |
|---|---|---|
| `Candidate.Sha` | SHA40 yang dipatok owner, tersedia di main | keputusan owner |
| `Mt5.Server`, `Mt5.Symbol`, `Collector.Symbol` | `XMGlobal-MT5 2`, `GOLD` | template (sama dengan laptop) |
| `Collector.Environment` | `DEMO LIVE` | template |
| `Collector.Enabled`, `Mt5.AutoStart` | `$false` | runbook §4. Ubah hanya dengan mandat (§9 runbook) |
| `Paths.Data` | `D:\QuantLabData` atau volume data lain | sesuai disk VPS |
| `Time.ApplyBootTuning` | `$false` sampai owner memutuskan CLK-BOOT-01 untuk VPS | keputusan owner |

- Config tidak boleh memuat password, login, email, token atau nomor akun. Skrip menolak pola rahasia.
- `state\mandat-collector.json` ditulis owner sendiri di VPS saat mandat diberikan. Berkas ini tidak disiapkan di
  laptop dan tidak dikirim lewat chat.
- Collector VPS menolak jalan bila |offset| jam > 0,1 s. Laptop tidak pernah memenuhi ini (B22). Itu tidak
  menghalangi VPS, tetapi V1b harus lulus sebelum mandat collector dipertimbangkan.

## 4. Google Drive

| Di laptop | Tindakan VPS | Jangan |
|---|---|---|
| Store `DriveOAuth` dan `DriveOAuth-OA-NAT-03-a/b/c` (`client.oauth.json`, `state.dpapi`, `installation.*`, penunjuk objek berisi ID Drive, fixture sintetis) | store baru dibuat oleh `drive_diagnostic` di profil `quantlab`, lewat [OAUTH_GRANT_VPS.md](OAUTH_GRANT_VPS.md) | menyalin isi store mana pun. `state.dpapi` tidak bisa didekripsi di mesin lain, dan menyalin `client.oauth.json` berarti memindah kredensial |
| Objek di Drive owner: root privat dan objek sintetis lane A/B/C | tetap di Drive. Instalasi VPS membuat root privat sendiri hanya dengan izin `provision --approve CREATE_PRIVATE_ROOT` | menghapus atau memindah objek laptop di Drive |
| Lane A/B/C laptop: PASS native 15 Des, pending review independen | **tidak diulang di laptop.** V5 di VPS adalah uji kelas VPS-native dengan grant, store dan folder baru, dan butuh izin per lane | menyebut V5 sebagai pengulangan lane laptop |
| Google Drive desktop | tidak terpasang di laptop dan tidak diperlukan | memasang klien sinkron untuk folder QuantLab |

Pertanyaan terbuka sebelum V6: lihat MIG-E-04 di README §7.

## 5. Transfer bukti ber-manifest (opsional, butuh mandat)

Hanya untuk kelas M (README §4). Manifest dan hash dari [README §5](README.md#5-manifest-lokal-butir-3).

**Di laptop** (sesudah jam sinkron, PowerShell 5.1, bukan sebagai agen):

```powershell
$src = Join-Path $env:USERPROFILE 'xauusd_evidence'
$man = Join-Path $env:LOCALAPPDATA 'QuantLab\migrasi-pre-vps-e-20261217\xauusd_evidence.SHA256SUMS'
$wt  = '<worktree main yang memuat deployment\vps\scripts>'
$t   = Join-Path $wt 'deployment\vps\scripts\Test-QuantLabManifest.ps1'
# 1. Sumber masih sama dengan manifest (berkas yang dikecualikan muncul sebagai EXTRA, itu wajar di sumber)
powershell -NoProfile -ExecutionPolicy Bypass -File $t -Root $src -Manifest $man -AllowExtra `
  -ExpectedManifestSha256 9ad2f9d4f57115d913edf9eb7a575bcc820b23f219557e675764f52509a05fab
# Harapkan: RESTORE_MANIFEST_VERIFIED files=280 ... exit 0
# 2. Salin HANYA entri manifest ke folder staging baru di luar $src
$stg = '<folder staging baru>'
if (Test-Path -LiteralPath $stg) { throw 'Staging sudah ada. Pilih folder baru.' }
Get-Content -LiteralPath $man | ForEach-Object {
  $rel  = $_.Substring(66) -replace '/', '\'
  $dest = Join-Path $stg $rel
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest) | Out-Null
  Copy-Item -LiteralPath (Join-Path $src $rel) -Destination $dest
}
# 3. Staging harus persis sama dengan manifest, tanpa berkas asing
powershell -NoProfile -ExecutionPolicy Bypass -File $t -Root $stg -Manifest $man `
  -ExpectedManifestSha256 9ad2f9d4f57115d913edf9eb7a575bcc820b23f219557e675764f52509a05fab
# Harapkan: RESTORE_MANIFEST_VERIFIED files=280 extra=0, exit 0
```

Lakukan hal yang sama untuk `evidence-native-20261215.SHA256SUMS` (`c4bfbfc8…`, 1 berkas).

**Transfer:** kanal dipilih owner dalam mandat. Pipeline Drive yang ada hanya untuk fixture sintetis, dan CLI
arsip produksi belum ada (DEP-C-03). Manifest ikut bersama data. Hash manifest dibaca dari laporan ini, bukan dari
salinan yang ikut data.

**Di VPS** (sebagai `quantlab`, ke folder di bawah `C:\QuantLab\evidence\laptop-20261217\`):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$s\Test-QuantLabManifest.ps1" -Root <folder hasil transfer> `
  -Manifest <xauusd_evidence.SHA256SUMS yang ikut transfer> `
  -ExpectedManifestSha256 9ad2f9d4f57115d913edf9eb7a575bcc820b23f219557e675764f52509a05fab
```

| Keluaran | Arti |
|---|---|
| `RESTORE_MANIFEST_VERIFIED files=280 extra=0`, exit 0 | diterima |
| `MANIFEST_REFUSED`, exit 2 | manifest tertukar, CRLF atau rusak. Berhenti dan jangan baca data |
| `RESTORE_MANIFEST_FAILED`, exit 1 | ada MISSING, MISMATCH atau EXTRA. Transfer tidak diterima |

Transfer bukti laptop **bukan** V6/B7. V6 menuntut restore data lewat jalur backup dan receipt sendiri (checklist V6).
