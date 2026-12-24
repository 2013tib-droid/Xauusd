# Runbook uji penerimaan native L8 / DC-IQA-01 (Windows, laptop owner)

Untuk sesi Claude Laptop. Sintetis saja: **tanpa MT5, order, pilot, backtest, data pasar, holdout, upload,
atau penghapusan berkas owner.** Dasar desain: [laporan Cloud 3](../reports/XAUUSD_L8_NATIVE_RELIABILITY_20261212.md).

## 0. Syarat sebelum mulai

- SHA kandidat tertulis, review independen atas EDR-L8-01..04 lulus, dan keputusan owner atas EDR-L8-01
  (jam deadline) tercatat di log. Tanpa itu, jalankan hanya sebagai **diagnosis**, dan jangan klaim apa pun.
- Sejak PAKET-15 (v1.73) kandidat harus memuat remediasi P1-01 (READY terlambat ditolak) dan P1-02 (fase
  dinilai pada deadline). SHA kandidat dan branch-nya tercatat di
  [laporan Paket 15](../reports/XAUUSD_L8_CLOSURE_PAKET15_20261214.md); review independen ulang atas
  P1-01/02 juga menjadi syarat sebelum hasil native dipakai untuk penerimaan.
- Jaringan **non-kantor** (Wi-Fi GUEST memblokir UDP 123 sehingga jam tidak bisa sinkron).
- Charger tercolok; Chrome, VS Code, dan proses Python lain ditutup; MT5 tertutup.
- Jam disinkronkan owner hari itu (`w32tm /resync` oleh owner; sesi laptop tidak mengubah jam).

## 1. Siapkan worktree dan venv (PowerShell 5.1)

```powershell
$sha = '<sha40 kandidat>'
$wt = "$env:LOCALAPPDATA\QuantLab\l8-$($sha.Substring(0,12))"
git fetch origin claude/paket15-l8-closure   # atau branch/main yang memuat SHA kandidat
git worktree add --detach $wt $sha
Set-Location $wt
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-data.txt -r requirements-realtime.txt -r requirements-drive-oauth.txt pytest
.\.venv\Scripts\python.exe -m pip check
```

Interpreter wajib **3.12.10 AMD64** (sama dengan CI Windows). Venv 3.13 hanya untuk diagnosis.

## 2. Preflight (read-only, wajib exit 0)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\preflight_native.ps1 -Venv "$wt\.venv" -Sha $sha
```

Gate: SHA/worktree bersih, Python 3.12.10, `pip check`, RAM bebas ≥ 2 GiB, C: ≥ 40 GiB, CPU ≤ 25 %, MT5 tertutup,
charger, W32Time bukan "Local CMOS Clock", selisih jam vs header Date ≤ 2 dtk, NTP UDP 123 terjangkau.
Gagal satu → **berhenti**. Catat yang gagal, jangan "coba saja".

## 3. Paket uji

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\uji_l8_native.ps1 -Sha $sha -Venv "$wt\.venv"
```

Urutan dan kriteria ditetapkan sebelum run:

| Langkah | Isi | Kriteria |
|---|---|---|
| 1a | `test_phase_05c_l8_lifecycle.py` 1× | semua lulus, 0 worker yatim |
| 1b | `test_worker_replaces_failed_process`, `test_worker_restart_exhaustion` 3× | semua lulus |
| 1c | DC-IQA-01 30× | **0/30** gagal, 0 `SDK_TIMEOUT`. Satu gagal = gagal; jangan diulang sampai lulus |
| 2 L1 | burner = CPU logis/2, BelowNormal, DC-IQA-01 5× | keselamatan: run gagal harus `SDK_TIMEOUT` + `RECOVERY_SESSION_LOST`; 0 yatim |
| 2 L2 | burner = CPU logis − 1, Idle, DC-IQA-01 5× | sama dengan L1 |
| 3 | `uji_native_05c.ps1` suite penuh | hanya bila langkah 1 lulus; L8 PASS hanya bila hijau penuh |

Ketersediaan di bawah beban (langkah 2) adalah **karakterisasi** untuk EDR-L8-05, bukan gate: kontrak 150 ms
belum dirancang tahan CPU penuh.

**Kontrol (prosedur v1.47 §4).** Jalankan juga 10× DC-IQA-01 pada basis `060ab84` (worktree dan venv 3.12.10
terpisah), berselang-seling dengan run kandidat (bisa dengan [`run_ab.ps1`](../reports/owner_evidence_20261212/dciqa_ab/run_ab.ps1)).
Kontrol harus gagal minimal sekali; bila 0/10, malam itu tidak diskriminatif — catat, jangan klaim.

