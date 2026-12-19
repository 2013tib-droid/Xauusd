# Hari pertama VPS: urutan eksekusi, durasi, keputusan owner, titik berhenti

Disusun 18 Des 2026 (pre-VPS acceptance delta). Dokumen ini **tidak memberi izin baru**. Ia hanya
mengurutkan langkah yang sudah ada di [INSTALL_RUNBOOK](INSTALL_RUNBOOK.md),
[ACCEPTANCE_CHECKLIST](ACCEPTANCE_CHECKLIST.md), [ROLLBACK_DECOMMISSION](ROLLBACK_DECOMMISSION.md) dan
[serah terima laptop](../../../reports/final_laptop_20261217/HANDOFF_VPS.md), lalu memberi estimasi durasi
dan titik berhenti. Bila dokumen ini berbeda dengan runbook, runbook yang berlaku.

Batas yang tidak berubah: deadline 150 ms, gate L8 1c **0/30**, offset jam **< 0,1 s**, lock 44 paket
ber-hash. Tidak ada pilot, trading, historical backtest, holdout, data pasar aktual, transfer data atau
collector pada hari pertama.

## 0. Sebelum menyewa (owner, tertulis)

| # | Keputusan | Kenapa diperlukan hari ini | Rujukan |
|---|---|---|---|
| K1 | Penyedia, region, kelas (disarankan 4 vCPU **non-burstable**, 8 GB, C: 80–100 GB, D: ≥ 100 GiB; sejak 19 Des 2026 owner mengizinkan ≥ 2 CPU logis dengan kelayakan diputuskan L8, dan profil volume tunggal tanpa D:), anggaran | instans | runbook §0–1 |
| K2 | `Candidate.Sha` = SHA40 merge PR pre-VPS acceptance delta di main (memuat MIG-E-01, S10b, `-Venv/-Node`) | S12–S13 dan V3 memakai SHA ini | log v1.79 OWN-20261215-01 |
| K3 | Model sesi ManualLogon/AutoLogon | MT5 dan collector butuh sesi interaktif | runbook §8.2 |
| K4 | Penerimaan MIG-E-01 ([laporan acceptance delta](../../../reports/DELIVERY_PRE_VPS_ACCEPTANCE_DELTA_20261218.md) §2) dan review #120 (§3) | prasyarat S13 dan V3 | checklist "Prasyarat masuk" |
| K5 | Izin run L8 resmi baru di VPS (ref `OWN-YYYYMMDD-NN`) | V3 tidak boleh jalan tanpanya | runbook L8 |
| K6 | Sumber klien OAuth VPS (a/b/c) | hanya bila V5 dijadwalkan; bukan hari pertama | OAUTH_RESTORE §1 |

Tanpa K1, K2 dan K4: jangan mulai. K5 dan K6 boleh menyusul, karena V3 dan V5 tidak jatuh di hari
pertama (V1b butuh ≥ 24 jam lebih dulu).

## 1. Hari pertama (H1): dari instans kosong sampai seri jam berjalan

Estimasi total **±3–5 jam kerja owner**, sebagian besar menunggu update Windows dan unduhan.

| Langkah | Isi | Durasi | Keluaran yang diharapkan | Berhenti bila |
|---|---|---|---|---|
| H1.1 | Buat instans (runbook §1): image Server 2022/2025 Desktop Experience, non-burstable, firewall RDP hanya dari IP owner, snapshot mingguan | 15–30 mnt | IP + kredensial Administrator | kelas burstable atau RDP terbuka ke publik |
| H1.2 | Login pertama, `sconfig` update, reboot, `tzutil /s "UTC"`, catat baseline (runbook §2) | 30–90 mnt | build 20348/26100, W32Time terlihat | build lain (S01 akan menolak) |
| H1.3 | Pasang Git (hash installer dibandingkan dengan rilis resmi), clone `--no-checkout`, `checkout --detach $sha` (runbook §3) | 10–15 mnt | `git rev-parse HEAD` = K2 | SHA tidak ada di remote |
| H1.4 | Config dari template; isi `Candidate.Sha`; `Collector.Enabled` dan `Mt5.AutoStart` tetap `$false` (runbook §4) | 10 mnt | — | `CONFIG_REFUSED_SECRET_PATTERN`; `CONFIG_MISSING_KEYS` (config lebih tua dari template SHA kandidat, VPS-CFG-01) |
| H1.5 | Deploy dry-run → tinjau rencana → `-Apply -Only S01..S13` (runbook §5). S10 Python NuGet, **S10b Node 22.24.0 zip resmi**, S13 venv dari lock | 30–45 mnt | dry-run ulang: hanya S14 GAGAL (MT5 belum ada), S15 RENCANA | S01–S03 gate gagal; hash S10/S10b/lock tidak cocok; `pip check` gagal. **Jangan `pip install` manual** |
| H1.6 | MT5 portable, login **demo** oleh owner, Algo Trading OFF, centang "Disable automatic trading via external Python API", tutup MT5 (runbook §6) | 20–30 mnt | signature MetaQuotes `Valid` | signature tidak valid |
| H1.7 | Deploy `-Apply` (S14 gate, S15 tugas), dry-run ulang **exit 0** | 10 mnt | Health+LogRotate aktif; Collector+MT5Terminal nonaktif | exit ≠ 0 |
| H1.8 | Preflight resmi sekali (bukan V2 formal) untuk deteksi dini DEP-C-01 (`PowerLineStatus` di VM) dan RAM/CPU | 5 mnt | exit 0 | gagal **hanya** karena gate charger: berhenti, laporkan DEP-C-01, gate tidak diubah |
| H1.9 | Latihan emergency stop **dry-run**: `Stop-QuantLabServices.ps1 -ConfigPath $cfg -IncludeTerminal -Latch` dan rollback dry-run `Remove-QuantLabVps.ps1 -Mode Rollback -ToSha <sha>` | 10 mnt | rencana T01–T04 tercetak, tidak ada perubahan | skrip error |
| H1.10 | **Mulai seri jam** `Measure-QuantLabClock.ps1 -Hours 26 -IntervalSeconds 300` (runbook §7). Jangan `w32tm /resync` manual | 5 mnt mulai, lalu 26 jam berjalan | CSV bertambah tiap 5 menit | sampel pertama tidak sinkron/sumber bukan NTP: catat, jangan "perbaiki" diam-diam |

