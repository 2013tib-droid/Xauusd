# Eksekusi native owner — 11 Desember 2026 (malam WIB)

Sesi Claude Code lokal di laptop owner. Basis `main` = `060ab84280490f020d7751f6d1f950d6d7136c4f`
(PR #73 B20 merge 11 Des 11:03 UTC). Branch kerja `owner/execution-20261211`, worktree terpisah di
`%LOCALAPPDATA%\QuantLab\owner-20261211`, sehingga checkout bersama dan sesi paralel tidak tersentuh.
Bukti mentah ada di [`owner_evidence_20261211/`](owner_evidence_20261211/README.md).

**Tidak ada order, pending order, atau transaksi. Tidak ada data yang dihapus. Tidak ada backtest,
optimasi, holdout, atau pilot. Tidak ada request tick historis ke MT5.** Kredensial, token, ID Drive,
nomor akun lengkap, dan URL sesi upload tidak dicatat di mana pun.

## 1. Ringkasan status

| Area | Status | Inti |
|---|---|---|
| OAuth Drive native (otorisasi, identitas, scope, token, refresh, DPAPI, persistensi) | **VERIFIED** (native, kode `1664e26` dan `060ab84`) | Semua perintah baca dan refresh lulus lintas hari dan lintas proses |
| Provisioning folder root (perbaikan OA-NAT-01) | **VERIFIED native, review independen pending** | `PRIVATE_ROOT_PINNED`, lalu `folder=verified` |
| Upload sintetis / primary cloud storage | **FAILED** (fail-closed) | Temuan baru **OA-NAT-02**: guard menolak URL sesi resumable asli Google |
| Restore | **NOT EXECUTED** | Diblokir OA-NAT-02. Alat juga belum punya restore ke direktori terpisah |
| Backup independen (B7) | **NOT ESTABLISHED** | Satu akun Drive bukan backup independen |
| W-NAT / L8 | **FAILED** | `lain` 380/380 lulus. `05c` gagal di ketiga run (2/1/1), semuanya `SDK_TIMEOUT`. Tes latensi recovery DC-IQA-01 gagal juga di run bersih. Kegagalan Q7 dari 10 Des sudah hilang |
| Jam Windows (B22) | **PASS WITH LIMITATIONS** | W32Time semula Stopped. Setelah resync owner: sumber NTP, offset +0,016…+0,041 dtk. Observasi ±35 menit, Root Dispersion 1,82 dtk, persistensi setelah reboot belum diuji |
| Spec MT5 GOLD (B17, C3) | **VERIFIED dari terminal demo, `qualified: false`** | Komisi dan slippage tidak terbaca lewat API |
| Kelayakan USD 100 | **0 dari 12 kombinasi lolos** | Lot minimum 0,01 = 1 oz tidak muat di SL 12–21 untuk risiko 0,5–7% |
| Pilot realtime 2 jam | **NOT EXECUTED, AWAITING OWNER APPROVAL**, prasyarat belum lengkap | Lihat §7 |
| Phase 04 | **BLOCKED / NOT AUTHORIZED** | Tidak berubah. Lihat §8 |

## 2. Rekonsiliasi awal

- `main` maju dari `6b6a2d9` ke `060ab84` sejak sesi 10 Des: PR #72 (Q12, v1.42) dan PR #73 (B20,
  v1.43, termasuk kandidat C8/C9 dan harness native) sudah merge.
- PR terbuka saat mulai: hanya #74 (Codex, Q10 + kesiapan Phase 04, klaim v1.44). Laporan ini memakai **v1.45**.
- Lanjutan sesi (±21:50–22:30 WIB): PR #74 sudah merge, `main` = `9c400be1` (log v1.44), dan tidak ada PR
  terbuka (GitHub API). Branch laporan dimajukan *fast-forward* ke `9c400be`. Delta `060ab84..9c400be`
  hanya dokumen dan `tests/test_cekdata_q10_independent.py`; `xauusd/`, `tools/`, `scripts/`,
  `tests/realtime/`, `web/quantlab/` dan berkas requirements **identik**, jadi hasil W-NAT pada `060ab84`
  berlaku untuk kode `main` saat ini.
- PR #70 (C10) dan #71 (OA-NAT-01) sudah merge. Q10 ada di #74. Q20 tidak ditemukan di log, board,
  maupun PR. Tidak ada pekerjaan yang dikerjakan ulang.
- Branch `owner/evidence-20261210` (bukti owner 10 Des, `a6c1f25`) sudah di-push tanpa PR. Isinya
  sudah direkonsiliasi oleh laporan B20 di `main`. Tidak digabung ke sini.
- Checkout bersama ada di `claude/oa-nat-01-provision-root` dan bersih. Ada satu stash lama (`revisi
  cekdata puncak NY 2026-12-09`) dan worktree lama `evidence-20261210`, `wnat-808c9b3feb00`,
  `DriveOAuth-review`. Semuanya dibiarkan.

## 3. OAuth dan backup Google Drive (Tugas A dan B)

### 3.1 OAuth: VERIFIED native

Dijalankan dua kali: dengan kode yang sudah direview (`1664e26`, worktree bersih) dan dengan `main`
`060ab84`. Berkas Drive di `main` identik dengan merge OA-NAT-01 `c80f961`.

