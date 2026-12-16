# Paket B · Remediasi engineering L8 & jam (16 Desember 2026)

Peran: Windows/realtime reliability engineering. Branch `delivery/20261216-b-realtime`, basis `main`
`963f084573564c11e21d97a2a9579061353c1d53` (#115). Bukti native yang dianalisis: commit `e475301` / PR #116
(`reports/native_delivery_20261215/`). Sesi cloud Linux, Python 3.12.3 dan 3.13. **Tidak ada** eksekusi laptop,
pilot, MT5, trading, backtest historis, atau perubahan Master Log, `progres.html`, kode Drive, VPS, protokol, dan
engine historis.

## 0. Status tegas

| Item | Status sesudah Paket B |
|---|---|
| Defect kode DC-IQA-01 (thread baru di jalur admission) | **FIXED di kode, terbukti di cloud Linux** (mekanisme diukur, tes regresi gagal di kode lama dan lulus di kode baru). **Belum terbukti di Windows native** |
| DC-IQA-01 / L8 / B20 | **Tetap FAIL / OPEN.** Run 15 Des tidak berubah. Penutupan butuh A/B native + review independen + run L8 resmi baru atas izin owner |
| L8-WRAP-01 | **FIXED di skrip, dites PS 7 (Linux).** Pembungkus menolak peramban, Python lain, MT5, VS Code/Claude, dua kali sebelum run, dan memantau selama run. PS 5.1 Windows: lewat CI `owner-tools` dan runbook langkah 2 |
| EDR-L8-05 | Aspek engineering tanpa keputusan baru selesai (§5). Keputusan kontrak tetap di owner |
| CLK-BOOT-01 / B22 | **Diagnosis siap, belum dijalankan native.** Hipotesis baru dari bukti: jeda sinkron = satu interval poll 2^10 dtk. Remediasi registry hanya lewat mode ubah yang butuh persetujuan tertulis |

Perbaikan ini **masih membutuhkan Windows native**. Linux tidak pernah mereproduksi DC-IQA-01 (0/10 tenang,
0/5 beban, laporan 12 Des; 0/10 lagi hari ini), jadi hijau di cloud tidak membuktikan apa pun tentang laptop.

## 1. Analisis trace kandidat `963f084` dan kontrol `060ab84`

**Kesetaraan kode yang diuji.** `git diff 060ab84 963f084` atas `xauusd/realtime/market_data/` dan berkas tes
DC-IQA-01 hanya menyentuh `sdk_worker.py` (+128/−18: EDR-L8-01..04, P1-01/02). `tick_capture.py`, `LatencySDK`,
dan tes DC-IQA-01 identik. Kedua lengan menguji fixture yang sama: baca SDK sintetis 130 ms, commit 30 ms,
deadline 150 ms.

**Kesetaraan dependency.** Repo hanya memuat satu `l8_pip_freeze.txt` (venv kandidat). Klaim "venv identik"
untuk A/B 15 Des tidak bisa diverifikasi dari bukti di repo karena freeze lengan kontrol tidak ikut. A/B itu
juga berjalan **sesudah Claude dan VS Code dibuka lagi**. 6/10 vs 4/10 tidak signifikan (Fisher dua sisi
p = 0,66). Kesimpulan: A/B 15 Des menunjukkan kontrol masih mereproduksi, tetapi tidak membuktikan beda.
`tools/owner/ab_dciqa.ps1` baru memakai **satu venv untuk kedua lengan**, jadi kesetaraan dependency terjamin
oleh konstruksi.

**Fase timeout.** Keenam kegagalan resmi berlabel `phase=execution`. Label itu hanya berarti anak sudah
mulai sebelum deadline. Dengan baca 130 ms dan deadline 150 ms, admission berapa pun antara 20 dan 150 ms
juga berakhir sebagai `execution`. Breakdown native 12 Des membuktikan ini: kegagalan berlabel sama punya
`worker_started` **20,9–47,1 ms** sesudah dispatch, sedangkan eksekusi anak normal (130,1–130,6 ms). Angka
`worker_started_ns` 15 Des ada di 44 log DEBUG di laptop, tetapi tidak ada di repo (hanya JUnit). Ringkasan
paket juga hanya mengambil label fase. Inilah sebab laporan 15 Des menyimpulkan "fase execution".

**Temuan baru: kegagalan mengumpul di recovery pertama generasi worker.** Dari daftar `failure` di JUnit:

| Run | Recovery ke- saat `SDK_TIMEOUT` | Durasi tes |
|---|---|---|
| idle-dciqa-23 | **1** | 13,4 dtk |
| idle-dciqa-24 | **1** | 12,0 dtk |
| L1-dciqa-3 | **1** | 10,9 dtk |
| L2-dciqa-1 | **1** | 9,3 dtk |
| L1-dciqa-1 | 3 | 9,5 dtk |
| idle-dciqa-21 | 61 | 22,6 dtk |

Run lulus menjalankan ±98 recovery (diukur di Linux). Bila peluang timeout sama untuk tiap panggilan,
peluang ≥ 4 dari 6 kegagalan jatuh tepat di panggilan pertama ≈ 1,5 × 10⁻⁷. Pengumpulan ini bukan kebetulan.
Kegagalan beban 12 Des juga terjadi ±10 dtk sesudah mulai, yaitu di recovery pertama.

## 2. Penyebab DC-IQA-01

**Terbukti di kode, diukur di Linux: thread baru di dalam jendela deadline.** `SDKWorker.request` mencap
`dispatched`, lalu membuat dan menjalankan **thread baru** (`_exchange`) yang baru kemudian mengirim permintaan
ke anak. Pembuatan thread, penjadwalan thread itu, dan serah-terima GIL kepadanya semuanya dibebankan ke slack
20 ms, sebelum anak menerima satu byte pun. Pengukuran A/B langsung (`SDKWorker`, `LatencySDK` 130 ms,
120–150 permintaan recovery per lengan, Linux 4 vCPU):

| Kondisi | Admission lama p50 / p95 / maks (ms) | Kirim dari pemanggil p50 / p95 / maks (ms) |
|---|---|---|
| tenang | 0,60 / 0,82 / 2,07 | 0,29 / 0,37 / 1,17 |
| 6 burner prioritas normal | 3,37 / 4,19 / 4,40 | 0,21 / 0,28 / 0,37 |
| 8 burner normal, ronde 1 | 3,45 / 7,32 / 8,06 | 0,17 / 0,24 / 3,43 |
| 8 burner normal, ronde 2 | 3,47 / 7,36 / 8,83 | 0,19 / 0,45 / 4,21 |
| 8 burner `nice 19` (≈ Idle) | 3,39 / 3,85 / 4,25 | 0,17 / 0,22 / 4,15 |

Burner berprioritas rendah pun tetap menambah ±3,4 ms per permintaan. Ini cocok dengan teka-teki lama
"lengan Idle tetap gagal" (laporan 12 Des §2).

**Disimpulkan untuk Windows, belum terbukti.** Di Windows, quantum penjadwal dan tunggu GIL berbatas waktu
mengikuti resolusi timer bawaan 15,6 ms. Hop thread yang sama sangat mungkin bernilai satu tick atau lebih,
cukup untuk menjelaskan sebagian besar admission 20–47 ms yang teramati native, terutama pada generasi baru.
Pembuktiannya ada di runbook: langkah 1 (memecah log 15 Des yang sudah ada) dan langkah 5 (A/B).

**Diuji dan tidak didukung di Linux: GC.** Gen-2 GC berlangsung 19–40 ms di induk dan anak, tetapi pada 3 run
(294 recovery) semuanya terjadi saat shutdown sesudah `stop`, dan tidak ada GC yang tumpang-tindih dengan
jendela recovery. Hipotesis ini tidak diperiksa di Windows.

**Tidak disasar perbaikan ini.** Eksekusi anak yang molor (12 Des `idleload-run2`: mulai 0,9 ms, `sleep(0,13)`
selesai 144,9 ms). Bila langkah 1 menunjukkan verdict `EKSEKUSI molor` dominan pada log 15 Des, sisa DC-IQA-01
adalah wilayah EDR-L8-05, bukan defect kode.

## 3. Perubahan kode

| Berkas | Perubahan |
|---|---|
| `xauusd/realtime/market_data/sdk_worker.py` | Permintaan dikirim dari thread pemanggil **sebelum** thread pembaca balasan dibuat; `_exchange` dihapus. Pengiriman tidak bisa memblok: satu permintaan per generasi, frame ≤ `MAX_REQUEST` (4.096) muat di buffer pipa terkecil (`BUFSIZE` 8.192 Windows); anak mati → `OSError/EOFError` → `SDK_INTERRUPTED_IPC`. Log `sdk_deadline` ditambah `generation=` dan `request=`. Deadline, slot, cadangan, startup, cleanup, fail-closed **tidak berubah** |
| `tests/realtime/test_phase_05c_l8_lifecycle.py` | 3 tes: (1) `Thread.start` pembaca diperlambat 400 ms, anak tetap mulai < 200 ms dan balasan diterima dalam deadline 600 ms (gagal `SDK_TIMEOUT` di kode lama, mutasi terverifikasi); (2) anak yang tidak pernah membaca: kirim tidak memblok, timeout `admission` dalam batas, worker dipanen; (3) format log baru |
| `tests/test_paket1_20261214.py` | Mock tes P1-02 diberi `pipe.send_bytes` tiruan (struktur internal berubah, maksud tes sama) |
| `tools/owner/l8_proses.ps1` (baru) | Klasifikasi proses terlarang L8-WRAP-01 (agen, peramban, Python, MT5; `msedgewebview2` dikecualikan dan dicatat) |
| `tools/owner/l8_tanpa_agen.ps1` | Memakai klasifikasi di atas saat mulai **dan** sesudah jeda tenang (exit 3), memantau tiap 5 dtk selama run (exit 4 = terkontaminasi), mencatat PID dan saran (Startup boost Edge, aplikasi latar Chrome), tidak pernah menutup proses. Hash `l8_proses.ps1` ikut dicatat |
| `tools/owner/uji_l8_native.ps1` | Ringkasan per run menambah `admission_ms=[…]` dari `worker_started_ns`; analisis otomatis `analisis_l8.txt/json` di akhir |
| `tools/owner/analisis_l8_log.py` (baru) | Penganalisis log read-only (stdlib): admission/eksekusi per recovery, recovery pertama vs berikutnya, verdict tiap timeout. Bisa dijalankan atas bukti 15 Des tanpa run baru |
| `tools/owner/ab_dciqa.ps1` (baru) | A/B diagnostik basis vs kandidat berselang-seling, satu venv, tolak proses terlarang, catat yatim |
| `tools/owner/diagnosa_jam_boot.ps1` (baru) | Diagnosis CLK-BOOT-01 read-only default (§6); mode ubah/pulihkan butuh admin + ref `OWN-YYYYMMDD-NN` + kalimat konfirmasi + cadangan `reg export` |
| `tools/owner/tests/*.ps1`, `tests/test_analisis_l8_log.py`, `.github/workflows/owner-tools.yml` (baru) | Tes PS 5.1/7 dan Python untuk skrip di atas |
| `docs/RUNBOOK_NATIVE_PAKET_B_20261216.md` (baru) | Runbook malam ini |

Tidak ada perubahan indikator/strategi/engine/metrik backtester, jadi fixture paritas web tidak perlu dibuat
ulang. Atas instruksi paket ini, Master Log, `progres.html` dan matriks blocker **tidak** diubah; status blocker
juga tidak berubah (L8 tetap FAIL). Pencatatan versi log diserahkan ke rekonsiliasi berikutnya.

## 4. L8-WRAP-01

Run resmi 15 Des lolos pembungkus dengan `chrome=16, msedge=5` karena hanya `Code`/`claude` yang ditolak.
Sekarang daftar larangan mengikuti runbook §0 dan disimpan di satu berkas. Diagnostik per kategori berbentuk
`peramban: chrome=16,msedge=5 (pid …). Tutup semua jendela peramban. Bila proses tetap ada …`. Pemeriksaan
kedua sesudah jeda tenang menangani Edge Startup boost yang hidup lagi sendiri. Selama run, kategori Python
diabaikan karena paket memulai Python sendiri. Kategori lain yang muncul membuat run **TERKONTAMINASI**
(exit 4): paket tetap dibiarkan selesai, exit-nya dicatat, tetapi run itu bukan bukti dan tidak diulang otomatis.

## 5. EDR-L8-05: yang dikerjakan tanpa keputusan baru

Keputusan berlaku (Paket 8 A): pertahankan 150 ms dan empat slot, dengan amplop operasi. Engineering yang
konsisten dengan keputusan itu:

1. **Mengurangi overhead non-SDK di dalam jendela** tanpa menyentuh angka kontrak (§3). Ini satu-satunya
   cara menambah ruang penjadwalan yang tidak mengubah kontrak.
2. **Amplop operasi kini ditegakkan**, tidak hanya ditulis: L8-WRAP-01 menolak proses latar yang dilarang.
3. **Data untuk keputusan berikutnya**: `analisis_l8_log.py` memecah slack per panggilan; `ab_dciqa.ps1`
   memberi pembanding yang dependency-nya identik.
4. **Kontrak tetap dikunci**: `test_recovery_contract_is_unchanged` dan 40 tes lifecycle L8 lama lulus tanpa perubahan.

Tidak dikerjakan karena butuh keputusan owner: 3 slot, poll > 1 dtk, `RECOVERY_FRACTION` > 0,8, atau
pemisahan batas eksekusi SDK dari tunjangan penjadwalan (opsi a–d laporan 12 Des). Timeout tidak diperpanjang.

## 6. CLK-BOOT-01 / B22

Bacaan ulang bukti 14–15 Des:

| Fakta | Nilai |
|---|---|
| Boot 15 Des → W32Time aktif (Automatic Delayed) | 20:57:12 → 20:59:59 = **167 dtk** |
| W32Time aktif → data NTP pertama (id 37) | 20:59:59 → 21:17:05 = **1.026 dtk** |
| `Poll Interval` di `w32tm /query /status` | **10 (1.024 dtk)** |
| Event resolusi peer gagal (134/129) sejak boot | **tidak ada** di ekspor event Time-Service |
| Boot 14 Des (jaringan sudah siap) | W32Time aktif dan data NTP pertama di detik yang sama, ±86 dtk sesudah boot |
| Offset sebelum sinkron | −0,62…−0,65 dtk, stabil. Konsisten dengan RTC CMOS beresolusi 1 dtk |
| Koreksi sesudah sinkron | −0,62 → −0,43 dtk dalam ±45 menit (±0,0044 dtk/menit), tanpa step |

Hipotesis yang paling cocok, **belum dibuktikan**: percobaan pertama W32Time gagal atau terlewat karena Wi-Fi
belum siap, lalu percobaan berikutnya menunggu satu interval poll 2^10 dtk. Selisihnya 2 dtk dari 1.024.
Hipotesis lama "backoff resolusi peer 15 menit" tidak didukung: jedanya 17,1 menit, bukan 15, dan event 134
tidak ada. Sesudah sinkron, selisih di bawah ambang step dikoreksi dengan slew lambat, sehingga < 0,1 dtk
butuh ±2 jam.

`tools/owner/diagnosa_jam_boot.ps1` mengumpulkan garis waktu boot, W32Time, Wi-Fi/jaringan, NTP dan RTC,
konfigurasi dan registry (baca saja), resolusi DNS dan stripchart tiap peer, lalu menilai H-POLL, H-BACKOFF,
H-NET, H-RTC dan H-SLEW secara otomatis. Kandidat remediasi (butuh OWN tertulis): `poll-cepat`
(`MinPollInterval=6`, `MaxPollInterval=10`), `akurasi-tinggi` (nilai panduan Microsoft untuk akurasi tinggi),
`trigger-jaringan` (`start/networkon`). Konsekuensi yang perlu dipertimbangkan owner: poll lebih sering
menambah lalu lintas NTP. Koreksi yang lebih cepat mempersingkat waktu tunggu sesudah boot, tetapi koreksi di
tengah sesi pilot tetap ditangani atestasi jam kolektor (fail-closed).

## 7. Hasil tes (cloud Linux, bukan Windows)

| Uji | Hasil |
|---|---|
| `tests/realtime` (Python 3.12.3) | **783 lulus**, 5 skip, 1 xfail, 4 gagal. Keempatnya tes dashboard yang butuh `web/quantlab/dist`, sama seperti laporan 12 Des. Sesudah `npm run build`, **4/4 lulus** |
| `tests/realtime/test_phase_05c_l8_lifecycle.py` | 43 lulus (40 lama + 3 baru) |
| Mutasi: 3 tes baru pada `sdk_worker.py` lama | tes inti **gagal** (`SDK_TIMEOUT`), tes log gagal, tes invarian buffer lulus (sesuai harapan) |
| DC-IQA-01 10× (5 tenang, 5 dengan 4 burner) | 10/10 lulus. Admission p99 0,53/0,32 ms, total maks 133,3/140,5 ms. Linux memang tidak pernah gagal, jadi ini bukan bukti perbaikan |
| `tests/` tanpa realtime | **1.672 lulus**, 12 skip, 3 xfail (sesudah penyesuaian mock P1-02; sebelum penyesuaian 1 gagal: `test_parent_resumes_after_child_finishes`) |
| `tools/owner/tests/uji_l8_proses.ps1` (pwsh 7.7, Linux) | 26/26 lulus, termasuk parse semua skrip owner |
| `tools/owner/tests/uji_diagnosa_jam.ps1` (pwsh 7.7, Linux) | 19/19 lulus |
| `tests/test_analisis_l8_log.py` | 4/4 lulus |
| CI hosted (Windows 3.12.10 W-NAT, PS 5.1/7 `owner-tools`) | lihat checks PR |

## 8. Blocker yang tersisa

1. **Bukti native perbaikan DC-IQA-01**: langkah 1 dan 5 runbook. Tanpa itu, perbaikan hanya terbukti di Linux.
2. **Review independen** atas perubahan `sdk_worker.py` dan skrip owner (oleh sesi yang bukan penulis).
3. **Run L8 resmi baru** sesudah merge, atas izin owner tersendiri. Run 15 Des tetap FAIL dan tidak diulang.
4. **EDR-L8-05**: bila sisa kegagalan ternyata eksekusi anak yang molor, kontrak 150 ms di bawah kontensi
   tetap butuh keputusan owner.
5. **B22**: diagnosis native sesudah restart (langkah 3). Perubahan W32Time hanya dengan OWN tertulis
   (langkah 6). Kriteria < 0,1 dtk tidak dilonggarkan.
6. Tidak berubah dan di luar paket ini: OA-NAT-03/B4 review independen, B7/C1-25, B8/B13, B19, progres 8–10.

## 9. Prompt eksekusi laptop (malam 16 Des)

```text
Kamu Claude Laptop di laptop owner (Windows 11, PowerShell 5.1). Tugas malam ini: bantu owner menjalankan
docs/RUNBOOK_NATIVE_PAKET_B_20261216.md di worktree kandidat Paket B, SHA <SHA_B> dari branch
delivery/20261216-b-realtime (PR Paket B). Basis pembanding main 963f084573564c11e21d97a2a9579061353c1d53.

Batas keras: tanpa MT5, pilot, trading, backtest historis, holdout, data pasar, upload, atau menghapus berkas.
Tanpa w32tm /resync. Tanpa perubahan registry/layanan kecuali owner menulis OWN-20261216-02 untuk langkah 6.
Jangan menjalankan uji_l8_native.ps1 resmi pada kandidat ini. Satu gagal = catat, jangan diulang.

Urutan:
1. Langkah 0 (worktree + venv 3.12.10, pip check bersih) dan langkah 2 (dua tes skrip owner, PS 5.1).
2. Langkah 1: jalankan analisis_l8_log.py atas %USERPROFILE%\xauusd_evidence\l8_20261215-215548-883ebb.
   Laporkan 6 baris timeout apa adanya (admission, durasi anak, verdict) dan hitungan recovery pertama.
3. Langkah 4 bersama owner: uji kering pembungkus dengan peramban terbuka (harus DITOLAK), lalu tertutup.
4. Langkah 3: minta owner restart. Sesudah restart KAMU TIDAK AKTIF: owner sendiri menjalankan
   diagnosa_jam_boot.ps1 pada ±3 dan ±25 menit sesudah boot. Sesudahnya baca kedua analisis.txt.
5. Langkah 5 hanya bila owner menulis OWN-20261216-01. Tutup sesi agen dan VS Code sebelum owner menjalankan
   ab_dciqa.ps1. Exit 3 atau 4 = catat penyebabnya, jangan ulang.
6. Tulis reports/native_paketb_20261216/README.md: tabel per langkah (perintah, exit, hasil, kriteria,
   verdict), verdict langkah 1 dan 5 memakai tabel baca runbook, keputusan owner verbatim, daftar folder
   bukti + SHA-256. Salin bukti tersamar (path pengguna, host, SSID diganti; tanpa token, .venv, basetemp).
   Jangan mengubah Master Log atau progres.html; serahkan ke rekonsiliasi cloud.

Nada: hasil apa adanya. "Kandidat masih gagal", "malam ini tidak diskriminatif", atau "B22 belum tercapai"
adalah hasil yang sah. Jangan menyebut L8 PASS: penerimaan hanya lewat review independen + run resmi + owner.
```
