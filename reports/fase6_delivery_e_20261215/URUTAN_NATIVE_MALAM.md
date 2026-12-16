# Claude Laptop dan owner · malam 15 Desember 2026 WIB

Target keputusan 16 Des 23.59 WIB. Estimasi 3–6 jam serial, sisakan waktu review.
Jangan mulai tanpa izin tertulis per jalur dan SHA main final dengan CI hijau.
Basis implementasi #111–114 (40616e7), termasuk C 97d7109. Abaikan pin branch lama.
Simpan bukti di luar repo. Catat jam, perintah, stdout/stderr dan exit tiap langkah.
Satu gate gagal menghentikan jalur itu. Gate bersama gagal menghentikan semuanya.
Jangan ulang sampai hijau. Jangan jalankan pilot, MT5, backtest, holdout, trading atau eviction.

## 1. Persiapan owner (25–45 menit)

Owner menyiapkan referensi IQA P1/wrapper dan keputusan tertulis EDR-L8-01.
Drive memerlukan IQA C, izin resume A, ACL/authorize/provision B dan C, fault sintetis
dan restore ke folder baru. Diagnosis perlu izin tersendiri dan tidak dihitung.
Wi-Fi rumah, tanpa proxy, charger, tutup browser, MT5, VS Code dan Claude.
Restart lalu jalankan skrip owner `2_w32time_cek_setelah_restart.cmd` dan PowerShell biasa.
B22 mensyaratkan sinkron otomatis tanpa resync, bukan Local CMOS Clock, offset absolut
<0,1 s. Simpan hasil. Jika gagal B22 tetap terbuka, L8 hanya sesuai preflight dan keputusan owner.

```powershell
w32tm /query /status
w32tm /stripchart /computer:time.windows.com /samples:5 /dataonly
$ErrorActionPreference = 'Stop'
$sha = Read-Host 'SHA 40 karakter disetujui owner'
git fetch origin main
if ($LASTEXITCODE -or $sha -notmatch '^[0-9a-f]{40}$' -or (git rev-parse FETCH_HEAD) -ne $sha) { throw 'Pin' }
$wt = "$env:LOCALAPPDATA\QuantLab\final-$sha"
$ev = "$env:USERPROFILE\xauusd_evidence\final-$sha"
New-Item -ItemType Directory -Path $ev
git worktree add --detach $wt $sha
if ($LASTEXITCODE) { throw 'Worktree' }
Set-Location $wt
if ((git rev-parse HEAD) -ne $sha -or (git status --porcelain)) { throw 'HEAD' }
py -3.12 -m venv .venv
$python = "$wt\.venv\Scripts\python.exe"
& $python -c "import sys,platform; assert sys.version_info[:3]==(3,12,10) and platform.machine()=='AMD64'"
& $python -m pip install -r requirements-data.txt -r requirements-realtime.txt -r requirements-drive-oauth.txt -r requirements-low-storage-backup.txt
& $python -m pip check
powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\preflight_native.ps1 -Venv "$wt\.venv" -Sha $sha
```

Di Windows PowerShell 5.1, ErrorActionPreference tidak menangkap semua exit program eksternal. Periksa exit 0 **tiap** perintah sebelum lanjut. RAM ≥2 GiB, C: ≥40 GiB, CPU ≤25%,
NTP UDP 123, selisih HTTP ≤2 s. Simpan output preflight.

## 2. Owner saja tanpa agen (90–180 menit)