| Pemeriksaan | Hasil | Dasar |
|---|---|---|
| Otorisasi | Sudah `AUTHORIZATION_BOUND` 10 Des (v1.41) dan tidak diulang | state ada |
| Identitas akun | Lulus pada setiap perintah | `account()` mencocokkan email dan `permissionId` yang dipin |
| Persistensi token lintas proses dan hari | Lulus | `inspect` di proses baru, sehari setelah otorisasi |
| Refresh token | `REFRESH_VERIFIED` | `refresh` memaksa pertukaran token |
| DPAPI current-user | Lulus | `state.dpapi` terbaca. Folder ACL dilindungi, pemilik dan satu-satunya aturan = user saat ini |
| Scope | Tepat `drive.file` | Diperiksa kode saat pertukaran dan refresh (`oauth_windows.py:283`, `:313`) |
| Provisioning root | `PRIVATE_ROOT_PINNED`, `folder=verified` | Diizinkan owner di sesi ini |
| Privasi folder | Lulus secara program | `verify_private`: `shared=false`, satu izin `owner`, bukan shared drive |

OA-NAT-01 sekarang **terverifikasi native**. Status review independen tetap pending, termasuk
mutation threshold OA-IQA-01. Owner masih bisa memeriksa *Share → General access → Restricted* di
Drive secara visual. Alat sudah memeriksanya lewat API, tetapi tangkapan layar belum ada.

Token mode Testing diperkirakan kedaluwarsa ±7 hari setelah 10 Des. Setelah itu perlu `reauthorize`
dengan izin owner.

### 3.2 Upload dan interupsi: FAILED, temuan baru OA-NAT-02

Owner mengizinkan jalur `interrupt` → `resume`. Kedua perintah berhenti dengan
`DIAGNOSTIC_REFUSED_CHECK_CAPACITY_BINDING_AND_LOCAL_STATE` (exit 2). Diagnosis memakai pembungkus
privat yang memanggil `drive_diagnostic.run` apa adanya dan menyensor pesan:

- Exception: `RemoteError("Unexpected resumable session endpoint")` dari guard
  `BoundDrive.request` (`scripts/low_storage/drive_diagnostic.py:53-58`), dipanggil dari
  `Drive.put` saat PUT pertama ke sesi resumable.
- URL sesi dari Google: host `www.googleapis.com`, path `/upload/drive/v3/files`, kunci query
  **`fields`, `session_crd`, `uploadType`, `upload_id`**. Guard hanya menerima
  `{upload_id, uploadType, upload_protocol}`.
- `fields` adalah gema parameter yang dikirim `Drive.begin` (`drive.py:166`). `session_crd` adalah
  parameter Google yang tidak terdokumentasi.
- CI tidak melihatnya karena adapter tes menulis ulang `location` menjadi `?upload_id=<x>` saja
  (`scripts/low_storage/test_drive_diagnostic.py:128-130`). Polanya sama dengan OA-NAT-01: mock
  lebih "bersih" daripada Google.

**Klasifikasi:** OA-NAT-02, HIGH untuk B4 (upload native tidak bisa jalan), fail-closed. Tidak ada
status sukses palsu. Tidak ada token yang terkirim ke endpoint lain.

**Keadaan setelah gagal**, diperiksa dengan `reconcile` (`READ_ONLY_RECONCILED`) dan `inspect`
(`folder=verified`):
- Di Drive hanya ada folder privat dan berkas reservasi (ruang turun 373 byte). Tidak ada objek
  fixture yang terpublikasi.
- Di lokal ada fixture sintetis 0 B, 1 B, dan 25 MiB, ditambah state jendela (`reservation_id`). Jalur
  berikutnya **wajib** `resume`, bukan `upload`.
- Sesi upload resumable yang sempat dibuka tidak menerima byte apa pun dan akan kedaluwarsa sendiri
  di sisi Google.

**Tidak diperbaiki lokal**, karena perbaikannya mengubah allowlist endpoint keamanan, yaitu kebijakan
keselamatan. Handoff ada di §10.

### 3.3 Status yang dibedakan

| Klaim | Status |
|---|---|
| OAuth native verified | **VERIFIED** |
| Primary cloud storage verified | **FAILED** (OA-NAT-02). Belum ada byte fixture yang tersimpan |
| Restore verified | **NOT EXECUTED**. Selain itu `drive_diagnostic` hanya membaca ulang dari Drive dan menghitung SHA-256. Ia tidak punya perintah restore ke direktori terpisah (lihat §10.4) |
| Independent backup established | **NOT ESTABLISHED**. Dua folder di satu akun Google tidak dihitung |

Tidak ada dataset historis atau cache MT5 yang diunggah.

## 4. Windows native W-NAT / L8 (Tugas C): FAILED

Skrip resmi `tools/owner/uji_native_05c.ps1` diambil lewat `git archive` dari SHA yang sama
(checklist B20 §5). Worktree `%LOCALAPPDATA%\QuantLab\wnat-060ab8428049` bersih, venv baru, `pip check`
bersih. Lingkungan: **SHA `060ab84280490f020d7751f6d1f950d6d7136c4f`** (kode identik dengan `main`
`9c400be`), Windows 11 Home Single Language 10.0.26300, Python 3.12.10 AMD64, Node v22.23.4,
PowerShell 5.1.26100.10248, resolusi `monotonic` 15,625 ms, `perf_counter` 100 ns.

