# Eksekusi native ronde 2 — 12 Desember 2026: MT5, GOLDmicro, data, backup B7, storage, temp, OAuth, environment

> **v1.50.** Rekonsiliasi #80 pada 13 Des dengan #79 (`00eac4a`). Bukti native dilaporkan owner. Preflight gagal pada RAM dan jam. B7 NOT ESTABLISHED. Manifest historis mencakup holdout sehingga tidak boleh digunakan untuk transfer. D-01 dan D-02 tetap terbuka. Nomor versi di bawah mengikuti snapshot 12 Des. #78 memakai v1.48 dan #79 v1.49 di main.
>
> Skrip awal pada `f259565` membaca byte untuk SHA-256, tanpa perlu mengurai bar. Klaim tidak ada akses isi tidak dapat diverifikasi dari manifest. Pengaman baru menolak G1-SEALED sebelum pencarian berkas. JSON asli dipertahankan untuk audit, tanpa otorisasi upload atau restore.

Sesi Claude Code lokal di laptop owner, mengikuti mandat "Native Execution Round 2" dari owner. Branch
`claude/native-round2-20261212`, ditumpuk di atas `ddd18db` (log v1.48, branch `claude/native-oa-nat-02-20261212`,
belum ada PR), di worktree terpisah `%LOCALAPPDATA%\QuantLab\native-r2-20261212`. `main` = `2bfa0ab` (PR #75).
PR terbuka saat sesi: #76 (v1.46), #77 (v1.47), #78 (Q21–Q23, juga memakai **v1.48**). Sesi ini memakai **v1.49**.
Bukti mentah: [`owner_evidence_20261212_r2/`](owner_evidence_20261212_r2/README.md).

**Tidak ada order, `order_check`, pilot, collector, backtest, akses isi holdout, unduhan tick/histori, upload,
backup aktual, eviction, penghapusan, perubahan DNS/firewall/jam/daya/keamanan, instalasi software, atau perubahan kode.**
Satu peluncuran terminal MT5 (tanpa argumen login) lalu ditutup normal. Perintah Drive hanya read-only.
OA-NAT-03, review independen OA-NAT-02, dan desain timeout L8 tidak disentuh (ditangani Claude Cloud).

**Jaringan sesi ini: Wi-Fi kantor "GUEST".** Ini ternyata akar masalah MT5 (§3) dan juga mengganggu git dan OAuth.
Jam laptop tertinggal ±3.752 dtk (±62 menit); semua jam di bawah adalah jam lokal laptop.

## 1. Ringkasan eksekutif

- **MT5 tidak tersambung karena jaringan kantor**, bukan karena akun, password, server broker, atau terminal. Wi-Fi
  GUEST hanya membuka TCP 80/443/53, memblokir port lain dan NTP (UDP 123), DNS DHCP-nya timeout, dan jawaban DNS
  difilter. Terminal tidak pernah membuka satu socket pun ke server. Akun yang sama login normal 10–11 Des dari
  jaringan lain. Ini juga menjelaskan kenapa jam tidak bisa sinkron. Owner: malam ini memakai Wi-Fi non-kantor.
- **GOLDmicro belum bisa diinventaris ulang** (terminal offline). Bukti 11 Des tetap berlaku: akun demo ini tidak punya
  `GOLDmicro`, dan portal owner hanya menawarkan Standard dan Ultra Low Standard. Tabel 36 skenario USD 100 tidak dihitung
  ulang karena tidak ada spec baru. Asumsi kontrak tidak diubah.
- **Data lokal:** tiga CSV, hash identik dengan catatan akuisisi. M5 dan tick tidak ada. `XAUUSD_M15.csv` mencampur
  validasi 2023–2024 dengan holdout dalam satu berkas tanpa pemisahan fisik (temuan D-01). Phase 04 belum siap.
- **Backup B7:** rencana dan manifest perencanaan (70 berkas, 80,9 MB) siap direview. Tidak ada upload.
- **Storage:** 54 hari = (150,8 − 20) ÷ (1,1 × 2 × 1,1). 137 hari mengabaikan reserve, staging, dan temp. B7 harus
  ada paling lambat hari ke-24 sejak collector mulai.
- **Temp:** 1,6 GB = W-NAT 11 Des (861 MB) + pytest Drive (839 MB). ±1,9 GB kandidat cleanup, ±193 MB KEEP.
- **OAuth:** token masih berlaku hari ini; jalur fail-safe kode 4 teramati native saat DNS gagal. Perkiraan
  kedaluwarsa mode Testing **17 Des ±22:00 WIB**. Runbook §9.
- **Windows:** Python 3.12.10 cocok dengan CI Windows; tidak ada paket yang menyimpang dari pin. `pwsh` tidak ada →
  5 tes `windows_store` error (ENV-PWSH-01). Baterai 0% kritis. Skrip preflight baru: hari ini GAGAL 2 syarat (RAM, jam).

## 2. Status tugas

| Tugas | Hasil | Status |
|---|---|---|
| 1. Koneksi MT5 | Akar masalah: kebijakan egress dan DNS Wi-Fi kantor | **DIAGNOSED — BLOCKED (butuh jaringan non-kantor)** |
| 2. GOLDmicro | Tidak bisa dibaca ulang; bukti 11 Des: tidak ada | **BLOCKED** (tetap: tidak tersedia di akun ini) |
| 3. Audit data lokal | Metadata, SHA-256, format, kesenjangan gate Phase 04 | **DONE** (2 temuan) |
| 4. Persiapan B7 | Rencana, eksklusi, manifest perencanaan lokal | **DONE — menunggu review dan izin** |
| 5. Kapasitas | Rekonsiliasi 54 vs 137 hari, 3 skenario, 5 horizon | **DONE** |
| 6. Temp 1,6 GB | KEEP / CANDIDATE / UNKNOWN | **DONE** (tidak ada yang dihapus) |
| 7. OAuth | Status, fail-closed, runbook 17 Des | **DONE** (mode Testing tidak bisa diverifikasi dari laptop) |
| 8. Environment | Inventaris + preflight | **DONE** (preflight hari ini GAGAL 2/14) |

## 3. Tugas 1 — koneksi MT5

Bukti: [diagnosa](owner_evidence_20261212_r2/net/diagnosa_koneksi_mt5_20261212.txt) ·
[jurnal 9–12 Des (nomor akun disamarkan)](owner_evidence_20261212_r2/mt5/jurnal_mt5_masked_20261209_12.txt) ·
[probe](owner_evidence_20261212_r2/mt5/mt5_probe_r2_attempt1.json) · cache [sebelum](owner_evidence_20261212_r2/mt5/cache_sebelum.txt)/[sesudah](owner_evidence_20261212_r2/mt5/cache_sesudah.txt).

| Pemeriksaan | Temuan |
|---|---|
| Internet | Wi-Fi "GUEST" (profil Public), IP publik 103.28.107.150. HTTPS ke Google/GitHub OK |
| Egress | TCP 80/443/53 terbuka; 22, 1443, 1950, 3000, 4444, 5000, 8080, 8443 diblokir; UDP 123 diblokir; ICMP tidak dibalas |
| DNS | Resolver DHCP 202.152.0.2 / .5.36 timeout 7 dtk; 6/35 lookup sistem gagal (`www.xm.com` 4/5). 8.8.8.8 dan 1.1.1.1 menjawab, tetapi jawaban dicegat: `portquiz.net` → 100.127.124.216 (CGNAT) lewat tiga resolver publik |
| Terminal | build 6380, proses sehat. Selama ±7 menit tidak ada koneksi TCP keluar sama sekali |
| Jurnal | 11:27:17 start → 11:27:31 `connection to XMGlobal-MT5 2 lost`. Tidak ada "authorized", tidak ada penolakan akun |
| Akun dan server | Akun identik dengan login sukses 9–11 Des (hash nomor akun sama). Sukses 10/11 Des: Access Server SG, sinkron 1644–1645 simbol, `demo account - hedging mode` |
| Python IPC | `mt5.initialize(timeout=120000)` → IPC timeout −10005 setelah 130,8 dtk. Ini akibat terminal offline, bukan sebab |
| Jam | −3.752 dtk; W32Time "Local CMOS Clock". UDP 123 diblokir, jadi NTP tidak mungkin sinkron di jaringan ini |
| AutoTrading | Tidak terbaca ulang (IPC). Terakhir 11 Des: `trade_allowed False`, `tradeapi_disabled True`. Tidak ada yang diubah |

**Klasifikasi.** Jaringan (paling mungkin). Autentikasi: tidak didukung, karena terminal tidak sampai membuka socket
dan tidak ada penolakan login. Server broker: tidak bisa diuji langsung (alamat access point terenkripsi di
`servers.dat`), tidak terbukti. Terminal: tidak didukung. Jam: faktor pengganggu, bukan penjelas utama, karena
kegagalan terjadi sebelum ada socket; dikecualikan setelah uji di jaringan lain. Mekanisme persisnya (port non-web,
DPI di 443, atau filter DNS) tidak bisa dipastikan dari sini.

Catatan: judul jendela saat terputus menulis "Netting", sedangkan API (11 Des) `margin_mode=2` dan jurnal menulis
hedging. Judul offline tidak dipakai sebagai bukti tipe akun.

**Langkah owner malam ini (satu per satu, jangan dirangkai):**
1. Sambungkan laptop ke Wi-Fi rumah (jaringan yang dipakai 10–11 Des) atau hotspot ponsel. Jangan memakai VPN atau
   akal-akalan di jaringan kantor.
2. Buka MT5 (`C:\Program Files\MetaTrader 5`). Tunggu pojok kanan bawah menunjukkan ping (bukan "No connection").
   Jika tetap tidak tersambung: menu **File → Login to Trade Account**, pastikan server `XMGlobal-MT5 2`, login sekali
   saja. Kalau ditolak, berhenti dan laporkan pesannya; jangan mencoba berulang.
3. Pastikan tombol **Algo Trading** di toolbar tetap mati (merah), lalu tutup MT5.
4. Sesi berikutnya menjalankan `owner_evidence_20261212_r2/mt5/mt5_probe_r2.py` sekali (read-only; berhenti otomatis
   bila AutoTrading menyala atau API trading tidak dinonaktifkan).

Sinkron jam (B22) sebaiknya dicoba di jaringan yang sama, karena NTP tidak bisa lewat Wi-Fi kantor.

## 4. Tugas 2 — GOLDmicro

- Snapshot spec, inventaris simbol, dan tipe akun **tidak bisa diambil** (terminal offline). Skrip sudah disiapkan:
  inventaris semua simbol `GOLD`/`XAU`, kolom `visible_in_market_watch` (membedakan "tersembunyi di Market Watch" dari
  "tidak ada"), `goldmicro_present`, `trade_mode`, `margin_mode`, spec lengkap, margin 0,01 lot via `order_calc_margin`
  (aritmetika, bukan order).
- Bukti yang berlaku: ekspor 11 Des menyebut simbol emas di akun ini hanya `GOLD`, `GOLD24-7`, `XAUEUR`, `XAUJPY`,
  `XAUCNH`. `symbols_get()` mengembalikan juga simbol yang disembunyikan dari Market Watch, jadi ketiadaan `GOLDmicro`
  di ekspor itu berarti tidak ditawarkan di akun, bukan sekadar disembunyikan (akan dikonfirmasi ulang dengan kolom
  `visible` saat online).
- Tipe akun: portal owner hanya menawarkan demo Standard dan Ultra Low Standard (K5). Sumber publik menyebut XM punya
  akun Micro di MT4/MT5 dengan lot 1.000 unit, tetapi **ukuran kontrak emasnya tidak terkonfirmasi** dari dokumen XM
  (pencarian web 12 Des hanya menemukan artikel pihak ketiga, tanpa spec emas XM). Butuh jawaban CS XM (pertanyaan disiapkan v1.46) atau spec
  simbol dari akun Micro.
- Tabel 36 skenario USD 100 **tidak dihitung ulang**: tidak ada spec baru. Tabel v1.48 (GOLD 100 oz/lot) tetap
  berlaku: pada risiko 1% tidak ada jarak SL ≥ 5 USD/oz yang muat 0,01 lot. Asumsi 1 oz tidak dipakai.

## 5. Tugas 3 — data historis lokal

Bukti: [audit](owner_evidence_20261212_r2/data/audit_kesiapan_data_20261212.txt) ·
[hash dan format](owner_evidence_20261212_r2/data/hash_format_20261212.txt). Hanya metadata: SHA-256, header, encoding,
jumlah baris. Rentang dari laporan `cekdata` yang ada, bukan dari isi CSV. Tidak ada baris harga yang dibaca.

| Berkas | TF | Rentang (server) | Baris | Encoding | SHA-256 vs catatan | Holdout |
|---|---|---|---|---|---|---|
| `XAUUSD_M15.csv` | M15 | 2023-01-03 → 2026-12-08 | 92.934 | ASCII, TAB | `df7bcb69…` cocok | **ya** |
| `XAUUSD_M15_2020_2022.csv` | M15 | 2020-01-02 → 2022-12-30 | 70.905 | **UTF-16LE** | `335d2db9…` cocok | tidak |
| `XAUUSD_M1_2020_2022.csv` | M1 | 2020-01-02 → 2022-12-30 | 1.062.423 | ASCII, TAB | `a5d935ee…` cocok | tidak |
| M5, tick bid/ask | — | — | — | — | **tidak ada** | — |

Provenance: export MT5 owner dari `XMGlobal-MT5 2`, harga BID bar, zona `Europe/Athens` (cekdata; D-TZ #77).
Tidak ada manifest provenance mesin.

- **D-01 (MEDIUM, holdout):** `XAUUSD_M15.csv` mencampur validasi 2023–2024 dengan holdout 2025-01-01..2026-12-01 di
  folder yang sama dengan data development. Guard kode menolak holdout, tetapi Q10 mensyaratkan pemisahan fisik, dan itu
  belum ada. Berkas tidak dipecah atau dipindah (butuh keputusan owner/kustodian).
- **D-02 (LOW):** encoding campur; manifest Phase 04 harus mencatat encoding.
- Belum tersedia untuk gate Phase 04: B2 tick, M5, partisi non-holdout terpisah + manifest, B3 kalender point-in-time,
  B17 spec qualified, B19 pembanding OHLC, L5 izin, B5 re-freeze. **Kesiapan: development 2020–2022 siap untuk L5
  setelah izin; Phase 04 BELUM SIAP.**

## 6. Tugas 4 — persiapan backup independen B7

Arsitektur yang sudah ada di kode: Google Drive = **arsip primer** (`archive.py`); backup independen = **AWS S3 di
failure domain lain**, dibuktikan dengan *restore receipt* bertanda tangan Ed25519 dari verifier terpisah setelah akses
primer dimatikan (`backup.py`, `backup_attest.py`). Upload/restore sintetis v1.48 hanya membuktikan mekanisme primer.

**Manifest perencanaan** ([skrip](owner_evidence_20261212_r2/backup/manifest_rencana.py) ·
[hasil](owner_evidence_20261212_r2/backup/manifest_rencana_20261212.json)): sistem belum punya dry-run untuk dataset
owner, jadi skrip lokal ini hanya mendaftar berkas, ukuran, dan SHA-256. Ia berhenti (fail-closed) bila ada path
terlarang atau pola rahasia di dalam cakupan. Tidak ada transfer.

| Grup | Isi | Berkas | Ukuran | Kelas |
|---|---|---|---|---|
| G1-DEV | M15 + M1 2020–2022 | 2 | 73,8 MB | WAJIB |
| G1-SEALED | `XAUUSD_M15.csv` (berisi holdout) | 1 | 5,8 MB | WAJIB, blob tersegel: tidak dipecah atau dibaca; restore hanya ke lokasi terpisah |
| G2-CEKDATA | laporan cekdata | 3 | 7,5 KB | WAJIB |
| G3-EVIDENCE | `%USERPROFILE%\xauusd_evidence` | 64 | 1,24 MB | WAJIB (scan: 0 nomor akun, 0 pola token/password) |
| G5 (nanti) | journal/partisi collector | — | ±1,1 GiB/hari (estimasi) | WAJIB setelah collector berjalan; lewat `archive.py` |

**Tidak boleh dicadangkan:** `DriveOAuth\state.dpapi`, `client.oauth.json`, `installation.*`, `.capture.lock`;
konfigurasi MT5 (`accounts.dat`, `servers.dat`, `common.ini` — kredensial); jurnal MT5 mentah (nomor akun); venv,
worktree, `.git` (sudah di GitHub); folder temp; berkas pribadi di luar proyek. Cache tick MT5 (2,3 GB) **tidak masuk**
tanpa keputusan I1/I2 owner (hak simpan data broker).

| Butir | Rencana |
|---|---|
| Checksum | SHA-256 per berkas di manifest; diverifikasi ulang setelah upload (readback) dan setelah restore (`Get-FileHash`, di luar Python) |
| Staging | Tidak perlu salinan untuk G1–G3 (80,9 MB, berkas tidak berubah); collector memakai staging `archive.py` |
| Restore | Ke direktori baru, absolut, di luar repo dan folder privat (pola `restore` v1.48); G1-SEALED ke lokasi terpisah dari data development |
| Retensi (usulan, keputusan owner) | Berkas mentah tidak pernah ditimpa (dialamatkan dengan SHA-256); minimal 2 salinan di failure domain berbeda sebelum eviction lokal apa pun; uji restore berkala |
| Waktu/bandwidth | Ukuran nyata 80,9 MB: ±1,6 menit naik (±0,85 MB/s, v1.48), ±1,1 menit turun (±1,25 MB/s). Collector 1,1 GiB/hari ≈ 23 menit naik + 16 menit uji restore per hari. Angka dari jaringan sesi v1.48, bukan Wi-Fi kantor |
| Syarat sebelum backup aktual | (1) review independen `9e8a188`/`3da96a4`; (2) OA-NAT-03 diselesaikan atau diterima tertulis; (3) owner menyetujui manifest per SHA-256; (4) keputusan perlakuan G1-SEALED; (5) failure domain kedua (S3) disiapkan dan diizinkan; (6) token OAuth tidak dalam jendela kedaluwarsa (§9); (7) izin tertulis terpisah untuk upload |

**Kesiapan backup aktual: NOT READY.** B7 tetap NOT ESTABLISHED.

## 7. Tugas 5 — kapasitas penyimpanan

Bukti: [skrip](owner_evidence_20261212_r2/storage/rekonsiliasi_kapasitas.py) ·
[hasil](owner_evidence_20261212_r2/storage/rekonsiliasi_kapasitas.txt). Laju 1,1 GiB/hari adalah estimasi R5.1
(journal nyata masih 0 B). C: bebas sekarang 150,2 GiB.

| Komponen | GiB |
|---|---|
| Kapasitas mentah C: | 150,8 |
| − safety reserve Windows | 20,0 |
| = kapasitas efektif | 130,8 |
| − restore scratch (sekali, 1 hari data) | 1,1 |
| Pertumbuhan harian: mentah 1,1 + staging 1,1 (duplikasi penuh, belum boleh dilepas) + temp 10% × 2,2 = 0,22 | **2,42 / hari** |
| Backup/arsip (Drive, S3) | remote, 0 lokal |

**54 vs 137:** 137 = 150,8 ÷ 1,1, yaitu seluruh ruang mentah tanpa reserve, staging, atau temp. 54 = 130,8 ÷ 2,42.
Staging adalah faktor terbesar (tanpa staging: 108 hari); reserve memotong 18 hari.

| Hari | A: tanpa eviction (kini) | B: staging dilepas setelah upload terverifikasi | C: eviction, simpan 14 hari | Drive (mentah) |
|---|---|---|---|---|
| 7 | 18,0 (14%) | 10,8 (8%) | 10,8 (8%) | 7,7 (2%) |
| 30 | 73,7 (56%) | 38,6 (30%) | 19,3 (15%) | 33,0 (8%) |
| 90 | 218,9 — **penuh** | 111,2 (85%) | 19,3 (15%) | 99,0 (25%) |
| 180 | penuh | 220,1 — **penuh** | 19,3 (15%) | 198,0 (51%) |
| 365 | penuh | penuh | 19,3 (15%) | 401,5 — **penuh (103%)** |

Habis: A hari ke-54, B hari ke-107, C stabil; Drive hari ke-355. **Kapan eviction perlu:** peringatan hari ke-24
(sisa < 30 hari), keputusan wajib hari ke-40, collector harus berhenti hari ke-47 (skenario A, dihitung dari hari
pertama collector menulis). Karena eviction tanpa B7 dilarang, B7 harus ESTABLISHED paling lambat hari ke-24. Drive
satu akun juga habis dalam setahun tanpa kompresi. Eviction tidak diaktifkan.

## 8. Tugas 6 — temp

Bukti: [audit](owner_evidence_20261212_r2/temp/audit_temp_20261212.txt). Pemilik ACL semua folder: akun owner.
Tidak ada yang direferensikan kode atau runbook `docs/`; referensi hanya di laporan bukti.

| Kelas | Isi | Ukuran |
|---|---|---|
| KEEP | `native-tmp-20261212` (log mentah ber-SHA v1.48), `dciqa-ab-20261212` (A/B v1.47), `restore-20261212-a8736be` (sampai review), `venv313-dciqa-diag`, tiga folder tes DC-IQA-01 yang gagal di `wnat-tmp-20261211-*\05c\test_in_deadline_recovery_late0` | ±193 MB |
| CANDIDATE FOR CLEANUP | `wnat-tmp-20261211-212837\lain` (561 MB), sisa `05c` tiga run (±299 MB), `drive-tmp-3661a0` (210 MB), `%TEMP%\pytest-of-Aitecf\pytest-11/12/13` (839 MB) | ±1.909 MB |
| UNKNOWN | `diag-tmp-dc1..10`, `wnat-tmp-dc-1..5` (±4 MB, diagnosis v1.46); `pytest-2/-3/-current` 8 Des (ACL menolak akun owner) | ±4 MB + ? |

Syarat cleanup: izin tertulis owner, konfirmasi Claude Cloud bahwa basetemp 05c 11 Des tidak dibutuhkan untuk
DC-IQA-01, dan hanya daftar di atas.

## 9. Tugas 7 — OAuth

Bukti: [transkrip](owner_evidence_20261212_r2/oauth/transkrip_oauth_20261212.txt).

| Butir | Temuan |
|---|---|
| Kondisi hari ini | `preflight` OK; `inspect` pertama **exit 4 `TOKEN_ENDPOINT_UNAVAILABLE_RETRY`** (DNS kantor); `reconcile` OK; `inspect` ulang `READ_ONLY_OK free_bytes=418934025507 folder=verified`; `refresh` `REFRESH_VERIFIED` |
| Mode Testing | Tidak bisa dibaca dari laptop tanpa Google Cloud Console; laporan 11 Des dan runbook §2 menyebut External Testing. **Tidak diverifikasi** |
| Perkiraan kedaluwarsa | Grant terbit ±10 Des 22:08 (`installation.locked`) → +7 hari = **17 Des ±22:00 WIB** (bila Testing) |
| Perilaku saat kedaluwarsa | `invalid_grant` → `AuthorizationExpired` → **exit 2 `AUTHORIZATION_REQUIRED_OR_REFUSED`**; tidak ada tulisan Drive; state tidak dihapus. Fail-closed (kode, `oauth_windows.py:273`) |
| Gangguan jaringan | `OSError` termasuk DNS → `ConnectionError` → exit 4, grant disimpan. **Teramati native hari ini** |
| Dampak ke backup | Upload/restore apa pun gagal tertutup sampai `reauthorize`. Jangan menjadwalkan backup yang melewati 17 Des tanpa reautorisasi |

**Runbook owner untuk 17 Des** (jaringan non-kantor, PowerShell biasa, satu langkah per kali):
1. **Sebelum 17 Des** (misal 15–16 Des), jalankan `refresh` lalu `inspect`. Harapkan `REFRESH_VERIFIED` dan
   `READ_ONLY_OK`. Ini tidak memperpanjang refresh token mode Testing; tujuannya memastikan semua sehat sebelum batas.
2. Setelah 17 Des ±22:00, jalankan `inspect`.
   - `READ_ONLY_OK`: proyek ternyata bukan Testing atau token masih berlaku. Catat tanggalnya, selesai.
   - exit 4 `TOKEN_ENDPOINT_UNAVAILABLE_RETRY`: masalah jaringan, **bukan** kedaluwarsa. Jangan otorisasi ulang; ganti
     jaringan, ulangi.
   - exit 2 `AUTHORIZATION_REQUIRED_OR_REFUSED`: lanjut ke langkah 3.
3. `reauthorize` dari terminal interaktif, akun Google yang sama, klien asli. Periksa akun dan scope `drive.file` di
   peramban. Harapkan `REAUTHORIZED_RECONCILED`.
4. `reconcile` lalu `inspect`. Harapkan `READ_ONLY_RECONCILED` dan `READ_ONLY_OK … folder=verified`.
5. Jangan mencabut token, mereset folder privat, atau mengubah Console. Pindah ke Personal/Production adalah keputusan
   terpisah.

Perintah (dari folder `DriveOAuth-main060ab84` atau worktree kode yang direview):
`& $python -m scripts.low_storage.drive_diagnostic refresh|inspect|reauthorize|reconcile`.

## 10. Tugas 8 — environment Windows

Bukti: [inventaris](owner_evidence_20261212_r2/env/inventaris_env_20261212.txt) ·
[preflight](owner_evidence_20261212_r2/env/preflight_uji_native.ps1) · [contoh hasil](owner_evidence_20261212_r2/env/preflight_contoh_20261212.txt).

- **Python:** 3.12.10 dan 3.13.2 terpasang. CI memakai 3.12 (Windows 3.12.10). Semua venv 3.12.10 sama dengan CI dan
  **0 paket menyimpang dari pin**. Venv 3.13 hanya untuk diagnosis DC-IQA-01 (QPC). Hasilnya bukan bukti kualifikasi,
  dan venv itu tidak punya pyarrow/duckdb/realtime. `python` di PATH bergantung shell (PowerShell VS Code → `.venv`
  checkout bersama; Git Bash → Python312), jadi uji native wajib memanggil interpreter venv dengan path lengkap.
- **PowerShell:** 5.1.26100 ada; `pwsh` tidak ada (keputusan owner). Lima error =
  `test_windows_dpapi_roundtrip_and_corruption`, `_refuses_overbroad_acl`, `_atomic_replace_failure`,
  `_installation_and_archive_locks_are_distinct`, `_protected_archive_end_to_end` (fixture `windows_store` memanggil
  `pwsh.exe`). **ENV-PWSH-01 (LOW):** CI memvalidasi blok ACL runbook di PowerShell 7, padahal owner menjalankannya di
  5.1. Itu celah cakupan, bukan bug yang terbukti.
- **Sumber daya:** RAM bebas 1,10–1,33 GiB dari 7,85; CPU 8–22% (VS Code, Chrome); C: 150,2 GiB.
- **Daya:** AC online, **baterai 0% "Low, Critical"**, Fast Startup aktif, uptime 11 jam. Charger tercabut = mati
  seketika = jam mundur (B22).
- **Preflight** (read-only; 14 syarat): SHA terpatok, worktree bersih, bukan checkout bersama, Python 3.12.10,
  `pip check`, RAM ≥ 2 GiB, disk ≥ 40 GiB, CPU ≤ 25%, MT5 tertutup, charger, W32Time, selisih jam ≤ 2 dtk, plus info
  basetemp. **Hari ini GAGAL 2:** RAM 1,33 GiB dan W32Time tidak sinkron. Uji native berikutnya jangan dimulai sebelum
  preflight exit 0 (tutup Chrome/VS Code yang tidak perlu; sinkron jam di jaringan non-kantor).

## 11. Defect dan temuan baru

| ID | Severity | Ringkasan | Status |
|---|---|---|---|
| ENV-NET-1212 | HIGH (lingkungan, memblokir Tugas 1–2) | Wi-Fi kantor: egress hanya web, NTP diblokir, DNS DHCP timeout, DNS difilter. MT5 tidak bisa tersambung, jam tidak bisa sinkron | OPEN → owner (jaringan lain) |
| D-01 | MEDIUM | `XAUUSD_M15.csv` mencampur validasi dan holdout tanpa pemisahan fisik | OPEN → owner/kustodian |
| D-02 | LOW | Encoding CSV campur (UTF-16LE vs ASCII) | OPEN → catat di manifest |
| ENV-PWSH-01 | LOW | Fixture Windows memakai `pwsh`, owner memakai PS 5.1 | OPEN → engineering/owner |
| ENV-POWER-1212 | INFO | Baterai 0% kritis di AC; tidak ada cadangan daya | dicatat ke B22 |
| LOG-VER-1.48 | INFO (proses) | Dua catatan v1.48 berbeda: PR #78 dan `ddd18db` | RESOLVED pada v1.50 |

Tidak ada defect kode baru yang terbukti.

## 12. Blocker yang berubah

- **B17/L4:** penyebab snapshot BLOCKED kini terdiagnosis (jaringan kantor), bukan akun atau broker. Status tetap.
- **B22:** penyebab tambahan: di jaringan kantor NTP (UDP 123) diblokir, jadi W32Time tidak bisa sinkron sama sekali.
- **B7:** rencana dan manifest perencanaan siap; status tetap NOT ESTABLISHED.
- **B4:** OAuth berlaku per 12 Des; batas Testing ±17 Des dicatat; jalur exit 4 teramati native.
- **B2/B18/B19, Phase 04:** tidak berubah; D-01 ditambahkan ke syarat pemisahan fisik.
- **B20/L8:** tidak dijalankan; preflight baru menjadi syarat masuk.

Gate tidak berubah: Phase 04 BLOCKED / NOT AUTHORIZED, pilot NO-GO, trading demo/live tidak diotorisasi, holdout
terkunci, backup NOT ESTABLISHED, profitabilitas UNKNOWN.

## 13. Keputusan yang dibutuhkan owner

1. Malam ini: jalankan MT5 dari jaringan non-kantor (§3), lalu izinkan satu probe read-only di sesi berikutnya.
2. Coba sinkron jam di jaringan yang sama; putuskan penggantian baterai atau UPS sebelum pilot.
3. D-01: cara memisahkan holdout secara fisik dari `XAUUSD_M15.csv` (siapa, di mana, kapan), tanpa membuka isinya.
4. B7: setujui atau ubah manifest (G1–G3) dan perlakuan G1-SEALED; tentukan failure domain kedua (S3 atau lainnya).
5. OAuth: tetap Testing (reauthorize tiap 7 hari) atau pindah mode. Langkah 17 Des di §9.
6. Cleanup temp ±1,9 GB (§8): izin tertulis setelah konfirmasi Claude Cloud.
7. ENV-PWSH-01: pasang PowerShell 7 atau minta engineering menambah fallback PS 5.1 di fixture.
8. Duplikasi versi diselesaikan pada rekonsiliasi #80.

## 14. SHA dan branch

| Peran | Nilai |
|---|---|
| `main` saat sesi | `2bfa0ab50f6c92a69da147da3788c9fc9997e91a` |
| Basis branch (v1.48) | `ddd18db26f6064ecb026c655e3685ad340f8f633` (`claude/native-oa-nat-02-20261212`) |
| Branch sesi ini | `claude/native-round2-20261212` (commit dan URL PR di laporan akhir sesi) |
| Kode yang dipakai `drive_diagnostic` | `ddd18db` (berisi `9e8a188`, `3da96a4`) |
| Data | `df7bcb69…`, `335d2db9…`, `a5d935ee…` (lengkap di bukti) |

## 15. Rekomendasi lanjutan

1. Sesi malam ini (jaringan non-kantor): probe MT5 → inventaris GOLD → bila `GOLDmicro` ada, hitung ulang 36 skenario
   dengan spec aktual; sinkron jam; preflight.
2. Claude Cloud: OA-NAT-03, review `9e8a188`/`3da96a4`, kontrak deadline DC-IQA-01 (tetap di jalurnya). Tambahan
   kecil: putuskan ENV-PWSH-01.
3. Owner + engineering: desain pemisahan fisik holdout (D-01) dan manifest partisi untuk checker Q10.
4. Sebelum collector dijalankan: B7 harus punya failure domain kedua; jam hitung 24 hari dimulai di hari pertama collector.
5. Tetapkan kebiasaan: jangan menjalankan uji native atau OAuth kritis dari Wi-Fi kantor.