**ENV-PWSH-01.** Tanpa `pwsh` terpasang:

```powershell
$env:XAUUSD_TEST_POWERSHELL = 'powershell.exe'
.\.venv\Scripts\python.exe -m pytest -q -rs scripts/low_storage/test_drive_diagnostic.py -k "test_windows_ or powershell" --basetemp "$env:LOCALAPPDATA\QuantLab\pwsh51-$($sha.Substring(0,7))" --junitxml "$env:USERPROFILE\xauusd_evidence\pwsh51.xml"
Remove-Item Env:\XAUUSD_TEST_POWERSHELL
```

Harapkan 5 tes `test_windows_*` lulus dan 8 tes pemilihan host lulus.

## 4. Sesudah uji

- `git status --porcelain` di worktree harus kosong.
- **Jangan hapus** basetemp atau evidence. Daftar kandidat cleanup ada di laporan Cloud 3 §8 dan tetap butuh
  izin tertulis owner.
- Laporkan: SHA, versi Python dan sumber jam, kondisi preflight, hasil tiap langkah, setiap `sdk_deadline`
  beserta `phase=`, distribusi `sdk_startup elapsed_ns`, CPU/RAM per run, dan seluruh folder bukti.
- L8 tetap **FAILED / PENDING NATIVE VERIFICATION** sampai review independen atas bukti ini dan keputusan owner.
  DC-IQA-01 ditutup hanya lewat review independen + keputusan owner atas EDR-L8-05, bukan oleh sesi laptop.

## 5. Helipod: urutan perintah L8 (V3), siap salin