| Run | Suite | Tes | Lulus | Gagal | Error | Skip* | Durasi | Kondisi mesin |
|---|---|---|---|---|---|---|---|---|
| 1, 21:28 (penuh) | `05c` | 370 | 355 | **2** | 0 | 13 | 509 dtk | Paralel dengan pekerjaan Drive/MT5, RAM bebas ±0,6 GiB |
| 1 | `lain` | 380 | **380** | 0 | 0 | 0 | 1.740 dtk | idem |
| 2, 22:12 (`-Hanya05C`) | `05c` | 370 | 356 | **1** | 0 | 13 | 403 dtk | **Terganggu:** skrip diagnostik sesi kedua tanpa guard `__main__` men-spawn worker rekursif ±22:11–22:21. RAM bebas ±0,7 GiB |
| 3, 22:28 (`-Hanya05C`) | `05c` | 370 | 356 | **1** | 0 | 13 | 336 dtk | **Bersih:** tidak ada proses python lain, CPU 24% → 19%, RAM bebas 1,28 GiB. Chrome dan VS Code tetap terbuka |

\* JUnit menghitung 1 strict xfail (W-NAT-06) sebagai skip. Wall time run 1: 2.518 dtk, termasuk
instalasi dan build dashboard.

**Kegagalan:**
- Run 1: `test_phase_05c_r3_reliability::test_worker_replaces_failed_process[1-SDK_TIMEOUT]` dan
  `test_phase_05c_r4_hardening::test_rolling_worker_budget_survives_isolated_crashes_and_restores_after_cooldown`.
  Keduanya `AdapterError: SDK_TIMEOUT` di `worker.request("connect", timeout=5)`: worker SDK pengganti
  tidak menjawab `connect` dalam 5 dtk. Diulang terisolasi 3×: **3/3 lulus** (25–31 dtk).
- Run 2: `test_phase_05c_r3_iqa_delta::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts`
  (lulus di run 1). Setelah 76 recovery berhasil, satu slot berakhir `SDK_TIMEOUT` dan collector
  kehabisan jatah restart. Diulang 5× (22:20–22:23): **1/5 gagal**, tetapi ulangan ini tumpang
  tindih dengan pengukuran sesi kedua, jadi tidak dihitung sebagai terisolasi.
- Run 3 (bersih): tes recovery yang sama **gagal lagi**, kali ini setelah 8 recovery (3,99 dtk),
  dengan `SDK_TIMEOUT`. Dua tes `connect` worker lulus.

**Diagnostik terkontrol** (sesi Claude kedua di laptop yang sama, `wnat/diagnostik/diagnostik_kondisi_A.txt`,
venv dan SHA sama, kode dan timeout tidak diubah):
- Latensi spawn + `connect` worker `SyntheticSDK`, 20 sampel: **min 1,78 dtk, median 2,54 dtk,
  maks 4,45 dtk**, terhadap batas `connect` 5 dtk di tes. Tidak ada sampel > 5 dtk, tetapi margin di
  ekor distribusi < 0,6 dtk.
- Dua tes run 1 diulang 5× dengan Chrome dan VS Code tetap terbuka (CPU 31–81%, RAM bebas 0,8–1,0
  GiB): **2/5 gagal**. Pada ulangan 2, pytest sesi ini berjalan bersamaan (faktor pengganggu).
- Ulangan sesi ini pukul 22:11 (`ulang_terisolasi_sdk_worker.txt`): 3/3 lulus. Ini juga berada di
  jendela rekursi sesi kedua, jadi tidak bersih.
- Batas `connect` produksi adalah 10 dtk (`sdk_worker.py:347`), sedangkan tes memakai 5 dtk.
- Belum ada kontrol dengan Chrome dan VS Code ditutup.

**Tafsiran.** Bukti yang tidak terganggu hanya run 3. Di run itu, tes latensi recovery
(`r3_iqa_delta`, DC-IQA-01) gagal dengan `SDK_TIMEOUT` tanpa beban dari sesi Claude, dan tes yang sama
juga gagal di run 2. Jadi kegagalan recovery **terulang native** (2 dari 3 run), dan ini bukti native
pertama yang relevan untuk **DC-IQA-01**. Akar masalahnya belum terverifikasi: bisa dari deadline
recovery, budget restart, atau latensi spawn worker di mesin 8 GB dengan aplikasi lain terbuka. Dua
tes `connect` worker (kelas W-NAT-08) hanya gagal di bawah beban tambahan. Latensi spawn median 2,54
dtk dan maksimum 4,45 dtk menunjukkan margin tes 5 dtk tipis. Batas produksi 10 dtk. Tidak ada
assertion, timeout, atau ambang yang diubah.

**Dibanding 10 Des (`808c9b3`):** 05c 358 tes / 2 gagal (harness Q7) / 7 skip → 370 / 1–2 gagal
(timing worker) / 13 skip. Keempat varian `test_q7_limitation_*` kini **lulus**, jadi perbaikan Q7 di
#73 terkonfirmasi native. `lain` 336 / 2 error setup → 380 / 0, sehingga error setup recovery 20 dtk
sudah hilang. Kelas W-NAT-08 (timing worker) tetap muncul.

