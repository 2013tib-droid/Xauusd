# XAUUSD — Paket C: VPS Deployment Readiness (16 Desember 2026)

Peran: Infrastructure and Deployment Engineer (Claude Cloud). Branch `delivery/20261216-c-vps`, basis main
`963f084` (#115). PR terbuka saat mulai: #116 (`claude/native-delivery-20261215`, log v1.79, memuat `e475301`).
Paket ini tidak menyentuh kode realtime, Drive, engine riset, Master Log atau `web/progres.html`.

**Tidak dilakukan:** pembelian/sewa/aktivasi VPS, login broker, transfer data nyata, upload nyata, pilot,
trading, backtest historis. Semua pengujian sintetis (simulasi fakta sistem + dry-run) di container Linux
dengan PowerShell 7.7.1.

## 1. Ringkasan

- **Siap untuk provisioning, belum siap untuk operasi.** Folder [`deployment/vps/`](../deployment/vps/) berisi
  config tanpa kredensial, lock dependensi ber-hash, 11 skrip PowerShell (dry-run default, idempotent),
  runbook instalasi, prosedur OAuth/restore, checklist penerimaan V0–V8, dan prosedur rollback/decommission.
  Setelah owner menyewa VPS, instalasi bisa berjalan tanpa merancang ulang sistem.
- **Rekomendasi arsitektur: satu Windows Server VPS non-burstable** untuk MT5 + collector + uji L8.
  Linux dengan MT5 di Wine **tidak setara** dengan native Windows dan tidak bisa memakai bukti kualifikasi
  yang ada. Hybrid hanya berguna bila ada beban riset berat; ia menambah biaya, tidak menggantikan Windows.
- **Biaya terverifikasi (AWS Singapura, harga publik 16 Des 2026):** kelas Minimum ±**USD 300/bulan**
  on-demand (±Rp 5,53 juta), ±USD 252 dengan komitmen 1 tahun; kelas Ideal ±USD 595 (±Rp 10,96 juta).
  Untuk akun < USD 1.000, biaya Minimum setara ±30% modal **per bulan**. Fakta ini harus ikut ditimbang
  owner; VPS tidak mengubah kelayakan lot minimum (§3.2 TRADING_PLAN, USD 100 = 12/12 TOLAK_MIN_LOT).
- **Tidak ada blocker yang tertutup.** L8/B20 FAIL (3/30 di laptop 15 Des), B22 FAIL (offset), B8/B13
  PIA, B4 PIA, B7/C1-25 NOT ESTABLISHED, B17 OPEN. Hasil VPS kelak adalah kelas bukti tersendiri.
- **Uji:** 65/65 lulus (`python3 -m pytest deployment/vps/tests -q`). Perilaku native Windows Server
  (Task Scheduler, ACL, W32Time, Ctrl+C lintas konsol, DPAPI) **NOT VERIFIED** sampai V0–V8 dijalankan.
- **Delapan dependensi** ke modul milik Paket B/D dilaporkan, tidak diimplementasikan (§9).

## 2. Sumber yang dipakai (tidak diulang)

| Sumber | Yang diambil | Status di paket ini |
|---|---|---|
| [v1.74 VPS transition](XAUUSD_NATIVE_ACCELERATION_VPS_TRANSITION_20261214.md) §8 | inventaris dependensi, komponen tak portabel, provisioning, spesifikasi, protokol V0–V6 | diimplementasikan; V0–V6 menjadi V0–V8 |
| [v1.75 Round 2](XAUUSD_NATIVE_ROUND2_20261214.md) §6–§8 | benchmark MT5 (±60–70 MB private, 0,2–1% CPU, puncak WS 224 MB), revisi spesifikasi, evaluasi OAuth VPS, `l8_tanpa_agen.ps1` | dipakai apa adanya; benchmark tidak diulang |
| `e475301` / #116 (v1.79) | L8 FAIL 3/30; B22 FAIL; CLK-BOOT-01; WIN-PIN-01; L8-WRAP-01; Drive A/B/C lulus native (PIA) | dasar gate V1/V3/V5, mitigasi WIN-PIN-01 di deploy |
| [`docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md`](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md), `tools/owner/preflight_native.ps1` | kriteria L8, gate preflight | dipanggil tanpa perubahan (V2/V3) |
| [`docs/PHASE_05C_WINDOWS_DEPLOYMENT.md`](../docs/PHASE_05C_WINDOWS_DEPLOYMENT.md) | CLI collector `tick_capture mt5-batch`, latch jam, batas ruang, Job Object | dibungkus, bukan ditulis ulang |
| [Runbook OAuth owner](XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md), `drive_diagnostic.py`, `drive_reliability.py` | store DPAPI, `authorize`/`reauthorize`/`restore` | dirujuk; tidak ada klien Drive baru |

## 3. Kebutuhan minimum dan rekomendasi

"Diukur" = dari bukti laptop di atas. "Estimasi" = turunan.

| Aspek | Minimum | Rekomendasi | Dasar |
|---|---|---|---|
| CPU | 4 vCPU **non-burstable** (bukan t3/B-series/shared) | 6–8 vCPU non-burstable | DC-IQA-01 sensitif kontensi (10/10 gagal CPU penuh, v1.49; 3/30 idle-dengan-browser, v1.79). vCPU cloud = hyperthread: 4 vCPU ≈ 2 core fisik (estimasi risiko) |
| RAM | 8 GB | 16 GB | Windows Server ±2,5–3,5 GB (estimasi), MT5 ≤ 0,25 GB (diukur), gate preflight RAM bebas ≥ 2 GiB, transformasi tick puncak 1,5 GiB RSS (diukur) |
| Storage | C: 80 GB + D: 100 GB SSD (NTFS) | C: 100 GB + D: 250 GB NVMe/SSD | gate C: ≥ 40 GiB; model staging 21,1 + 2,42·d GiB (93,7 GiB/30 hari, 238,9/90 hari); data historis ≤ 60 GB |
| Windows | Server 2022 (build 20348) atau 2025 (26100) Datacenter x64, PowerShell 5.1 bawaan | sama; lisensi termasuk di tagihan | ENV-PWSH-01 lulus pada PS 5.1 tanpa pwsh (v1.79) |
| Konektivitas MT5 | egress ke server broker; ping diukur **dari VPS kandidat** | region dengan ping terendah ke access server (laptop: 191 ms via SG) | lokasi server XM tidak diketahui |
| NTP | UDP 123 keluar; W32Time Automatic (bukan Delayed), NTP eksplisit, poll 900 dtk | + keputusan owner atas backoff (CLK-BOOT-01) | B22 target \|offset\| < 0,1 dtk |
| Drive | HTTPS 443 tanpa proxy TLS; grant **baru** per VPS (store DPAPI user `quantlab`) | klien OAuth Desktop khusus VPS | DPAPI terikat user+mesin |
| Python | CPython 3.12.10 AMD64, venv dari lock ber-hash, `pip check` bersih | sama | sama dengan CI Windows dan gate preflight |
| Sesi | user lokal non-admin, sesi interaktif hidup (RDP disconnect, bukan logoff) | ManualLogon (default) | MT5 GUI + IPC Python butuh sesi desktop yang sama |

## 4. Perbandingan arsitektur

| Kriteria | Windows VPS | Linux VPS (MT5 di Wine) | Hybrid (Windows + Linux) |
|---|---|---|---|
| MT5 + paket `MetaTrader5` | native, didukung MetaQuotes | tidak resmi; Python Windows harus ikut berjalan di Wine | Windows |
| Bukti kualifikasi yang ada (L8, ENV-PWSH-01, OA-NAT-03, preflight) | berlaku sebagai kelas "VPS-native" setelah V0–V8 | **tidak berlaku**: Job Object, `perf_counter_ns`/QPC, W32Time, DPAPI (`oauth_windows.py`), pywin32 semuanya teremulasi; butuh kualifikasi ulang dari nol | Windows: berlaku; Linux: hanya untuk riset/verifikasi |
| Jam | W32Time, gate preflight bisa dipakai | `preflight_native.ps1` tidak bisa dipakai; jam Wine = jam host | — |
| Kompleksitas operasi | satu host | satu host + lapisan emulasi | dua host, dua set kredensial, dua patching |
| Biaya (AWS SG, kelas Minimum, on-demand) | ±USD 300 | ±USD 166 (lebih murah ±USD 134, = lisensi Windows) | ±USD 385 |
| Verdict | **Disarankan** | Tidak disarankan untuk collector/MT5. Wine ≠ native | Hanya bila riset berat perlu dipisah; tidak mengurangi kebutuhan Windows |

Catatan Linux: host Linux tetap berguna sebagai **tujuan verifikasi restore** (manifest kompatibel
`sha256sum -c`) dan untuk N-C10 (tes low-storage di filesystem Linux), tanpa MT5.

## 5. Estimasi biaya bulanan (USD dan IDR)

### 5.1 Harga terverifikasi

Diambil 16 Des 2026 dari AWS Price List API publik (`pricing.us-east-1.amazonaws.com`, offer EC2
ap-southeast-1 berlaku 2026-12-01, VPC 20261214171413, S3 terkini). Singapura (ap-southeast-1) dan Jakarta
(ap-southeast-3) memberi harga sama untuk tipe yang dibandingkan. 1 bulan = 730 jam.

| Item | Harga | USD/bulan |
|---|---|---|
| c6i.xlarge (4 vCPU, 8 GiB) Windows, lisensi termasuk, on-demand | 0,380 /jam | 277,40 |
| c6i.xlarge Windows, Reserved 1 tahun standard, no upfront | 0,31409 /jam | 229,29 |
| c6i.xlarge Linux on-demand (komponen lisensi Windows = 0,184 /jam = 134,32/bulan) | 0,196 /jam | 143,08 |
| c6i.2xlarge (8 vCPU, 16 GiB) Windows on-demand / RI 1 thn | 0,760 / 0,62819 /jam | 554,80 / 458,58 |
| m6i.xlarge (4 vCPU, 16 GiB) Windows on-demand | 0,424 /jam | 309,52 |
| c6i.large (2 vCPU, 4 GiB) Linux on-demand (host kedua hybrid) | 0,098 /jam | 71,54 |
| EBS gp3 | 0,096 /GB-bulan | — |
| Snapshot EBS | 0,05 /GB-bulan | — |
| IPv4 publik | 0,005 /jam | 3,65 |
| S3 Standard (jalur backup independen B7, 50 TB pertama) | 0,025 /GB-bulan | — |

### 5.2 Total per skenario

Kurs **Rp 18.417/USD** = JISDOR 4 Des 2026 menurut berita yang mengutip BI (JournalArta); **belum
dicek di halaman resmi BI**, jadi kolom IDR adalah estimasi. Rentang ±3% untuk gerak kurs.

| Skenario | Komponen | USD/bulan | IDR/bulan (±3%) |
|---|---|---|---|
| **Minimum, on-demand** | c6i.xlarge Win + gp3 180 GB + snapshot ±40 GB* + IPv4 | **300,33** | Rp 5,53 juta (5,37–5,70) |
| Minimum, RI 1 tahun | sama, RI no upfront (komitmen 12 bulan) | 252,22 | Rp 4,65 juta (4,51–4,78) |
| **Ideal, on-demand** | c6i.2xlarge Win + gp3 350 GB + snapshot ±60 GB* + IPv4 | **595,05** | Rp 10,96 juta (10,63–11,29) |
| Ideal, RI 1 tahun | sama, RI | 498,83 | Rp 9,19 juta (8,91–9,46) |
| Linux saja (tidak disarankan) | c6i.xlarge Linux + gp3 180 GB + snapshot* + IPv4 | 166,01 | Rp 3,06 juta |
| Hybrid | Minimum Windows + c6i.large Linux + gp3 100 GB + IPv4 kedua | 385,12 | Rp 7,09 juta |
| Tambahan B7 (opsional) | S3 Standard 100 GB, tanpa request/egress | 2,50 | Rp 46 ribu |

\* Ukuran snapshot inkremental adalah **estimasi**. Juga estimasi/belum diverifikasi: egress internet
(upload Drive ±1,1 GiB/hari ≈ 33 GB/bulan, diperkirakan masuk kuota gratis bulanan AWS — tidak dicek di
offer file), pajak (PPN) dan biaya kartu. Lisensi Windows sudah termasuk di tarif "Windows" (bukan BYOL).

### 5.3 Penyedia lain (belum terverifikasi)

Harga penyedia VPS murah tidak bisa diambil dari sumber resmi di sesi ini. Indikasi dari hasil pencarian:
Vultr menagih lisensi Windows terpisah (contoh di halaman Windows Core: paket 2 CPU/4 GB dasar USD 20 +
lisensi USD 32/bulan), dan paket "CPU dedicated" 4 vCPU tidak terkonfirmasi. Paket "forex VPS" murah
umumnya vCPU bersama, yang bertentangan dengan syarat non-burstable. Sebelum memilih penyedia non-AWS,
owner perlu harga tertulis untuk: vCPU dedicated, lisensi Windows, disk, snapshot, IP, egress.

## 6. Skrip deployment dan pin

| Sifat | Implementasi |
|---|---|
| Dry-run default | `-Apply` wajib untuk perubahan; dry-run keluar 10 bila ada rencana. Simulasi + `-Apply` ditolak |
| Idempotent | tiap langkah: periksa → ubah hanya yang belum sesuai → periksa ulang. Uji: host sesuai = 31 `[SESUAI]`, 0 rencana |
| Tanpa kredensial | config berpola rahasia/email ditolak (`CONFIG_REFUSED_SECRET_PATTERN`); password user via `Read-Host -AsSecureString`; tidak ada `ConvertTo-SecureString -AsPlainText` |
| Riwayat + rollback | `State\deploy-history.jsonl` mencatat nilai lama sebelum tiap perubahan sistem |
| Kompatibilitas | Windows PowerShell 5.1; tes AST menolak sintaks khusus PS 7 |

**Pin:**

| Komponen | Pin | Status |
|---|---|---|
| Python 3.12.10 x64 | paket NuGet `python` 3.12.10 (PSF), SHA-256 `0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8` | **terverifikasi**: dihitung dari unduhan; SHA-512 cocok dengan `packageHash` katalog NuGet; 14.515.433 byte |
| Paket Python | `pins/requirements-vps-win-py312.lock.txt`: 43 paket `==` + `--hash=sha256`, `pip install --require-hashes --no-deps --only-binary=:all:` | **terverifikasi** konsisten (`pip install --dry-run --no-index --require-hashes`, platform win_amd64) |
| Lock vs laptop | google-auth 2.63.5, cryptography 51.0.1, requests 2.34.2, MetaTrader5 5.0.6231, pywin32 311 sama dengan inventaris v1.74 §8.1 | sesuai |
| Git for Windows | ≥ 2.45; installer + SHA-256 diisi owner dari halaman rilis resmi | API GitHub repo git-for-windows tidak terjangkau dari sesi ini |
| MT5 | build **tidak bisa dipatok** (terminal memperbarui diri); diverifikasi tanda tangan MetaQuotes + build dicatat | batasan yang harus diterima |

Lock dibuat di Linux untuk platform Windows. Penanda `sys_platform == "win32"` tidak terevaluasi saat
resolusi, jadi `pywin32` dan `colorama` ditambahkan eksplisit. Instalasi nyata di VPS (S13) adalah
verifikasi pertama di Windows.

## 7. Layanan, pemulihan, monitoring, log, jam, batas sumber daya, kapasitas

| Komponen | Desain |
|---|---|
| Tugas terjadwal | `\QuantLab\Health` (5 menit, S4U tanpa password tersimpan), `LogRotate` (harian 00:15, S4U), `Collector` (saat logon `quantlab` +2 menit, Interactive, nonaktif default), `MT5Terminal` (saat logon, `/portable`, nonaktif default). Semua `IgnoreNew` |
| Kenapa bukan Windows Service | MT5 dan IPC paket `MetaTrader5` butuh desktop interaktif yang sama; layanan berjalan di Session 0 |
| Recovery sesudah reboot | collector hanya jalan bila: Enabled, tanpa HALT, worktree = current, **mandat tertulis berlaku untuk SHA itu**, reboot diizinkan mandat, terminal hidup, jam sinkron ≤ 0,1 dtk (menunggu ≤ 60 menit, CLK-BOOT-01), disk cukup, journal tidak UNTRUSTED. Penolakan keluar 0 sehingga restart Task Scheduler (maks 3×/5 menit) tidak melewati gate |
| Latch HALT | dipasang otomatis bila journal `clock_trust UNTRUSTED` (sebelum start atau sesudah collector gagal); hanya owner yang menghapus |
| Monitoring | disk sistem/data + proyeksi hari sampai penuh (24 jam), journal vs anggaran, jam, latch, collector diharapkan/hidup/memori/log basi, terminal, reboot tertunda. JSONL + `health-latest.json`; tidak ada aksi otomatis dan tidak ada notifikasi eksternal (butuh kredensial) |
| Log rotation | hanya `Logs`: > 20 MiB atau berkas kemarin → zip terverifikasi lalu hapus asli; retensi 30 hari / 20 arsip per nama; berkas terkunci dilewati; menolak bila `Logs` bertumpang tindih dengan Evidence/Data/State |
| Jam | W32Time Automatic (tidak delayed), NTP eksplisit, poll 900 dtk; backoff CLK-BOOT-01 hanya dengan keputusan owner; VMICTimeProvider dilaporkan, tidak diubah; seri ≥ 24 jam dengan `Measure-QuantLabClock.ps1` |
| Batas sumber daya | collector menegakkan `--min-free-mib 20480` dan `--journal-budget-mib 61440` sendiri; memori dipantau (WARN > 1,5 GiB, tanpa kill otomatis); tugas pendek dibatasi 15 menit; standby/hibernate off; Windows Update tanpa reboot otomatis |
| Kapasitas | gate deploy: C: ≥ 40 GiB, D: ≥ 100 GiB NTFS; health WARN < 60 GiB / proyeksi < 14 hari, CRIT < 25 GiB (D:) atau < 20 GiB (C:). Tabel di runbook §10 |

## 8. Pemakaian ulang

- **Collector:** `xauusd.realtime.market_data.tick_capture mt5-batch` dipanggil apa adanya; argumen dari config.
  Pembungkus hanya memutuskan boleh/tidak dan menulis log keputusan.
- **Drive:** `drive_diagnostic`/`drive_reliability` (authorize, inspect, restore, lane A/B/C) dipakai owner sesuai
  runbook yang ada. Tidak ada tugas upload terjadwal karena pipeline yang ada sengaja menuntut persetujuan
  per perintah dan hanya untuk fixture sintetis.
- **Preflight/L8:** `preflight_native.ps1`, `uji_l8_native.ps1`, `l8_tanpa_agen.ps1` tanpa perubahan.
- **Manifest:** format SHA256SUMS yang sama dengan folder bukti repo. Skrip manifest hanya verifikasi
  berkas; tidak menyentuh Drive.

## 9. Dependensi ke modul lain (dilaporkan, tidak diubah)

| ID | Modul / pemilik | Isi | Dampak bila tidak ditangani |
|---|---|---|---|
| DEP-C-01 | `tools/owner/preflight_native.ps1` (engineering + review) | gate charger membaca `PowerLineStatus`; di sebagian VM bisa `Unknown` | V2 gagal di VPS tanpa sebab nyata; gate tidak boleh dilewati |
| DEP-C-02 | `tick_capture` (Paket B, realtime) | tidak ada sinyal stop rapi selain SIGINT/SIGTERM; Stop memakai Ctrl+C lintas konsol (belum terverifikasi native) | bila Ctrl+C gagal, stop menjadi hard stop (aman untuk journal, tercatat sebagai penyimpangan) |
| DEP-C-03 | `scripts/low_storage/archive.py` (Paket B/D) | belum ada CLI produksi untuk mengarsipkan tick nyata ke Drive; yang ada hanya fixture sintetis | VPS bisa menangkap data tetapi pengarsipan ke Drive belum bisa dijadwalkan |
| DEP-C-04 | `tick_capture` (Paket B) | semua galat keluar dengan kode 1; fault jam tidak dibedakan | pembungkus harus membaca `clock_trust` di journal (sudah dilakukan, read-only) |
| DEP-C-05 | `.gitattributes` (WIN-PIN-01, engineering) | pin protokol riset gagal pada checkout CRLF | dimitigasi di deploy (`core.autocrlf=false`); perbaikan repo tetap perlu |
| DEP-C-06 | `preflight_native.ps1` (PF-01) | sampling CPU 5×0,8 dtk berderau | V2 bisa gagal sesaat; aturan "jangan ulang sampai lulus" tetap berlaku |
| DEP-C-07 | CI (`pages.yml` atau workflow baru) | lock VPS tidak dicek terhadap `requirements-*.txt` di CI; tes paket ini tidak dijalankan CI | lock bisa kedaluwarsa diam-diam bila requirements berubah |
| DEP-C-08 | probe MT5 read-only | hanya ada sebagai bukti di `reports/owner_evidence_20261214_native_vps/mt5/` | V7 memakai salinan dari folder bukti; sebaiknya dipindah ke `tools/owner/` dengan review |

## 10. OAuth, restore, acceptance, rollback

- **OAuth** ([`OAUTH_RESTORE.md`](../deployment/vps/docs/OAUTH_RESTORE.md)): token tidak dipindah; grant baru oleh
  owner di sesi RDP sebagai `quantlab`; `client.oauth.json` diunduh langsung di VPS atau klien khusus VPS;
  Testing = reauthorize mingguan; pencabutan saat decommission.
- **Restore lintas mesin:** manifest di mesin asal → hash manifest lewat kanal terpisah → verifikasi
  `Test-QuantLabManifest.ps1 -ExpectedManifestSha256` (menolak CRLF, path tidak aman, entri ganda, berkas
  asing). Rahasia dikecualikan dari manifest.
- **Acceptance** ([`ACCEPTANCE_CHECKLIST.md`](../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md)): V0–V2 otomatis;
  V3 L8/B20/DC-IQA-01, V4 B8/B13, V5 B4/OA-NAT-03, V6 B7/C1-25, V7 MT5 read-only, V8 pemulihan host manual.
  Kriteria sama dengan laptop, tanpa pelonggaran.
- **Rollback** ([`ROLLBACK_DECOMMISSION.md`](../deployment/vps/docs/ROLLBACK_DECOMMISSION.md)): R1 config/tugas,
  R2 SHA (worktree/venv lama dipertahankan), R3 nilai sistem dari riwayat, R4 snapshot penyedia, R5
  decommission dengan manifest akhir dan checklist manual M1–M6.

## 11. Hasil pengujian

```
python3 -m pytest deployment/vps/tests -q
65 passed
```

| Kelompok | Tes | Isi |
|---|---|---|
| Statis | 5 | inventaris, tanpa kredensial (pola `check_secrets_tracked` + email), dry-run default, lock ber-hash mencakup semua requirements, hash Python config = laporan |
| Sintaks | 1 | 11 berkas PowerShell ter-parse tanpa galat; tanpa sintaks khusus PS 7 |
| Deploy | 18 | host baru = 23 rencana + gate MT5; host sesuai = 0 rencana (idempotent); exit 10; 10 gate menolak; tanpa SHA; simulasi menolak `-Apply`; 3 config berahasia ditolak |
| Collector | 18 | `WOULD_START` dengan argumen benar; 15 penolakan (mandat, SHA, reboot, worktree, MT5, jam, disk, UNTRUSTED → HALT) semuanya exit 0; reboot diizinkan mandat; HALT menang |
| Health | 10 | OK; disk WARN/CRIT; C: CRIT; jam CRIT/WARN; journal CRIT; reboot WARN; collector diharapkan tetapi mati; proyeksi hari penuh |
| Rotasi log | 1 | dry-run tidak mengubah; `-Apply` mengarsip berkas besar dan kemarin, memangkas arsip > 30 hari, tidak menyentuh Evidence; kali kedua 0 perubahan |
| Manifest | 7 | roundtrip; kompatibel `sha256sum -c`; rahasia dikecualikan; MISMATCH/EXTRA/MISSING; hash manifest salah; 5 manifest tidak sah; tidak menimpa / tidak di dalam root |
| Stop/Remove/Acceptance | 5 | rencana stop + latch tanpa menulis; rollback menolak bila collector hidup; RevertSystem membaca nilai lama pertama; acceptance V0–V2 AUTO-PASS dan butir MANUAL; gagal tanpa seri jam |

Contoh dry-run host baru (simulasi, dipotong):

```
[SESUAI]  S01 OS Windows Server x64: build 20348 (diizinkan 20348/26100), arch AMD64, ProductType 3 (3 = server)
[SESUAI]  S02 sumber daya: 4 CPU logis (min 4), RAM 7.8 GiB (min 7.5)
[RENCANA] S04 user lokal 'quantlab' ada (sekarang False)
[RENCANA] S07 W32Time StartType Manual, delayed=False (target Automatic, tidak delayed)
[RENCANA] S10 Python '3.12.10 AMD64' di C:\QuantLab\python\3.12.10 (sekarang ''); paket NuGet SHA-256 0eb85c2d…
[GAGAL]   S14 MT5 terminal64.exe di C:\QuantLab\mt5, tanda tangan valid oleh MetaQuotes (sekarang 'missing', versi ''). Instal + login demo oleh owner
[RENCANA] S15 tugas \QuantLab\Collector (AtLogon, logon Interactive) = disabled (sekarang missing)
Deploy: sesuai=7 rencana=23 diubah=0 gagal=1
```

**Belum terverifikasi (hanya bisa di VPS):** semua cabang `-Apply` yang mengubah Windows (user lokal,
ACL, powercfg, W32Time, registry Windows Update/RDP, Task Scheduler), unduhan dan ekstraksi NuGet,
instalasi lock di Windows, probe fakta nyata (CIM, `w32tm`, `Get-AuthenticodeSignature`), Ctrl+C lintas
konsol, dan perilaku tugas S4U/Interactive. Uji sintetis membuktikan logika keputusan, bukan perilaku OS.

## 12. Keputusan owner yang dibutuhkan

1. Sewa VPS atau tidak, mengingat biaya ±30–60% modal per bulan untuk akun < USD 1.000 (§5).
2. Penyedia, region (diukur dari VPS kandidat), kelas Minimum/Ideal, on-demand vs komitmen 1 tahun.
3. Model sesi: ManualLogon (default) atau AutoLogon.
4. Sumber `client.oauth.json` di VPS (unduh ulang / klien khusus VPS / tanpa Drive) dan status aplikasi OAuth.
5. Penyetelan W32Time sesudah boot (CLK-BOOT-01, `Time.ApplyBootTuning`).
6. Izin terpisah untuk tiap butir MANUAL V3–V8 dan mandat collector.
7. Penanganan DEP-C-01..08 oleh paket pemilik modul.

## 13. Verdict

**Deployment package: READY FOR PROVISIONING (sintetis).** Instalasi dapat dilakukan dari runbook tanpa
desain ulang begitu VPS tersedia.
**Operasi di VPS: NOT READY.** Tidak ada izin VPS, collector, pilot atau trading; V0–V8 belum dijalankan;
blocker native (L8/B20, B22, B8/B13, B4, B7/C1-25, B17) tetap pada status v1.79.
Penulis paket ini sama dengan pelaksana uji sintetis; review independen atas skrip diperlukan sebelum
dipakai di VPS.

Master Log, `web/progres.html` dan matriks blocker tidak diperbarui di PR ini sesuai mandat Paket C;
pencatatan diserahkan ke sesi integrasi.
