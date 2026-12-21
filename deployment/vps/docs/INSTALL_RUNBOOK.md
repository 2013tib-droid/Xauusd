# Runbook instalasi Windows VPS QuantLab

Dipakai **sesudah** owner menyetujui sewa VPS secara tertulis (penyedia, region, kelas spesifikasi,
anggaran). Paket C tidak memberi izin itu. Setiap langkah punya keluaran yang diharapkan; bila keluaran
berbeda, berhenti dan catat. Jangan "coba saja" (aturan runbook native yang sama).

Tidak ada langkah di sini yang menjalankan pilot, trading, backtest historis, transfer data nyata atau
upload nyata. Collector baru boleh jalan sesudah §9 dan mandat tertulis tersendiri.

## 0. Keputusan owner sebelum menyewa

| Keputusan | Pilihan | Rujukan |
|---|---|---|
| Arsitektur | Windows VPS tunggal (disarankan) / hybrid / Linux | laporan §3 |
| Kelas | Minimum 4 vCPU non-burstable, 8 GB, disk sesuai §1; Ideal 6–8 vCPU, 16 GB, 250–300 GB | laporan §2 |
| Region | diukur dari VPS kandidat (ping MT5), bukan dari laptop | v1.75 §7 |
| Anggaran bulanan | USD dan IDR | laporan §4 |
| Model sesi | ManualLogon (default) atau AutoLogon | §8.2 |
| `client.oauth.json` | unduh ulang di VPS / klien Desktop baru khusus VPS / tanpa Drive | [OAUTH_RESTORE.md](OAUTH_RESTORE.md) §1 |
| SHA kandidat | SHA40 yang dipatok | log v1.79 (OWN-20261215-01) |

## 1. Membuat instans di penyedia

1. Image **Windows Server 2022 Datacenter** atau **2025 Datacenter**, x64 Desktop Experience, bahasa Inggris (nama grup dan keluaran W32Time/powercfg), lisensi termasuk (atau BYOL bila
   owner memiliki lisensi yang sah).
2. Tipe instans **non-burstable** (bukan t3/t4g/B-series/"shared CPU"). Kredit CPU yang habis menghasilkan
   pola kontensi yang sama dengan laptop (DC-IQA-01 gagal 10/10 saat CPU penuh, v1.49).
3. Disk: sistem **C: 80–100 GB** SSD; volume data **D: ≥ 100 GiB bebas** SSD (contoh 128 GiB) (Ideal 250–300 GB NVMe), NTFS.
   Host dengan satu disk tanpa D: (mis. Helipod) boleh memakai **profil volume tunggal**
   (`vps.config.volume-tunggal.example.psd1`, keputusan owner 19 Des 2026, log v2.02): data berupa folder di C:,
   C: bebas ≥ 42 GiB (turun dari 46 atas keputusan owner, log v2.05). Ambang itu hanya menjamin sekitar 8 hari pengumpulan pada laju perencanaan 1,1 GiB/hari
   (eviction mati), lalu collector berhenti sendiri di 20 GiB bebas.
4. Jaringan: IP publik statis bila tersedia. Firewall penyedia: **RDP 3389 hanya dari IP owner**; tidak
   ada port lain yang dibuka masuk. Keluar: HTTPS 443, NTP UDP 123, port server MT5.
5. Snapshot terjadwal volume sistem mingguan (Sabtu) sebagai titik rollback R4. Snapshot **bukan** backup
   independen data (B7).
6. Catat: penyedia, region, tipe, harga per jam/bulan, ID instans (di catatan owner, bukan di repo).

## 2. Login pertama (Administrator, RDP)

```powershell
# Patch penuh lalu reboot. Pasang update hanya di jendela perawatan (Sabtu, pasar tutup).
sconfig            # opsi 6: Download and install updates
# Zona waktu: UTC disarankan (log dan collector memakai UTC; menghindari kerancuan DST server broker).
tzutil /s "UTC"
# Catat baseline untuk bukti V0
Get-ComputerInfo | Select-Object OsName, OsVersion, OsBuildNumber, CsNumberOfLogicalProcessors, CsTotalPhysicalMemory
w32tm /query /status
```