**Relevansi skip terhadap readiness:**
- 7 skip Q6-F1 (`q6_independent` 1, `q6f1_remediation` 6; "flush direktori hanya nyata di POSIX"):
  jalur Windows memang tanpa fsync direktori. Tidak menghalangi pilot, tetapi berarti Q6-F1 hanya
  terverifikasi di POSIX.
- 5 skip karakterisasi R3 ("run unchanged against the pinned R3 candidate"): dokumentasi batasan yang
  sudah diterima. Tidak mengubah readiness.
- 1 strict xfail W-NAT-06 (`test_phase_05c_windows_native`, `data_pipeline/storage.py` beku): relevan
  hanya bila akuisisi berjalan di Windows (B21).

**L8: FAILED** (tiga run, masing-masing ≥ 1 kegagalan, termasuk satu run bersih). Reproduksi dan handoff ada di §10.2. Artefak
lengkap ada di `owner_evidence_20261211/wnat/`: tiga run (`wnat_20261211-*`, `SHA256SUMS` cocok),
hasil ulang, dan `diagnostik/`.

## 5. Jam dan sumber daya (Tugas E)

### 5.1 Jam (B22)

| Waktu (WIB) | Pengukuran | Hasil |
|---|---|---|
| 21:28 | `w32tm /query /status` | **Layanan W32Time Stopped** (0x80070426), StartType Automatic |
| 21:28:57 | `stripchart time.windows.com`, 5 sampel, tanpa sinkronisasi | +0,0061 … +0,0122 dtk |
| 21:40:57 | idem | +0,0191 … +0,0260 dtk. Drift ±0,07 dtk/jam |
| ±21:46 | Owner, PowerShell Administrator: `Start-Service W32Time; w32tm /resync /force` | `The command completed successfully` |
| 21:47:11 | `w32tm /query /status /verbose` | Leap 0, **Stratum 3, sumber `pool.ntp.org`**, Last Successful Sync 21:46:53, Last Sync Error 0, Phase Offset 0,0266 dtk. Root Dispersion 7,79 dtk sesaat setelah sinkron |
| 21:47:11 | `stripchart time.windows.com` dan `pool.ntp.org`, 5+5 sampel | +0,0164 … +0,0274 dtk |

Sumber waktu kini tersinkron, dan offset terhadap dua server < ±0,1 dtk. Sebelum resync, jam berjalan
bebas dengan drift yang akan melewati ±0,1 dtk dalam ±1 jam, jadi kemungkinan ini juga menjelaskan
+0,93 dtk pada 9 Des. Root Dispersion yang besar sesaat setelah sinkron perlu diukur ulang (§5.3).
Pengukuran dengan Zscaler tidak dilakukan karena prosesnya tidak terdeteksi. Zona waktu Windows
`SE Asia Standard Time` (UTC+7), jam server MT5 UTC+2, dan header `Date` dari Google/Cloudflare sama
dengan UTC lokal sampai detik.

### 5.2 Sumber daya

- C: ±150 GiB bebas dari 475 GiB. Drive 418,96 GB bebas.
- RAM 7,85 GiB. Bebas 0,57–0,79 GiB saat suite tes berjalan, dengan Chrome (±2,1–2,5 GiB) dan
  VS Code (±1–1,4 GiB) terbuka. Terminal MT5 hanya ±0,1 GiB.
- Cache MT5 (`bases`) 2.202 MiB. GOLD tick 1.337 MiB (61 berkas bulanan sejak 2022-01, terakhir
  ditulis 10 Des 23:08), GOLD history 434 MiB. Sejak 9–10 Des tidak bertambah dari request historis.
  Sesi ini tidak meminta tick historis.
- Ukuran tick GOLD 2026-06..11: 28,7–40,0 MiB/bulan (format kompresi MT5), atau ±1,3–1,9 MiB per hari
  bursa. Ini batas bawah kepadatan. Journal SQLite collector akan lebih besar. Angka per jam yang sah
  hanya didapat dari pilot (`tick_density`). Ruang 1.178 MiB yang diminta runbook jauh di bawah ruang
  bebas.

### 5.3 Pengukuran ulang jam

| Waktu (WIB) | Status W32Time | Offset `time.windows.com` | Offset `pool.ntp.org` |
|---|---|---|---|
| 21:47:11 (sesaat setelah resync 21:46:53) | Stratum 3, `pool.ntp.org`, State **Hold**, Root Dispersion **7,79 dtk**, Phase Offset 0,0266 | +0,0164 … +0,0260 | +0,0224 … +0,0274 |
| 21:51:10 | sama, State Hold, Root Dispersion 7,79 dtk, poll 1.024 dtk | +0,0207 … +0,0319 | +0,0252 … +0,0272 (1 sampel timeout 0x800705B4) |
| 22:22:30 | Stratum 3, `pool.ntp.org`, State **Sync**, sinkron otomatis 22:21:17, Last Sync Error 0, Root Dispersion **1,82 dtk**, Phase Offset 0,0338 | +0,0307 … +0,0412 | +0,0308 … +0,0388 |

[Bukti 22:22](owner_evidence_20261211/jam/jam_pengukuran_ulang.txt), [bukti 21:47](owner_evidence_20261211/jam/jam_setelah_resync.txt).