```powershell
$review = Read-Host 'Referensi review diterima'
$edr = Read-Host 'Referensi keputusan EDR-L8-01'
$opts = @('-NoProfile','-ExecutionPolicy','Bypass','-File','tools\owner\l8_tanpa_agen.ps1','-Sha',$sha,'-Venv',"$wt\.venv",'-ReviewRef',$review,'-EdrL8Ref',$edr)
powershell @opts -UjiKering
# Baca log. DITOLAK walau exit 0 atau bukti kurang => STOP.
powershell @opts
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

Ketersediaan di bawah beban (langkah 2) adalah **karakterisasi** untuk EDR-L8-05, kontrak 150 ms tetap berlaku.

Simpan semua log wrapper, JUnit, PID/yatim, beban, empat slot, deadline 150 ms,
recovery dan stop sesi. Untuk kontrol berselang-seling gunakan dua worktree bersih
(kontrol detached 060ab84 dengan venv identik terpisah dan kandidat), di luar 30 run resmi.
Jangan pakai run_ab.ps1 lama yang membandingkan dua interpreter di basis yang sama.

```powershell
$base = Read-Host 'Path worktree kontrol 060ab84'
if ((git -C $base rev-parse HEAD) -ne (git rev-parse '060ab84^{commit}') -or (git -C $base status --porcelain)) { throw 'Kontrol' }
$case = 'tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts'
foreach ($i in 1..10) {
  foreach ($dir in @($base,$wt)) {
    Push-Location $dir
    $tag = "$(git rev-parse --short HEAD)-$i"
    .\.venv\Scripts\python.exe -m pytest -q $case --junitxml "$ev\$tag.xml"
    "exit=$LASTEXITCODE"
    Pop-Location
  }
}
$env:XAUUSD_TEST_POWERSHELL = 'powershell.exe'
& $python -m pytest -q -rs scripts/low_storage/test_drive_diagnostic.py -k "test_windows_ or powershell" --junitxml "$ev\pwsh51.xml"
```

Kontrol harus mereproduksi DC-IQA-01 ≥1/10, kandidat 0 gagal. Bila 0/10 pada kontrol,
tidak diskriminatif. ENV-PWSH-01 tanpa pwsh harus 5 Windows + 8 pemilihan host lulus.

## 3. Claude Laptop setelah L8 (60–90 menit)

Pakai kembali variabel sesi dan worktree kandidat. Ulang preflight. Grant A valid,
Drive bebas ≥50 GB, hanya akun owner dan drive.file. Tutup browser sesudah authorize.
Jangan sentuh data atau token produksi. Tiap exit harus sesuai tabel. Stop bila >10 menit
per perintah (Ctrl+C lalu status), auth ditolak, kapasitas kurang, proxy, 409, duplikat,
unggah ulang objek lengkap, INCONSISTENT, VersionChanged, VERSION_DRIFT, konflik jurnal,
jangkar hilang atau bergeser, objek hilang, perubahan scope atau rahasia di trace.

```powershell
Get-Content reports/finalization_c_20261215/hash_kandidat.txt | Where-Object { $_ -match '^[a-f0-9]{40} ' } | ForEach-Object {
  $blob,$digest,$file = $_ -split '\s+'
  if ((git hash-object $file) -ne $blob) { throw $file }
  "$file $blob"
}
& $python -m pytest -q -rs scripts\low_storage\test_oa_nat_03_transfer_recovery.py scripts\low_storage\test_oa_nat_03_settle.py scripts\low_storage\test_drive_diagnostic_restore.py scripts\low_storage\test_finalization_c_storage.py --basetemp "$ev\pytest-fin-c"
# 143 passed, nol skip/xfail. Lainnya STOP.
$lane = 'a'
$r = { & $python -m scripts.low_storage.drive_reliability --lane $lane @args; "exit=$LASTEXITCODE" }
& $r preflight
& $r inspect
```

Untuk setiap lane catat F0/F1 dengan `& $r inspect`. Setelah publikasi cek status segera
dan ≥10 menit kemudian sebelum restore, keduanya PUBLISHED. Target dan staging harus baru.
Cek setiap restore dengan `Get-ChildItem $target -File | Get-FileHash` ($target sesuai tabel),
empat SHA256 sama dengan nama file dan tidak ada .RESTORE_INCOMPLETE. Gagal harus tanpa target.

### Lane A — lanjutkan jendela yang tertahan (bukti utama)

Lane A berada di `UPLOADED_NOT_PUBLISHED` (`publication: remote-unpinned`, v2 stabil sejak 14 Des). Jangan
buat lane A baru.

| Langkah | Perintah | Harapan |
|---|---|---|
| A6 | `& $r status` | `UPLOADED_NOT_PUBLISHED`, `publication: remote-unpinned`. Lainnya → berhenti |
| A7 | `& $r resume --approve RESUME_SYNTHETIC --trace "$ev\a7.jsonl"` | exit 0 `SYNTHETIC_SHA256_VERIFIED`, durasi ±15–60 dtk |
| A8 | `& $r status` segera dan lagi ≥ 10 menit kemudian | `PUBLISHED` dua-duanya. `VERSION_DRIFT` → temuan R-MAS-A-2, berhenti |
| A9 | `& $r restore --approve RESTORE_SYNTHETIC --target "$env:LOCALAPPDATA\QuantLab\restore-mas-a-a"` | `RESTORE_SHA256_VERIFIED files=4 bytes=…`; `restore-mas-a-a.RESTORE_INCOMPLETE` **tidak ada**; `Get-FileHash` tiap berkas = namanya |

Di `a7.jsonl`, untuk `publication` harus ada ≥ 11 event `metadata` status 200 berturut, semua `version=2`, dan
jarak `t_ms` baca pertama sampai terakhir ≥ 5.000 ms. Tidak boleh ada `upload-*`/`session-put` ber-body.


### Siapkan B lalu C satu per satu

Ulang blok ini sebelum tabel masing-masing. Stop bila folder sudah ada.

```powershell
$lane = Read-Host 'b atau c'
if ($lane -cnotin @('b','c')) { throw 'Lane' }
$priv = Join-Path $env:LOCALAPPDATA "XAUUSD QuantLab\DriveOAuth-OA-NAT-03-$lane"
if (Test-Path -LiteralPath $priv) { throw 'Lane sudah ada: pakai yang ada atau laporkan, jangan buat ulang.' }
New-Item -ItemType Directory -Path $priv -Force | Out-Null
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = [System.Security.AccessControl.DirectorySecurity]::new()
$acl.SetOwner($sid)
$acl.SetAccessRuleProtection($true, $false)
$inherit = [System.Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
$rule = [System.Security.AccessControl.FileSystemAccessRule]::new($sid, 'FullControl', $inherit, 'None', 'Allow')
$acl.AddAccessRule($rule)
Set-Acl -LiteralPath $priv -AclObject $acl -ErrorAction Stop
Copy-Item -LiteralPath (Join-Path $env:LOCALAPPDATA 'XAUUSD QuantLab\DriveOAuth\client.oauth.json') -Destination $priv
```

Blok ACL sama persis dengan runbook OAuth §1. `Copy-Item` (bukan `Move-Item`) agar berkas asli tetap dan
salinan mewarisi ACL lane. Lalu, dari terminal interaktif:

```powershell
$r = { & $python -m scripts.low_storage.drive_reliability --lane $lane @args; "exit=$LASTEXITCODE" }
& $r preflight                                 # OFFLINE_PREFLIGHT_OK
& $r authorize                                 # akun Google yang sama; AUTHORIZATION_BOUND
& $r inspect                                   # READ_ONLY_OK free_bytes=… folder=pending
& $r provision --approve CREATE_PRIVATE_ROOT   # PRIVATE_ROOT_PINNED
& $r inspect                                   # catat free_bytes (F0)
& $r status                                    # LANE_STATUS {"roles":{},"window":"NO_WINDOW"}
```

### Lane B — proses mati dan respons hilang

| Langkah | Perintah | Exit | `status` sesudahnya |
|---|---|---|---|
| B1 | `& $r upload --approve WRITE_SYNTHETIC --fault kill:multi-chunk:1:3145728 --trace "$ev\b1.jsonl"` | 75 | `TRANSFER_INCOMPLETE`, `multi-chunk: session-open` |
| B2 | `& $r resume --approve RESUME_SYNTHETIC --fault dropkill:multi-chunk:final --trace "$ev\b2.jsonl"` | 76 | `UNCONFIRMED_REMOTE_COMPLETE`, `multi-chunk: remote-unpinned` |
| B3 | `& $r resume --approve RESUME_SYNTHETIC --fault kill:publication:0:400 --trace "$ev\b3.jsonl"` | 75 | `UPLOADED_NOT_PUBLISHED`, `publication: session-open` |
| B4 | `& $r resume --approve RESUME_SYNTHETIC --trace "$ev\b4.jsonl"` | 0 | `PUBLISHED` |
| B5 | `& $r inspect` | 0 | catat free_bytes (F1) |
| B6 | `& $r restore --approve RESTORE_SYNTHETIC --target "$env:LOCALAPPDATA\QuantLab\restore-oanat03-b"` | 0 | `RESTORE_SHA256_VERIFIED files=4` |
| B7 | `& $r upload --approve WRITE_SYNTHETIC`; `& $r interrupt --approve INTERRUPT_SYNTHETIC`; `& $r resume --approve RESUME_SYNTHETIC` | 2, 2, 2 | ketiganya ditolak dengan `LANE_REFUSED class=RemoteError` (DOC-B7-01); `status` tetap `PUBLISHED` |



Yang dicek di trace:
- `b1.jsonl`: event `fault` (`sent_bytes=3145728`) lalu `fault-exit` 75.
- `b2.jsonl`: `session-put` pertama dengan `body_bytes=0` → `server_range` = `bytes=0-N`, dengan N+1 kelipatan
  262.144 dan ≥ 8.388.608 (yang benar-benar disimpan Google setelah body terpotong). `session-put` data
  berikutnya mulai di `bytes N+1-…` (melanjutkan, bukan dari 0).
- `b3.jsonl` dan `b4.jsonl`: **tidak ada** `session-put` ber-`body_bytes>0` untuk `multi-chunk` (objek lengkap
  tidak diunggah ulang).
- F0 − F1 = jumlah `size` objek unik lane ini (0 + 1 + 26.214.400 + manifest + reservasi, dari event metadata
  terakhir per peran). Lebih besar = duplikat.

### Lane C — putus koneksi di tengah body

| Langkah | Perintah | Harapan |
|---|---|---|
| C1 | `& $r upload --approve WRITE_SYNTHETIC --fault cut:multi-chunk:2:1048576 --trace "$ev\c1.jsonl"` | exit 0 `SYNTHETIC_SHA256_VERIFIED` |
| C2 | `& $r status` | `PUBLISHED` |
| C3 | `& $r restore --approve RESTORE_SYNTHETIC --target "$env:LOCALAPPDATA\QuantLab\restore-oanat03-c"` | `RESTORE_SHA256_VERIFIED files=4` |

Di `c1.jsonl`: `fault` (`sent_bytes=1048576`), `ConnectionError`, lalu query `session-put` `body_bytes=0` dengan
`server_range` ≥ 16 MiB − 1, lalu lanjut dari offset itu dalam proses yang sama.


### Analisis trace (semua lane)

Per peran, ambil `kind=metadata` `status=200` urut `seq`:

```powershell
Get-Content "$ev\a7.jsonl" | ConvertFrom-Json | ? { $_.kind -eq 'metadata' -and $_.status -eq 200 } | select seq,t_ms,role,version,size,sha256_prefix
```

| Pola sesudah tulis terakhir objek | Kesimpulan |
|---|---|
| `v` (0–n kali) → `v+1` → ≥ 10 baca `v+1` → lanjut readback, exit 0 | settle bekerja native (sampel H1 baru) |
| ≥ 11 baca `v` tanpa langkah, exit 0 | objek tidak naik versi pada sampel itu; tetap valid |
| Langkah kedua, turun, atau perubahan ukuran/checksum | fail-closed seperti yang dimaksud. Berhenti, laporkan sebagai temuan Drive baru |
| `VersionChanged` di readback sesudah ≥ 10 baca tenang | R-MAS-A-2 terjadi. Berhenti, jangan ubah konstanta |


## 4. Serah bukti (15–25 menit)

```powershell
Get-ChildItem $ev -Recurse -Filter *.jsonl | Select-String -Pattern 'http|@|upload_id|Bearer|[A-Za-z]:\\' -List | Select-Object Path
```

Jika ada kecocokan, karantina lokal. Periksa manual seluruh salinan, samarkan path,
SID, email, ID Drive, URL, token dan rahasia. Jangan sertakan OAuth atau basetemp.
Simpan ACL tersamarkan, trace, status, F0/F1, tabel per peran, hash, exit dan bukti jam.
Di direktori salinan bersih jalankan `Get-ChildItem -Recurse -File | Get-FileHash | Export-Csv ..\SHA256SUMS.csv -NoTypeInformation`.
Serahkan ke IQA dan integrasi sebelum 16 Des 22.00 WIB. Jangan hapus lane atau bukti.
Owner memutus EDR-L8-05 dan durabilitas rename NTFS (N-C9). IQA menilai trace,
B8/B13 recovery, watermark, liveness dan bridge. B7/C1-25 tetap perlu receipt N6/C1-20,
manifest dan restore lintas mesin berizin terpisah. Run ini tidak menutup Fase 6.