Harapkan build 20348 (2022) atau 26100 (2025). Simpan keluaran ke `C:\QuantLab\evidence\` setelah §5.

## 3. Bootstrap berkas deployment

Pasang Git for Windows x64 ≥ 2.45 dari rilis resmi setelah membandingkan SHA-256 installer
dengan hash rilis. Buka ulang Windows PowerShell 5.1 x64 sebagai Administrator.

```powershell
$sha = Read-Host 'SHA40 yang sudah disetujui owner dan tersedia di main'
if ($sha -notmatch '^[0-9a-f]{40}$') { throw 'SHA40 diperlukan' }
$boot = 'C:\QuantLab\bootstrap'
git -c core.autocrlf=false clone --no-checkout https://github.com/2013tib-droid/Xauusd.git $boot
if ($LASTEXITCODE) { throw 'clone gagal' }
git -C $boot -c core.autocrlf=false checkout --detach $sha
if ($LASTEXITCODE -or (git -C $boot rev-parse HEAD) -ne $sha) { throw 'checkout gagal' }
```

Bila Git Credential Manager meminta login (repo privat), owner yang mengetik. Sesudah deploy selesai,
hapus kredensial GitHub dari Windows Credential Manager bila tidak diperlukan lagi.

## 4. Config

```powershell
New-Item -ItemType Directory -Force C:\QuantLab\config | Out-Null
Copy-Item C:\QuantLab\bootstrap\deployment\vps\config\vps.config.example.psd1 C:\QuantLab\config\vps.config.psd1
notepad C:\QuantLab\config\vps.config.psd1   # isi Candidate.Sha sama dengan $sha; sesuaikan Paths.Data bila bukan D:
```

Host tanpa volume data terpisah: salin `vps.config.volume-tunggal.example.psd1` sebagai gantinya, atau pada config
yang sudah ada ubah tepat empat nilai: `Paths.Data = 'C:\QuantLab\data'`, `Requirements.MinLogicalCpu = 2`,
`Requirements.MinDataFreeGiB = 42`, `Health.WarnDataFreeGiB = 35`. Bila folder data berada di volume sistem, S03
memeriksa ambang sistem (40) dan data (42; dulu 46, log v2.05) pada volume yang sama tanpa menjumlahkannya, dan S03b menolak ambang
alarm yang tidak masuk akal (WARN harus di bawah ambang data, CRIT di antara WARN dan titik henti collector).
Preflight L8 tetap menuntut C: ≥ 40 GiB, jadi jalankan V2/V3 sebelum collector mengisi C:.

Pertahankan Collector.Enabled dan Mt5.AutoStart pada $false. Jangan menulis password, email, token atau ID akun di config. Skrip menolak config berpola rahasia
(`CONFIG_REFUSED_SECRET_PATTERN`).

Config wajib memuat semua kunci template dari SHA yang sama. Deploy membandingkan config dengan
`deployment\vps\config\vps.config.example.psd1` di worktree skrip sebelum langkah pertama dan berhenti dengan
`CONFIG_MISSING_KEYS <kunci>` bila ada yang hilang (VPS-CFG-01: config dari template lama tanpa blok `Node`
dulu baru gagal di S10b dengan `Cannot bind argument to parameter 'Path'`). Perbaikannya: salin blok yang disebut
dari template, nilai lain tidak berubah. Kunci tambahan di config dibiarkan. Hanya kunci yang dicek, bukan nilai.

## 5. Deploy: dry-run, terapkan, ulangi dry-run

```powershell
$cfg = 'C:\QuantLab\config\vps.config.psd1'
$d = 'C:\QuantLab\bootstrap\deployment\vps\scripts\Deploy-QuantLabVps.ps1'
powershell -NoProfile -ExecutionPolicy Bypass -File $d -ConfigPath $cfg -PlanOut C:\QuantLab\plan-1.txt
```

Pada mesin baru S14 akan gagal sampai MT5 dipasang. Hentikan jika ada kegagalan lain.
Tinjau rencana dahulu. Setelah persetujuan owner, terapkan S01–S13 dari Administrator.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File $d -ConfigPath $cfg -Apply -Only S01,S02,S03,S04,S05,S06,S07,S08,S09,S10,S11,S12,S13
if ($LASTEXITCODE) { throw 'Periksa kegagalan provisioning sebelum lanjut' }
```