- **Offset:** semua 30 sampel sukses di +0,016 … +0,041 dtk terhadap dua server, jadi **di dalam ±0,1 dtk**.
- **Drift:** median offset naik ±0,012 dtk dalam ±35 menit (±0,02 dtk/jam), padahal ada satu sinkron
  otomatis di 22:21. Sebelum resync, jam yang berjalan bebas melaju ±0,07 dtk/jam. Pengamatan hanya
  ±35 menit, jadi angka drift ini indikatif.
- **Root Dispersion** turun dari 7,79 ke 1,82 dtk setelah W32Time masuk State Sync. Ini estimasi
  ketidakpastian dari W32Time, bukan offset terukur. Nilainya masih jauh di atas 0,1 dtk, jadi **belum
  bisa dipakai sebagai bukti bahwa jam terikat < ±0,1 dtk**. Kriteria runbook §1.5 dan checklist B20
  §5.3 (sumber NTP, offset terukur < ±0,1 dtk) terpenuhi pada sampel malam ini. Kriteria yang lebih
  ketat soal dispersion belum ditetapkan oleh runbook; itu keputusan review, bukan ditafsirkan di sini.
- **Catatan:** W32Time ditemukan `Stopped` pada 21:28 walaupun StartType Automatic. Jika layanan
  kembali berhenti setelah reboot, jam kembali berjalan bebas. Pada hari pilot status harus dicek
  ulang (checklist §11 langkah 2).

**B22: sinkronisasi dan offset terpenuhi malam ini (owner laptop, observasi ±35 menit). Bukan bukti
stabilitas jangka panjang, dan Root Dispersion masih 1,82 dtk.**

## 6. MT5 dan kelayakan USD 100 (Tugas D)

Terminal `C:\Program Files\MetaTrader 5` build 6380, tersambung ke **akun DEMO** (`trade_mode=0`),
server `XMGlobal-MT5 2`, nomor akun berakhiran …619. Ini cocok dengan pernyataan owner 10 Des dari
Members Area XM: jenis akun **Standard**, USD, 1:1000. Jenis akun sendiri tetap *owner-reported*
karena tidak tersedia lewat API. `margin_mode=2` (retail hedging). AutoTrading terminal mati.
Pukul 21:58 WIB owner mencentang *Disable automatic trading via external Python API*; dibaca ulang
`tradeapi_disabled=True` (§7). Exporter `tools/owner/export_mt5_symbol_spec.py` hanya membaca (tanpa `order_send`/`order_check`,
tanpa tick historis): `SPEC_EXPORTED symbol=GOLD mode=DEMO checks=OK`, 14:40:26 UTC.

| Parameter | Nilai | Catatan |
|---|---|---|
| Simbol | `GOLD` | Simbol emas lain: `GOLD24-7`, `XAUEUR`, `XAUJPY`, `XAUCNH`. Tidak ada `GOLDmicro` |
| Contract size | 100 oz/lot | 0,01 lot = 1 oz |
| Volume min / step / max | 0,01 / 0,001 / 50 | |
| Tick size / tick value | 0,01 / USD 1,00 per lot | = USD 0,01 per 0,01 lot |
| Spread saat ekspor | 55 poin = USD 0,55 | bid 3.717,55 / ask 3.718,10. Satu sampel, bukan rata-rata |
| Stop level / freeze level | 0 / 0 | |
| Margin 0,01 lot | USD 3,72 | `order_calc_margin` (hitung lokal) |
| Stop-out / margin call | 20% / 50% | |
| Swap long / short | −74,75 / +16,53 (mode poin), rollover 3 hari = Rabu | Belum dikonfirmasi dari dokumen broker |
| Komisi, slippage | **tidak tersedia lewat API** | Tetap `null`, tidak ditebak |
| Jam server | UTC+2 | Cocok dengan Athens maupun NY+7 di bulan Desember, jadi tidak memutus D-TZ |

Konsisten dengan ekspor 10 Des: kontrak, lot, swap, dan stop level sama. Spread 54 → 55 dan margin
3,79 → 3,72 berubah karena harga.

**Kelayakan USD 100** (`xauusd.smallcap.kelayakan`, satu sumber sizing repo, biaya pulang-pergi
USD 0,55/oz dari spread terukur, komisi dan rollover dianggap 0, harga 3.718):

| SL (USD/oz) | 0,5% | 1% | 2% | 3% | 5% | 7% |
|---|---|---|---|---|---|---|
| 12 | SKIP (min 2.510) | SKIP (1.255) | SKIP (627,50) | SKIP (418,33) | SKIP (251) | SKIP (179,29) |
| 21 | SKIP (4.310) | SKIP (2.155) | SKIP (1.077,50) | SKIP (718,33) | SKIP (431) | SKIP (307,86) |

Angka dalam kurung = modal minimum (USD) agar 0,01 lot muat. Satu lot minimum pada SL USD 12
membawa kerugian USD 12,55 = **12,55% dari USD 100**. Pada SL 21, USD 21,55 = 21,55%. Bahkan
skenario riset 7% tidak muat. Sesuai TRADING_PLAN §3.2, setup dilewati dan lot tidak dipaksakan.
Komisi yang belum diketahui hanya akan menaikkan angka ini. Hasil ini aritmetika spec, bukan
backtest, dan tidak mengatakan apa pun soal profitabilitas. Akun Micro tidak tersedia di portal
owner (K5), jadi tidak ada asumsi bahwa Micro punya kontrak yang sama.