H1.10 adalah jalur kritis: V1b butuh ≥ 24 jam **dengan satu reboot di dalam seri**. Mulai seri secepat
mungkin sesudah H1.7; H1.8–H1.9 boleh berjalan sambil seri berjalan (keduanya read-only/dry-run).

## 2. Hari kedua (H2): reboot terjadwal, lalu penilaian V0–V2

| Langkah | Isi | Durasi | Berhenti bila |
|---|---|---|---|
| H2.1 | ±12 jam setelah H1.10: `Stop-QuantLabServices.ps1 -Apply`, reboot, login (ManualLogon: RDP lalu disconnect), jalankan ulang Measure (CSV di-append). Gap reboot harus ≤ 600 dtk | 15 mnt | gap > 600 dtk: seri tetap disimpan, butuh disposisi IQA; **jangan** menambal sampel atau mengulang sampai hijau |
| H2.2 | Setelah ≥ 24 jam total: tutup MT5/IDE, `Test-QuantLabVpsAcceptance.ps1` (V0a/b, V1a/b, V2), simpan `vps-acceptance-*` + SHA256SUMS | 15 mnt | **V1b AUTO-FAIL** → B22 tetap FAIL di VPS; berhenti, laporkan, keputusan owner. Tidak ada V3 |
| H2.3 | V0c pernyataan owner (tanpa credential laptop) | 5 mnt | ada `state.dpapi`/`client.oauth.json` hasil salinan |

## 3. Sesudah V0–V2 hijau: V3/V4 (L8, B8/B13) — hanya dengan K4 + K5

| Langkah | Isi | Durasi | Berhenti bila |
|---|---|---|---|
| H3.1 | Tutup semua agen/IDE/peramban di VPS (PF-02). Perintah V3 di [checklist §V3](ACCEPTANCE_CHECKLIST.md): `l8_tanpa_agen.ps1 -Venv <venv S13> -Node <Node S10b> -ReviewRef … -EdrL8Ref …` | 1a ±0,5 mnt, 1b ±1 mnt, 1c 30×±28 dtk ≈ 15 mnt, L1/L2 ≈ 5 mnt, langkah 3 suite penuh ±60–90 mnt | preflight gagal; pembungkus exit 4 (TERKONTAMINASI). **Run gagal tidak diulang** |
| H3.2 | Penilaian mesin: `python tools\owner\nilai_bukti_l8.py <l8_*> --pembungkus <l8run_*> --json nilai.json` | 1 mnt | `TIDAK_DAPAT_DINILAI` (integritas/kelengkapan/kontaminasi) atau `GAGAL` |
| H3.3 | Kirim folder `l8run_*`, `l8_*`, `wnat_*` + `nilai.json` ke reviewer independen | — | — |

`KANDIDAT_LULUS_MENUNGGU_IQA` bukan PASS. L8/B8/B13 hanya tertutup lewat review independen + keputusan
owner. V5 (Drive sintetis, K6), V6 (restore lintas mesin), V7 (probe MT5 read-only) dan V8 (pemulihan
host) mengikuti izin masing-masing di checklist, tidak dijadwalkan di sini.

## 4. Rollback dan darurat (kapan saja)

| Situasi | Perintah | Rujukan |
|---|---|---|
| curiga jam/feed/disk | `Stop-QuantLabServices.ps1 -ConfigPath $cfg -Apply -IncludeTerminal -Latch -Reason "<alasan>"` | ROLLBACK §1 |
| SHA bermasalah | R2: `Remove-QuantLabVps.ps1 -Mode Rollback -ToSha <sha lama> -Apply` | ROLLBACK §2 |
| perubahan Windows perlu dibatalkan | R3: `Remove-QuantLabVps.ps1 -Mode RevertSystem` lalu `-Apply` | ROLLBACK §2 |
| OS rusak | R4: restore snapshot di konsol penyedia, lalu dry-run Deploy + V0 ulang | ROLLBACK §2 |

Jalur `-Apply` emergency stop (nonaktifkan tugas, Ctrl+C lintas konsol, hard stop, latch HALT,
penolakan `HALT_PRESENT`) sudah diuji di runner Windows Server 2022 hosted (workflow
`windows-regresi-delta`, job `emergency-stop`). Itu bukan bukti VPS-native; DEP-C-02 tetap diverifikasi
di V8.

## 5. Yang tidak dilakukan pada hari pertama

Collector, mandat collector, pilot, trading, sinyal actionable, historical backtest, holdout, data pasar
aktual, transfer kelas M/K, grant OAuth (kecuali V5 diizinkan), perubahan ambang, `w32tm /resync` manual,
`pip install` di luar lock, dan menjalankan ulang uji yang gagal sampai hijau.