| Langkah | Isi | Jenis |
|---|---|---|
| S01–S03 | OS Server x64 build terdaftar; ≥ 2 CPU logis (kelayakan CPU diputuskan L8/V3 di host itu, keputusan owner 19 Des 2026), ≥ 7,5 GiB; C: ≥ 40 GiB bebas, data ≥ 100 GiB NTFS (profil volume tunggal: folder data di C:, C: ≥ 42 GiB, ambang tidak dijumlahkan) | gate |
| S03b | hanya profil volume tunggal: WARN data < ambang data, CRIT data di antara WARN dan titik henti collector, titik henti ≥ CRIT sistem | gate |
| S04 / S04b | user lokal `quantlab` (password diketik owner) di Remote Desktop Users; **bukan** Administrators | ubah / gate |
| S04c | `quantlab` punya hak *Log on as a batch job* (`SeBatchLogonRight`) untuk tugas S4U di S15. Hanya hak itu yang ditulis lewat `secedit`; SID lama dipertahankan, grup tidak diubah (DEPLOY-S15-01). S15 `-Apply` menolak sebelum registrasi bila hak belum ada | ubah |
| S05 | folder `C:\QuantLab\*` dan `D:\QuantLabData` dengan ACL privat (tanpa pewarisan; quantlab, Administrators, SYSTEM) | ubah |
| S06 | standby AC 0, hibernate off | ubah |
| S07 / S07b | W32Time Automatic (bukan Delayed), Type NTP, `time.windows.com,0x9 pool.ntp.org,0x9`, poll 900 dtk | ubah |
| S07c | penyetelan backoff CLK-BOOT-01, **hanya** bila `Time.ApplyBootTuning = $true` (keputusan owner) | ubah opsional |
| S08 | Windows Update: unduh otomatis, pasang manual, tanpa reboot otomatis saat user login | ubah |
| S09 / S09b | RDP NLA aktif; tidak ada aturan firewall inbound untuk dashboard 3000/8000 | ubah / gate |
| S10 | Python 3.12.10 x64 dari paket NuGet PSF, SHA-256 terverifikasi, ke `C:\QuantLab\python\3.12.10` | ubah |
| S10b | Node.js 22.24.0 portabel dari zip resmi nodejs.org, SHA-256 terverifikasi, ke `C:\QuantLab\node\22.24.0`; hanya untuk build `web/quantlab/dist` di suite penuh V3 | ubah |
| S11 | Git ≥ 2.45 (pasang otomatis hanya bila installer + SHA-256 diisi di config) | gate / ubah |
| S12 | clone bare `core.autocrlf=false` (WIN-PIN-01) + worktree terlepas `C:\QuantLab\wt\<sha12>` | ubah |
| S13 / S13b | venv `C:\QuantLab\venv\<sha12>` dari lock ber-hash, `pip check`, `pip freeze` ke Evidence; `State\current.json` | ubah |
| S14 | `terminal64.exe` ada di `Mt5.InstallDir` dan bertanda tangan valid MetaQuotes | gate (sesudah §6) |
| S15 | tugas `\QuantLab\Health`, `LogRotate` (aktif); `Collector`, `MT5Terminal` (nonaktif sampai diizinkan) | ubah |

Sebelum S13, kandidat wajib memuat perbaikan MIG-E-01 (Paket 7A), hasil CI lock Windows dan review independen yang diterima. Jangan memasang paket tambahan secara manual; bila lock atau uji gagal, hentikan S13.

Exit 10 pada dry-run berarti ada perubahan terencana, 1 berarti gagal. Saat penerapan,
periksa langkah pertama yang gagal sebelum melanjutkan. Perubahan sebelumnya tidak dibatalkan otomatis.
Lihat [rollback](ROLLBACK_DECOMMISSION.md). Pertahankan bootstrap sampai verifikasi akhir.

## 6. MT5 (owner, interaktif, login sebagai `quantlab`)

**Periksa sesi RDP.** Jalankan `whoami` di PowerShell pada VPS. Jika hasilnya `NAMA-VPS\administrator`,
tutup jendela RDP dengan **X** lalu pilih **Disconnect**. **Jangan pilih Sign out** karena seri jam B22
berjalan di sesi Administrator. Dari komputer owner, buka kembali Remote Desktop Connection (`mstsc`)
ke VPS yang sama, pilih **More choices → Use a different account**, lalu masuk sebagai `.\quantlab`.
Jalankan `whoami` lagi dan pastikan hasilnya `NAMA-VPS\quantlab` (sesuai nama mesin).