## 7. Kesiapan pilot realtime 2 jam (Tugas F)

**NOT EXECUTED. AWAITING OWNER APPROVAL, dan prasyaratnya belum lengkap.** Dicocokkan dengan
runbook `docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md` §1–2:

| Prasyarat | Status malam ini |
|---|---|
| Persetujuan tertulis `persetujuan-pilot.txt` (§1.1) | **BELUM ADA** |
| Akun DEMO, satu terminal | OK (`trade_mode=0`) |
| "Disable automatic trading via external Python API" (§1.2) | **AKTIF, terverifikasi**. 14:43 UTC masih `False`; owner mencentangnya, lalu 14:57:59 dan 14:58:09 UTC `tradeapi_disabled=True`, `trade_mode=0` (DEMO), `terminal_trade_allowed=False`. Dibaca dengan venv clone pilot (`MetaTrader5==5.0.6231`), hanya `terminal_info`/`account_info` ([bukti](owner_evidence_20261211/mt5/tradeapi_setelah.txt)) |
| Tepat satu clone di mesin pilot (§1.3) | **SEBAGIAN.** Clone khusus pilot dibuat di lokasi runbook `%USERPROFILE%\QuantLab\Xauusd` (clone baru dari GitHub, riwayat penuh), detached di `060ab84280490f020d7751f6d1f950d6d7136c4f`, `git status --porcelain` kosong, berisi `tick_density.py`, venv Python 3.12.10 x64, `pip check` bersih ([bukti](owner_evidence_20261211/pilot/clone_dan_alat.txt)). Salinan lain **tidak dihapus** sesuai instruksi owner: checkout bersama `COWORK OS\XAUUSD`, empat worktree di `%LOCALAPPDATA%\QuantLab` (termasuk worktree laporan ini dan worktree W-NAT) dan dua di `%LOCALAPPDATA%\XAUUSD QuantLab`. Jadi bunyi harfiah "tepat satu clone" belum terpenuhi. Rekomendasi evaluasi (ChatGPT): **ACCEPT WITH CONDITIONS**, menunggu persetujuan owner dan review formal runbook. Syaratnya: (a) hanya clone pilot yang **aktif** untuk collector dan replay, dipatok ke satu SHA 40-hex yang ditulis di persetujuan; (b) journal dan log hanya di `%LOCALAPPDATA%\QuantLabPrivate\pilot05c`, di luar semua checkout; (c) tidak ada sesi Claude, pytest, atau alat lain yang berjalan dari salinan lain selama jendela pilot (malam ini terlihat pytest sesi Claude lain berjalan bersamaan, §4); (d) tidak ada salinan yang dihapus. Status: **AWAITING OWNER DECISION** |
| Journal pra-`75dd179` | **Tidak ditemukan.** Pencarian nama berkas (tidak ada yang dibuka) diperluas ke seluruh `%USERPROFILE%`, satu-satunya volume lokal C:. Yang cocok hanya kode `tick_journal.py` di checkout/worktree dan dua `building.sqlite3` sisa tes replay sintetis di scratchpad sesi Claude lain ([bukti](owner_evidence_20261211/pilot/utc_dan_journal.txt)) |
| Dua provider UTC | OK: `generate_204` → 204, Cloudflare trace → 200, header `Date` sama dengan jam lokal sampai detik (diulang 15:01 UTC). WinHTTP tanpa proxy, proses Zscaler tidak ada |
| Alat dan sizing (§2.2–2.3) | OK, offline: `mt5-batch` hanya menawarkan `--environment {DEMO LIVE}` dan mewajibkan `--min-free-mib`/`--journal-budget-mib`; sizing = 350 / 700 / 1.178 MiB, sama dengan runbook |
| Jam host tersinkron (§1.5) | OK malam ini: W32Time Running, sumber `pool.ntp.org`, State Sync, offset +0,016…+0,041 dtk. Root Dispersion 1,82 dtk dan W32Time sempat `Stopped`; cek ulang pada hari pilot (§5.3) |
| Ruang kosong ≥ 1.178 MiB di NTFS lokal | OK: C: ±150 GiB bebas |
| W-NAT native lulus pada SHA pilot | **TIDAK**: `05c` gagal di tiga run pada `060ab84` (§4) |
| DC-IQA-01 timing recovery native | **OPEN, gagal native** (tes recovery gagal di run bersih, §4) |
| RAM | Bebas 0,6–0,8 GiB saat suite tes berjalan, dengan Chrome ±2,4 GiB dan VS Code ±1 GiB. Tutup aplikasi berat sebelum pilot |

Checklist eksekusi yang siap dipakai ada di §11.

## 8. Phase 04 dan validasi historis

Tidak berubah: **BLOCKED / NOT AUTHORIZED**. PR #74 (Codex, Q10 dan matriks kesiapan Phase 04)
sudah merge sebagai `9c400be` (log v1.44), jadi tidak dikerjakan ulang di sini. Yang masih butuh laptop owner:

- **D-TZ (L2)**: keputusan tertulis. Jam server UTC+2 di Desember tidak membedakan kedua kandidat.
  Pemeriksaan candle FOMC/NFP di minggu beda-DST (laporan Q1/Q4 §7) tetap jalannya.
