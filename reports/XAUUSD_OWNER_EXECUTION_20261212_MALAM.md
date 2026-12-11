# Eksekusi native owner — 11–12 Desember 2026, sesi malam (±23:20–00:30 WIB)

Sesi Claude Code lokal di laptop owner, lanjutan dari [laporan lanjutan 11 Des](XAUUSD_OWNER_EXECUTION_20261211_LANJUTAN.md)
(draft PR #76, `ab02254`, log v1.46). Branch `owner/execution-20261212-malam` dibuat dari `ab02254`, di worktree
terpisah `%LOCALAPPDATA%\QuantLab\owner-20261212`. PR #75 sudah merge ke `main` (`2bfa0ab`, v1.45). PR #76 tidak
diubah dan tidak di-merge. Bukti mentah ada di [`owner_evidence_20261212/`](owner_evidence_20261212/README.md).

**Tidak ada order, pilot, collector operasional, backtest, akses holdout untuk riset, unduhan tick, upload/resume
Drive, reboot, perubahan setting daya, atau penghapusan data.** Kode repo, timeout, dan assertion tidak diubah.
Folder temp diagnostik lama dan baru dibiarkan.

## 1. Ringkasan

| Tugas | Hasil | Kelas |
|---|---|---|
| B19 screenshot | **2/2 diambil owner, isi dicek.** 29 Jan 2026 17:15: range 282,13 (cocok dengan ≈282). 9 Agu 2021 01:45: O=H 1753,56, L=C 1680,44 | Diamati di sesi ini (terminal XM sendiri) |
| Jam dan baterai | **Mekanisme teridentifikasi (hipotesis kuat).** Fast Startup + baterai mati + charger dicabut semalaman → RTC tanpa daya → Windows melanjutkan dengan jam saat "shutdown" → W32Time men-*step* ±22 jam. Mulai 31 Okt 2026 | Event Log + WMI + keterangan owner |
| DC-IQA-01 A/B | **Hipotesis "utama" v1.46 dikoreksi.** Kode yang sama: 3.12 (`GetTickCount64`) gagal 6/10, 3.13 (`monotonic` = QPC) gagal 3/10, semuanya `SDK_TIMEOUT` → `RECOVERY_SESSION_LOST`. Fisher dua sisi p = 0,37. Jam kasar bukan satu-satunya penyebab, dan ganti jam saja tidak menutup DC-IQA-01 | Diamati di sesi ini, diagnostik |
| Prosedur uji kandidat DC-IQA-01 | Siap (§4), belum dijalankan | — |
| Checklist Drive | Siap (§5). Temuan: di state sekarang hanya `resume` yang mungkin. Interupsi native belum pernah teruji dan tidak bisa diulang di jendela ini | Pembacaan kode `main` `2bfa0ab` |
| D-TZ | **Owner menyetujui rekomendasi PR #76 §7.4** dalam sesi ini | Keputusan owner |
| Uji charger | Owner belum bisa malam ini. **PENDING** | — |

## 2. Jam Windows dan baterai (Tugas 2)

[Bukti](owner_evidence_20261212/jam/jam_baterai_20261212.txt). Semua pemeriksaan read-only. Tidak ada setting yang diubah.

**Kondisi 11 Des 23:22.** W32Time `Running`, sumber `pool.ntp.org` stratum 3, Root Dispersion 0,086 dtk,
offset ke `time.windows.com` +0,043…+0,051 dtk (5 sampel). Masih < ±0,1 dtk, setara dengan v1.46.

**Riwayat step.** Event Log System tersimpan sejak 1 Sep 2025. Step ≥ 60 dtk **pertama kali** muncul 31 Okt 2026
(1.734.239 dtk ≈ 20 hari). Sesudahnya ada 10 kali lagi, dan tiap step ≈ lama laptop tidak dipakai (paling besar
2.061.845 dtk ≈ 23,9 hari, 11 Nov → 5 Des). Sebelum 31 Okt tidak ada sama sekali.

**Urutan menurut RecordId (10 → 11 Des).** Restart bersih 23:08:41 (`boot type 0x0`). Event berikutnya adalah
`6013 uptime 197 dtk` dan step "dari 2026-12-10T16:11:57Z ke 2026-12-11T14:22:05Z". 23:08:41 + 197 dtk = 23:11:58,
tepat jam basi itu. Jadi **jam dinding dan uptime membeku di titik yang sama**, lalu sistem lanjut tanpa boot baru.
Itu pola resume dari hibernasi. Event sleep/resume normal tercatat 139 kali di log yang sama, tetapi tidak ada di jeda ini.

**Daya dan baterai.**
- Fast Startup aktif (`HiberbootEnabled=1`). "Shut down" dari Start menghibernasi kernel, dan uptime berlanjut. S0/Modern Standby tidak didukung.
- Baterai: kapasitas penuh **13.093 dari 37.130 mWh (35%)**, 546 siklus. Terbaca 0%, dan di AC **tidak mengisi** (`Charging=False`).
  `powercfg /batteryreport` berhenti mencatat sejak minggu 31 Okt–7 Nov 2026.
- Kernel-Power 41 (mati tanpa shutdown bersih) 5× sejak 5 Nov. Kernel-Processor-Power 37 (CPU dibatasi firmware)
  naik dari 1–2/bulan menjadi 12 (Nov) dan 8 (Des).
- Keterangan owner: akhir sesi = Shut down, charger dicabut malam, laptop langsung mati tanpa charger.

**Mekanisme (hipotesis kuat, belum diuji langsung).** Sejak baterai rusak (±31 Okt), mencabut charger memutus daya
total. RTC di laptop ini tampaknya tidak bertahan tanpa daya baterai utama. Saat dinyalakan, Windows melanjutkan
hibernasi Fast Startup dengan jam terakhir, lalu W32Time (start *Delayed*) men-*step* ±2–3 menit kemudian.
Sebab status `Stopped` pada 11 Des belum terjelaskan.

**Uji pembeda tanpa mengubah setting:** satu malam dengan charger tetap tercolok setelah Shut down. Bila besok
tidak ada step ±22 jam, mekanismenya terkonfirmasi. Owner belum bisa malam ini, jadi uji ini **PENDING**.
Alternatifnya mematikan Fast Startup, tetapi itu perubahan setting daya dan butuh izin owner. Tidak dilakukan.

**Dampak pilot.** (1) Tanpa baterai, listrik padam = laptop mati seketika, collector berhenti di tengah tulis.
(2) Selama ±3 menit pertama setelah menyala jam salah ±22 jam. Atestasi UTC dua provider seharusnya fail-closed,
tetapi pilot hanya boleh dimulai setelah `w32tm /query /status` menunjukkan sinkron hari itu. Penggantian
baterai atau UPS adalah keputusan perangkat keras owner.

**B22: tetap PASS WITH LIMITATIONS.** Sebab step kini teridentifikasi sebagai hipotesis, tetapi belum tertutup.

## 3. DC-IQA-01: A/B interpreter (Tugas 5, diagnostik)

**Alasan.** v1.46 menyebut resolusi `GetTickCount64` (15,625 ms) sebagai penyebab utama. Python 3.13.2 sudah
terpasang di laptop, dan `monotonic()`-nya memakai QPC (100 ns), terverifikasi native. Dengan begitu hipotesis
bisa diuji tanpa mengubah kode: tes, SHA, timeout, dan assertion sama, hanya interpreter yang berbeda.

**Rancangan, ditetapkan sebelum run.** Worktree W-NAT `060ab84` (read-only, `git status` tetap kosong).
3.12 = venv W-NAT yang ada (3.12.10). 3.13 = venv baru di luar worktree (`venv313-dciqa-diag`, hanya
pytest 9.2.0, numpy 2.5.5, pandas 3.1.2, python-dateutil 4.0.0, tzdata 2026.6, versi pin repo). 10 putaran
× (3.12 lalu 3.13), tanpa plugin dan tanpa ulangan. Masing-masing dengan `--basetemp` + JUnit di luar worktree.
[Skrip](owner_evidence_20261212/dciqa_ab/run_ab.ps1) · [hasil](owner_evidence_20261212/dciqa_ab/hasil_ab.txt) · [run](owner_evidence_20261212/dciqa_ab/runs/).

| Lengan | `monotonic` | Run gagal | `SDK_TIMEOUT` | Durasi run lulus |
|---|---|---|---|---|
| 3.12.10 | `GetTickCount64`, 15,625 ms | **6/10** | 6 (semua → `RECOVERY_SESSION_LOST`) | 25,6–25,8 dtk |
| 3.13.2 | QPC, 100 ns | **3/10** | 3 (semua → `RECOVERY_SESSION_LOST`) | 25,7–29,1 dtk |

23:47–23:56 WIB. RAM bebas 0,37–1,46 GiB, CPU 6–94% (dicatat per run). Tidak ada Python lain. MT5 terbuka.
Selama run, sesi ini membuat satu worktree git dan owner berinteraksi dengan MT5/dialog. Karena lengan
berselang-seling, gangguan itu kena ke keduanya. Kegagalan 3.13 terjadi pada CPU 22%, 94%, dan 22%.

**Tafsir.**
- Jam QPC **tidak menghilangkan** kegagalan. Dengan `monotonic` beresolusi 100 ns, `SDK_TIMEOUT` berarti
  round-trip recovery benar-benar melewati 150 ms. Jadi penyebab yang di v1.46 disebut "penyumbang" (jitter
  penjadwalan Windows, balasan tertahan di induk) cukup untuk menggagalkan tes sendirian.
- Selisih 6/10 vs 3/10 tidak bermakna (p = 0,37). Resolusi jam mungkin ikut menyumbang, tetapi efeknya belum
  terbukti. 3.12 gabungan dengan v1.46: 10/20 run gagal.
- Konsekuensi untuk engineering: opsi "ganti sumber waktu deadline ke QPC" (v1.46 §3.6) **tidak cukup sebagai
  perbaikan**, dan tetap merupakan pelonggaran ±10 ms yang butuh keputusan keselamatan. Pertanyaan yang tersisa
  adalah kontrak: apakah 150 ms dengan latensi uji 130 ms (slack 20 ms) memang realistis di Windows desktop
  8 GB, dan apakah satu `SDK_TIMEOUT` recovery harus mengakhiri sesi. Keduanya keputusan desain/keselamatan,
  bukan untuk sesi laptop.
- Batas: tanpa plugin QPC, run ini tidak memisahkan apakah jeda terjadi di anak, IPC, atau thread induk. Sampel kecil.

**Status: L8 tetap FAILED, DC-IQA-01 tetap OPEN.**

## 4. Prosedur uji native kandidat perbaikan DC-IQA-01 (siap pakai, belum dijalankan)

Prosedur ini untuk **sesudah** engineering memilih kontrak deadline (§3.6 laporan lanjutan 11 Des) dan
kandidatnya lolos review independen. Sesi laptop tidak mengubah `RECOVERY_TIMEOUT`, `IQA_RECOVERY_LATENCY`,
timeout `connect`, assertion, atau kode produksi. Kalau diff kandidat menyentuh salah satunya tanpa keputusan
yang sudah direview, **jangan jalankan**. Laporkan saja.

**Prasyarat**
- SHA kandidat dan SHA basis (`060ab84` atau `main` saat itu) tertulis. Review independen lulus. Keputusan
  kontrak tercatat di log.
- Laptop: charger **tercolok** (baterai mati, §2), tidak ada proses Python/pytest lain, Chrome dan VS Code
  ditutup bila bisa, W32Time `Running` dan sudah di-*step* hari itu (`w32tm /query /status`, lihat §2).
- Tidak ada MT5, order, pilot, backtest, atau holdout. Uji ini sintetis.

**Langkah**
1. Worktree baru di luar checkout bersama: `git worktree add "$env:LOCALAPPDATA\QuantLab\dciqa-<sha12>" <sha>`.
   Venv baru dari `requirements.txt` + `requirements-realtime.txt` dengan **Python 3.12.10** (interpreter
   produksi). `pip check` harus bersih.
2. Cek pagar: `git diff 060ab84 <sha> -- xauusd/realtime/market_data/sdk_worker.py tests/realtime/test_phase_05c_r3_iqa_delta.py`.
   Cocokkan dengan keputusan yang direview: konstanta 150 ms, latensi 130 ms, batas `connect` 5/10 dtk, dan
   assertion tes. Simpan keluaran diff.
3. Catat `time.get_clock_info('monotonic')` dan `('perf_counter')` dari venv itu.
4. **Rancangan tetap, ditulis sebelum run:** 30 run tes
   `tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts`
   pada kandidat, berselang-seling dengan 10 run kontrol pada basis. Gunakan `-p no:cacheprovider`,
   `PYTHONDONTWRITEBYTECODE=1`, `--basetemp` dan `--junitxml` per run di luar worktree. Skrip A/B malam ini
   ([`run_ab.ps1`](owner_evidence_20261212/dciqa_ab/run_ab.ps1)) bisa dipakai dengan dua path venv diganti.
5. Kriteria:
   - **Kontrol harus masih gagal** minimal sekali (basis 3.12 gagal 4/10 pada 11 Des dan 6/10 malam ini, §3).
     Kalau kontrol 0/10, malam itu tidak diskriminatif. Catat dan jangan klaim apa pun.
   - Kandidat **lulus** hanya bila 0/30 gagal dan 0 baris `SDK_TIMEOUT`. Dengan laju gagal basis ±50%/run,
     peluang 0/30 secara kebetulan < 10⁻⁸. Kalaupun lajunya hanya 10%, peluangnya ±4%.
   - Satu kegagalan kandidat = **gagal**. Jangan ulang sampai lulus.
6. Opsional: satu batch 5 run dengan plugin pasif `diagplug.py` (bukti 11 Des) untuk memastikan tidak ada
   deadline yang terpicu di bawah 150 ms waktu nyata QPC.
7. Bila semua lulus: satu run suite W-NAT penuh `tools/owner/uji_native_05c.ps1 -Sha <sha>` (L8) dengan kondisi
   mesin dicatat. Jika ada tes sintetis jam bertick kasar (permintaan engineering §3.6), tes itu harus ikut lulus di Windows.
8. Sesudahnya: `git status --porcelain` di worktree harus kosong. **Jangan hapus** folder temp atau evidence.
9. Laporan: SHA, versi Python dan sumber jam, jumlah run per lengan, kegagalan beserta log, kondisi RAM/CPU per
   run. L8 PASS hanya bila suite penuh hijau. DC-IQA-01 ditutup hanya lewat review independen dan keputusan owner,
   bukan oleh sesi laptop.

## 5. Checklist Google Drive: upload, resume, restore (setelah OA-NAT-02 diperbaiki)

**Gerbang (semua wajib sebelum perintah tulis apa pun):**
- [ ] Perbaikan OA-NAT-02 merge ke `main`. Tiga strict xfail di `test_oa_nat_02_session_url.py` sudah dicabut
      dan lulus, dan `test_session_url_with_unknown_query_key_stays_refused` tetap lulus.
- [ ] Review independen (sesi lain dari penulis) lulus, termasuk ambang mutasi OA-IQA-01 dan review OA-NAT-01.
- [ ] Izin tertulis owner yang **terpisah** untuk `resume --approve RESUME_SYNTHETIC`, dan nanti untuk restore.
- [ ] Token mode Testing masih berlaku (perkiraan kedaluwarsa ±17 Des). Kalau `inspect` minta otorisasi ulang,
      berhenti dan jalankan `reauthorize` hanya atas izin owner.

**Fakta kode yang membatasi urutan** (`scripts/low_storage/drive_diagnostic.py:211–219`, `main` `2bfa0ab`):
`upload` dan `interrupt` **ditolak** selama state lokal punya `reservation_id` ("Existing synthetic window
requires resume"). Setelah `published`, semua transfer ditolak. Jadi di state laptop sekarang:
- "Upload" = **`resume`** pada jendela yang ada. Jangan jalankan `upload`.
- Uji **interupsi di tengah transfer** tidak bisa diulang di jendela ini. 11 Des, `interrupt` ditolak
  OA-NAT-02 sebelum ada byte terkirim, jadi interupsi native belum pernah benar-benar teruji. Membuat jendela
  baru berarti mengubah atau mereset state lokal, dan itu keputusan engineering plus owner, bukan improvisasi
  laptop. Catat sebagai **NOT TESTED**.

**Langkah (Windows PowerShell non-elevated, worktree baru pada SHA yang direview):**
1. `git worktree add "$env:LOCALAPPDATA\QuantLab\drive-<sha12>" <sha>`, venv baru dari `requirements-drive-oauth.txt`, `pip check` bersih.
2. `python scripts/low_storage/drive_diagnostic.py preflight` → `OFFLINE_PREFLIGHT_OK`.
3. `… inspect` → `READ_ONLY_OK free_bytes=… folder=verified`. Catat `free_bytes` (11 Des: 418.960.240.761).
4. `… reconcile` → `READ_ONLY_RECONCILED`. Selain ini: **berhenti**.
5. `… resume --approve RESUME_SYNTHETIC`. Catat kode keluaran dan baris status saja.
   - Exit 2 `DIAGNOSTIC_REFUSED_…`: berhenti, jalankan `reconcile` dan `inspect`, lalu laporkan. Jangan coba `upload`.
   - Exit 3 `SYNTHETIC_INTERRUPTED_RUN_RESUME`: koneksi putus di tengah. Inilah satu-satunya bukti interupsi
     alami. Jalankan `resume` lagi **sekali**, lalu laporkan.
6. `… inspect` dan `… reconcile` lagi. Fixture 0 B, 1 B, dan 25 MiB tercatat dengan versi yang cocok. `free_bytes`
   turun ±25 MiB ditambah metadata.
7. **Restore: BLOCKED sampai ada perintah yang direview.** `drive_diagnostic` belum punya `restore`
   (handoff v1.45 §10.4). Kriteria sesudah perintah ada: tujuan berupa direktori **baru** di luar folder privat
   dan tolak bila sudah ada. SHA-256 tiap berkas harus sama dengan fixture lokal. Tidak ada berkas lokal yang ditimpa.
8. Catat: SHA kode, perintah, kode keluaran, `free_bytes` sebelum/sesudah, kecocokan SHA-256. **Jangan** catat
   token, client ID, email, ID Drive, atau URL sesi.
9. Sesudahnya: B4 bisa naik ke "upload native VERIFIED" bila langkah 5–6 lulus. Restore tetap terpisah.
   **B7 tetap NOT ESTABLISHED**, karena satu akun Google bukan backup independen.

## 6. B19: dua screenshot (Tugas 1)

[Bukti](owner_evidence_20261212/b19/screenshot_b19.txt). Owner mengikuti panduan PR #76 §6 langkah demi
langkah. Satu koreksi untuk panduan itu: di MT5 kotak navigasi cepat baru muncul **setelah menekan Enter**,
bukan saat mulai mengetik. Chart tidak menampilkan "waiting for update". Tidak ada Request bar/tick,
Strategy Tester, atau unduhan. PNG ada di luar repo (`%USERPROFILE%\xauusd_evidence\b19\`), nomor akun tidak tampak.

| Bar (jam server) | Data Window | SHA-256 PNG |
|---|---|---|
| 2026.01.29 17:15 (holdout) | range High−Low **282,13**. OHLC tidak ditulis di repo | `07746bea…778172e` |
| 2021.08.09 01:45 | O 1753,56, H 1753,56, L 1680,44, C 1680,44, range 73,12, tick vol 1085, spread 23 | `94600230…585d085` |

**Status B19/L3:** bukti chart **ADA**. Bar 29 Jan 2026 yang disimpan terminal XM cocok dengan range yang
tercatat, dan ini melengkapi analisis tick owner sebelumnya. **Pembanding harga independen dari provider
lain belum ada**, jadi B19 belum ditutup. Keputusan kustodian (bar dipertahankan apa adanya) tetap berlaku.
Candle tidak diubah atau dihapus.

## 7. D-TZ: keputusan owner (Tugas 5)

Dalam sesi ini (dialog AskUserQuestion, 11 Des ±23:50 WIB), owner memilih **"Setuju rekomendasi"** untuk
PR #76 §7.4:
- `--source-tz Europe/Athens` untuk export XM `GOLD` 2020–2022 dengan SHA-256
  `a5d935ee118f752645eaba647e347f98c6a5a9c0514e59d23b6b8548eee625a2`.
- 2023 ke atas **kondisional**: dicek ulang dengan `cekdata` tanpa `--source-tz` pada partisi yang diizinkan
  saat L5/Phase 04 dibuka.

Owner diberi tahu bahwa laporan PR #76 belum direview independen. **L2 = DECIDED (lingkup di atas).**
L5 tetap BLOCKED karena masih butuh otorisasi tertulis terpisah. Tidak ada konfigurasi yang diubah dan tidak
ada `diagnostik` yang dijalankan.

## 8. Pekerjaan native lain (Tugas 5)

| Pekerjaan | Status malam ini |
|---|---|
| B19 screenshot | **DONE** (§6) |
| Diagnosis jam/baterai | **DONE** (§2). Uji charger PENDING owner |
| A/B DC-IQA-01 3.12 vs 3.13 | **DONE** (§3) |
| Keputusan D-TZ | **DONE** (§7) |
| Pertanyaan CS XM (PR #76 §8) | PENDING, aksi owner di luar laptop |
| Tes native DPAPI/NTFS Drive (5 error karena `pwsh` tidak terpasang, v1.45) | BLOCKED. Memasang PowerShell 7 = instal perangkat lunak, butuh izin owner |
| Uji kandidat DC-IQA-01, resume/restore Drive, W-NAT penuh | BLOCKED, menunggu engineering + review (§4, §5) |
| Pilot, backtest, `diagnostik` L5 | NOT AUTHORIZED |

## 9. Pertanyaan dan keputusan owner

1. **Uji charger** (tanpa ubah setting): di malam yang bisa, setelah Shut down biarkan charger tercolok. Sesi
   berikut cukup membaca Event Log.
2. **Perangkat keras:** ganti baterai atau pakai UPS sebelum pilot? Tanpa salah satunya, listrik padam = laptop mati.
3. **Fast Startup:** perlu dimatikan? (Opsional, perubahan setting daya, hanya dengan izin tertulis.)
4. **PowerShell 7 (`pwsh`):** izinkan instalasi agar 5 tes native DPAPI/NTFS bisa jalan lagi?
5. Kirim 5 pertanyaan CS XM (PR #76 §8).

## 10. Handoff

- **Engineering (Claude Cloud), DC-IQA-01:** pakai §3 sebagai koreksi atas v1.46 §3.4. QPC saja tidak cukup.
  Keputusan kontrak deadline dan perilaku fail-closed recovery diperlukan sebelum ada kandidat. Uji native
  kandidat mengikuti §4.
- **Engineering, OA-NAT-02:** sertakan dalam perbaikan cara menguji interupsi native yang tidak memerlukan
  reset manual state (§5), atau nyatakan secara tertulis bahwa interupsi hanya diuji sintetis.
- **Review independen:** laporan PR #76 dan laporan ini adalah bukti owner-laptop, bukan review.
- **PR:** branch ini berbasis PR #76. Jangan di-merge sebelum PR #76. Base yang wajar adalah
  `owner/execution-20261211-lanjutan`, atau `main` setelah #76 merge.

Gate tidak berubah: Phase 04 BLOCKED / NOT AUTHORIZED, pilot NO-GO, backup NOT ESTABLISHED, profitabilitas UNKNOWN.
