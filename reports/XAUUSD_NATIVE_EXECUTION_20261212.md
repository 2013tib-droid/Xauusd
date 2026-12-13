# Eksekusi native — 12 Desember 2026 (siang): OA-NAT-02, backup/restore sintetis, W-NAT, MT5, storage, B19

> **Rekonsiliasi #79, 13 Des 2026 (v1.49).** Commit guard dan restore sesudah penataan ulang riwayat adalah `319cfed` dan `d0f2a94`. Perbandingan direktori `scripts/` terhadap `9e8a188` dan `3da96a4` masing-masing identik. SHA uji laptop `9a28523` dan `a8736be` belum dapat diverifikasi independen. Klaim native di bawah berasal dari sesi owner. Enam kasus baru mencakup kunci asing kosong, target bersarang dan Git, ID dan versi jurnal, serta verifikasi objek kosong. Tidak ada transfer aktual dalam review ini.


Sesi Claude Code lokal di laptop owner, mengikuti mandat "Native Execution & Blocker Resolution" dari owner.
Branch `claude/native-oa-nat-02-20261212`, ditumpuk di atas PR #77 (`e09cddf`, log v1.47), worktree terpisah
`%LOCALAPPDATA%\QuantLab\native-20261212`. `main` saat sesi = `2bfa0ab` (PR #75). PR #76 dan #77 belum merge
dan tidak diubah. Bukti mentah: [`owner_evidence_20261212_native/`](owner_evidence_20261212_native/README.md).

**Tidak ada order, pilot, collector operasional, backtest, akses holdout, unduhan tick/histori, perubahan
setting daya/jam/terminal, atau penghapusan data owner.** Satu-satunya yang dihapus adalah folder basetemp
pytest buatan sesi ini sendiri (7,8 GB). Timeout, assertion, dan kode realtime tidak diubah.

**Kondisi jam selama sesi.** W32Time `Running` tetapi tidak tersinkron (sumber "Local CMOS Clock", NTP
time.windows.com timeout 0x800705B4). Jam lokal **tertinggal ±3.750 dtk** dibanding header `Date` Google,
Microsoft, dan GitHub (dua sumber sepakat dalam 5 dtk). Semua jam di laporan ini adalah jam lokal laptop.
Uji Drive tidak bergantung jam klien; uji DC-IQA-01 memakai `monotonic` dan referensi jam dinding internal
yang konsisten di dalam satu run. Jam tidak diperbaiki (di luar mandat). [Bukti](owner_evidence_20261212_native/jam/jam_20261212.txt)

## 1. Ringkasan

| Tugas | Hasil | Status |
|---|---|---|
| A. OA-NAT-02 | Perbaikan guard sesi resumable + 29 tes regresi. Upload native **`SYNTHETIC_SHA256_VERIFIED`** | **FIXED, VERIFIED NATIVE — PENDING INDEPENDENT REVIEW** |
| A. Defect baru OA-NAT-03 | `match` pasca-readback menolak objek yang baru diunggah; lolos pada run berikutnya | **OPEN** (fail-closed, bukan false success) |
| B. Backup/restore sintetis | Perintah `restore` baru; restore native `RESTORE_SHA256_VERIFIED files=4 bytes=26215254`, SHA-256 dicek ulang `Get-FileHash` | **PASS WITH LIMITATIONS** (mekanisme sintetis) |
| B. Interupsi di tengah transfer | Monitor kill tidak terpicu; transfer selesai lebih dulu | **NOT TESTED** |
| C. L8 / DC-IQA-01 | Penyebab dilokalisasi: worker terlambat dijadwalkan di bawah kontensi CPU; slack 20 ms dan batas spawn 5 dtk terlalu tipis untuk laptop ini | **L8 FAILED (tetap)**, akar masalah terdiagnosis |
| D. MT5 / USD 100 | `GOLDmicro` tidak ada di akun (bukti 11 Des). Snapshot baru BLOCKED (terminal gagal konek + IPC timeout). Tabel kelayakan dari spec 11 Des | **PASS WITH LIMITATIONS** (aritmetika saja) |
| E. Storage | Inventaris read-only + proyeksi 1–365 hari | **DONE** (proyeksi memakai estimasi R5.1) |
| F. B19 | Pembanding berita publik konsisten, bukan OHLC | **B19 OPEN** |

## 2. SHA

| Peran | SHA |
|---|---|
| `main` saat sesi | `2bfa0ab50f6c92a69da147da3788c9fc9997e91a` |
| Basis branch (PR #77) | `e09cddf1172933ccdd6d172935db8d15ca3ea0d1` |
| Uji native OA-NAT-02 (upload) | `9a285232bc6f58698c1192ae94a9e383be4d45b1` (berbasis `main`) |
| Uji native restore | `a8736be47ef3b1f6dfac85a9d930740d0cbdcbfc` (berbasis `main`) |
| Commit di branch ini | `9e8a188` (OA-NAT-02), `3da96a4` (restore): cherry-pick, isi `scripts/` identik byte-per-byte (`git diff a8736be 3da96a4 -- scripts/` kosong) |
| Uji DC-IQA-01 | worktree yang sama; `xauusd/` dan `tests/realtime/` identik dengan `060ab84` |

## 3. Tugas A — OA-NAT-02

**Akar masalah.** `BoundDrive.request` hanya menerima kunci query `{upload_id, uploadType, upload_protocol}`
pada PUT sesi resumable. Google mengembalikan `fields`, `session_crd`, `uploadType`, `upload_id` (bukti 11 Des),
sehingga PUT pertama selalu ditolak. Adapter tes `Endpoint` menulis ulang URL menjadi `?upload_id=<x>`, jadi CI buta.

**Perbaikan** (`scripts/low_storage/drive_diagnostic.py`, fungsi `session_endpoint`). Tetap fail-closed, tidak
melonggarkan secara menyeluruh:
- skema, host, dan path dipatok di guard: `https://www.googleapis.com/upload/drive/v3/files`, tanpa fragment
  (sebelumnya host hanya dicek oleh `Drive.request` setelah token diminta);
- query di-parse `strict_parsing`, setiap kunci tunggal, `upload_id` wajib;
- kunci yang kita kirim (`uploadType`, `fields`) harus kembali dengan nilai yang sama persis;
- kunci opak Google (`upload_id`, `session_crd`, `upload_protocol`) tidak kosong, ASCII tercetak tanpa spasi, maks 4.096;
- kunci lain tetap ditolak. Transport tetap menolak redirect (`NoRedirect`).

**Tes.** Tiga strict xfail dicabut. `test_oa_nat_02_session_url.py` kini 29 tes: bentuk Google dan bentuk minimal
diterima; host lain, `http`, port, userinfo, sufiks host, kunci asing, kunci ganda, `upload_id` kosong/hilang,
`uploadType=media`, `fields` berubah, spasi/kontrol di nilai opak, pasangan rusak, fragment, path lain ditolak
**sebelum ada PUT**. Adapter `Endpoint` sekarang mengembalikan bentuk URL Google, sehingga seluruh suite
diagnostik berjalan di atas bentuk asli.
- Kontrol: tes baru terhadap guard lama → 13 gagal / 14 lulus.
- Mutasi: 11/11 mutan guard terbunuh ([log](owner_evidence_20261212_native/drive/mutasi_oa_nat_02.txt)).
- Suite Drive: 76 lulus + 5 error yang sudah diketahui (`pwsh` tidak terpasang, tes DPAPI/NTFS native); `test_low_storage` 11 lulus.

**Native** ([transkrip](owner_evidence_20261212_native/drive/transkrip_drive_20261212.txt)). State yang sama dengan 11 Des, tidak direset.
`preflight`/`inspect`/`reconcile` OK, `inspect` lintas proses dan lintas hari OK (autentikasi bertahan, refresh otomatis).
`resume --approve RESUME_SYNTHETIC` (izin dari mandat owner) melewati guard. Hasil akhir: `SYNTHETIC_SHA256_VERIFIED`.
`free_bytes` turun tepat 26.215.254 B = 26.214.400 + 853 (manifest) + 1 + 0, jadi tidak ada objek ganda.
`refresh` → `REFRESH_VERIFIED`.

### 3.1 Defect baru OA-NAT-03 (MEDIUM, ketersediaan; fail-closed)

Dua run `resume` pertama ditolak "Remote metadata conflicts with archive identity" di `Drive.match` yang
dipanggil di akhir `Drive.blocks` (pasca-readback), masing-masing tepat pada objek yang **baru saja** diunggah
lewat sesi resumable (multi-chunk 25 MiB, lalu manifest 853 B). Probe read-only sesudahnya: objek lengkap,
ukuran dan `sha256Checksum` cocok, `version=2`, stabil; readback 25 MiB manual lulus tanpa selisih metadata.
Run ketiga lulus seluruhnya. **Hipotesis:** metadata (kemungkinan besar `version`) belum stabil sesaat setelah
upload resumable, sehingga `match` pertama dan kedua melihat nilai berbeda. Transisinya **tidak teramati
langsung** (run yang gagal belum diinstrumentasi; run terinstrumentasi hanya melihat versi 2 yang stabil).

Dampak: upload pertama sebuah objek baru selalu berakhir dengan penolakan dan butuh `resume` lagi. Tidak ada
false success: tiap penolakan berhenti sebelum catatan versi atau publikasi ditulis, dan `reconcile` tetap konsisten.
Sesi ini **tidak** menambahkan retry atau melonggarkan `match` (larangan mandat). Untuk engineering: putuskan apakah
versi dipatok setelah metadata stabil, atau identitas konten (`size` + `sha256Checksum`) cukup selama readback,
dengan tes yang mensimulasikan kenaikan versi asinkron. Lalu reproduksi native dengan jendela baru dan log `match`.

## 4. Tugas B — backup dan restore sintetis

**Perintah baru** `drive_diagnostic restore --approve RESTORE_SYNTHETIC --target <dir>` (handoff v1.45 §10.4).
Drive read-only (klien tanpa izin tulis menolak mutasi). Target wajib absolut, belum ada, dibuat eksklusif, di luar
folder privat dan di luar repo Git. Catatan jurnal harus cocok dengan fixture lokal sebelum unduh. Unduhan memakai
`Drive.download` yang sudah ada (rentang byte, fsync per blok, verifikasi versi). SHA-256 dihitung ulang dari berkas
hasil. 8 tes baru; 6/7 mutan terbunuh, sisanya `mkdir(exist_ok=True)` yang sudah didahului cek `lexists`
(lapisan anti-race, ekuivalen tanpa race) ([log](owner_evidence_20261212_native/drive/mutasi_restore.txt)).

| Butir | Hasil | Kelas |
|---|---|---|
| Upload | `SYNTHETIC_SHA256_VERIFIED` (§3) | VERIFIED native |
| Download ke direktori restore terpisah | `RESTORE_SHA256_VERIFIED files=4 bytes=26215254` (21 dtk) | VERIFIED native |
| SHA-256 sebelum/sesudah | 4/4 cocok, dihitung ulang dengan `Get-FileHash` di luar Python | VERIFIED native |
| Ukuran dan integritas | 0 / 1 / 26.214.400 / 853 B cocok | VERIFIED native |
| Upload terputus di tengah transfer | Monitor kill tidak terpicu (penghitung I/O proses tidak menangkap kiriman TLS); objek sudah selesai | **NOT TESTED** |
| Pemulihan setelah proses berakhir di tengah publikasi | Dua run berakhir (ditolak OA-NAT-03) setelah objek terunggah tetapi sebelum versi dicatat; run berikutnya memakai objek yang ada tanpa unggah ulang, tanpa duplikat | VERIFIED native (bukan kill di tengah byte) |
| File duplikat | `upload`/`interrupt` → "Existing synthetic window requires resume"; `resume` → "already published"; `provision` → "Archive root already pinned"; `free_bytes` tepat | VERIFIED native |
| Overwrite tanpa izin | restore ke target yang ada → exit 2, isi tidak berubah; target di dalam folder privat → exit 2, tidak dibuat; tanpa `--approve` → ditolak | VERIFIED native |
| Persistensi autentikasi | proses baru tiap perintah, lintas hari sejak 10 Des | VERIFIED native |
| Refresh token resmi | `refresh` → `REFRESH_VERIFIED` | VERIFIED native |

**Batas.** Ini bukti **mekanisme** pada fixture sintetis 25 MiB di satu akun Google. **Backup independen (B7)
tetap NOT ESTABLISHED**: satu akun bukan backup independen, tidak ada data produksi, interupsi di tengah transfer
belum teruji, dan kode belum direview independen. Token mode Testing diperkirakan kedaluwarsa ±17 Des.
Jendela sintetis di state laptop sekarang sudah `published`; uji interupsi berikutnya butuh mekanisme jendela baru
dari engineering (handoff v1.47 §10).

## 5. Tugas C — L8 / W-NAT / DC-IQA-01

Bukti: [`wnat/dciqa_breakdown_20261212.txt`](owner_evidence_20261212_native/wnat/dciqa_breakdown_20261212.txt).
Rancangan tiap lengan ditetapkan sebelum run, tanpa ulangan. Log DEBUG bawaan `sdk_worker` (`sdk_latency`,
`sdk_deadline`) diaktifkan; Python 3.13.2 (`monotonic` = QPC, sistem-wide, jadi stempel anak dan induk sebanding).

| Lengan (Python 3.13, tes recovery DC-IQA-01) | Gagal | Catatan |
|---|---|---|
| Mesin tenang (MT5 tertutup, CPU 5–16%) | **0/10** | 946 panggilan recovery; overhead di luar SDK p99 1,85 ms, maks 17,9 ms |
| 7 burner CPU prioritas normal (CPU 99–100%) | **10/10** | semua `SDK_TIMEOUT`; `worker_started` 20,9–47,1 ms setelah dispatch |
| 7 burner prioritas Idle | **2/5** | satu `worker_started` 22,6 ms, satu `sleep(0.13)` anak molor ke 144,9 ms |

Spawn worker → `connect` pertama (`SyntheticSDK`, batas di tes 5 dtk): tenang 1,45–1,76 dtk (3.12) dan
1,35–1,45 dtk (3.13); di bawah beban CPU **3,90–4,49 dtk**. Dua kegagalan W-NAT 11 Des selain DC-IQA-01
(`test_worker_replaces_failed_process[1-SDK_TIMEOUT]`, `test_rolling_worker_budget…`) gagal tepat di `connect`
pertama setelah spawn (5,3 dtk), dengan RAM bebas 0,81 GiB.

**Kesimpulan.**
- Fase yang molor adalah **penjadwalan proses worker** (bangun membaca pipe, atau tidur yang molor), bukan IPC
  (p99 0,3–0,6 ms), serialisasi, fsync jurnal (di luar panggilan), file locking, konsistensi jurnal, atau quarantine.
- Kelas: **resource laptop + kontrak deadline yang tipis**. Slack 20 ms (150 − 130 ms) ≈ satu kuantum penjadwal
  Windows; batas spawn 5 dtk tinggal ±0,5 dtk margin di bawah beban. Sesi malam v1.47 (MT5 terbuka, CPU sampai
  94%) gagal 3/10, konsisten dengan ini. Resolusi `GetTickCount64` (v1.46) menambah noise tetapi bukan penyebab utama.
- Relevansi produksi: collector nyata berjalan berdampingan dengan terminal MT5. Apakah kontrak 150 ms aman
  bergantung pada latensi SDK MT5 nyata, yang belum diukur. Ini **keputusan desain/keselamatan** engineering
  (kontrak per platform dari distribusi terukur, prioritas proses worker, worker cadangan pra-spawn, dan apakah satu
  `SDK_TIMEOUT` recovery harus mengakhiri sesi), bukan perbaikan dengan memperbesar timeout.
- Perbedaan Windows/Linux: `spawn` (bukan `fork`) membuat startup worker ±1,5 dtk saat tenang; penjadwal Windows
  desktop tidak memberi jaminan bangun di bawah ±15 ms saat CPU penuh.

**Status: L8 tetap FAILED, DC-IQA-01 tetap OPEN.** Suite W-NAT penuh tidak dijalankan ulang: tanpa perubahan
kode atau kontrak, run penuh hanya mengulang hasil yang sama. Tidak ada tes yang bergantung pada jam dinding di lengan ini.

## 6. Tugas D — MT5 dan kelayakan modal USD 100

- **`GOLDmicro` tidak ada.** Ekspor 11 Des: simbol emas di akun demo `XMGlobal-MT5 2` hanya `GOLD`, `GOLD24-7`,
  `XAUEUR`, `XAUJPY`, `XAUCNH`; Micro tidak ditawarkan di portal owner (K5). Asumsi mandat berbeda dari bukti.
- **Snapshot baru BLOCKED.** `mt5.initialize` meluncurkan terminal (`C:\Program Files\MetaTrader 5`, build 6380),
  tetapi log terminal mencatat "connection to XMGlobal-MT5 2 lost" dan otorisasi MQL5.community gagal; dua
  percobaan berakhir IPC timeout (−10005). Skrip berhenti sebelum panggilan simbol mana pun. Terminal yang
  diluncurkan sesi ini ditutup normal. Cache tick/histori **tidak tumbuh** ([sebelum](owner_evidence_20261212_native/mt5/cache_sebelum.txt) /
  [sesudah](owner_evidence_20261212_native/mt5/cache_sesudah.txt)). 12 Des adalah Sabtu, jadi spread baru pun hanya kutipan Jumat.
- **AutoTrading / trade API.** Bukti terakhir (11 Des): `terminal_trade_allowed False`, `tradeapi_disabled True`.
  Sesi ini tidak bisa membacanya ulang karena IPC timeout. Tidak ada order, `order_check`, atau `order_send`.
- Spec yang dipakai: `GOLD`, kontrak 100 oz/lot, min 0,01, step broker 0,001 (repo 0,01), maks 50, tick 0,01 =
  1 USD/lot, calc mode CFD-leverage, 1:1000, stops/freeze level 0, spread 0,55 USD/oz (Jumat 11 Des), swap long
  −74,75 / short +16,53 poin per lot (Rabu 3×), margin 0,01 lot 3,72 USD. Komisi, slippage, dan jam sesi tidak tersedia lewat API.

Tabel lengkap 36 sel (SL 5/8/12/15/21/30 × risiko 0,5–7%): [kelayakan_usd100_tabel.txt](owner_evidence_20261212_native/mt5/kelayakan_usd100_tabel.txt).
Sizing memakai `xauusd.engine.size_position` dengan kebijakan `skip` (TRADING_PLAN §3.2), biaya pulang-pergi 55 USD/lot (spread, komisi 0 = batas bawah).

| SL (USD/oz) | Risiko | Budget | Lot ideal | 0,01 lot rugi di SL | Modal minimum | Layak |
|---|---|---|---|---|---|---|
| 12 | 1% | 1,00 | 0,0008 | 12,55 (12,6%) | 1.255 | TIDAK |
| 12 | 7% | 7,00 | 0,0056 | 12,55 | 179 | TIDAK |
| 21 | 1% | 1,00 | 0,0005 | 21,55 (21,6%) | 2.155 | TIDAK |
| 21 | 7% | 7,00 | 0,0032 | 21,55 | 308 | TIDAK |
| 5 | 7% | 7,00 | 0,0126 | 5,55 (5,5%) | 79 | YA (skenario riset) |

Dari 36 sel hanya SL 5 USD/oz pada risiko 7% yang menghasilkan 0,01 lot. Pada aturan 1%, modal USD 100 tidak
bisa membuka satu posisi pun untuk SL ≥ 5 USD/oz. Margin (3,72 USD) bukan pembatas; lot minimum yang membatasi.
Angka SL 12/21 sama dengan hasil 11 Des dan Q3. **Kelayakan ukuran posisi tidak berarti strategi profitable.**

## 7. Tugas E — penyimpanan

[Inventaris](owner_evidence_20261212_native/storage/inventaris_20261212.txt) · [proyeksi](owner_evidence_20261212_native/storage/proyeksi.txt).
C: 475 GiB, bebas 150,8 GiB; RAM 7,85 GiB (bebas 1,0–1,6); Drive bebas 390,2 GiB. Cache tick MT5 (terminal
owner) 1,40 GB, histori 0,79 GB. Journal collector nyata 0 B.

Proyeksi dengan estimasi R5.1 1,1 GiB/hari (bukan angka terukur), staging 1×, satu hari scratch restore, temp 10%,
cadangan Windows 20 GiB:

| Hari | Kebutuhan lokal tanpa eviction | % ruang C: terpakai | Arsip Drive | % Drive bebas |
|---|---|---|---|---|
| 1 | 3,5 GiB | 3% | 1,1 GiB | 0,3% |
| 7 | 18,0 GiB | 14% | 7,7 GiB | 2,0% |
| 30 | 73,7 GiB | 56% | 33,0 GiB | 8,5% |
| 90 | 218,9 GiB | 167% | 99,0 GiB | 25,4% |
| 365 | 884,4 GiB | 676% | 401,5 GiB | 103% |

Tanpa eviction lokal, C: habis ±54 hari. Eviction butuh backup independen terverifikasi (B7), jadi batas ini nyata
saat ini. Kompresi belum diukur pada tick nyata. Pelajaran sesi: uji mutasi suite Drive memakan ±7,8 GB temp
(fixture 25 MiB per tes); di laptop ini basetemp harus dibersihkan setelah tiap batch.

## 8. Tugas F — B19

[Catatan pembanding](owner_evidence_20261212_native/b19/pembanding_b19_20261212.txt). 9 Agu 2021 01:45 server = 8 Agu
22:45 UTC: low XM 1.680,44 vs low publik 1.677,9–1.684 (Kitco, BullionStar, Reuters/MarketWatch), jam cocok dengan
flash crash pembukaan Asia. 29 Jan 2026 17:15 server = 15:15 UTC: hanya high/low harian publik (5.594,82 / 5.109,62,
CNBC), tanpa stempel menit. Ini konsistensi berita, **bukan validasi OHLC**. **B19 tetap OPEN.** Pembanding memadai
butuh bar M1/M15 dari provider lain pada jam UTC yang sama; pilihan sumber adalah keputusan owner.

## 9. Defect baru

| ID | Severity | Ringkasan | Status |
|---|---|---|---|
| OA-NAT-03 | MEDIUM (ketersediaan) | `match` pasca-readback menolak objek resumable yang baru diunggah; lolos di run berikutnya | OPEN → engineering |
| DC-IQA-01 (dipertajam) | HIGH (tetap) | Kegagalan berasal dari keterlambatan penjadwalan worker di bawah kontensi CPU; slack 20 ms | OPEN → keputusan kontrak |
| W-NAT spawn | MEDIUM | `connect` pertama setelah spawn 3,9–4,5 dtk di bawah beban vs batas 5 dtk | OPEN → engineering |
| ENV-CLOCK-1212 | INFO (lingkungan) | Jam lokal −3.750 dtk, NTP timeout, W32Time tidak sinkron | dicatat ke B22 |
| ENV-MT5-1212 | INFO (lingkungan) | Terminal gagal konek ke server + IPC timeout | dicatat, butuh owner |

## 10. Handoff

- **Review independen (Claude Cloud / Codex):** diff `9e8a188` dan `3da96a4` (guard `session_endpoint`, perintah
  `restore`), termasuk ambang mutasi, dan klaim "fail-closed" pada OA-NAT-03.
- **Engineering:** OA-NAT-03; mekanisme jendela sintetis baru untuk uji interupsi native tanpa reset manual; keputusan
  kontrak deadline DC-IQA-01 dan batas spawn berdasarkan distribusi §5.
- **Owner:** lihat laporan akhir sesi (koneksi terminal MT5, sinkronisasi jam, sumber pembanding B19, izin
  pembersihan temp lama).

Gate tidak berubah: Phase 04 BLOCKED / NOT AUTHORIZED, pilot NO-GO, backup NOT ESTABLISHED, profitabilitas UNKNOWN.