- **L5**: menurut Q10-F1 (v1.44), CSV development harus dipisah fisik sebelum `xauusd.diagnostik`.
  Butuh izin tertulis.
- **B19 / L3**: tangkapan layar candle 29 Jan 2026 17:15 (holdout, jangan diubah).
- **B17**: komisi dan swap dari dokumen XM atau jawaban tertulis support.
- **B2/B3/B5**: data tick berkualifikasi, kalender, dan izin tertulis. Bukan pekerjaan malam ini.

Tidak ada backtest, optimasi, akses holdout, atau perubahan strategy registry.

## 9. Ringkasan blocker

| Blocker | Sebelum | Sesudah malam ini |
|---|---|---|
| B4 Drive OAuth native | BLOCKED (OA-NAT-01) | OAuth **VERIFIED**. OA-NAT-01 **verified native** (review independen pending). Kini **BLOCKED oleh OA-NAT-02** di upload |
| B7 Backup independen | NOT ESTABLISHED | **NOT ESTABLISHED** (tidak berubah) |
| B17 Spec broker | Owner-reported, `qualified:false` | Spec GOLD **diekspor ulang dan ditautkan ke akun demo** (server, akhiran login). Komisi, slippage, dan dokumen swap masih terbuka. `qualified:false` |
| C3 Profil Standard vs `GOLD` | OPEN | Bukti tersedia: simbol `GOLD`, kontrak 100. Rekonsiliasi profil tetap tugas engineering |
| B20 / L8 W-NAT | OPEN | **FAILED** pada `060ab84`. Akar Q7 tertutup native. Sisa: timing worker/recovery |
| B22 Jam | OPEN | **PASS WITH LIMITATIONS** (lihat §5) |
| B13 / DC-IQA-01 | OPEN / BLOCKED | **OPEN, kini dengan bukti native gagal**: tes recovery gagal di 2 dari 3 run, termasuk run bersih |
| B9 Izin pilot | NOT GIVEN | NOT GIVEN. Prasyarat lain juga belum lengkap (§7) |
| B5, B2, B3, D-TZ, L5, B19 | — | Tidak berubah |

**Ditutup malam ini:** tidak ada blocker yang tertutup penuh. Yang terverifikasi native: OAuth (bagian
B4), OA-NAT-01, perbaikan harness Q7 (bagian B20), dan sinkronisasi jam (B22, dengan batasan).

## 10. Handoff

### 10.1 OA-NAT-02 untuk Claude Cloud (engineering), lalu review independen

**Reproduksi (sintetis, tanpa jaringan, sudah di PR ini):**
[`scripts/low_storage/test_oa_nat_02_session_url.py`](../scripts/low_storage/test_oa_nat_02_session_url.py).
Tes ini memakai fixture `installation` yang ada dan hanya mengubah header `location` sesi resumable
menjadi bentuk asli Google
(skema `https`, host `www.googleapis.com`, path `/upload/drive/v3/files`, query `uploadType=resumable&fields=…&upload_id=…&session_crd=…`,
nilai sintetis). Kodenya tidak diubah dan pengaman upload tidak dilonggarkan.

| Tes | Status di `9c400be` | Arti "selesai" |
|---|---|---|
| `test_upload_accepts_google_session_url_shape` | **strict xfail** (gagal dengan `Unexpected resumable session endpoint`, sama dengan bukti native) | Lulus, xfail dicabut |
| `test_session_url_on_other_host_or_scheme_is_refused[https://upload.invalid.test]`, `[http://www.googleapis.com]` | **strict xfail** (guard hanya memeriksa path, jadi PUT dengan token Bearer terkirim ke host/skema lain) | Lulus, xfail dicabut |
| `test_session_url_with_unknown_query_key_stays_refused` | **lulus** | Harus tetap lulus. Kunci query di luar allowlist tetap ditolak |

Hasil di laptop owner (`main` `060ab84`, venv `DriveOAuth-main060ab84`, `--basetemp` di luar Temp): berkas ini dan `test_drive_diagnostic.py` **48 lulus, 3 strict xfail, 5 error**. Kelima error adalah tes native DPAPI/NTFS yang memanggil `pwsh`, yang tidak terpasang di lingkungan ini (`FileNotFoundError`). Pada 10 Des tes itu lulus dengan alias `pwsh`, jadi ini masalah lingkungan, bukan regresi.

**Yang perlu diputuskan engineering, bukan di laptop:**
- Allowlist kunci query untuk URL sesi. Usulan minimal: tambah `fields` dan `session_crd`, tetap
  tolak kunci lain, dan pertahankan pemeriksaan path.
- Guard sekarang hanya memeriksa **path**, tidak memeriksa **host** atau skema. Sebaiknya ikut
  mengunci `https` + `www.googleapis.com`, supaya token tidak pernah dikirim ke host lain walaupun
  allowlist dilonggarkan.
- Mock dan adapter tes harus memakai bentuk URL asli. Tes negatif host asing, skema `http`, dan kunci
  query tak dikenal sudah ada di berkas reproduksi di atas.
- **Batas yang tidak boleh dilanggar:** perbaikan tidak boleh mencabut pemeriksaan path, tidak boleh
  menerima kunci query sembarang, dan tidak boleh menghapus syarat `upload_id`. Mengganti guard menjadi
  "terima apa pun dari header `location`" melemahkan pengaman dan ditolak.
