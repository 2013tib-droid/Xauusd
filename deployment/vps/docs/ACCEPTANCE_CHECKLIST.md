# Checklist penerimaan Windows VPS (V0–V8)

Dasar: protokol V0–V6 v1.74 §8.5, gate native yang berlaku (runbook L8, preflight resmi, runbook
OA-NAT-03) dan status blocker v1.79 (PR #116). **Bukti VPS adalah kelas bukti tersendiri** ("VPS-native"),
terpisah dari laptop-native dan hosted CI. Hasil VPS tidak menutup kegagalan laptop secara otomatis, dan
riwayat kegagalan laptop tetap tercatat.

AUTO = dinilai `Test-QuantLabVpsAcceptance.ps1`. MANUAL = owner menjalankan prosedur repo yang ada dan
menyimpan bukti. **Tidak ada butir yang menutup blocker.** Penutupan hanya lewat review independen atas
bukti + keputusan owner, dengan host disebut eksplisit.

| ID | Butir | Blocker terkait | Cara | Kriteria lulus (sama dengan laptop, tanpa pelonggaran) | Bukti |
|---|---|---|---|---|---|
| V0a | Provisioning lengkap | — | AUTO | `Deploy-QuantLabVps.ps1` dry-run exit 0 (S01–S15 `[SESUAI]`) | `deploy-plan.txt` |
| V0b | Penunjuk deployment | — | AUTO | `current.json` = `Candidate.Sha`; worktree bersih | `ringkasan.txt` |
| V0c | Tanpa credential laptop | B4 | MANUAL | tidak ada `state.dpapi`/`client.oauth.json`/login MT5 yang disalin dari laptop; grant VPS baru | pernyataan owner + daftar folder |
| V1a | Jam saat ini | **B22** | AUTO | W32Time bersumber NTP, \|offset\| ≤ 0,1 dtk | `ringkasan.txt` |
| V1b | Seri jam | **B22**, CLK-BOOT-01 | AUTO atas CSV | ≥ 24 jam, semua sampel sinkron dengan offset terukur, max \|offset\| < 0,1 dtk, ≥ 1 reboot di dalam seri, tanpa resync manual | `clock-series-<host>.csv` |
| V2 | Preflight resmi | B20 | AUTO | `tools/owner/preflight_native.ps1` exit 0, ambang tidak diubah (MT5 tertutup, CPU ≤ 25%, RAM ≥ 2 GiB, C: ≥ 40 GiB, jam, NTP) | `preflight.txt` |
| V3 | L8 native | **L8 / B20**, DC-IQA-01 | MANUAL | `l8_tanpa_agen.ps1` → `uji_l8_native.ps1` pada SHA ter-review: 1a lulus 0 yatim; 1b 3/3; **1c 0/30**; L1/L2 hanya gagal aman; langkah 3 suite penuh hijau; kontrol `060ab84` 10× berselang-seling gagal ≥ 1×. Agen/IDE di luar host VPS (PF-02) | folder `l8run_*`, `l8_*`, JUnit |
| V4 | Recovery fail-closed | **B8 / B13** | MANUAL (bagian V3) | setiap kegagalan = `SDK_TIMEOUT` + `RECOVERY_SESSION_LOST`, 0 worker yatim, stop sesi fail-closed; penerimaan IQA | log `sdk_deadline … phase=` |
| V5 | Drive sintetis | **B4 / OA-NAT-03** | MANUAL | lane A/B/C dengan grant baru di VPS, exit sesuai tabel runbook (75→76→75→0), `PUBLISHED`, 3 restore `RESTORE_SHA256_VERIFIED`, F0−F1 tanpa duplikat, settle v1→v2 sekali, 0 rahasia di trace; review independen | trace `*.jsonl`, transkrip |
| V6 | Restore lintas mesin | **B7 / C1-25** | MANUAL | `Test-QuantLabManifest.ps1 -ExpectedManifestSha256` exit 0 di mesin **lain**; plus receipt N6/C1-20 dari jalur backup independen (S3, `backup_attest.py`) bila owner menyetujui. Drive saja = B7 tetap NOT ESTABLISHED | manifest + keluaran verifikasi |
| V7 | MT5 read-only | B17 (tidak menutup) | MANUAL | DEMO, `trade_allowed=false`, `tradeapi_disabled=true`, zona server UTC+2 (musim dingin), spec `GOLD` sama dengan 11/14 Des; ping server dari VPS dicatat | JSON probe tersamar |
| V8 | Pemulihan host | V6 v1.74 | MANUAL | reboot + putus RDP tidak menyalakan collector tanpa mandat: `wrapper.jsonl` = `NO_MANDATE` atau `REBOOT_REQUIRES_MANDATE_RENEWAL`; dengan mandat ber-`restart_sesudah_reboot`, collector menunggu jam sinkron dulu | `wrapper.jsonl`, `health-*.jsonl` |

### V1b: validasi seri sebelum AUTO-PASS
Gunakan cadence runbook 300 detik; toleransi gap paling banyak 600 detik, termasuk
reboot. Ini batas konservatif untuk penilaian otomatis, bukan perubahan ambang B22:
gap di atasnya membutuhkan disposisi IQA atas bukti yang ada, tidak otomatis lulus
dan bukan perintah mengulang sampai hijau. Timestamp UTC harus naik ketat, boot
tidak boleh setelah sampel, perubahan boot harus berada di antara dua sampel,
sumber harus NTP yang dikonfigurasi, dan offset harus terukur/finite serta < 0,1 s.
CSV bukan bukti tidak ada resync manual; owner/IQA tetap harus membuktikannya.
AUTO-PASS bukan penerimaan native.

**Metode M-B, khusus seri B22d.** Ini pelonggaran V1b yang [diputuskan owner](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974512984)
dengan [definisi IQA](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7973697275), bukan perbaikan teknis. Default validator tetap V1b asli (`-Metode M-A`).
Dengan `-Metode M-B`, sampel di (T0, T0 + 600 s] wajib |offset| < 1,0 s, sampel terakhir di jendela itu
dan semua sampel di luar jendela tetap < min(0,1; `TargetOffsetS`), dan reboot harus tepat satu.
T0 adalah sampel terakhir sebelum reboot. Hasilnya baris `V1b-MB`, yaitu "PASS metode M-B" dan
**bukan** V1b AUTO-PASS. Penilai L8 tidak menerimanya sebagai V1b, dan menolaknya kecuali opsi `--mb-*` diberikan. Metode dikunci dalam pra-registrasi
sebelum seri dimulai, tidak berlaku surut ke B22c, dan tidak boleh diganti sesudah hasil terlihat.

## Prasyarat masuk tiap butir MANUAL

- **V3/V4:** review independen P1-01/02 sudah ada (#115); EDR-L8-01 disetujui (OWN-20261215-02);
  perbaikan DC-IQA-01 sisa (3/30 di laptop 15 Des) dan L8-WRAP-01 sudah direview; izin run L8 baru dari
  owner. Run yang gagal **tidak diulang** sampai lulus.
- **V5:** izin owner per lane; folder Drive baru per lane; tanpa data nyata.
- **V6:** izin owner terpisah (N-C9, manifest owner, restore lintas mesin) sesuai log v1.79.
- **V7:** izin probe read-only; terminal login demo oleh owner.

### V3 di VPS: perintah

Venv lock S13 dipakai untuk semua langkah, termasuk suite penuh langkah 3 (tanpa pip install), dan
dist dibangun dengan Node S10b. Tanpa `-Node`, langkah 3 berhenti di build dist (tidak melewati tes).

```powershell
$c = Import-PowerShellDataFile C:\QuantLab\config\vps.config.psd1
$short = $c.Candidate.Sha.Substring(0,12)
Set-Location (Join-Path $c.Paths.Worktrees $short)
powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\l8_tanpa_agen.ps1 `
  -Sha $c.Candidate.Sha -Venv (Join-Path $c.Paths.Venvs $short) -Node $c.Node.InstallDir `
  -ReviewRef "<review #120/DC-IQA-01>" -EdrL8Ref "<izin run L8 owner>"
```

Helipod dengan K2 `44b41c8`: jangan pakai blok di atas. Pembungkus di worktree K2 belum punya kontrol
`060ab84` yang berselang-seling maupun `-DelaySeconds` untuk memutus RDP. Ikuti
[runbook L8 §5](../../../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md#5-helipod-urutan-perintah-l8-v3-siap-salin),
yang dijalankan dari checkout alat terpisah.

## Catatan host VPS yang berbeda dari laptop

- Gate charger di `preflight_native.ps1` membaca `PowerLineStatus`. Di VM tanpa baterai nilainya biasanya
  `Online`, tetapi bisa `Unknown` pada sebagian hypervisor. Bila V2 gagal **hanya** karena gate ini,
  berhenti dan laporkan (DEP-C-01). Gate tidak boleh dilewati atau diubah tanpa penulis lain + review.
- Resolusi jam dan penjadwalan vCPU berbeda dari laptop; hasil laptop tidak berlaku di VPS dan sebaliknya.
- vCPU cloud adalah hyperthread. "4 vCPU non-burstable" ≈ 2 core fisik; bila V3 gagal karena kontensi,
  kelas Ideal (6–8 vCPU) adalah variabel berikutnya, bukan pelonggaran kontrak.

## Satu rangkaian Helipod C: untuk B22, L8 dan B8/B13

- [ ] Ikuti [H1–H3](HARI_PERTAMA_VPS.md) dengan SHA 40 digit yang direview dan izin owner per langkah. Pakai profil volume tunggal, dry-run S01–S03b SESUAI sebelum Apply. C: ≥ 42 GiB untuk data (log v2.05) dan ≥ 40 GiB untuk sistem pada volume yang sama. Perhitungkan instalasi MT5 dan venv agar S03 tetap terpenuhi setelah Apply. Simpan plan, selesaikan S14 dan ukur CPU bersih. Collector tetap mati.
- [ ] H1.10–H2.3 pada host yang sama. Catat host, UTC, reboot dan bukti tanpa resync manual. Untuk seri yang sudah berjalan di folder khusus, teruskan path CSV seri utama lewat `-ClockCsv` ke `Test-QuantLabVpsAcceptance.ps1` dari checkout deploy yang direview. Jangan mulai seri kedua atau gunakan CSV cek silang. Simpan CSV asli, snapshot dan hash manifest terpisah. Stop bila V0–V2 tidak lengkap atau gagal. Jangan menambal atau memilih ulang seri.
- [ ] Sebelum V3 siapkan kontrol terpisah dan urutan berselang-seling sesuai [runbook L8](../../../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md). Pastikan K4/K5, PF-02 dan V0c. Jalankan perintah V3 di atas sekali dengan referensi review dan izin sebenarnya. Deadline 150 ms, idle 0/30. Arsipkan semua hasil termasuk kegagalan, kontrol, suite penuh, log beban dan worker yatim untuk V4.
- [ ] Gunakan checkout alat terpisah yang direview dan memuat opsi `--vps`, termasuk bila kandidat K2 lebih lama. Jangan salin alat ke worktree kandidat. Isi path absolut dari run tersebut. Simpan keluaran di luar folder bukti.

```powershell
$c = Import-PowerShellDataFile C:\QuantLab\config\vps.config.psd1
$short = $c.Candidate.Sha.Substring(0,12)
$toolsRoot = Read-Host 'Root checkout alat yang direview'
$auto = Read-Host 'Folder vps-acceptance-* dengan manifest di sebelahnya'
$wrap = Read-Host 'Folder l8run_*'
$run = Read-Host 'Folder l8_*'
$python = Join-Path (Join-Path $c.Paths.Venvs $short) 'Scripts\python.exe'
& $python (Join-Path $toolsRoot 'tools\owner\nilai_bukti_l8.py') $run --pembungkus $wrap --vps $auto --sha $c.Candidate.Sha
$LASTEXITCODE
```

- [ ] **Hanya bila owner sudah menerima `V1b-MB` secara tertulis sesudah hasil B22d dan disposisi IQA ada.** Tanpa opsi di bawah, penilai menolak snapshot yang memuat baris `V1b-MB`. Snapshot diambil dengan `-Metode M-B -ClockCsv <CSV formal>`, dan tidak boleh ada reboot sesudahnya. Tambahkan ketujuh opsi ini ke perintah di atas:

```powershell
$mb = @(
  '--mb-arsip', (Read-Host 'Folder arsip-final-* dari Tutup B22d'),
  '--mb-paket', (Read-Host 'Folder vps-acceptance-* formal di evidence\b22d'),
  '--mb-config', 'C:\QuantLab\config\vps.config.psd1',
  '--mb-validator-sha', (Read-Host 'SHA40 checkout validator snapshot'),
  '--mb-pra-sha256', (Read-Host 'SHA-256 pra-registrasi yang disetujui'),
  '--mb-disposisi', (Read-Host 'Tautan disposisi IQA atas hasil B22d'),
  '--mb-keputusan', (Read-Host 'Tautan keputusan owner sesudah hasil'))
& $python (Join-Path $toolsRoot 'tools\owner\nilai_bukti_l8.py') $run --pembungkus $wrap --vps $auto --sha $c.Candidate.Sha @mb
$LASTEXITCODE
```

  Penilai mencocokkan baris, CSV, config `Time`, SHA alat dan pra-registrasi dengan hasil formal, lalu menuntut L8 mulai > 600 s sesudah Event 12 dengan |offset| < 0,1 s. Laporannya selalu menulis "V1b-MB, bukan PASS V1b". Isi kedua tautan, SHA validator dan config yang benar-benar dipakai, serta pernyataan tanpa resync tetap diperiksa manual oleh IQA.
- [ ] Exit 1 gagal, 2 bukti tidak dapat dinilai, 0 hanya kandidat untuk IQA. Mode VPS mencocokkan empat berkas snapshot dengan manifest lokal, status AUTO dan SHA pembungkus. IQA tetap memverifikasi hash dari kanal terpisah, asal host, waktu, seri mentah, kontrol (≥1 gagal dari 10), suite, beban dan recovery V4. Serahkan semua anomali ke owner tanpa rerun. Historical backtest, pilot dan trading tetap NO-GO.
