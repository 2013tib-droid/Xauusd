# Cloud 3 — Windows L8: rekayasa timing worker, ENV-PWSH-01 dan paket uji native (12–13 Des 2026)

Sesi Claude Code **cloud** (Linux, bukan laptop owner). Branch `cloud/l8-native-reliability-20261212`, ditumpuk
di atas `claude/native-round2-20261212` (`3cbd8a6`, log v1.49, PR #80). `main` = `2bfa0ab`. PR terbuka saat
preflight: #76–#82, #84; nomor log v1.50 (#81), v1.51 (#82), v1.52 (#84) sudah dipakai, jadi paket ini **v1.53**.
Tidak menyentuh Drive upload, backup B7, holdout, strategi trading, MT5, pilot atau order.

**Status yang tidak berubah oleh paket ini:** L8 **FAILED / PENDING NATIVE VERIFICATION**. DC-IQA-01 **OPEN**.
Semua uji di bawah adalah Linux/sintetis; tidak ada klaim Windows native PASS.

## 1. Ringkasan

| Tugas | Hasil | Status |
|---|---|---|
| A. Desain timeout & lifecycle | 6 anggaran dipisahkan; 3 cacat desain ditemukan (spawn ikut memakan deadline operasi, deadline diukur dengan jam bertick 15,6 ms di 3.12, klasifikasi timeout tidak ada) | Patch EDR-L8-01..03 **PROPOSED, PENDING INDEPENDENT REVIEW** |
| A. Kontrak 150 ms & stop sesi | Tidak diubah. Ruang anggaran 4 slot hanya menyisakan < 10 ms untuk penjadwalan; Windows tenang sudah 17,9 ms | **Keputusan owner/engineering** (EDR-L8-05) |
| B. Regresi & fault injection | 25 tes baru (admission/execution/reply, startup, stop, cleanup, kolektor); 7/7 mutan terdeteksi | PASS (Linux, sintetis) |
| C. ENV-PWSH-01 | Fixture memilih host PowerShell berdasarkan kapabilitas; 5.1 didukung; langkah CI mematok 5.1 | **FIXED, CI hosted Windows hijau (5.1 + 7); PENDING NATIVE** |
| D. Paket uji native | `tools/owner/preflight_native.ps1`, `tools/owner/uji_l8_native.ps1`, runbook | READY, BELUM DIJALANKAN |
| D. Folder temp W-NAT | Keputusan per folder (§8) | Tidak ada yang dihapus |

## 2. Root cause assessment

Bukti yang dipakai: laporan [11 Des](XAUUSD_OWNER_EXECUTION_20261211.md), [11 Des lanjutan §3](XAUUSD_OWNER_EXECUTION_20261211_LANJUTAN.md),
[malam 11–12 Des §3–4](XAUUSD_OWNER_EXECUTION_20261212_MALAM.md), [12 Des siang §5](XAUUSD_NATIVE_EXECUTION_20261212.md),
[ronde 2 §8, §10](XAUUSD_NATIVE_EXECUTION_20261212_R2.md), dan [breakdown fase](owner_evidence_20261212_native/wnat/dciqa_breakdown_20261212.txt).

DC-IQA-01 menguji recovery dengan baca SDK sintetis 130 ms dan batas ujung-ke-ujung 150 ms (dispatch induk → balasan
dipakai induk). Slack 20 ms harus menampung **dua** kebangunan lintas proses (worker membaca permintaan; induk membaca
balasan) plus serialisasi dan IPC. Kegagalan native punya tiga kontributor yang terpisah:

| # | Kontributor | Bukti | Kelas |
|---|---|---|---|
| R1 | **Jam deadline kasar di Python 3.12/Windows.** `time.monotonic` = `GetTickCount64` (15,625 ms, teramati telat ≥ 18 ms). Deadline 150 ms terpicu pada 131,6–148,8 ms nyata | v1.46: 3/3 kegagalan terinstrumentasi; A/B v1.47 3.12 6/10 vs 3.13 3/10 (tidak signifikan, p ≈ 0,37) | Cacat desain produksi (pengukuran) |
| R2 | **Penjadwalan worker di bawah kontensi CPU.** `worker_started` 20,9–47,1 ms sesudah dispatch; IPC p99 < 0,6 ms | v1.48: tenang 0/10, 7 burner normal 10/10, 7 burner Idle 2/5 | Lingkungan + kontrak tipis |
| R3 | **Spawn ikut dihitung ke deadline operasi.** `request()` mengambil `dispatched` **sebelum** `_start()`; spawn Windows 1,35–1,76 dtk tenang, 3,90–4,49 dtk dibebani, batas tes `connect` 5 dtk | Kode `060ab84`; W-NAT 11 Des gagal tepat di `connect` pertama sesudah spawn (5,3 dtk, RAM bebas 0,81 GiB) | Cacat desain (anggaran bercampur) |

**Yang belum terjelaskan (jangan dianggap selesai):**
- Lengan *Idle-priority* gagal 2/5. Thread prioritas normal seharusnya mendahului burner Idle; satu kegagalan
  justru `worker_started` 22,6 ms, satu lagi `sleep(0,13)` di anak molor ke 144,9 ms. Kontensi prioritas
  sama tidak menjelaskan ini. Kandidat yang belum diuji: power throttling/EcoQoS laptop, timer coalescing,
  baterai 0 % "Low, Critical" saat run, atau gangguan dari proses lain. Prioritas worker yang lebih tinggi
  karena itu **bukan** perbaikan yang terbukti.
- Latensi baca recovery MT5 nyata belum pernah diukur. 130 ms adalah stres sintetis dari IQA-R3.
- Karakterisasi Linux di cloud (4 CPU, CFS) **tidak mereproduksi** kegagalan: 0/10 tenang dan 0/5 dengan
  4 burner penuh. Linux tidak bisa dipakai sebagai pengganti bukti Windows.

## 3. Engineering decision record

Konstanta yang **tidak** berubah: `RECOVERY_TIMEOUT` 150 ms, `FOREGROUND_TIMEOUT` 750 ms, `connect` 10 dtk,
native 100 ms, `RECOVERY_COMMIT_RESERVE` 40 ms, `RECOVERY_SCHEDULING_RESERVE` 5 ms, `RECOVERY_FRACTION` 0,8,
`RESTART_LIMIT` 4, latensi tes 130 ms, batas tes `connect` 5 dtk, semua assertion tes yang ada, dan stop sesi
fail-closed `RECOVERY_SESSION_LOST`.

### 3.1 Enam anggaran (sesudah patch)

| Anggaran | Definisi | Nilai | Diukur dengan | Kegagalan |
|---|---|---|---|---|
| Startup | spawn + import + factory → frame READY tervalidasi (token 0, pid anak) | `STARTUP_TIMEOUT` 10 dtk (**baru, terpisah**) | `perf_counter_ns` | `SDK_STARTUP_TIMEOUT` / `SDK_STARTUP_FAILED`, dihitung ke `RESTART_LIMIT` |
| Connection | operasi `connect` sesudah READY | 10 dtk produksi (tes 5) | `perf_counter_ns` | `SDK_TIMEOUT` |
| Operation deadline | dispatch → balasan dipakai, per permintaan | recovery 150 ms, foreground 750 ms, native 100 ms | `perf_counter_ns` (**diganti**) | `SDK_TIMEOUT` + `phase=` |
| Recovery budget | per siklus poll: `0,8 × poll`, slot = 150 + 40 + 5 ms, 4 slot = 780 ms | tidak berubah | jam kolektor (`monotonic_ns`) | defer slot, bukan kegagalan |
| Cleanup | grace 50 ms, terminate 250 ms, kill 500 ms, reader 250 ms (kini konstanta bernama) | tidak berubah, maks ±1,05 dtk | — | `RuntimeError` bila worker tetap hidup (tidak dilupakan) |
| End-to-end | recovery: deadline + cleanup + commit; kolektor: jarak commit ≤ `max(2, 1,5 × poll)` | tidak berubah | — | `CAPTURE_STALE` / `RECOVERY_SESSION_LOST` |

### 3.2 Keputusan

**EDR-L8-01 — Jam deadline worker = `time.perf_counter_ns`.** *PROPOSED.*
Justifikasi: R1. `perf_counter` adalah QPC di Windows (semua versi Python) dan `CLOCK_MONOTONIC` di Linux;
monotonik, resolusi ≤ 1 µs, dan sistem-wide sehingga stempel anak dan induk sebanding. Dipakai untuk stempel
fase anak, deadline, dan log latensi. **Tidak** dipakai untuk durasi data (`timer_ns` halaman tetap jam kolektor,
karena dibandingkan dengan `ReadClock` induk) maupun anggaran siklus kolektor dan atestasi jam.
Dampak: batas tertulis 150 ms tidak berubah, tetapi di Windows/3.12 deadline efektif bergeser dari 131–150 ms
nyata menjadi tepat 150 ms. Itu **pelonggaran nyata ≤ 1 tick (≤ 15,6 ms)** dibanding perilaku hari ini — persis
yang diperingatkan laporan v1.46 §3.6 dan v1.47 §3. Karena itu EDR ini butuh review independen dan persetujuan
owner sebelum dianggap berlaku. Alternatif yang ditolak: "150 ms − 1 tick di Windows" (mengencangkan kontrak
diam-diam dan tetap nondeterministik terhadap fase tick). Bukti dari v1.47: QPC saja **tidak** menutup DC-IQA-01
(3.13 3/10), jadi EDR ini perlu tapi tidak cukup.

**EDR-L8-02 — Startup budget dipisah dari operasi (handshake READY).** *PROPOSED.*
Justifikasi: R3. Startup bukan jalur panas: di mode operasional setiap kegagalan worker menghentikan kolektor,
jadi spawn hanya terjadi saat sesi mulai, sebelum `capture_started_ns` dan sebelum `CAPTURE_STARTUP_GRACE`.
Nilai 10 dtk = 2,2 × maksimum terukur di bawah beban (4,49 dtk, `SyntheticSDK`); impor modul MT5 asli belum
terukur, jadi runbook mewajibkan pengukuran `sdk_startup elapsed_ns`. Dampak: deteksi startup macet tetap ≤ 10 dtk;
waktu terburuk sampai sesi tersambung naik dari 10 menjadi 20 dtk; tidak ada dampak ke jarak capture.
Frame READY divalidasi ketat (tuple, token 0, status `ready`, pid sama dengan proses yang di-spawn) — READY palsu
ditolak. Tes `connect` 5 dtk kini mengukur yang dimaksud (connect), bukan spawn. Ini bukan pelonggaran agar tes
lulus: spawn tetap dibatasi, dengan alasan kegagalan sendiri dan tes sendiri.

**EDR-L8-03 — Klasifikasi fase timeout.** *PROPOSED.* `timeout_phase()` (fungsi murni) memetakan stempel anak ke
`admission` (anak belum mulai: penjadwalan/IPC permintaan), `execution` (SDK sedang jalan), atau `reply`
(anak selesai; serialisasi, IPC balasan, atau penjadwalan induk). Ditulis di log `sdk_deadline phase=` dan
`SDKWorker.timeout_phases`. Alasan jurnal tetap `SDK_TIMEOUT` (skema dan tes lama tidak berubah). Stempel hanya
diagnostik: tidak pernah memperpanjang deadline.

**EDR-L8-04 — Cleanup dan worker yatim.** *PROPOSED (tanpa perubahan nilai).* Konstanta bernama; tes baru untuk
anak yang mengabaikan SIGTERM (kill menyelesaikan dalam anggaran) dan untuk worker yang tidak bisa dimatikan
(`RuntimeError`, objek proses tetap tercatat, tidak dilupakan). Job Object Windows tetap jaminan akhir saat
induk mati.

**EDR-L8-05 — Kontrak 150 ms vs penjadwal Windows. *TIDAK DIUBAH — KEPUTUSAN DIBUTUHKAN.***
Aritmetika anggaran recovery saat ini (poll 1 dtk): `0,8 > 4 × (0,150 + 0,040 + S)` ⇒ **S < 10 ms**. Overhead
di luar SDK yang terukur di Windows tenang: p99 1,85 ms, **maks 17,9 ms** (n = 946); di bawah beban maks 62 ms.
Jadi tidak ada cara memberi tunjangan penjadwalan yang cukup untuk Windows tanpa mengubah salah satu dari:
(a) 4 slot → 3 slot per siklus (kapasitas burst recovery turun ±25 %); (b) interval poll > 1 dtk;
(c) `RECOVERY_FRACTION` > 0,8 (porsi capture turun); (d) memisahkan batas eksekusi SDK (150 ms dari mulai anak)
dari tunjangan penjadwalan eksplisit dengan batas keras ujung-ke-ujung baru; atau (e) mempertahankan kontrak
dan menetapkan **amplop operasi** (preflight CPU ≤ 25 %, RAM ≥ 2 GiB, charger, tanpa beban berat) sebagai
syarat produksi, dengan kegagalan di luar amplop sebagai stop fail-closed yang diharapkan.
Rekomendasi engineering: **(e) untuk sekarang**, karena semua opsi lain mengubah batas yang dikunci review
konsolidasi ("150 ms deadline and fail-closed session stop must be kept") dan belum ada latensi MT5 nyata untuk
mendasarinya. (d) adalah kandidat desain berikutnya bila owner memutuskan kontrak harus tahan beban; ia butuh
latensi MT5 terukur dan review keselamatan tersendiri. Prioritas proses worker lebih tinggi tidak
direkomendasikan sebagai perbaikan (bukti Idle-priority, §2).

## 4. Patch

| Berkas | Perubahan |
|---|---|
| `xauusd/realtime/market_data/sdk_worker.py` | `_clock_ns = perf_counter_ns`; handshake READY + `STARTUP_TIMEOUT`; `_await_ready`; deadline sesudah startup; `timeout_phase`; `timeout_phases`, `startup_ns`; log `sdk_startup`; konstanta cleanup bernama |
| `tests/realtime/test_phase_05c_l8_lifecycle.py` | 25 tes baru (nama `phase_05c` → ikut suite W-NAT 05c dan `uji_native_05c.ps1`) |
| `scripts/low_storage/test_drive_diagnostic.py` | ENV-PWSH-01: `select_powershell` berbasis kapabilitas, `powershell_environment`, + 10 tes unit; fixture gagal (bukan skip) bila tidak ada host |
| `.github/workflows/phase-02b-low-storage.yml` | Langkah Windows yang mematok `XAUUSD_TEST_POWERSHELL=powershell.exe` |
| `tools/owner/preflight_native.ps1`, `tools/owner/uji_l8_native.ps1` | Paket uji native (§7) |
| `docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md` | Runbook |

Tidak ada perubahan indikator/strategi/engine/metrik backtester, jadi fixture paritas web tidak perlu dibuat ulang.

## 5. Laporan uji cloud (Linux, bukan bukti Windows)

Lingkungan: container cloud Linux, 4 CPU, **Python 3.12.3** (CI Linux memakai 3.12; Windows CI/produksi 3.12.10),
paket dari `requirements-data.txt` + `requirements-realtime.txt` (+ `requirements-drive-oauth.txt` untuk Drive).

| Uji | Hasil |
|---|---|
| `tests/realtime -k "phase_05c or collector_v2"` (termasuk 25 tes baru) | **389 lulus**, 5 skip, 1 xfail. Run pertama 4 gagal karena `web/quantlab/dist` belum di-build (gagal sama di basis); sesudah build 4/4 lulus |
| `tests/realtime -k "not (phase_05c or collector_v2)"` | **380 lulus** |
| `tests/` tanpa realtime | **1.310 lulus**, 11 skip, 3 xfail |
| Tes worker yang ada (r3_reliability, r3_iqa_delta, r5_isolation, r4_hardening) | 81 lulus, 5 skip (tanpa perubahan tes) |
| `scripts/low_storage/test_drive_diagnostic.py` | 57 lulus, 5 skip (5 tes DPAPI/NTFS hanya Windows) |
| DC-IQA-01 diulang 10× tenang / 5× dengan 4 burner CPU penuh | 0/10, 0/5 gagal, 0 baris `sdk_deadline` (Linux tidak mereproduksi Windows) |
| Parse `preflight_native.ps1`, `uji_l8_native.ps1` (parser PowerShell 7.4.6) | OK. Belum pernah dieksekusi di Windows |

**CI hosted (GitHub Actions, VM Windows/Linux — bukan laptop owner):**

| Run | SHA | Hasil |
|---|---|---|
| W-NAT [49059158294](https://github.com/2013tib-droid/Xauusd/actions/runs/49059158294) | `765091b` | 5/5 job lulus: 05c Windows 382 lulus/12 skip/1 xfail (25/25 tes L8 baru lulus), `lain` Windows, `owner-command` (PowerShell 5.1), 05c/lain Linux. `sdk_worker.py` dan tes realtime identik dengan head |
| Low-storage [49059156714](https://github.com/2013tib-droid/Xauusd/actions/runs/49059156714) | `765091b` | Windows **gagal** di langkah PS 5.1: 5 error fixture (lihat §6) |
| Low-storage [49059807454](https://github.com/2013tib-droid/Xauusd/actions/runs/49059807454) | `81142f4` | gagal lagi, kini dengan stderr: `Set-Acl` tidak bisa dimuat |
| Low-storage [49060095059](https://github.com/2013tib-droid/Xauusd/actions/runs/49060095059) | `3b3b7c4` | **9/9 job lulus**; langkah PS 5.1: 15 lulus (5 `test_windows_*` + 10 pemilihan host) |

VM hosted punya CPU, penjadwal dan beban yang berbeda dari laptop owner; hijau di sana tidak menutup L8.

**Mutasi (tes baru harus menangkap kembalinya perilaku lama):**

| Mutan | Hasil |
|---|---|
| M1 deadline kembali ke `monotonic_ns` | terbunuh (`test_coarse_collector_clock_cannot_fire_the_deadline_early`) |
| M2 spawn kembali dihitung ke deadline operasi | terbunuh (`test_slow_startup_is_not_charged_to_connect`) |
| M3 pid READY tidak dicek | terbunuh (`test_forged_ready_is_refused`) |
| M4 anggaran startup diabaikan | terbunuh (`test_startup_budget_is_enforced_and_child_reaped`) |
| M5 fase execution salah label | terbunuh (tabel `timeout_phase`) |
| M6 stop saat startup dihitung sebagai kegagalan | terbunuh |
| M7 `kill()` dilewati | terdeteksi sebagai **hang** (proses pytest tidak pernah selesai; dihentikan timeout 60 dtk), bukan assertion |

Tes fault injection mencakup: admission terlambat 400 ms → `phase=admission`, anak dipanen, waktu ≤ deadline +
cleanup; eksekusi 1 dtk → `phase=execution`; balasan tertahan 300 ms di induk → `phase=reply`; sapuan
(admission, eksekusi) = (0,0), (20,50), (50,50) ms lulus dan (0,300), (300,0) ms gagal; balasan telat tidak pernah
sampai ke generasi berikutnya; kolektor dengan baca recovery 400 ms berhenti sendiri dengan `RECOVERY_SESSION_LOST`,
satu `RECOVERY` ber-`failure=SDK_TIMEOUT`, jumlah tick tidak berubah (tidak ada false success), worker `None`.

## 6. ENV-PWSH-01

Lima tes (`test_windows_dpapi_roundtrip_and_corruption`, `_refuses_overbroad_acl`, `_atomic_replace_failure`,
`_installation_and_archive_locks_are_distinct`, `_protected_archive_end_to_end`) error karena fixture
`windows_store` memanggil `pwsh.exe` secara harfiah untuk menjalankan blok ACL runbook.

| Opsi | Penilaian |
|---|---|
| 1. Dukungan PowerShell 5.1 | Blok ACL hanya memakai `[Type]::new()` (PS ≥ 5.0), `DirectorySecurity`, `FileSystemAccessRule`, `Set-Acl`. Bukti native 10 Des: 52/52 lulus termasuk 5 tes ini dengan 5.1 yang di-alias sebagai `pwsh`. **Layak** |
| 2. Deteksi berbasis kapabilitas | Dipilih, digabung dengan 1: coba `pwsh.exe` lalu `powershell.exe`; host diterima hanya bila versi ≥ 5 **dan** tipe .NET yang dipakai blok itu tersedia. `XAUUSD_TEST_POWERSHELL` mematok satu host tanpa fallback. Host yang dipakai dicatat di JUnit (`user_properties`) |
| 3. PS 7 sebagai prasyarat resmi | Tidak perlu: tidak ada fitur PS 7 di blok itu. Owner tidak perlu instal tambahan |

**Temuan CI (diperbaiki di `3b3b7c4`).** Pada run pertama probe memilih `powershell.exe` 5, tetapi blok ACL gagal:
step CI berjalan di `pwsh`, sehingga `PSModulePath` berisi modul PowerShell 7 dan diwarisi 5.1, yang lalu tidak bisa
memuat `Set-Acl`. Perbaikan: probe kapabilitas kini wajib memuat `Set-Acl`, dan host dijalankan tanpa `PSModulePath`
warisan (`powershell_environment`). Di laptop owner tanpa PS 7 kondisi ini tidak terjadi, tetapi probe yang lama
akan menerima host yang tidak mampu — itu yang ditutup.

Keandalan tidak berkurang: tidak ada host mampu → **fixture gagal** dengan pesan ENV-PWSH-01 (bukan skip);
langkah CI Windows baru menjalankan kelima tes khusus dengan 5.1, jadi celah cakupan "CI hanya PS 7" tertutup.
Status: **CI hosted Windows hijau untuk 5.1 dan 7** (run 49060095059); **bukti native di laptop owner masih dibutuhkan**. Teks runbook Drive OAuth (§1 "PowerShell 7")
tidak diubah di paket ini (di luar lingkup Drive); setelah CI 5.1 hijau, frasa itu bisa diganti
"PowerShell 7 atau Windows PowerShell 5.1".

## 7. Native acceptance

Runbook: [`docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md`](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md). Ringkas: preflight
(RAM ≥ 2 GiB, jam sinkron ≤ 2 dtk, UDP 123 terjangkau = bukan Wi-Fi kantor, Python 3.12.10, CPU ≤ 25 %, charger,
MT5 tertutup) → tertarget tenang (lifecycle 1×, spawn 3×, DC-IQA-01 30×) → beban terkontrol (keselamatan, bukan
gate ketersediaan) → suite penuh hanya bila tertarget lulus. Plus kontrol basis `060ab84` sesuai prosedur v1.47 §4.

**Kekuatan statistik — supaya hasil tidak salah baca.** Satu run DC-IQA-01 ±95 panggilan recovery; 30 run
±2.850 panggilan. Lulus 0/30 dengan peluang ≥ 80 % menuntut laju per panggilan overhead > 20 ms ≤ ±8 × 10⁻⁵.
Bukti tenang 12 Des: 0/946 panggilan (maks 17,9 ms) — konsisten, tetapi batas atas 95 % (aturan tiga) masih
±3 × 10⁻³. Artinya kandidat yang benar pun bisa gagal kriteria 0/30 di laptop ini; kegagalan seperti itu adalah
data untuk EDR-L8-05, bukan alasan mengulang sampai lulus.

## 8. Folder temp W-NAT — keputusan (tanpa menghapus apa pun)

| Folder (audit ronde 2) | Keputusan | Alasan |
|---|---|---|
| `native-tmp-20261212` (8,2 MB) | **KEEP** | Log mentah ber-SHA-256 yang mendasari §2 (R2) dan EDR-L8-03 |
| `dciqa-ab-20261212` (5,5 MB) | **KEEP** | A/B 3.12 vs 3.13 yang mendasari EDR-L8-01 |
| `wnat-tmp-20261211-*\05c\test_in_deadline_recovery_late0` (3 folder, 0,79 MB) | **KEEP** sampai DC-IQA-01 ditutup | Jurnal dari run yang gagal; reviewer independen bisa memeriksa konsistensi jurnal pasca-kegagalan |
| `diag-tmp-dc1..10`, `wnat-tmp-dc-1..5` (±4 MB, UNKNOWN) | **KEEP** sampai review EDR-L8-01 | Basis diagnosis v1.46 (jam bertick) |
| `venv313-dciqa-diag` (153 MB) | **KEEP** sampai langkah 1 runbook selesai, lalu **CANDIDATE FOR CLEANUP** | Lingkungan pembanding QPC; bisa dibuat ulang, bukan bukti |
| `wnat-tmp-20261211-*\05c` sisa (±299 MB) | **CANDIDATE FOR CLEANUP** | Basetemp tes yang **lulus**; hasilnya sudah di JUnit XML; tidak dipakai analisis ini (konfirmasi Claude Cloud yang diminta ronde 2 §8) |
| `wnat-tmp-20261211-212837-16a869d8\lain` (561 MB) | **CANDIDATE FOR CLEANUP** | Suite `lain` 380/380 lulus; tidak terkait DC-IQA-01 |
| `drive-tmp-3661a0`, `%TEMP%\pytest-of-Aitecf\pytest-11/12/13`, `restore-20261212-a8736be` | Di luar lingkup L8 | Keputusan ada di jalur Drive (Cloud 1/2); dari sisi L8 tidak ada keberatan |
| `%TEMP%\pytest-of-Aitecf\pytest-2/-3/-current` (ACL menolak) | UNKNOWN | Butuh owner |

Pembersihan tetap butuh izin tertulis owner dan hanya untuk daftar CANDIDATE di atas.

## 9. Residual risk

1. **Windows native belum diuji** untuk semua patch; Linux tidak mereproduksi masalah (§5).
2. EDR-L8-01 melonggarkan deadline efektif Windows/3.12 ≤ 15,6 ms dibanding perilaku saat ini → butuh keputusan.
3. EDR-L8-05 terbuka: di bawah kontensi CPU, kontrak 150 ms tetap akan gagal (fail-closed). Amplop operasi
   menjadi syarat; pelanggarannya harus dideteksi preflight, bukan oleh collector.
4. Anggaran siklus kolektor masih memakai `monotonic_ns` (kasar di 3.12/Windows): admisi slot bisa meleset
   ±15,6 ms. Dampak kecil terhadap batas 2 dtk, tetapi belum diubah agar atestasi jam tidak tersentuh.
5. Latensi startup dan recovery MT5 nyata belum terukur; 10 dtk startup dan 130 ms adalah asumsi.
6. Kegagalan Idle-priority (§2) belum terjelaskan; mungkin ada mode kegagalan lain (daya/timer).
7. Worker yang tidak bisa dimatikan memunculkan `RuntimeError` yang tidak ditangkap kolektor (kolektor berhenti
   tanpa FAULT di jurnal; Job Object membersihkan anak saat induk keluar). Belum pernah teramati.
8. ENV-PWSH-01: CI hosted hijau; belum ada run native di laptop owner.
9. Same-author: belum ada review independen.

## 10. Bukti yang harus dihasilkan Claude Laptop

1. `preflight.txt` exit 0 (RAM, jam, UDP 123, Python 3.12.10, CPU, charger) dan info jam Python.
2. Folder `xauusd_evidence\l8_<stamp>\`: log DEBUG + JUnit per run, `ringkasan.txt`, `SHA256SUMS.txt`,
   `diff-pagar.txt`, `pip-freeze.txt`.
3. Lifecycle 1× hijau (25 tes) dengan baris `sdk_startup outcome=READY elapsed_ns=…` (distribusi startup Windows).
4. Spawn W-NAT 3× hijau.
5. DC-IQA-01 30× kandidat + 10× kontrol basis `060ab84` berselang-seling (v1.47 §4), dengan CPU/RAM per run;
   setiap `sdk_deadline` beserta `phase=`.
6. Lengan beban L1/L2: jumlah gagal, fase, `session_lost`, dan **orphans=0** di setiap run.
7. Bila langkah 1 lulus: folder `wnat_*` suite penuh.
8. ENV-PWSH-01: lima tes `test_windows_*` pada `test_drive_diagnostic.py` dengan PS 5.1 (tanpa `pwsh`),
   `user_properties powershell=powershell.exe 5` di JUnit.
9. Catatan kondisi: jaringan (bukan GUEST), daya, aplikasi terbuka, `git status --porcelain` kosong sesudahnya.