- Jalankan ulang ambang mutasi OA-IQA-01 dan sertakan review OA-NAT-01 dalam paket yang sama. Review
  harus oleh sesi lain dari penulis perbaikan.

**Setelah kandidat lolos review:** owner menjalankan `resume --approve RESUME_SYNTHETIC` (bukan
`upload`) pada jendela yang sudah ada, lalu `inspect`, `reconcile`, dan restore terpisah (§10.4).

### 10.2 W-NAT / DC-IQA-01 untuk Claude Cloud

**Reproduksi minimal di laptop owner** (worktree `wnat-060ab8428049`, venv yang sama):

```powershell
$env:PYTHONTZPATH=''; $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
1..5 | % { .venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp="$env:LOCALAPPDATA\QuantLab\wnat-tmp-r$_" `
  tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts }
```

Hasil malam ini: 4 lulus, 1 gagal (ulangan ini terganggu sesi kedua). Bukti yang tidak terganggu
adalah run 3 suite penuh `05c` (22:28, `wnat_20261211-222831-282ae76e`), dengan tes yang sama gagal
setelah 8 recovery. Dua tes worker (`r3_reliability`, `r4_hardening`) hanya gagal di bawah beban
tambahan.

**Pertanyaan engineering, tanpa melonggarkan ambang:**
- Berapa waktu spawn dan `connect` worker SDK di Windows 3.12 (spawn, bukan fork) pada mesin 8 GB?
  Ukur dengan `perf_counter`, dan catat distribusinya, bukan hanya nilai maksimum.
- Apakah timeout `connect` 5 dtk dan deadline recovery 150 ms adalah kontrak produksi atau hanya
  asumsi tes? Kalau kontrak produksi, kegagalan ini temuan DC-IQA-01, bukan flakiness. Keputusan
  mengubah deadline adalah keputusan keselamatan yang butuh review.
- Satu `SDK_TIMEOUT` setelah 76 recovery menghabiskan jatah restart. Perlu dicek apakah ini perilaku
  yang dimaksud (fail-closed) atau penghitungan budget yang terlalu ketat.

### 10.3 Codex

- Q12-F1/Q12-F2 dan B16 tetap pada antrean review yang sudah ada. Malam ini tidak ada perubahan.
- PR #74 sudah merge (v1.44). Branch ini berbasis `9c400be` dan memakai v1.45.

### 10.4 Restore terpisah

`drive_diagnostic` memverifikasi SHA-256 dari pembacaan Drive, tetapi tidak menulis restore ke folder
lain. Repo punya jalur restore **independen** berupa tanda terima restore AWS S3
(`scripts/low_storage/backup.py`, `backup_attest.py`). Jalur itu ditunda owner sejak v1.17 dan tidak
terhubung ke `drive_diagnostic`. Kriteria Tugas B ("restore ke direktori terpisah, tidak menimpa data asli") butuh perintah
`restore --approve RESTORE_SYNTHETIC` atau prosedur manual yang direview: unduh ke folder baru di luar
folder privat, tolak bila tujuan sudah ada, lalu bandingkan SHA-256 dengan manifest lokal.

## 11. Checklist eksekusi pilot (siap dipakai setelah izin tertulis)

Urutan ini tidak mengganti runbook. Ia hanya menandai apa yang dibuktikan malam ini dan apa yang
masih harus dicentang pada hari pilot.

1. Gate engineering: W-NAT native lulus pada SHA yang akan dipatok (§4). DC-IQA-01 diterima atau
   secara tertulis diterima sebagai batasan oleh owner.
2. Jam: W32Time `Running`, `w32tm /query /status` menunjukkan sumber NTP (bukan Local CMOS Clock), lima
   sampel `stripchart` < ±0,1 dtk tepat sebelum mulai.
3. MT5: terminal demo `XMGlobal-MT5 2`, *Tools → Options → Expert Advisors → Disable automatic trading
   via external Python API* dicentang, cek ulang `tradeapi_disabled=True`. Simbol `GOLD`.
4. Clone pilot `%USERPROFILE%\QuantLab\Xauusd` (sudah dibuat malam ini di `060ab84`). Pada hari pilot
   patok ke SHA yang lulus W-NAT, cek `git rev-parse HEAD` dan `git status --porcelain` kosong. Salinan
   lain tidak dihapus tetapi tidak dipakai, dan tidak ada sesi Claude/pytest lain yang berjalan selama
   pilot (syarat ACCEPT WITH CONDITIONS di §7, menunggu keputusan owner).
5. Folder privat `%LOCALAPPDATA%\QuantLabPrivate\pilot05c` di NTFS lokal, di luar OneDrive dan checkout.
   Journal baru. Ruang ≥ `required_free_at_start_mib` (runbook §2.3).
6. `persetujuan-pilot.txt` diisi dan disimpan **sebelum** collector jalan, maksimum 2 jam.
7. Tutup Chrome, VS Code, dan aplikasi berat lain. Matikan sleep dan tunda Windows Update.
8. Satu collector saja. Berhenti pada kriteria abort runbook §4 tanpa diulang di sesi yang sama.
   Simpan artefak sesuai runbook.
