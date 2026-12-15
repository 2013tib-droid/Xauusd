# XAUUSD QuantLab — Native Acceleration & VPS Transition Sprint (14 Des 2026, sesi malam)

> MAS-B · Angka 16 berkas mengacu pada sumber 935c36e. Manifest VPS distribusi mencakup 15 berkas karena JSON mentah probe broker dikecualikan.

Sesi Claude Code di laptop pribadi owner (Windows 11, jaringan rumah). Log v1.74. Branch
`claude/native-acceleration-vps-20261214`, basis main `bc2d4f5` (#107, v1.73). Saat mulai tidak ada PR terbuka.
CI `Situs & Uji` pada main (run 49288954582) success. Bukti tersanitasi ada di
[`owner_evidence_20261214_native_vps/`](owner_evidence_20261214_native_vps/) (`SHA256SUMS.txt`, `* -text`).

Sesi ini tidak membuka order, tidak mengaktifkan trading, tidak menyentuh holdout, berkas campuran tersegel
atau data asli owner, tidak menghapus apa pun, dan tidak mengubah konfigurasi sistem permanen.

## 1. Ringkasan eksekutif

- **Tidak ada blocker yang tertutup malam ini.** L8 tetap FAILED / PENDING NATIVE, B7 NOT ESTABLISHED, B17 OPEN,
  Phase 04 BLOCKED, pilot NO-GO, profitabilitas UNKNOWN.
- **N1 lulus setelah dua tindakan owner.** Preflight resmi gagal pertama kali karena tiga hal: RAM bebas 0,83 GiB,
  CPU 55% (Chrome terbuka) dan W32Time **Stopped/Manual**. Sesudah owner menutup Chrome dan menjalankan
  `net start w32time; w32tm /resync`, preflight lulus (exit 0). Offset NTP ≤ 2,8 ms dalam 5 sampel.
- **N2 BLOCKED.** Paket `uji_l8_native.ps1` dua kali berhenti di preflight internalnya: CPU 30% saat Chrome terbuka
  lagi, lalu 28% setelah Chrome ditutup. Rata-rata 60 detik sebelumnya 11,3%. Runbook menyatakan "gagal satu →
  berhenti", jadi tidak ada uji L8 yang berjalan. Prasyarat penerimaan juga belum ada: review independen P1-01/02
  dan keputusan EDR-L8-01. Hasil apa pun malam ini hanya akan berstatus diagnosis.
- **N3 PARTIAL. Temuan terpenting malam ini: OA-NAT-03 = H1, terkonfirmasi native pada 5/5 objek.** Google Drive
  menaikkan `version` objek baru dari 1 ke 2 tanpa request tulis, 0,4–2,1 detik setelah respons tulis, lalu
  versinya stabil. Pin versi menolak setiap objek baru sekali (`VersionChanged`). Lane A berhenti di batas runbook
  (3 resume) pada `UPLOADED_NOT_PUBLISHED`. Lane B/C tidak dijalankan karena hanya akan menabrak penolakan yang
  sama. Restore tidak dijalankan.
- **N4 PASS untuk verifikasi, B17 tetap OPEN.** Demo `XMGlobal-MT5 2` tersambung, `trade_allowed=false`,
  `tradeapi_disabled=true`, server **UTC+2** (Desember). Spesifikasi `GOLD` identik dengan 11 Des. Tidak ada
  simbol mikro. Komisi tidak tersedia lewat API. USD 100 → **12/12 TOLAK_MIN_LOT**.
- **N5 PARTIAL (hanya inventaris).** Berkas development 2020–2022 (M1/M15) sudah terpisah. Tick lokal hanya
  tersedia sejak 2022-01. M5 tidak ada. D-TZ M15, D-01/D-02, B19-2021 dan Q25 masih menunggu.
- **N6/N7 selesai sebagai dokumen.** Inventaris dependensi, komponen yang tidak portabel, prosedur provisioning,
  spesifikasi VPS dan protokol penerimaan VPS (§8–§9). Semuanya usulan dan menunggu keputusan owner.

## 2. Status N1–N7

| Tugas | Status | Inti |
|---|---|---|
| N1 Native preflight | **PASS** (setelah intervensi owner; 1 gagal tercatat) | §3 |
| N2 L8 native reliability | **BLOCKED** | preflight internal gagal 2×; prasyarat review/keputusan belum ada |
| N3 Google Drive native | **PARTIAL** | tes sintetis 40/1 xfail; lane A: H1 terkonfirmasi; lane A tidak PUBLISHED; B/C/restore tidak dijalankan |
| N4 MT5 & spec | **PASS** (verifikasi) / B17 **OPEN** | spec sama dengan 11 Des; komisi UNKNOWN; tanpa mikro |
| N5 Kesiapan data | **PARTIAL** | inventaris + rencana; tidak ada ekspor |
| N6 Kesiapan VPS | **PASS** (dokumen) | usulan; tidak ada deployment |
| N7 Handoff | **PASS** (dokumen) | §9 |

## 3. N1 — Preflight lingkungan native

Pengukuran read-only, 14 Des 21:00–21:17 WIB (14:00–14:17 UTC).

| Item | Hasil |
|---|---|
| OS | Windows 11 Home Single Language 10.0.26300, boot terakhir 12 Des |
| CPU | Intel i7-8565U, 4 core / 8 logis, maks 1.992 MHz; tidak ada throttling frekuensi (90% maks, 115% performa) |
| RAM | 7,85 GiB total; bebas 0,94 GiB (Chrome + VS Code) → 2,90 GiB setelah Chrome ditutup |
| Disk | C: 475 GiB, bebas 150 GiB |
| Daya | AC online, `Charging=True`, tetapi `RemainingCapacity=0` (FullChargedCapacity 12.936 mWh). Baterai tidak menyimpan muatan |
| Jam | W32Time **Stopped, StartType Manual** (12 Des masih Automatic Delayed). Owner menyalakan layanan dan resync dengan hak admin; StartType tidak diubah. Sesudahnya Stratum 3, sumber `pool.ntp.org`, offset −2,8…+0,6 ms (5 sampel vs `time.windows.com`), Root Dispersion 7,76 dtk sesaat setelah resync |
| Jaringan | Wi-Fi rumah (SSID disamarkan); UDP 123 terjangkau; tanpa proxy (`HTTPS_PROXY`/`ALL_PROXY` kosong) |
| PowerShell | Windows PowerShell 5.1.26100; `pwsh` tidak terpasang (ENV-PWSH-01 tidak mewajibkannya) |
| Python | 3.12.10 AMD64 (venv baru di worktree terpatok), 3.13 hanya untuk diagnosis; `pip check` bersih |
| MT5 | terminal tertutup saat preflight; paket `MetaTrader5` 5.0.6231 di venv pilot |
| Beban latar | VS Code (14 proses, host sesi agen ini), Edge WebView (5), proses `svchost`/Memory Compression saat RAM tertekan, agen keamanan endpoint (`csfalconcontainer`). Tidak ada yang dimatikan atau di-bypass |

Riwayat preflight resmi (`tools/owner/preflight_native.ps1`, semua tercatat di `env/`):

| # | WIB | SHA | Hasil | Gate gagal |
|---|---|---|---|---|
| 1 | 21:05:32 | `e9d430e` | GAGAL | RAM 0,83 GiB; CPU 55%; W32Time |
| 2 | 21:09:52 | `e9d430e` | **LULUS** | — (CPU 17%) |
| 3 | 21:10:23 | `e9d430e` (di dalam paket L8) | GAGAL | CPU 30% (Chrome dibuka lagi 21:10:35) |
| 4 | 21:14:1x | `e9d430e` (di dalam paket L8) | GAGAL | CPU 28% (Chrome tertutup) |
| 5 | ±21:17 | `f151155` (Drive) | **LULUS** | — (CPU 15%) |

Risiko operasional baterai (bukan penyebab otomatis kegagalan): listrik padam berarti laptop mati seketika,
dan riwayat v1.47 menunjukkan jam bisa salah ±22 jam sesudahnya. Malam ini charger tersambung sepanjang sesi dan
tidak ada kegagalan yang bisa dikaitkan dengan baterai.

**Temuan PF-01 (LOW, engineering, belum diperbaiki).** Gate CPU di `preflight_native.ps1` mengambil 5 sampel
`LoadPercentage` × 0,8 detik tepat sesudah `pip check` dan beberapa panggilan Python. Di host ini hasilnya
berselang-seling 15–30% padahal rata-rata 60 detik 11,3%. Usulan: tunggu reda ≥ 10 detik lalu ambil sampel
≥ 30 detik. **Ambang 25% tetap.** Perubahan ini butuh penulis lain dan review; sesi ini tidak mengubah gate.

**Temuan PF-02 (operasional).** Runbook L8 mensyaratkan VS Code ditutup, padahal sesi Claude Code di laptop ini
berjalan di VS Code. Agen dan beban yang diuji berbagi host 4 core yang sama. Uji L8 native sebaiknya dijalankan
owner dari PowerShell tanpa VS Code, atau di host terpisah (VPS) dengan agen di luar host uji.

## 4. N2 — L8 native reliability

Status prasyarat pada main `bc2d4f5`:

| Item | Status |
|---|---|
| P1-01 / P1-02 | FIX IMPLEMENTED / PENDING INDEPENDENT REVIEW (`e9d430e`, #107) |
| EDR-L8-01 | menunggu keputusan owner (jam deadline) |
| EDR-L8-05 | Paket 8 A: 150 ms dan empat slot dipertahankan |
| EDR-L8-04 / DC-IQA-01 | OPEN |
| B20/L8 | FAILED / PENDING NATIVE |
| B8, B13 | BLOCKED / OPEN |

Kandidat yang dipatok: `e9d430ea9afb5d38a17af3da788472e61fee4449`. Worktree terlepas
`%LOCALAPPDATA%\QuantLab\l8-e9d430ea9afb`, venv 3.12.10, `pip check` bersih. `git diff e9d430e bc2d4f5` hanya
menyentuh `xauusd/kualifikasi/`, jadi kode realtime di main identik dengan kandidat.

Eksekusi: paket `uji_l8_native.ps1` dijalankan dua kali (21:10:21 dan 21:14:10 WIB). Keduanya exit 2 di preflight
internal (CPU 30% dan 28%), jadi **tidak ada satu pun tes L8 yang berjalan**. Kontrol `060ab84` dan uji
ENV-PWSH-01 juga tidak dijalankan. Folder bukti `l8_20261214-211022-4fbd81` dan `l8_20261214-211411-68c382`
tersimpan di laptop dan hanya berisi `preflight.txt`.

Keputusan: percobaan tidak diulang. Penyebab nyata (Chrome, W32Time) sudah ditangani dan sisanya derau
pengukuran (PF-01). Mengulang gate yang sama sampai lulus melanggar runbook. Kontrak 150 ms, empat slot dan stop
fail-closed tidak disentuh.

Atribusi penyebab tidak bisa ditentukan malam ini karena tidak ada run. Bukti 12 Des (v1.49) tetap berlaku:
penjadwalan worker di bawah kontensi CPU dan spawn 3,9–4,5 dtk vs batas 5 dtk. Itu faktor scheduler/host, bukan
hanya kode. Yang dibutuhkan berikutnya: host tenang tanpa agen, review independen P1-01/02 dan keputusan EDR-L8-01.

## 5. N3 — Google Drive native (OA-NAT-03, B4, P7-01, B7)

**Prasyarat B4 (Paket 8).** QA independen Paket 7 ("Drive PASS terbatas untuk masuk preflight sintetis") pada
`f151155`. Preflight kanonik #5 LULUS. Izin sesi tertulis owner diberikan di dialog sesi pukul 14:18 UTC, mencakup
tiga folder lane, salinan `client.oauth.json`, login per lane, provision folder baru, upload/resume sintetis dengan
fault injection dan restore ke folder baru. Folder `DriveOAuth` asli tidak disentuh dan token lama tidak dibaca
maupun di-refresh.

Kode: worktree `f15115538d92d8fe4ce35e6757c9446879114ba2`. `drive.py` `a108ae9c…`, `drive_reliability.py`
`f1249513…`. Berkas Drive dan requirements identik dengan main `bc2d4f5`; perubahan sesudahnya (P7-01) hanya ada
di `owner_backup.py` (S3).

| Langkah | Hasil |
|---|---|
| Tes sintetis `test_oa_nat_03_transfer_recovery.py` (Windows, 3.12.10) | **40 passed, 1 xfailed** (sesuai harapan) |
| Lane A `preflight` → `authorize` (owner, terminal interaktif) → `inspect` → `provision` → `inspect` → `status` | `OFFLINE_PREFLIGHT_OK` → `AUTHORIZATION_BOUND` → `READ_ONLY_OK folder=pending` → `PRIVATE_ROOT_PINNED` → `folder=verified` (F0 = 418.934.025.507 B) → `NO_WINDOW` |
| A1 `upload` | exit 2 `LANE_REFUSED class=VersionChanged` → `RESERVATION_INCOMPLETE` |
| A3 `resume` #1 | exit 2 `VersionChanged` → `UNCONFIRMED_REMOTE_COMPLETE` |
| A3 `resume` #2 | exit 2 `VersionChanged` → `UNCONFIRMED_REMOTE_COMPLETE` |
| A3 `resume` #3 (batas runbook) | exit 2 `VersionChanged` → `UPLOADED_NOT_PUBLISHED` (`publication: remote-unpinned`) |
| A4 `status` segera dan +10 menit (14:36 UTC) | `UPLOADED_NOT_PUBLISHED` dua kali; tanpa `VERSION_DRIFT`/`INCONSISTENT` |
| F0 − F1 | 26.215.627 B = 26.214.400 + 1 + 0 + 373 (reservation) + 853 (manifest) → **tanpa duplikat** |
| Rahasia di trace (`http`, `@`, `upload_id`, `Bearer`, path) | 0 di keempat trace |

**Analisis §6** (versi per peran; `W` = respons tulis, angka = `t_ms` dalam trace):

| Peran | Urutan | Naik ke v2 sesudah tulis | Sesudahnya |
|---|---|---|---|
| reservation | W1@16984, 1@17406, 2@18312 | +1.328 ms | stabil v2 (20 pembacaan di a2–a4) |
| empty | W1@23453, 2@23890 | ≤ +437 ms | stabil |
| one-byte | W1@32859, 1@33312, 2@34984 | +2.125 ms | stabil |
| multi-chunk | W1@45968, 1@46453, 2@47390 | +1.422 ms | stabil |
| publication | W1@56562, 1@57250, 2@58172 | +1.610 ms | — |

Kesimpulan: **H1 (kenaikan versi asinkron) terkonfirmasi untuk 5/5 sampel.** Tidak ada versi turun (H2 tidak
teramati), `sha256_prefix` dan ukuran tidak berubah saat versi naik, dan tidak ada konflik lain (H3). Sesuai
kriteria §9 runbook, lane A memenuhi tujuan buktinya. Tetapi lane A **tidak** mencapai `PUBLISHED` dan restore A5
tidak dijalankan.

Lane B dan C tidak dijalankan. §7 runbook menghentikan seluruh runbook bila kode keluar di luar tabel; batas
resume terlampaui tanpa exit 0. Karena H1 deterministik, setiap objek baru di lane B/C juga akan ditolak sekali,
sehingga urutan exit 75→76→75→0 dan uji putus koneksi tidak bisa dinilai bersih sebelum engineering memutuskan
perilaku pin. Login lane B/C tidak dilakukan.

**Handoff engineering OA-NAT-03 (usulan, tidak diimplementasikan).** Pertimbangkan penerimaan terbatas: tepat
satu kenaikan `v → v+1` pada objek yang baru ditulis sesi itu, dengan `sha256`, ukuran, nama dan parent sama,
dalam jendela waktu terbatas (data malam ini: ≤ 2,2 dtk). Sesudahnya re-pin ke `v+1`. Kenaikan lain, penurunan
versi atau perubahan checksum tetap ditolak. Ini mengubah semantik keamanan (`VersionChanged` tidak lagi selalu
menolak), jadi butuh penulis, tes mutasi dan review independen. Trace a1–a4 adalah bukti masukannya.

Status token: grant lane A dibuat 14 Des ±14:20 UTC. Aplikasi OAuth masih berstatus Testing, sehingga refresh
token umumnya kedaluwarsa 7 hari sesudah grant. Ini perkiraan, bukan hasil baca token. Grant `DriveOAuth` asli
tidak diperiksa malam ini (izin inspect instalasi lama terpisah). Perkiraan lama "17 Des ±22:00" tetap belum
terverifikasi.

Jejak yang tersisa (tidak dihapus): folder Drive lane A (±26 MiB, 4 objek + reservation), folder lokal
`DriveOAuth-OA-NAT-03-a` (ACL hanya user owner), trace di `%LOCALAPPDATA%\QuantLab\oanat03-ev-20261214`, basetemp
`pytest-oanat03-20261214`, dan tiga berkas `login_lane_*.cmd` di Desktop owner. Ketiga berkas itu hanya
pemanggil `authorize` dan tidak memuat rahasia. Semuanya kandidat cleanup, hanya dengan izin owner.

Status gate: **OA-NAT-03 OPEN** (penyebab terkonfirmasi, perbaikan belum ada). **B4 OPEN** (lane A sebagian, B/C
dan restore belum). **P7-01** tidak tersentuh sesi ini dan tetap FIX IMPLEMENTED / PENDING INDEPENDENT REVIEW.
**B7 NOT ESTABLISHED.** Upload Drive berhasil sekalipun tidak membuktikan backup independen.

## 6. N4 — MT5 dan spesifikasi broker (B17)

Probe read-only `mt5/mt5_probe_20261214.py` (berbasis skrip 12 Des) dijalankan 14:27 UTC. Probe ini batal sebelum
panggilan simbol bila `trade_allowed` atau `tradeapi_disabled` salah, atau bila akun bukan DEMO. Tidak ada
`symbol_select`, `order_send`/`order_check` atau unduhan histori. `order_calc_margin`/`order_calc_profit` adalah
hitungan lokal. Nomor akun, nama dan email tidak dicetak.

| Item | Nilai |
|---|---|
| Terminal | build 6380, `connected=true`, ping 191 ms, `trade_allowed=false`, `tradeapi_disabled=true` (sebelum dan sesudah) |
| Akun | DEMO, server `XMGlobal-MT5 2`, USD, leverage 1:1000, margin call 50%, stop-out 20% (mode persen). Flag `trade_allowed`/`trade_expert` di level akun = true, tetapi terminal dan API mengunci trading |
| Zona server | tick `time` − UTC = 7.199–7.200 dtk pada 10 sampel (umur tick ≤ 1,3 dtk) → **UTC+2** pada Desember. Konsisten dengan Europe/Athens musim dingin; perilaku DST tidak teruji dengan sampel ini |
| Simbol emas | `GOLD`, `GOLD24-7`, `XAUCNH`, `XAUEUR`, `XAUJPY`; **tidak ada `GOLDmicro`** atau simbol mikro lain |
| `GOLD` | kontrak 100 oz, min 0,01, step 0,001, maks 50, tick 0,01 = USD 1/lot, digit 2, stops/freeze level 0 |
| Spread `GOLD` | 0,55–0,56 USD/oz (10 sampel/10 dtk, Senin 14:27 UTC; satu titik waktu, bukan distribusi) |
| Swap `GOLD` | mode poin; long −74,84, short +17,79; rollover 3× Rabu (11 Des: −74,75 / +16,53) |
| Margin 0,01 lot | USD 3,70 (harga 3.696,78) |
| `GOLD24-7` | spec sama, spread 2,00 USD/oz, swap long −90,11 / short +5,01, rollover 3× hari 7 |
| Komisi, slippage, jam sesi | **tidak tersedia lewat API Python** → UNKNOWN |

Kelayakan USD 100 (`python -m xauusd.smallcap.kelayakan`, profil `xm_standard_gold.export_20261211.json`, harga
3.696,78, biaya pulang-pergi 0,55): **12/12 TOLAK_MIN_LOT**. Pada risiko 1%, modal minimum (batas bawah karena
komisi belum diketahui) **USD 1.255 untuk SL 12** dan **USD 2.155 untuk SL 21**. Lot minimum 0,01 = 1 oz berarti
USD 1 per USD 1 gerak harga, sehingga SL 12 sudah 12% modal USD 100. Sesuai TRADING_PLAN §3.2, setup seperti itu
dilewati dan risiko tidak dibesarkan.

B17 tetap **OPEN**. Spesifikasi struktural kini terverifikasi native dua kali (11 dan 14 Des). Yang masih kurang:
komisi/slippage tertulis dari XM, produk ≤ 0,1 oz yang terverifikasi, dan review independen. Profil tetap
`qualified:false` dan tidak diubah.

## 7. N5 — Kesiapan data historis

Inventaris berdasarkan metadata direktori (nama, ukuran, tanggal). Tidak ada berkas yang dibuka, di-hash ulang
atau dipindah.

| Berkas / sumber | Ukuran | Status |
|---|---|---|
| `data/XAUUSD_M1_2020_2022.csv` | 61,9 MB (9 Des) | development terpisah; SHA `a5d935ee…` per log; D-TZ Europe/Athens DECIDED (v1.47) |
| `data/XAUUSD_M15_2020_2022.csv` | 8,4 MB (9 Des) | development terpisah; SHA `335d2db9…` per log; **D-TZ M15 PENDING** |
| `data/XAUUSD_M15.csv` | 5,6 MB (8 Des) | berkas campuran lama (≤ 100.000 bar, memuat holdout): **tersegel, tidak disentuh** |
| Cache terminal MT5 (`Program Files\MetaTrader 5`) histori `GOLD` | `.hcc` 2016–2026, ±20 MB/tahun | sumber ekspor ulang; bukan dataset |
| Cache tick `GOLD` | 2022: 172 MB, 2023: 187, 2024: 261, 2025: 312, 2026: 404 MB (biner) | **tidak ada tick 2020–2021** di sumber ini |
| M5 | — | tidak ada berkas; bisa diturunkan dari M1 |

Status gate: D-TZ M15 `335d2db9` PENDING. D-01 (validasi 2023–2024 + holdout) dan D-02 OPEN. B19-2021 EVENT
CORROBORATED / PENDING (protokol PROPOSED, menunggu owner). B19-2026 BLOCKED. Q25 OPEN, re-review F1–F9 di #105
masih pending. L5 ditunda owner (Paket 8 C).

Bukti tambahan untuk Q25 yang hanya bisa diambil dari laptop: SHA-256 berkas development (`hash_sumber` lewat
mandat), `pisah` mode verifikasi (`berhenti: EOF`, `identik_dengan_sumber: true`), serta `cekdata` otomatis dan
eksplisit pada SHA yang sama. Semuanya butuh mandat. Malam ini tidak dijalankan.

Rencana ekspor development bersih (Paket 8 B3), **belum dijalankan**. Alat `scripts/mt5_history_export.py` saat
ini hanya punya tahap `Probe`, `Pilot` dan `Full` (2020-01 s.d. 2026-11). Belum ada tahap "development
2020–2022", jadi engineering perlu menambahkan tahap atau mandat berbatas sebelum ekspor dev-only. Bentuk
perintah sesudah amandemen dan mandat:

```powershell
python -m scripts.mt5_history_export preflight --terminal "C:\Program Files\MetaTrader 5\terminal64.exe" --server "XMGlobal-MT5 2"
python -m scripts.mt5_history_export acquire --terminal "C:\Program Files\MetaTrader 5\terminal64.exe" `
  --server "XMGlobal-MT5 2" --symbol GOLD --kind m1 --start 2020-01-01T00:00 --end 2023-01-01T00:00 `
  --output "<folder privat di luar repo>" --stage <tahap dev yang disetujui> --approval <kode mandat>
```

Estimasi ruang (diukur = dari berkas yang ada; estimasi = turunan):

| Produk | Ukuran |
|---|---|
| M1 2020–2022 CSV | 62 MB (diukur, berkas sekarang) |
| M15 2020–2022 CSV | 8,4 MB (diukur) |
| M5 2020–2022 | ±13 MB (estimasi, seperlima baris M1) |
| Tick 2022 (dev, satu-satunya tahun dev yang tersedia) | 172 MB biner (diukur); CSV ±0,5–1 GB (estimasi 3–6×) |
| Validasi 2023–2024 M1 via ekspor ulang (D-01 jalur disarankan) | ±45 MB CSV (estimasi) |
| Cadangan staging dan manifest | ≤ 2 GB total (estimasi) |

## 8. N6 — Transisi ke Windows VPS (persiapan, bukan deployment)

### 8.1 Inventaris dependensi

| Komponen | Kondisi laptop (diukur) | Kebutuhan di VPS |
|---|---|---|
| Python | 3.12.10 AMD64 (sama dengan CI Windows); 3.13 hanya diagnosis | 3.12.10 x64 persis |
| Paket kunci | numpy 2.5.5, pandas 3.1.2, pyarrow 21.0.0, pytest 9.2.0, google-auth 2.63.5, google-auth-oauthlib 1.2.2, pywin32 311, cryptography 51.0.1, requests 2.34.2, tzdata 2026.6, MetaTrader5 5.0.6231 | dari `requirements-*.txt`; `pip check` bersih; `pip freeze` dicatat per SHA |
| MT5 | terminal build 6380 di `C:\Program Files\MetaTrader 5`; data dir `%APPDATA%\MetaQuotes\Terminal\<hash path>` | instalasi baru; login demo diketik owner; Algo Trading OFF; `tradeapi_disabled` diverifikasi |
| PowerShell | 5.1 (`pwsh` tidak ada) | 5.1 bawaan Windows Server; fixture ENV-PWSH-01 memilih host otomatis |
| Git / Node | git 2.56, Node 22.23 | git untuk worktree terpatok; Node hanya untuk parity web |
| Penyimpanan lokal | `%LOCALAPPDATA%\XAUUSD QuantLab\…`, `%LOCALAPPDATA%\QuantLab\…`, `%USERPROFILE%\xauusd_evidence` | NTFS lokal, di luar folder sinkron, ACL privat per user |
| OAuth Drive | `state.dpapi` dienkripsi `CryptProtectData` cakupan user | grant baru di VPS (§8.3) |
| Jaringan | rumah: UDP 123 dan HTTPS terbuka; kantor GUEST memblokir MT5/NTP | egress HTTPS 443, UDP 123, port server MT5; tanpa proxy untuk lane Drive |
| Jam | W32Time Manual/Stopped setelah reboot (temuan malam ini) | W32Time Automatic + sumber NTP eksplisit; target L8 < 0,1 dtk |
| Izin Windows | ACL folder privat (SID user), tanpa admin untuk uji | user non-admin khusus; admin hanya untuk provisioning |
| Startup/sesi | MT5 GUI butuh desktop interaktif user yang sama dengan proses Python (IPC) | sesi interaktif tetap hidup: autologon atau tugas terjadwal "at logon" (keputusan keamanan owner), RDP *disconnect* bukan *logoff* |
| Monitoring/log | log DEBUG pytest, jurnal tick, evidence folder | sama, ditambah pemantauan ruang disk dan kesehatan proses |
| Recovery/restart | worker restart limit, stop `RECOVERY_SESSION_LOST` fail-closed | sama; restart host tidak boleh melanjutkan diam-diam (pilot tetap butuh mandat) |
| Backup/restore | Drive primer (B2), S3 kandidat independen; B7 NOT ESTABLISHED | sama; Drive di VPS tetap bukan backup independen |
| Sumber daya | lihat §8.4 | lihat §8.4 |

### 8.2 Komponen yang tidak portabel

| Komponen | Terikat pada | Konsekuensi |
|---|---|---|
| `state.dpapi` (token OAuth) | user Windows + mesin (DPAPI cakupan user) | tidak bisa didekripsi di VPS; **jangan disalin**; grant baru |
| `client.oauth.json` | proyek Google Cloud owner (rahasia klien) | menyalinnya ke VPS = memindah credential → butuh keputusan owner; alternatifnya owner mengunduh ulang langsung di VPS atau membuat klien OAuth baru |
| Login MT5 | tersimpan di profil terminal | owner mengetik ulang di VPS; tidak disalin |
| Path absolut | `%LOCALAPPDATA%`, `%USERPROFILE%`, `C:\Program Files\MetaTrader 5`, data dir MT5 per path instalasi | aman selama memakai variabel lingkungan; `winprep` mencari `terminal64.exe` di Program Files/LOCALAPPDATA |
| ACL dengan SID | user laptop | dibuat ulang per user VPS (blok ACL runbook) |
| Username | path evidence dan venv | tidak di-hardcode di kode; di dokumen hanya sebagai contoh |
| Hardware/jam | resolusi `GetTickCount64` 15,6 ms, QPC 100 ns, scheduler 4 core | perilaku VPS berbeda (vCPU bersama, hypervisor); **hasil laptop tidak berlaku di VPS dan sebaliknya** |
| Sesi user | MT5 GUI dan `authorize` (butuh TTY + peramban) | butuh RDP interaktif untuk provisioning |
| Konfigurasi terminal | Algo Trading, `tradeapi_disabled`, simbol Market Watch | diverifikasi ulang di VPS, bukan disalin |

### 8.3 Prosedur provisioning aman (usulan)

1. Owner menyetujui pembelian VPS, penyedia, region dan anggaran secara tertulis. **Belum ada izin.**
2. Instal Windows Server bersih, patch, buat user lokal non-admin khusus QuantLab, aktifkan MFA/akses RDP terbatas IP.
3. W32Time Automatic dengan sumber NTP eksplisit; catat `w32tm /query /status` dan seri offset 24 jam.
4. Instal Python 3.12.10 x64, git; `git worktree` terpatok per SHA kandidat (pola laptop); venv per tugas.
5. Instal MT5 resmi; owner login demo sendiri lewat RDP; Algo Trading OFF; verifikasi `tradeapi_disabled=true`
   lewat probe read-only (§6).
6. OAuth: grant **baru** di VPS lewat sesi RDP interaktif (`authorize` butuh TTY). Tidak ada `state.dpapi`, token
   atau email yang dipindah dari laptop. Keputusan owner soal sumber `client.oauth.json` (§8.2).
7. Jalankan `preflight_native.ps1` tanpa perubahan gate.
8. Jalankan protokol penerimaan VPS (§8.5). Semua hasil dicatat sebagai kelas bukti **VPS-native** terpisah dari
   laptop-native dan hosted CI.

### 8.4 Spesifikasi VPS

Yang **diukur**:
- laptop i7-8565U 4C/8T, RAM 7,85 GiB. Dengan VS Code + Chrome RAM bebas 0,83–0,94 GiB; tanpa Chrome 2,7–3,0 GiB.
- DC-IQA-01 sensitif kontensi CPU: 10/10 gagal saat CPU penuh dan 2/5 saat burner Idle (v1.49).
- Keterlambatan worker 21–47 ms; spawn worker 3,9–4,5 dtk vs batas 5 dtk (v1.49).
- Upload 25 MiB sintetis ±15 dtk di jaringan rumah.
- Ping server MT5 dari rumah 191 ms.
- Model ruang Paket 3/7: 21,1 + 2,42·d GiB, yaitu 93,7 GiB untuk 30 hari dan 238,9 GiB untuk 90 hari (asumsi
  raw 1,1 GiB/hari).

Yang **diestimasi**:

| Kelas | vCPU | RAM | Disk | Catatan |
|---|---|---|---|---|
| Minimum | 4 vCPU **dedicated** (bukan burstable/shared) | 8 GB | 150 GB SSD | cukup untuk L8, collector satu simbol dan cadangan staging ±30 hari |
| Ideal | 6–8 vCPU dedicated | 16 GB | 250–300 GB NVMe | ruang untuk staging 90 hari, uji beban L1/L2 tanpa mengganggu collector, dan agen/IDE di host terpisah |

Region dipilih berdasarkan ping ke server MT5 yang diukur dari VPS kandidat (bukan dari laptop). Instans
burstable tidak dianjurkan karena kredit CPU habis menghasilkan pola yang sama dengan kontensi laptop.

### 8.5 Protokol penerimaan VPS (usulan)

- **V0 Provisioning:** checklist §8.3 lengkap; tidak ada credential laptop di VPS; `git status` bersih pada SHA
  kandidat.
- **V1 Jam:** W32Time tersinkron; seri offset ≥ 24 jam dengan |offset| < 0,1 dtk (target L8 log §2a); tetap
  tersinkron setelah satu reboot terjadwal.
- **V2 Preflight:** `preflight_native.ps1` exit 0 tanpa mengubah ambang; agen/IDE tidak berjalan di host uji.
- **V3 L8:** `uji_l8_native.ps1` pada SHA yang sudah direview independen (P1-01/02) dan sesudah keputusan
  EDR-L8-01, dengan kriteria yang sama persis dengan runbook laptop (lifecycle tanpa yatim, restart 3×, 0/30
  DC-IQA-01, stres L1/L2 hanya gagal aman, suite penuh hijau), plus kontrol `060ab84` 10× berselang-seling.
- **V4 Drive:** lane A/B/C sintetis dengan grant baru, sesudah keputusan perilaku OA-NAT-03.
- **V5 MT5 read-only:** probe §6 di VPS; zona server, spesifikasi dan kunci trading sama.
- **V6 Pemulihan host:** reboot dan putus RDP tidak menyalakan collector atau pilot tanpa mandat; stop fail-closed
  tercatat.

Riwayat kegagalan laptop (v1.45–v1.73 dan malam ini) **tetap tercatat**. Hasil VPS adalah kelas bukti baru dan
tidak menutup L8 laptop secara otomatis. L8 hanya ditutup lewat review independen atas bukti + keputusan owner,
dengan host yang disebut eksplisit.

## 9. N7 — Handoff untuk Claude Cloud dan Codex

**Masih butuh laptop (atau, sesudah izin, VPS) dan owner:**
- L8 native diagnosis/penerimaan di host tenang tanpa agen (setelah review P1-01/02 dan keputusan EDR-L8-01).
- Lane Drive B/C dan restore A/B/C, setelah perilaku OA-NAT-03 diputuskan dan direview.
- Ekspor development bersih, `pisah` mode verifikasi dan hash development (butuh mandat).
- Bukti B19-2021 dari sumber independen (akun JForex atau unduhan manual owner).
- Persistensi W32Time (StartType Automatic; perubahan permanen, butuh izin owner).

**Bisa dikerjakan di cloud tanpa perangkat fisik:**
- Review independen P1-01/02 (`e9d430e`), P7-01 (`ba83d27`), Q25 (#105), OA-NAT-01 OA-IQA-01.
- Desain dan implementasi perbaikan OA-NAT-03 (§5) beserta tes mutasi. Trace a1–a4 adalah masukan; penulis
  dan reviewer harus berbeda.
- PF-01: sampling CPU preflight yang stabil tanpa mengubah ambang.
- Tahap dev-only untuk `mt5_history_export` (§7).
- Draf runbook VPS dari §8 setelah owner memutuskan arah.

**Dependensi Windows VPS:** §8.1–§8.2.

**Urutan migrasi usulan:** (1) keputusan owner soal VPS dan anggaran → (2) review independen P1-01/02 + keputusan
EDR-L8-01 → (3) provisioning V0–V2 → (4) V3 L8 di VPS dan, bila owner mau, satu run laptop tanpa agen sebagai
pembanding → (5) perbaikan + review OA-NAT-03 → V4 Drive → (6) V5/V6 → (7) baru sesudah itu pembahasan pilot
dengan mandat tertulis tersendiri.

**Kriteria penerimaan:** sama dengan [checklist Paket 6](XAUUSD_NEXT_MILESTONE_ACCEPTANCE_20261214.md) (Native-1..3,
B4, B7) ditambah V0–V6 di atas. Bukti VPS disebut sebagai kelas tersendiri.

**Hindari konflik:** jangan mengubah `sdk_worker.py`, `drive*.py` atau `owner_backup.py` tanpa mengecek PR terbuka
lebih dulu. Paket 12/14/15 masih menunggu review.

## 10. Keputusan owner yang dibutuhkan

1. **EDR-L8-01** (jam deadline `perf_counter_ns`), syarat penerimaan L8.
2. **W32Time StartType Automatic** di laptop (perubahan permanen). Tanpa ini, setiap reboot menggagalkan gate jam.
3. **Arah VPS:** izin pembelian, penyedia/region, anggaran, kelas spesifikasi (§8.4), dan model sesi (autologon vs
   tugas "at logon").
4. **`client.oauth.json` untuk VPS:** unduh ulang di VPS, klien OAuth baru, atau tidak sama sekali.
5. **Status aplikasi OAuth** (Testing → Production/verifikasi) bila grant 7 hari menjadi beban operasional.
6. **Cleanup** jejak malam ini (folder Drive lane A, folder lokal lane, restore/basetemp, berkas Desktop), hanya
   dengan izin tertulis.
7. Keputusan lama yang tetap terbuka: D-TZ M15, jalur D-01, kebijakan B19-2021, pencabutan penundaan L5, jawaban
   tertulis XM soal komisi/slippage, D6.

## 11. Verdict deployment readiness

**NOT READY.** Tidak ada izin VPS, deployment, pilot atau trading. Selain itu:
- L8 FAILED / PENDING NATIVE (malam ini tidak ada run);
- OA-NAT-03 punya penyebab terkonfirmasi tetapi belum ada perbaikan;
- B7 NOT ESTABLISHED;
- B17 OPEN dan USD 100 tidak layak secara mekanis di `GOLD` (1 oz minimum);
- data historis NOT QUALIFIED.

Yang siap adalah rencana: inventaris, prosedur provisioning dan protokol penerimaan VPS, semuanya menunggu
keputusan owner.

## 12. Bukti

Folder [`owner_evidence_20261214_native_vps/`](owner_evidence_20261214_native_vps/):
`env/` (lima preflight, status W32Time, stripchart NTP), `drive/` (hash modul, pytest, transkrip lane A, trace
a1–a4), `mt5/` (probe dan hasil JSON). Hash di `SHA256SUMS.txt`. Username, SSID dan path pribadi disamarkan.
Bukti mentah (termasuk folder `l8_*`) tetap di `%USERPROFILE%\xauusd_evidence\` laptop.

Batasan: satu host, satu malam, satu titik waktu spread. Tidak ada run L8. Lane Drive hanya A dan tanpa restore.
Penulis laporan ini sama dengan pelaksana, jadi review independen atas bukti masih diperlukan.