1. Unduh installer MT5 dari situs broker. Sebelum menjalankannya, periksa berkas yang diunduh
   (sesuaikan nama dan lokasi bila berbeda).

   ```powershell
   Get-AuthenticodeSignature -LiteralPath "$env:USERPROFILE\Downloads\mt5setup.exe" |
       Select-Object Status, @{Name='Subjek'; Expression={$_.SignerCertificate.Subject}}
   ```

   Lanjut hanya jika `Status` adalah `Valid` dan subjek sertifikat menunjukkan MetaQuotes.

2. Jalankan installer. Jika tersedia pilihan folder, pilih `Mt5.InstallDir` (`C:\QuantLab\mt5`).
   Jika installer XM langsung memasang ke `C:\Program Files\MetaTrader 5` seperti pada
   [Helipod, 19 Desember 2026 (v2.07)](../../../reports/fase6_20261219/LAPORAN_APPLY_REBOOT_MT5_20261219.md), tutup MT5 bila terbuka otomatis,
   lalu salin seluruh folder ke `Mt5.InstallDir`.

   ```powershell
   robocopy 'C:\Program Files\MetaTrader 5' 'C:\QuantLab\mt5' /E
   if ($LASTEXITCODE -ge 8) { throw 'Penyalinan MT5 gagal' }
   ```

   Untuk kedua cara instalasi, periksa ulang tanda tangan terminal di folder tujuan.

   ```powershell
   Get-AuthenticodeSignature -LiteralPath 'C:\QuantLab\mt5\terminal64.exe' |
       Select-Object Status, @{Name='Subjek'; Expression={$_.SignerCertificate.Subject}}
   ```

   **Berhenti** jika status bukan `Valid` atau penanda tangan bukan MetaQuotes. Jika keduanya sesuai,
   jalankan terminal dari folder tujuan sebagai `quantlab`.

   ```powershell
   & 'C:\QuantLab\mt5\terminal64.exe' /portable
   ```

   Pastikan terminal terbuka dan **File → Open Data Folder** mengarah ke `C:\QuantLab\mt5`.
   Hanya setelah pemeriksaan ini berhasil, uninstall instalasi XM di `C:\Program Files\MetaTrader 5`
   bila ada. Jika tidak ada entri uninstall atau masih ada sisa berkas, pastikan folder itu hanya berisi
   salinan lama sebelum menghapusnya. Jangan hapus `Mt5.InstallDir`.

3. Login **akun demo** (`XMGlobal-MT5 2`) diketik owner. Investor password bila tersedia. Keputusan
   "simpan password" ada pada owner dan berlaku hanya di profil terminal.
4. Tools → Options → Expert Advisors: **Algo Trading OFF**, centang **Disable automatic trading via external
   Python API**. Market Watch: simbol `GOLD` terlihat.
5. Catat build terminal (Help → About) ke bukti. Build tidak bisa dipatok karena terminal memperbarui diri.
6. Tutup MT5 di semua sesi sebelum V2. Probe V7 memerlukan izin terpisah.
7. Putuskan koneksi RDP, sambungkan kembali ke sesi Administrator dan cek `whoami`.
   Verifikasi S14 dan rencana S15 dengan skrip dari worktree kandidat.

```powershell
$cfg = 'C:\QuantLab\config\vps.config.psd1'
$c = Import-PowerShellDataFile -LiteralPath $cfg
$s = Join-Path $c.Paths.Worktrees ($c.Candidate.Sha.Substring(0,12) + '\deployment\vps\scripts')
$d = Join-Path $s 'Deploy-QuantLabVps.ps1'
powershell -NoProfile -ExecutionPolicy Bypass -File $d -ConfigPath $cfg
```

Lanjut hanya bila S01–S14 sesuai dan hanya S15 direncanakan. Bila sudah exit 0, lewati penerapan.

