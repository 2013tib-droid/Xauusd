# PAKET-15-20261214 · Penutupan engineering L8: P1-01 dan P1-02

14 Desember 2026 · branch `claude/paket15-l8-closure` · basis main `1499640` (merge #104, log v1.70) ·
**kode kandidat `e9d430ea9afb5d38a17af3da788472e61fee4449`** (SHA PR yang memuat laporan ini hanya menambah dokumen).
Sesi cloud Linux, Python 3.13.18 (venv dari `requirements-data.txt` + `requirements-realtime.txt`).
**Bukan laptop owner, bukan review independen.** Hasil hosted Windows CI pada PR ini juga **bukan** bukti
native (lihat §5).

Tanpa pilot, collector operasional, MT5, order, backtest historis, data pasar, holdout, Drive/S3 atau sizing.
Tidak ada perubahan pada 150 ms, empat slot, reserve 40/5 ms, `RECOVERY_FRACTION`, `STARTUP_TIMEOUT` 10 dtk,
`RESTART_LIMIT`, keputusan jam EDR-L8-01, maupun stop sesi `RECOVERY_SESSION_LOST`.

## 1. Rekonsiliasi

Pemeriksaan awal: tidak ada PR terbuka. `sdk_worker.py` terakhir berubah di `765091b` (#95, Cloud 3), sebelum
review Paket 1. Kedua tes strict-xfail Paket 1 masih gagal di main `1499640` dengan `--runxfail`
(`None == 'SDK_STARTUP_TIMEOUT'` dan `Counter({'reply': 1}) == {'execution': 1}`). Jadi **P1-01 dan P1-02 belum
diperbaiki sesudah #95**; patch ini bukan duplikat.

| Item | Status sebelum | Status sesudah Paket 15 | Catatan |
|---|---|---|---|
| EDR-L8-01 jam deadline `perf_counter_ns` | Kode lulus (Paket 1), keputusan owner pending (Paket 8 C) | **Tidak berubah** | Patch tidak menyentuh jam; tidak ada keputusan clock baru |
| EDR-L8-02 handshake READY / startup | Gagal P1-01 | **FIX IMPLEMENTED / PENDING INDEPENDENT REVIEW** | §2 |
| EDR-L8-03 klasifikasi fase | Gagal diagnosis P1-02 | **FIX IMPLEMENTED / PENDING INDEPENDENT REVIEW** | §3 |
| EDR-L8-04 cleanup / yatim | Lulus terbatas Linux; containment Windows terbuka | **Tidak berubah**; tes baru memeriksa nol PID yatim saat startup gagal | Risiko sisa reader lama (§6) |
| EDR-L8-05 kontrak 150 ms × 4 slot | Diputuskan owner (Paket 8 A): pertahankan | **Dipertahankan**, dikunci tes `test_recovery_contract_is_unchanged` | — |
| P1-01 HIGH READY terlambat diterima | OPEN | **FIX IMPLEMENTED / PENDING INDEPENDENT REVIEW** | — |
| P1-02 MEDIUM fase timeout salah | OPEN | **FIX IMPLEMENTED / PENDING INDEPENDENT REVIEW** | — |
| DC-IQA-01 recovery timing native | OPEN/BLOCKED | **OPEN/BLOCKED** | Butuh laptop owner; patch tidak mengubah jalur recovery |
| ENV-PWSH-01 host PowerShell | FIXED di CI hosted Windows (5.1 + 7), PENDING NATIVE | **Tidak berubah** | Workflow low-storage main `029eb78` lulus |
| L8 | FAILED / PENDING NATIVE | **FAILED / PENDING NATIVE** | Tidak ada klaim penerimaan |

## 2. P1-01 — READY terlambat

Sebelumnya `_await_ready` memulai jam **sesudah** `process.start()` dan Job Object, lalu menerima READY apa pun
setelah `poll` positif tanpa memeriksa waktu lagi; `recv_bytes` atas frame parsial bisa menahan induk tanpa batas.

Perbaikan (`xauusd/realtime/market_data/sdk_worker.py`):

1. Deadline startup absolut (`began + STARTUP_TIMEOUT`) ditetapkan **sebelum** spawn; spawn, Job Object, impor
   anak, factory dan READY memakai satu anggaran. Nilai 10 dtk tidak berubah.
2. Frame READY dibaca di thread pembantu (didaftarkan sebagai `reader` generasi, jadi `close` ikut join dengan
   batas `READER_WAIT`). Induk menunggu lewat antrian dengan sisa deadline, sehingga frame parsial atau macet
   tidak bisa menahan induk melewati batas.
3. Sesudah frame diterima dan di-decode, `stop` dan waktu diperiksa ulang. READY sah hanya bila `now < deadline`
   — aturan batas yang sama dengan penerimaan balasan operasi (`_clock_ns() >= deadline` → timeout). Tepat di
   deadline = `SDK_STARTUP_TIMEOUT`; stop selama receive = `SDK_STOPPING` (bukan kegagalan, bukan sukses).
4. Generasi yang gagal startup dibersihkan oleh `_failed` (terminate/kill terbatas) tanpa dispatch: `token`
   tetap 0.

Batas yang jujur: `process.start()` adalah panggilan OS yang memblokir dan tidak bisa dipotong di tengah. Yang
dijamin: waktunya dihitung ke anggaran startup, dan READY sesudah batas ditolak lalu anak dibunuh.

## 3. P1-02 — fase timeout dinilai pada deadline

`timeout_phase(token, progress, dispatched, deadline)` kini membandingkan stempel anak dengan deadline absolut,
bukan dengan saat induk kebetulan bangun:

- `admission`: token lain, atau `started` tidak dalam `[dispatched, deadline)`;
- `execution`: sudah mulai sebelum deadline, tetapi `finished` tidak dalam `[started, deadline)`;
- `reply`: selesai sebelum deadline; sisa waktu habis di serialisasi, IPC balasan atau penjadwalan induk.

Stempel tetap diagnostik saja: tidak memperpanjang operasi. Alasan jurnal tetap `SDK_TIMEOUT`, skema tidak
berubah. Kasus Paket 1 (mulai 1 ms, selesai 160 ms, induk bangun 170 ms) kini tercatat `execution`.

## 4. Tes dan bukti

Tes baru di `tests/realtime/test_phase_05c_l8_lifecycle.py` (nama `phase_05c` → ikut suite W-NAT 05c,
`uji_native_05c.ps1` dan langkah 1a `uji_l8_native.ps1`):

| Tes | Yang dikunci |
|---|---|
| `test_ready_boundary_is_strict[-1/0/+1]` | READY pada deadline −1 ns diterima; 0 dan +1 ns ditolak (jam tiruan, induk bangun terlambat secara deterministik) |
| `test_ready_after_stop_during_receive_is_stopping_not_success` | stop selama receive/decode → `SDK_STOPPING` |
| `test_stalled_partial_ready_frame_cannot_outlive_startup_deadline` | frame parsial yang tak pernah selesai tetap dibatasi deadline |
| `test_held_spawn_charges_startup_budget_and_reaps_without_dispatch` | spawn nyata ditahan melewati anggaran → timeout, `token == 0`, nol PID yatim |
| `test_late_ready_from_real_child_is_rejected_and_reaped` | anak nyata yang READY sesudah batas dibunuh, tanpa dispatch |
| `test_timeout_phase_is_judged_at_the_deadline` (7 kasus) | mulai/selesai tepat di batas, sebelum batas, dan sesudah batas yang baru terlihat belakangan |
| `test_recovery_contract_is_unchanged` | 150 ms, 4 slot, reserve 40/5 ms, fraksi 0,8, startup 10 dtk |

Penanda strict-xfail P1-01/P1-02 di `tests/test_paket1_20261214.py` dilepas; tes aslinya tidak diubah dan kini
lulus. Tes klasifikasi lama hanya diberi argumen `deadline` yang lebih besar dari semua stempelnya (hasil sama).

**Mutasi (Linux).** Empat mutan dimatikan semua: hapus pemeriksaan ulang deadline sesudah receive (2 gagal),
kembalikan aturan fase lama (3 gagal), hapus pemeriksaan ulang stop (1 gagal), deadline dihitung sesudah spawn
(1 gagal).

**Hasil uji (Linux, cloud, 2 CPU, Python 3.13.18; bukan CI pin 3.12, bukan Windows):**

| Run | Hasil |
|---|---|
| Kontrol main `1499640`: Paket 1 + lifecycle | 36 lulus, 2 xfail ketat; `--runxfail` → 2 gagal (temuan terlihat) |
| Kontrol: tes kandidat dijalankan atas `sdk_worker.py` main | 22 gagal, 31 lulus. Dua tes Paket 1 gagal dengan `AssertionError` (kontrol bermakna). 13 tes fase gagal karena tanda tangan `timeout_phase` baru (`TypeError`), jadi bukan bukti perilaku; tes startup baru gagal karena perilaku |
| Kandidat: Paket 1 + lifecycle | 53 lulus |
| Kandidat: `tests/realtime` + `tests/test_paket1_20261214.py` (dashboard di-build) | **797 lulus, 5 skip, 1 xfail** (W-NAT-06, sudah ada), 404 dtk |

Suite di luar realtime tidak diulang: perubahan hanya menyentuh `sdk_worker.py` dan tesnya; tidak ada modul
indikator/strategi/engine/metrik yang berubah, jadi fixture paritas web tidak perlu dibuat ulang.

## 5. CI

Workflow `Phase 05C Windows remediation (W-NAT)` berjalan otomatis pada PR yang menyentuh `xauusd/realtime/**`
atau `tests/realtime/**`: matriks `windows-latest` (Python 3.12.10) dan `ubuntu-latest` (3.12), suite `05c`
dan `lain`. Hasilnya **runner hosted GitHub, bukan laptop owner**: penjadwal, beban, `spawn` dan jam laptop
owner tetap harus dibuktikan lewat [runbook native](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md).

## 6. Risiko sisa dan yang tidak dikerjakan

- **EDR-L8-04 reader lama.** `_receive` menulis `self.delivery` (telemetri latensi). Bila reader generasi lama
  lolos dari `READER_WAIT` 250 ms, ia secara teori bisa menimpa telemetri permintaan baru. Hasil permintaan
  tidak tertukar (antrian per permintaan + token). Tidak diubah di sini karena bukan temuan terbuka P1; tetap
  catatan review.
- **DC-IQA-01 / EDR-L8-05.** Aritmetika 4 × (150 + 40 + 5) = 780 dari 800 ms tidak berubah; ruang penjadwalan
  Windows tetap < 10 ms per slot. Patch ini **tidak** menyelesaikan kegagalan recovery di bawah beban; itu
  menunggu bukti native di dalam amplop operasi atau keputusan kontrak baru (di luar lingkup, butuh owner).
- **EDR-L8-01** tetap menunggu keputusan owner; tidak ada keputusan clock baru di sini.

## 7. Langkah berikutnya

1. **Review independen** (sesi yang bukan penulis) atas SHA kandidat di PR ini: ulang kontrol main vs kandidat,
   mutasi, dan suite W-NAT 05c.
2. Owner memutuskan EDR-L8-01 (sudah pending sejak Paket 8).
3. Sesudah 1 dan 2: laptop owner menjalankan [runbook native](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md) dengan SHA
   kandidat (preflight → lifecycle 1× → restart 3× → tenang 0/30 → L1/L2 → 05c penuh). Simpan semua run,
   termasuk yang gagal.
4. L8 tetap **FAILED / PENDING NATIVE**; pilot tetap **NO-GO**.