**Syarat, berhenti bila satu belum:** seri B22 selesai dan V0–V2 hijau (V1b: lihat pengecualian di bawah blok), prasyarat §0, izin owner K5, dan
[firewall O-5](../reports/fase6_20261219/LAPORAN_O3_O10_20261219.md#6-o-5-pembatasan-rdp-lewat-firewall-cloud-selama-l8)
terpasang sekitar 15 menit sebelumnya dengan satu reconnect yang sudah dicoba. Jendela paling cepat
20 Des 2026 sesudah 03:24 UTC. Jalankan dari root checkout alat (main yang sudah direview, bersih,
terpisah dari K2). Pembungkus di worktree K2 `44b41c8` belum punya `-DelaySeconds` maupun kontrol Helipod,
jadi jangan memakai perintah V3 di checklist VPS untuk run ini. Gunakan PowerShell 5.1 biasa dengan IDE,
agen, browser, MT5 dan Python tertutup.

~~~powershell
& {
$ErrorActionPreference = 'Stop'
# 1. Checkout alat: bersih, catat HEAD untuk laporan.
if (git status --porcelain) { throw 'Checkout alat tidak bersih' }
"alat=$(git rev-parse HEAD)"
$ab = (Resolve-Path .\reports\fase6_20261219\run_ab_helipod.ps1).Path
$c = Import-PowerShellDataFile C:\QuantLab\config\vps.config.psd1
$sha = '44b41c81c2172cb1db05a3d9117e4f86cee7ca30'
if ($c.Candidate.Sha -ne $sha) { throw 'K2 berbeda' }
$review = Read-Host 'Referensi review P1-01/02 dan DC-IQA-01'
$edr = Read-Host 'Referensi EDR-L8-01, K4 dan K5'
if (!$review -or !$edr) { throw 'Referensi belum lengkap' }
# 2. Cek kontrol 060ab84 (read-only). Paket memeriksanya lagi sesudah jeda.
$kwt = 'C:\QuantLab\wt\kontrol-060ab8428049'
$kpy = 'C:\QuantLab\venv\kontrol-060ab8428049\Scripts\python.exe'
if ((git -C $kwt rev-parse HEAD) -ne '060ab84280490f020d7751f6d1f950d6d7136c4f') { throw 'SHA kontrol salah' }
if (git -C $kwt status --porcelain) { throw 'Kontrol tidak bersih' }
& $kpy -c "import sys,platform; sys.exit(sys.version_info[:3] != (3,12,10) or platform.machine() != 'AMD64')"
if ($LASTEXITCODE -ne 0) { throw 'Python kontrol salah' }
& $kpy -m pip check
if ($LASTEXITCODE -ne 0) { throw 'pip check kontrol gagal' }
# 3. Preflight kandidat K2 (read-only).
Set-Location C:\QuantLab\wt\44b41c81c217
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\owner\preflight_native.ps1 -Sha $sha -Venv C:\QuantLab\venv\44b41c81c217
if ($LASTEXITCODE -ne 0) { throw 'Preflight gagal' }
# 4. Kontrol dan kandidat berselang-seling. Putus RDP begitu mulai_jeda tercetak.
'Saat baris mulai_jeda muncul: putus RDP dalam 90 detik.'
powershell -NoProfile -ExecutionPolicy Bypass -File $ab -Node $c.Node.InstallDir -ReviewRef $review -EdrL8Ref $edr -DelaySeconds 90
"exit=$LASTEXITCODE"
}
~~~

**Pengecualian V1b untuk seri metode M-B.** `V1b-MB` bukan V1b hijau. Untuk satu run ini saja, syarat V1b
boleh dipenuhi oleh `V1b-MB` bila **ketiganya** sudah ada: hasil formal B22d PASS metode M-B, disposisi IQA
atas hasil itu, dan keputusan tertulis owner yang dibuat **sesudah** hasil keluar. V0, V1a dan V2 tetap wajib hijau.

- Disposisi IQA: `BELUM ADA`
- Keputusan owner: `BELUM ADA`

Selama salah satunya masih `BELUM ADA`, syarat tidak terpenuhi dan L8 HOLD. Tautannya diisi lewat PR yang
direview, bukan di host. Penilaian buktinya memakai opsi `--mb-*` di checklist VPS.

**Kapan memutus RDP.** Langkah 1–3 dijalankan saat RDP masih tersambung. Bila salah satunya gagal,
blok berhenti sebelum apa pun diukur. Begitu baris `mulai_jeda delay_seconds=90` muncul, tutup jendela
RDP (Disconnect atau tombol X) dalam 90 detik. Jangan sign out dan jangan reconnect selama run.
Sesudah jeda 90 detik, pembungkus menunggu jeda tenang 120 detik, memeriksa ulang proses terlarang, lalu
mencatat `mulai_pengukuran`. Waktu UTC kedua baris tersimpan di `pembungkus.txt`. Tepat sebelumnya,
pembungkus mencatat `jam_sebelum_pengukuran`: Event 12 terakhir dan offset NTP terukur. Baris itu hanya
catatan. Pembungkus tidak menolak run karenanya, jadi pastikan sendiri sebelum mulai bahwa boot terakhir
sudah lebih dari 600 detik dan offset di bawah 0,1 detik.

**Isi run.** Paket mengulang preflight wajib, lalu menjalankan 1a dan 1b, kemudian 1c dengan urutan
kontrol 1, kandidat 1, …, kontrol 10, kandidat 10, lalu kandidat 11–30. Sesudah itu beban L1/L2 dan suite
penuh sesuai §3. Estimasi dari [HARI_PERTAMA H3.1](../deployment/vps/docs/HARI_PERTAMA_VPS.md) ditambah
10 kontrol adalah 1,5–2 jam. Itu perkiraan, bukan jaminan. Sambung lagi paling cepat 2 jam 30 menit
sesudah `mulai_jeda`. Bila run belum selesai (baris `Bukti pembungkus:` belum ada), segera putus lagi dan
catat waktu reconnect di laporan, karena pembungkus tidak mendeteksi reconnect. Run tetap tidak diulang.

**Sesudahnya.** `exit=0` berarti langkah 1 dan keselamatan lulus serta kontrol gagal setidaknya sekali.
Itu belum PASS: hasil suite penuh hanya tercatat di baris `LANGKAH3` pada `ringkasan.txt`, tidak ikut
exit code. `exit=1` berarti ada yang gagal atau kontrol 0/10 (tidak diskriminatif). `exit=2` berarti
preflight paket gagal, `exit=3` berarti pembungkus menolak mulai, dan `exit=4` berarti run terkontaminasi.
Jalankan sekali saja. Kirim `%USERPROFILE%\xauusd_evidence\l8run_*`, `l8_*`, `wnat_*` dan
`C:\QuantLab\evidence\dciqa-ab-*` dari run ini, lalu cabut aturan firewall O-5. Deadline 150 ms dan idle
0/30 tetap. L8 PASS hanya lewat review independen dan keputusan owner. Pilot, historical backtest dan
trading tetap NO-GO.