Untuk setiap Health/LogRotate yang perlu didaftarkan, owner mengetik sandi akun lokal layanan
di prompt aman pada konsol VPS tepercaya. Administrator mendaftarkan S4U lintas akun
([Microsoft](https://learn.microsoft.com/en-us/windows/win32/taskschd/security-contexts-for-running-tasks)).
Sandi hanya untuk registrasi, diproses sementara sebagai teks oleh COM. Jangan masukkan ke chat,
argumen, config atau log. Tanpa owner, tunda Apply. Bila gagal, STOP dan periksa inventaris
parsial sebelum keputusan berikutnya. Verifikasi XML kedua tugas memakai akun yang benar,
S4U dan LeastPrivilege. Dry-run tidak meminta sandi.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File $d -ConfigPath $cfg -Apply
if ($LASTEXITCODE) { throw 'Deploy gagal' }
powershell -NoProfile -ExecutionPolicy Bypass -File $d -ConfigPath $cfg
if ($LASTEXITCODE) { throw 'V0a belum siap' }
```

Sesudah dua interval Health, periksa kesegaran State\health-latest.json dan temuan §8.1.
Pastikan tugas Health dan LogRotate aktif, Collector dan MT5Terminal nonaktif.

## 7. Jam (V1, B22)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$s\Measure-QuantLabClock.ps1" -ConfigPath $cfg -Hours 26 -IntervalSeconds 300
```

Seri ≥ 24 jam, termasuk **satu reboot terjadwal** di tengahnya (jalankan ulang skrip sesudah reboot, CSV
di-append). Jangan `w32tm /resync` manual selama seri; yang diuji adalah sinkron otomatis sesudah boot
(CLK-BOOT-01). Bila VMICTimeProvider aktif (S07 INFO) dan offset tidak stabil, catat dan minta keputusan owner.

Setelah reboot, definisikan ulang $cfg, $c dan $s seperti §6. Simpan seri asli. Untuk pengukuran
baru arsipkan CSV lama secara terpisah. Sampel tanpa offset atau tidak sinkron menggagalkan V1b. Jadwalkan reboot dan lanjutkan pengukuran segera; gap > 600 detik (termasuk reboot) menahan AUTO-PASS untuk disposisi IQA. Jangan menutup gap dengan sampel buatan atau mengulang sampai hijau. Skrip mengambil sampel akhir setelah durasi monotonic tercapai; timestamp jam tetap bukti yang diperiksa.
Saat seri selesai, tutup MT5 dan IDE, pastikan QUANTLAB_VPS_FACTS tidak diset, lalu jalankan
bagian otomatis [checklist](ACCEPTANCE_CHECKLIST.md) dari Administrator.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$s\Test-QuantLabVpsAcceptance.ps1" -ConfigPath $cfg
```

Simpan folder Evidence\vps-acceptance-* beserta SHA256SUMS. Exit 0 hanya mencakup V0a/b,
V1a/b dan V2. Berhenti di sini. V0c dan V3–V8 perlu bukti dan izin sesuai checklist.
Untuk V6 gunakan hash manifest dari kanal terpisah tanpa -AllowExtra sesuai [prosedur restore](OAUTH_RESTORE.md).
Jangan aktifkan collector sebagai bagian dari provisioning.

## 8. Operasi harian

### 8.1 Monitoring

`State\health-latest.json` dan `Logs\health\health-<tanggal>.jsonl` (tiap 5 menit). Tindakan:

| Temuan | Arti | Tindakan owner |
|---|---|---|
| `disk_data` WARN/CRIT | < 60 / < 25 GiB atau proyeksi penuh < 14 hari | hentikan capture baru, pindahkan journal tertutup sesuai prosedur §10, jangan hapus bukti |
| `disk_system` CRIT | C: < 20 GiB | bersihkan `C:\QuantLab\downloads`, cache pip; jangan hapus Evidence |
| `clock` CRIT/WARN | tidak sinkron / offset > 0,1 dtk | jangan mulai collector; periksa `w32tm /query /status`, UDP 123 |
| `halt_latch` CRIT | latch HALT aktif | investigasi penyebab (fault jam/journal); hapus latch hanya dengan catatan tertulis |
| `collector` CRIT | diharapkan jalan tetapi mati | baca `Logs\collector\wrapper.jsonl` dan `.err.log`; jangan relaunch sebelum penyebab diketahui |
| `terminal` CRIT | terminal MT5 mati | buka terminal; periksa koneksi; collector akan menolak tanpa terminal |
| `reboot_pending` WARN | update menunggu reboot | jadwalkan di jendela Sabtu lalu §8.2 |

Health hanya menulis log. Ia tidak pernah memulai, menghentikan atau memperbaiki apa pun. Notifikasi ke
luar mesin (email/Telegram) **tidak** disertakan karena butuh kredensial; bila owner menginginkannya,
itu keputusan dan pekerjaan terpisah.

### 8.2 Reboot dan pemulihan

1. Sebelum reboot terencana: `Stop-QuantLabServices.ps1 -ConfigPath $cfg -Apply` (collector berhenti rapi).
2. Reboot. **ManualLogon:** owner RDP sebagai `quantlab`, lalu *disconnect* (tutup jendela RDP), **jangan
   sign out** — MT5 dan collector butuh sesi interaktif yang hidup. **AutoLogon:** dikonfigurasi owner
   sendiri (mis. Sysinternals Autologon menyimpan password terenkripsi LSA); skrip tidak mengaturnya.
3. Tugas `Collector` (bila aktif) mulai 2 menit sesudah logon. Ia menunggu jam sinkron sampai
   `Collector.ClockWaitMinutes`, lalu menolak bila belum. Bila mandat tidak mengizinkan restart sesudah
   reboot, keputusan `REBOOT_REQUIRES_MANDATE_RENEWAL` dicatat dan collector tidak jalan (V8).
4. Periksa `health-latest.json` sesudah 10 menit.

### 8.3 Windows Update

Unduh otomatis, pasang manual Sabtu. Urutan: stop layanan (§8.2.1) → pasang → reboot → §8.2 → dry-run
Deploy harus tetap exit 0 → catat build OS baru di bukti.

## 9. Mengaktifkan collector (hanya dengan mandat)

Prasyarat: V0–V2 AUTO-PASS dan butir MANUAL yang dipersyaratkan mandat sudah diterima. Mandat ditulis
owner sendiri ke `C:\QuantLab\state\mandat-collector.json`:

```json
{
  "mandat_id": "OWN-2026MMDD-NN",
  "sha": "<sha40 = Candidate.Sha>",
  "berlaku_mulai_utc": "2026-12-20T00:00:00Z",
  "berlaku_sampai_utc": "2026-12-20T02:00:00Z",
  "symbol": "GOLD",
  "environment": "DEMO LIVE",
  "restart_sesudah_reboot": false
}
```

Lalu `Collector.Enabled = $true` di config dan `Deploy-QuantLabVps.ps1 -Apply -Only S15`. Coba dulu
`Start-QuantLabCollector.ps1 -ConfigPath $cfg` tanpa `-Apply`: harus mencetak `WOULD_START` dan perintah
lengkap. Untuk pilot 2 jam ikuti `docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md` — mandat pilot terpisah.

Latch `State\HALT` dipasang otomatis bila journal berstatus `clock_trust UNTRUSTED`. Menghapusnya hanya
sesudah investigasi tertulis (isi `cleared_by` di catatan owner, lalu hapus berkas).

## 10. Kapasitas penyimpanan

| Komponen | Ukuran | Sumber |
|---|---|---|
| Windows Server + update | 25–35 GB di C: | estimasi |
| Python + venv + worktree per SHA | ±3 GB per SHA (laptop 2,9 GB) | diukur v1.75 |
| MT5 instalasi + data dir | 0,3 + 2,3–2,8 GB | diukur v1.75 |
| Staging collector + Drive | 21,1 + 2,42·d GiB → 93,7 GiB (30 hari), 238,9 GiB (90 hari) | model Paket 3/7 |
| Journal capture | dibatasi `JournalBudgetMiB` (60 GiB default); collector berhenti sendiri | config |
| Data historis (riset) | ≤ 60 GB | v1.75 §4 |

`MinFreeMiB` collector (20 GiB) ≥ cadangan Windows di `storage.py` (20 GB). Replay butuh ruang terpisah
≥ dua kali ukuran journal (dokumen 05C). Jangan menjalankan replay di volume yang sama saat capture aktif.

## 11. Batas sumber daya

- Satu instans per tugas (`MultipleInstances IgnoreNew`); collector dan terminal tanpa batas waktu; tugas
  pendek dibatasi 15 menit.
- Collector: anggaran journal dan ruang bebas minimum ditegakkan collector sendiri; worker MT5 sudah berada
  dalam Job Object kill-on-close (perilaku native NOT VERIFIED, dokumen 05C).
- Memori collector dipantau (`MaxCollectorMemoryMiB` 1.536). Pelampauan = WARN, bukan kill otomatis:
  membunuh collector di tengah batch lebih berisiko daripada memperingatkan.
- Restart Task Scheduler maksimal 3× per 5 menit, dan pembungkus menolak (exit 0) bila gate tidak terpenuhi.
- Agen/IDE (Claude Code, VS Code) **tidak** dijalankan di VPS saat uji L8 (PF-02).
