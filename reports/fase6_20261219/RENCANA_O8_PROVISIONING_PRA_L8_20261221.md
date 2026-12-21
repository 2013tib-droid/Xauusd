# O-8 · Rencana eksekusi final: provisioning sebelum L8 (21–22 Des 2026)

**Status: USULAN · HOLD.** Disusun 21 Des 2026 ±02:30Z (09:30 WIB) di Helipod, basis main `ef2d217` (#191). Owner pada prinsipnya menyetujui perubahan urutan: semua provisioning yang dibutuhkan V0–V2 selesai sebelum L8 formal. Rencana ini menunggu disposisi IQA (Q1–Q7, §7) dan izin eksekusi owner per butir (E1–E8, §8). **Belum ada perubahan host.** Sesi ini hanya membaca host. Feature freeze v2.13, semua gate, ambang dan kriteria L8 tidak berubah. Bukti asli tidak disentuh.

## 1. Konflik urutan (temuan #191, terverifikasi ulang)

| Syarat | Sumber | Akibat |
|---|---|---|
| O-8 (19 Des): S04c/S15 baru **sesudah** L8, dengan K2 baru | [LAPORAN_O3_O10](LAPORAN_O3_O10_20261219.md) | S15 belum terpasang saat L8 |
| L8 §5: V0–V2 hijau sebelum V3 | [runbook L8 §5](../../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md) | — |
| V0a = dry-run `Deploy-QuantLabVps.ps1` exit 0 (S01–S15 SESUAI) | [ACCEPTANCE_CHECKLIST](../../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md) | Tanpa S04c+S15, exit 10 (plan K2 terakhir: empat tugas missing) |
| `check_vps` mewajibkan V0a–V2 AUTO-PASS dan V0b = `--sha` run | [nilai_bukti_l8.py](../../tools/owner/nilai_bukti_l8.py) `check_vps` | Snapshot harus menunjuk SHA yang sama dengan L8 |
| Alat L8 mengunci K2 | `uji_l8_native.ps1` (`'Perlu K2 dan 30 run'`), [run_ab_helipod.ps1](run_ab_helipod.ps1), runbook §5 `$sha` | L8 pada SHA lain butuh jalur kontrol baru (kode baru, dilarang freeze) |

Akibatnya terbentuk lingkaran. Jika S15 ditunda sampai sesudah L8, V0a tidak pernah hijau. Jika SHA baru dideploy dulu, L8 butuh kode kontrol baru. Kedua urutan itu tidak bisa dijalankan.

## 2. Penyelesaian: provisioning dengan K2 tetap

S04c dan S15 diterapkan **pada K2 `44b41c8` yang sudah terpasang**. Config produksi tidak diubah. Alatnya berasal dari checkout terpisah di main. L8 tetap berjalan pada K2, dan migrasi ke SHA baru (bila diperlukan) dilakukan sesudah L8 tanpa L8 ulang. Dasar teknis, semua diperiksa read-only di sesi ini:

1. **Tidak ada keterikatan alat ↔ kandidat.** `Deploy-QuantLabVps.ps1` membaca SHA hanya dari `Candidate.Sha`. Tidak ada pemeriksaan HEAD alat terhadap kandidat. Pemeriksaan S15 `-Apply` (`TASK_TARGET_NOT_READY`) memakai current/HEAD/venv **target** K2, yang sudah sesuai sejak Apply 19 Des.
2. **Registrasi S15 identik.** Diff `44b41c8..ef2d217` pada blok S15 hanya menambah gate hak batch sebelum registrasi. Argumen, trigger, principal dan settings tidak berubah. Action menunjuk skrip di `C:\QuantLab\wt\44b41c81c217`. `Watch-QuantLabHealth.ps1` dan `Invoke-QuantLabLogRotation.ps1` identik antara K2 dan main.
3. **Jalur runtime identik.** `git diff --exit-code 44b41c8 ef2d217 -- xauusd tests/realtime 'requirements*' deployment/vps/pins tools/owner/preflight_native.ps1` kosong (exit 0).
4. **K4/K5 tetap berlaku.** Tidak ada S12/S13 baru dan pointer tidak berubah, jadi K4 OWN-20261219-K4 dan K5 (izin L8, log v2.04) tetap mencakup K2. Tidak perlu K4/K5 baru sebelum L8.
5. **S04c lewat skrip resmi.** Hak batch tidak diberikan manual (arahan O-8 tetap). S04c dijalankan dari alat main yang memuat #174/#177. Kode K2 tidak punya langkah S04c, tetapi V0a dinilai dengan alat main yang memeriksanya.
6. **Konsekuensi yang perlu disposisi (Q6).** Health (dan collector kelak) memakai modul K2, yaitu `Get-QlClockStatus` sebelum #179/#188. Bila offset tidak terbaca, hasilnya WARN (gagal aman), bukan lolos palsu. Seri B22c dan penilaian V1b tetap memakai alat #188, sesuai rencana B22 yang sudah diterima.

**Usulan pengganti O-8 (O-8′), untuk dicatat owner sebelum eksekusi:** "S04c dan S15 diterapkan pada K2 `44b41c8` sebelum L8, dari checkout alat main `ef2d217` yang bersih dan detached, tanpa mengubah config produksi atau pointer. Hak batch hanya lewat S04c. L8 dijalankan satu kali pada K2. K2 baru hanya sesudah L8 dan disposisi IQA (Q6), dengan K4 baru sebelum S13."

## 3. Satu checkout alat

- **Alat provisioning, acceptance dan L8:** worktree baru `C:\QuantLab\wt-alat-ef2d217`, detached di `ef2d2177f0cb21d6a40aa5a08e2ed5181eb427cf`. Ukurannya ±19 MiB. Check `uji`, `build` dan `deploy` sukses pada SHA persis ini, dan juga pada `49ae0fd`. Delta `49ae0fd..ef2d217` hanya satu laporan. Checkout ini memuat perbaikan alat L8 #181/#183/#189.
- `wt-alat-l8` tetap di `83a6ace` sebagai alat gladi dan tidak diubah. `C:\QuantLab\bootstrap` tidak dipakai.
- **B22c tetap** `wt-b22c` di `408757e` sesuai [RUNBOOK_B22C](RUNBOOK_B22C.md). Alat jam tidak berubah `408757e..ef2d217`, jadi validator V1b di snapshot L8 sama dengan validator formal B22c.

## 4. Urutan eksekusi final (UTC / WIB; host = UTC+8)

Usulan utama **T-A**: S04c/S15 dipasang selama B22b. B22b sudah pasti AUTO-FAIL V1b (baris 20 synced=False, baris 21 URUTAN_BOOT_INVALID, verifikasi 20 Des 11:40Z). Dengan begitu B22c berjalan penuh dalam keadaan host final (Health aktif), dan tidak ada perubahan host di tengah B22c.

| # | Waktu | Tahap | Gate/izin |
|---|---|---|---|
| 0 | 21 Des 01:50Z | Read-only selesai: B22b 196 baris sinkron, PID 2760/4756, C: 46,27 GiB, tidak ada task `\QuantLab\`, riwayat Task Scheduler nonaktif | — |
| 1 | 21 Des ±03:00–04:00Z (10–11 WIB), **paling lambat selesai 09:00Z** | Provisioning K2-tetap: blok §4.1 | Q1–Q3, E1–E4 |
| 2 | Sejak registrasi | Observasi Health (§5) | — |
| 3 | 21 Des 09:40Z → 11:45Z | Transisi B22b → B22c sesuai `C:\QuantLab\state\eksekusi-b22b-b22c-20261221.md` (privat host) yang disetujui (P1–P4): Salin, Nilai, Tutup B22b, Pasang, Tugas, reboot 11:30Z (18:30 WIB), Verifikasi. Tambahan: Health harus muncul lagi ≤ 10 menit sesudah boot | P1–P4 (ada) |
| 4 | 21 Des 16:15Z (23:15 WIB) | LogRotate run 1 (00:15 host) | — |
| 5 | 22 Des ±09:50Z (16:50 WIB) | B22c Salin + Nilai (P6), disposisi IQA V1b | P6 (ada) |
| 6 | Sesudah disposisi | Tutup B22c (kedua task dinonaktifkan, PID dihentikan) | E6 |
| 7 | ±10:15Z | Snapshot L8: blok §4.2 | E5 |
| 8 | Mulai **10:30–13:00Z** (17:30–20:00 WIB) | L8 §5 dari `wt-alat-ef2d217` pada K2, satu kali, ±3 jam termasuk tanpa reconnect 2 j 30 m. Harus selesai sebelum LogRotate 16:15Z | E7, K5 (ada) |
| 9 | Sesudah L8 | `nilai_bukti_l8.py --vps <snapshot> --pembungkus <run> --sha 44b41c8…`, bukti V4, IQA, owner | — |
| 10 | 22 Des 16:15Z (23:15 WIB) | LogRotate run 2 (rotasi nyata, §5). Lalu dry-run penuh exit 0. Penerimaan Health/LogRotate lengkap ±16:30Z | — |

Jika disposisi B22c baru tiba sesudah 13:00Z, L8 dimulai paling cepat 16:45Z (23:45 WIB) atau 23 Des pagi. Jangan memotong jendela L8.

**Alternatif T-D** (bila IQA menolak T-A): provisioning sesudah Tutup B22c, 22 Des ±10:05Z. L8 tidak bergeser (Health dua catatan ±10:20Z, snapshot ±10:30Z). Rotasi nyata LogRotate baru 23 Des 16:15Z, jadi penerimaan pilot mundur satu hari.

### 4.1 Provisioning K2-tetap (Administrator, Windows PowerShell 5.1, satu blok per izin)

Ini blok A–F #191 bagian C dengan tiga perbedaan: HEAD alat ≠ kandidat, config **tidak** diubah, dan S12/S13 tidak dijalankan. Verifikasi rinci (himpunan SID per hak, deny/GPO, XML, rollback) tetap mengikuti #191.

~~~powershell
$ErrorActionPreference = 'Stop'
if ($env:QUANTLAB_VPS_FACTS) { throw 'Simulasi aktif' }
$k2   = '44b41c81c2172cb1db05a3d9117e4f86cee7ca30'
$alat = 'ef2d2177f0cb21d6a40aa5a08e2ed5181eb427cf'
Set-Location C:\QuantLab\wt-alat-ef2d217
if ((git rev-parse HEAD) -ne $alat) { throw 'SHA alat' }
if (git status --porcelain) { throw 'Checkout alat kotor' }
git symbolic-ref -q HEAD; if ($LASTEXITCODE -ne 1) { throw 'Harus detached' }
$scripts = (Resolve-Path .\deployment\vps\scripts).Path
$d   = Join-Path $scripts 'Deploy-QuantLabVps.ps1'
$cfg = 'C:\QuantLab\config\vps.config.psd1'   # string persis; S15 menanamnya di argumen tugas
$c   = Import-PowerShellDataFile $cfg
$current = Join-Path $c.Paths.State 'current.json'
if ($c.Candidate.Sha -ne $k2 -or (Get-Content $current -Raw | ConvertFrom-Json).sha -ne $k2 -or
    $c.Collector.Enabled -or $c.Mt5.AutoStart) { throw 'Baseline berbeda' }
$ev = 'C:\QuantLab\evidence\o8-k2-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
New-Item -ItemType Directory -Path $ev | Out-Null
Copy-Item $cfg, $current -Destination $ev
@(Get-ScheduledTask | Where-Object TaskPath -eq '\QuantLab\').Count | Set-Content "$ev\inventaris.txt"  # wajib 0
(Get-LocalUser quantlab).SID.Value | Set-Content "$ev\sid.txt"
secedit /export /cfg "$ev\before.inf" /areas USER_RIGHTS; if ($LASTEXITCODE -ne 0) { throw 'Ekspor hak' }
wevtutil gl Microsoft-Windows-TaskScheduler/Operational | Set-Content "$ev\tsop-sebelum.txt"
& $d -ConfigPath $cfg -PlanOut "$ev\awal.txt"
if ($LASTEXITCODE -ne 10) { throw "Dry-run awal exit $LASTEXITCODE" }
~~~

Rencana awal wajib hanya berisi S04c dan empat tugas S15. Langkah lain yang RENCANA atau GAGAL berarti STOP. Cocokkan hash K2 dengan `state\k2-sebelum-20261220.csv` dan simpan keanggotaan grup `quantlab`.

~~~powershell
# E2: S04c (S04/S04b wajib sudah SESUAI)
& $d -ConfigPath $cfg -Apply -Only S04; if ($LASTEXITCODE -ne 0) { throw 'S04' }
secedit /export /cfg "$ev\after.inf" /areas USER_RIGHTS; if ($LASTEXITCODE -ne 0) { throw 'Ekspor hak' }
Compare-Object (Get-Content "$ev\before.inf") (Get-Content "$ev\after.inf") | Out-File "$ev\hak-diff.txt"
~~~

Selisih yang boleh ada hanya `*<SID quantlab>` pada SeBatchLogonRight. Selisih lain, deny, atau perubahan SID berarti STOP sebelum S15.

~~~powershell
# E3: riwayat Task Scheduler untuk bukti penerimaan (dapat dikembalikan: /e:false)
wevtutil sl Microsoft-Windows-TaskScheduler/Operational /e:true
# E4: S15 dari alat yang sama (gate hak batch mencegah registrasi parsial)
[DateTime]::UtcNow.ToString('o') | Set-Content "$ev\registrasi-utc.txt"
& $d -ConfigPath $cfg -Apply -Only S15; if ($LASTEXITCODE -ne 0) { throw 'S15' }
Get-ScheduledTask -TaskPath '\QuantLab\' | ForEach-Object {
  Export-ScheduledTask -TaskPath $_.TaskPath -TaskName $_.TaskName | Out-File "$ev\task-$($_.TaskName).xml" }
& $d -ConfigPath $cfg -PlanOut "$ev\akhir.txt"
if ($LASTEXITCODE -ne 0) { throw 'V0a belum hijau' }
~~~

Periksa XML. Health dan LogRotate harus S4U `quantlab` Limited, satu action PowerShell, working directory `C:\QuantLab`, skrip di `wt\44b41c81c217`, `-ConfigPath` persis, `-Apply` hanya pada LogRotate. Health: `Repetition/Interval` PT5M **tanpa** `Duration` terbatas. Collector dan MT5Terminal harus Interactive, disabled, logon delay PT2M, dan tanpa proses. Jika ada yang gagal, ikuti rollback §9.

### 4.2 Snapshot V0–V2 untuk L8 (sesudah B22c diterima)

~~~powershell
$csv = Read-Host 'Path salinan formal CSV B22c (bukti-<UTC>, bukan berkas asli)'
& "$scripts\Test-QuantLabVpsAcceptance.ps1" -ConfigPath $cfg -ClockCsv $csv
if ($LASTEXITCODE -ne 0) { throw 'Acceptance' }
$snap = (Get-ChildItem C:\QuantLab\evidence -Directory -Filter 'vps-acceptance-*' | Sort-Object Name | Select-Object -Last 1).FullName
& "$scripts\New-QuantLabManifest.ps1" -Root $snap -Output "$snap.SHA256SUMS"
~~~

Snapshot ini memakai config produksi. **Snapshot P6 B22c (config `vps.config.b22c.psd1`) pasti V0a GAGAL:** argumen tugas menanam path config produksi, sehingga `F-Task` = `stale`, dan S03 b22c masih 46 GiB. Snapshot P6 dipakai hanya untuk V1b (Q7). Lengkapi V0c manual. Jika exit ≠ 0, STOP dan jangan menjalankan ulang demi hijau.

## 5. Jadwal penerimaan Health dan LogRotate (T-A, registrasi R ≈ 03:30Z)

Health menulis `Logs\health\health-<yyyyMMdd UTC>.jsonl` dan `State\health-latest.json` tiap 5 menit. LogRotate mengarsip berkas yang terakhir ditulis sebelum hari ini (UTC) atau > 20 MiB.

| Kapan | Bukti | Lulus bila |
|---|---|---|
| R+1 dan R+6 menit | 2 catatan JSONL berurutan, `health-latest.json`, `Get-ScheduledTaskInfo` (LastTaskResult 0), event Operational | Keduanya OK, **termasuk `clock`** |
| Sesudah reboot B22c (11:30Z) | Catatan pertama ≤ 10 menit sesudah boot | Repetisi bertahan lintas reboot |
| 21 Des 16:15Z (run 1) | Inventaris `Logs` sebelum/sesudah, LastTaskResult, event | Berkas health 21 Des masih "hari ini". Hasil yang diharapkan: eksekusi **tanpa perubahan**. Jangan diklaim sebagai uji kompresi |
| 22 Des 16:15Z (run 2) | Sama, plus arsip `health-20261221.jsonl.<utc>.zip` | Arsip terverifikasi (isi = ukuran asli), berkas asli terhapus, LastTaskResult 0 |
| ±16:30Z | Dry-run penuh, hak efektif, ruang C: | Exit 0, ≥ 42 GiB |

Rekam UTC, ID instans, mulai/akhir dan hasil tiap eksekusi sebelum tertimpa. Event hilang atau hasil menyimpang berarti penerimaan tertahan, tanpa memaksa run.

**Risiko yang dipantau sejak menit pertama:** apakah `w32tm /query /status` dapat dibaca akun `quantlab` S4U Limited belum pernah diuji. Jika catatan pertama memberi `clock` ≠ OK karena akses, STOP dan bawa ke IQA. Jangan mengubah ACL atau layanan. T-A menemukan masalah ini ±30 jam sebelum L8.

## 6. B22c dan opsi penghentian dini B22b

Ikuti runbook B22c dan paket P1–P6. **Usulan dasar: tidak menghentikan B22b lebih awal.** Tahap Salin menolak rentang < 24 jam (`BELUM_24_JAM`), jadi penghentian dini adalah penyimpangan prosedur. Opsinya diajukan ke IQA (Q5), bukan diasumsikan. Bila disetujui IQA dan owner sebelum ±04:00Z, B22c dapat mulai ±04:15Z dan selesai 22 Des ±04:15Z (11:15 WIB), sehingga jendela L8 maju ±5,5 jam. Syaratnya: B22b ditutup sebagai AUTO-FAIL dengan alasan yang sudah diketahui, salinan dan hash diambil tanpa mengubah berkas asli, jam reboot P4 baru (1–3 jam sesudah mulai), dan operator hadir saat verifikasi reboot.

## 7. Permintaan disposisi IQA

- **Q1 Alat.** `ef2d217` dipakai untuk provisioning, acceptance dan alat L8 (memuat #183/#189). B22c tetap `408757e`.
- **Q2 K2-tetap.** S04c/S15 pada K2 dengan alat main, L8 pada K2, K4/K5 lama tetap berlaku, O-8′ menggantikan O-8. Apakah ini syarat yang cukup untuk V0a/V0b?
- **Q3 Waktu.** T-A (selama B22b yang sudah AUTO-FAIL) atau T-D. Apakah B22c dengan Health aktif dapat diterima? Usulan: dapat diterima, karena itu kondisi produksi. Risiko dua `w32tm /stripchart` bersamaan tiap 5 menit dicatat. Kegagalan karena hal ini adalah temuan, bukan alasan rerun.
- **Q4 Health selama L8.** Usulan: tetap aktif (representatif, bukan pola kontaminasi pemantau L8), dan jendela L8 menghindari LogRotate 16:15Z. Alternatif menonaktifkan sementara tidak disarankan karena mengubah keadaan V0a sesudah snapshot.
- **Q5 Penghentian dini B22b** (§6): setuju atau tolak.
- **Q6 Sesudah L8.** Apakah pilot memerlukan K2 baru (modul jam #179/#188 di runtime Health/collector)? Jika ya: K4 baru, S12/S13/S15 sesuai #191, V0–V2 ulang dengan CSV B22c yang sama, dan penerimaan Health/LogRotate ulang. **Tanpa L8 ulang**, karena jalur runtime identik (§2.3). Jika tidak: K2 tetap sampai pilot.
- **Q7 Snapshot.** Snapshot L8 adalah §4.2 (config produksi + CSV B22c). Snapshot P6 hanya untuk V1b.

## 8. Izin eksekusi owner yang diminta

| Butir | Isi | Waktu |
|---|---|---|
| E1 | Membuat worktree `wt-alat-ef2d217` (detached, ±19 MiB) | T-A |
| E2 | `-Apply -Only S04` (S04c, hak batch hanya untuk SID `quantlab`) | T-A |
| E3 | Mengaktifkan log Microsoft-Windows-TaskScheduler/Operational | T-A |
| E4 | `-Apply -Only S15` (empat tugas: Health/LogRotate aktif, Collector/MT5Terminal nonaktif) | T-A |
| E5 | Snapshot acceptance §4.2 | 22 Des |
| E6 | Tutup B22c sesudah disposisi | 22 Des |
| E7 | Jendela L8: firewall O-5, IDE/agen/peramban ditutup, referensi review/EDR. Owner menjalankan §5 | 22 Des |
| E8 | Rollback §9 bila ada tahap gagal | bila perlu |

P1–P6 (B22b/B22c) sudah disetujui dan tidak diminta ulang.

## 9. Rollback (lebih sederhana karena pointer tidak berubah)

Tidak ada R2, karena `current.json` dan config tetap K2. Sebelum pemulihan, simpan kondisi gagal, history, hak dan XML. **R1:** hentikan dan nonaktifkan tugas terdampak (disable tidak menghentikan instans yang sedang jalan). Dengan izin eksplisit, lepas registrasi hanya untuk tugas yang terbukti dibuat di jendela ini, sesudah ekspor XML. **R3 terarah:** hanya jika SID tidak ada sebelumnya dan ditambahkan di jendela ini, hapus SID itu saja dari SeBatchLogonRight. Jangan mengimpor policy penuh. Kembalikan log Operational ke keadaan `tsop-sebelum.txt`. Akhiri dengan dry-run (exit 10 = kembali ke baseline empat tugas absen) dan pertahankan HALT, bukti dan worktree.

## 10. Yang tidak berubah

Feature freeze v2.13. K2 `44b41c8`. Ambang 150 ms, idle 0/30, kontrol `060ab84` ≥ 1/10 gagal berselang-seling, L1/L2 gagal aman, nol worker yatim, suite penuh, satu run tanpa rerun demi hijau. Tanpa resync manual. Bukti asli B22b/B22c tidak diubah. VPS-SEC-01 tetap terbuka (ditunda owner). Pilot, historical backtest dan trading tetap NO-GO. Master Log tidak diubah di PR ini. v2.16 tetap untuk hasil formal B22b dan mulai B22c.
