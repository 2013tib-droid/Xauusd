# Runbook native — OA-NAT-03 dan transfer terputus (Claude Laptop)

Untuk: sesi Claude Code lokal di laptop owner. Dasar: [laporan Cloud 2](XAUUSD_OA_NAT_03_TRANSFER_RECOVERY_20261212.md).
Semua data sintetis (fixture tetap 0 B, 1 B, 25 MiB + manifest). **Tidak ada backup data aktual, pilot,
order, backtest, holdout, atau penghapusan.** Folder `DriveOAuth` asli **tidak disentuh**.

> **Catatan delivery 15 Des 2026 (Paket E, tanpa mengubah langkah).** Sejak #108, §1 butir 2 (branch
> `claude/drive-recovery-b7-20261214`) dan butir 7 (`40 passed, 1 xfailed`) **digantikan** oleh
> [MAS-A §10.0](XAUUSD_MAS_A_20261215.md#10-runbook-verifikasi-native-claude-laptop-setelah-kandidat-tersedia):
> SHA kandidat `2217108` (blob berkas Drive identik di main `5f17bab`), harapan `107 passed` tanpa xfail, dan
> pengecualian `VersionChanged` di §9 dicabut. Bagian lain runbook ini tetap berlaku.

## 0. Ringkasan

| Lane | Tujuan | Perintah tulis |
|---|---|---|
| A | Bukti OA-NAT-03: urutan `version` per GET metadata pada objek baru | `upload` (+ `resume` bila ditolak) |
| B | Proses mati di tengah body → respons akhir hilang + proses mati → proses mati saat publikasi → recovery | `upload`/`resume` dengan `--fault` |
| C | Koneksi putus di tengah body, recovery di proses yang sama | `upload --fault cut:…` |

Setiap lane = folder privat baru + grant OAuth baru (akun Google yang sama) + folder Drive baru + satu
jendela sintetis. Lane dibatasi `a`, `b`, `c`. Perkiraan: 60–90 menit, < 200 MiB disk lokal
(3 × 25 MiB fixture + restore), ±80 MiB Drive. Semua lane juga menyumbang sampel OA-NAT-03 karena setiap
lane mengunggah objek baru dengan trace aktif.

## 1. Prasyarat (semua wajib; satu yang tidak terpenuhi → BLOCKED)

1. **Izin tertulis owner** di sesi itu, menyebut: membuat tiga folder privat lane, `authorize` per lane di
   peramban, `provision` folder Drive baru per lane, `upload`/`resume` sintetis dengan fault injection, dan
   `restore` ke folder baru. Izin untuk `DriveOAuth` asli **tidak** mencakup ini.
2. Kode: worktree bersih dari branch `claude/drive-recovery-b7-20261214` pada SHA yang dicatat di PR.
   Catat `git rev-parse HEAD` dan `Get-FileHash` `scripts\low_storage\drive.py` dan `drive_reliability.py`.
3. Python 3.12.x/3.13.x dengan `requirements-drive-oauth.txt` (`pip check` bersih). Venv lama
   `DriveOAuth-main060ab84\.venv` boleh dipakai bila `pip check` bersih (dependensi tidak berubah).
4. Jaringan langsung tanpa proxy: `$env:HTTPS_PROXY`, `$env:ALL_PROXY` kosong (fault injection menolak proxy).
   Wi-Fi rumah dianjurkan (laporan v1.50: Wi-Fi kantor tamu).
5. Disk: volume sistem punya cadangan 20 GB + 200 MiB (alat menolak sendiri bila kurang). Drive bebas ≥ 50 GB.
6. Charger tercolok (baterai 0%, B22). Preflight Windows harus lulus, termasuk pemeriksaan jam. Trace monotonic hanya mengukur durasi.
7. Tes sintetis lulus di laptop:
   ```powershell
   & $python -m pytest -q -rs scripts\low_storage\test_oa_nat_03_transfer_recovery.py --basetemp "$env:LOCALAPPDATA\QuantLab\pytest-oanat03"
   ```
   Harapkan `40 passed, 1 xfailed`. Hasil lain → BLOCKED, laporkan output.

## 2. Siapkan lane (ulangi untuk `a`, `b`, `c`)

```powershell
$lane = 'a'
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

Di Drive, folder baru bernama sama dengan folder diagnostik lama; jangan ubah atau pindahkan.

## 3. Lane A — bukti OA-NAT-03

`$ev` = folder bukti di luar folder lane, mis. `"$env:LOCALAPPDATA\QuantLab\oanat03-ev"`.

| Langkah | Perintah | Harapan |
|---|---|---|
| A1 | `& $r upload --approve WRITE_SYNTHETIC --trace "$ev\a1.jsonl"` | exit 0 `SYNTHETIC_SHA256_VERIFIED`, **atau** exit 2 `LANE_REFUSED class=VersionChanged reason=…` |
| A2 | `& $r status` | `PUBLISHED`, atau `UNCONFIRMED_REMOTE_COMPLETE`/`UPLOADED_NOT_PUBLISHED` setelah penolakan |
| A3 | bila A1 ditolak: `& $r resume --approve RESUME_SYNTHETIC --trace "$ev\a2.jsonl"` (maks. 3 kali, nama trace baru tiap kali) | akhirnya exit 0 |
| A4 | `& $r status` segera, lalu lagi setelah ≥ 10 menit | `PUBLISHED` dua-duanya; `VERSION_DRIFT` = temuan R2 |
| A5 | `& $r restore --approve RESTORE_SYNTHETIC --target "$env:LOCALAPPDATA\QuantLab\restore-oanat03-a"` | `RESTORE_SHA256_VERIFIED files=4 bytes=…`; `Get-FileHash` tiap berkas = nama berkasnya |

## 4. Lane B — proses mati dan respons hilang

| Langkah | Perintah | Exit | `status` sesudahnya |
|---|---|---|---|
| B1 | `& $r upload --approve WRITE_SYNTHETIC --fault kill:multi-chunk:1:3145728 --trace "$ev\b1.jsonl"` | 75 | `TRANSFER_INCOMPLETE`, `multi-chunk: session-open` |
| B2 | `& $r resume --approve RESUME_SYNTHETIC --fault dropkill:multi-chunk:final --trace "$ev\b2.jsonl"` | 76 | `UNCONFIRMED_REMOTE_COMPLETE`, `multi-chunk: remote-unpinned` |
| B3 | `& $r resume --approve RESUME_SYNTHETIC --fault kill:publication:0:400 --trace "$ev\b3.jsonl"` | 75 | `UPLOADED_NOT_PUBLISHED`, `publication: session-open` |
| B4 | `& $r resume --approve RESUME_SYNTHETIC --trace "$ev\b4.jsonl"` | 0 | `PUBLISHED` |
| B5 | `& $r inspect` | 0 | catat free_bytes (F1) |
| B6 | `& $r restore --approve RESTORE_SYNTHETIC --target "$env:LOCALAPPDATA\QuantLab\restore-oanat03-b"` | 0 | `RESTORE_SHA256_VERIFIED files=4` |
| B7 | `& $r upload --approve WRITE_SYNTHETIC`; `& $r interrupt --approve INTERRUPT_SYNTHETIC`; `& $r resume --approve RESUME_SYNTHETIC` | 2, 2, 2 | ketiganya ditolak dengan `LANE_REFUSED class=RemoteError` (DOC-B7-01); `status` tetap `PUBLISHED` |

**OA-NAT-03 di lane B:** bila B3 atau B4 berakhir exit 2 `class=VersionChanged` sebelum fault terpicu,
catat sebagai sampel OA-NAT-03, jalankan `status` (harus bukan `INCONSISTENT`), lalu ulangi langkah yang sama
dengan nama trace baru (maks. 2 kali per langkah).

Yang dicek di trace:
- `b1.jsonl`: event `fault` (`sent_bytes=3145728`) lalu `fault-exit` 75.
- `b2.jsonl`: `session-put` pertama dengan `body_bytes=0` → `server_range` = `bytes=0-N`, dengan N+1 kelipatan
  262.144 dan ≥ 8.388.608 (yang benar-benar disimpan Google setelah body terpotong). `session-put` data
  berikutnya mulai di `bytes N+1-…` (melanjutkan, bukan dari 0).
- `b3.jsonl` dan `b4.jsonl`: **tidak ada** `session-put` ber-`body_bytes>0` untuk `multi-chunk` (objek lengkap
  tidak diunggah ulang).
- F0 − F1 = jumlah `size` objek unik lane ini (0 + 1 + 26.214.400 + manifest + reservasi, dari event metadata
  terakhir per peran). Lebih besar = duplikat.

## 5. Lane C — putus koneksi di tengah body

| Langkah | Perintah | Harapan |
|---|---|---|
| C1 | `& $r upload --approve WRITE_SYNTHETIC --fault cut:multi-chunk:2:1048576 --trace "$ev\c1.jsonl"` | exit 0 `SYNTHETIC_SHA256_VERIFIED` (atau `VersionChanged` → `resume` seperti lane A) |
| C2 | `& $r status` | `PUBLISHED` |
| C3 | `& $r restore --approve RESTORE_SYNTHETIC --target "$env:LOCALAPPDATA\QuantLab\restore-oanat03-c"` | `RESTORE_SHA256_VERIFIED files=4` |

Di `c1.jsonl`: `fault` (`sent_bytes=1048576`), `ConnectionError`, lalu query `session-put` `body_bytes=0` dengan
`server_range` ≥ 16 MiB − 1, lalu lanjut dari offset itu dalam proses yang sama.

## 6. Analisis OA-NAT-03 (semua trace)

Untuk tiap peran di tiap trace, ambil event `kind=metadata`, `status=200`, urut `seq`: daftar `(t_ms, version,
sha256_prefix)`. Satu baris PowerShell cukup: `Get-Content a1.jsonl | ConvertFrom-Json | ? kind -eq metadata | select seq,t_ms,role,version,sha256_prefix`.

| Pola | Kesimpulan |
|---|---|
| `v` lalu `v+1` untuk peran yang sama tanpa request tulis ke objek itu di antaranya, lalu stabil | **H1** (kenaikan versi asinkron) terkonfirmasi untuk sampel itu; catat jeda `t_ms` sejak respons upload terakhir |
| Versi pernah turun (mis. `2` lalu `1`) | **H2** (baca metadata tidak monoton) |
| `sha256_prefix` `null` lalu terisi bersamaan dengan kenaikan versi | catatan tambahan untuk H1 (checksum diisi belakangan) |
| Penolakan `class=RemoteError reason=Remote metadata conflicts…` tanpa transisi versi | **H3 / lain**: hentikan, kirim trace ke engineering |
| Tidak ada penolakan dan tidak ada transisi di semua lane | **NOT REPRODUCED** (bukan bukti tidak ada) |

## 7. Kondisi penghentian

Hentikan seluruh runbook, kumpulkan bukti, laporkan bila:
- kode keluar tidak sesuai tabel (selain penolakan `VersionChanged` yang diizinkan di atas);
- `status` = `INCONSISTENT`, atau `VERSION_DRIFT` di luar langkah A4;
- `status` = `PUBLISHED` setelah exit ≠ 0, atau bukan `PUBLISHED` setelah exit 0;
- satu perintah > 10 menit (Ctrl+C, lalu `status`);
- exit 4 dua kali berturut-turut (jeda 5 menit), `AUTHORIZATION_REQUIRED_OR_REFUSED`, atau penolakan kapasitas;
- peramban meminta akun atau izin lain selain akun owner dengan scope `drive.file`;
- trace memuat `http`, `@`, `upload_id`, `Bearer`, atau path Windows (`Select-String`).

Jangan pernah: menjalankan perintah ini tanpa `--lane`, menyentuh `DriveOAuth` asli, menghapus apa pun di
Drive, atau mengulang suite sampai lulus.

## 8. Bukti yang dikumpulkan

Simpan di `reports/owner_evidence_<tanggal>_oanat03/` (tanpa token, ID Drive, email, URL sesi):
1. SHA kode, hash dua berkas, versi Python, `pip check`, output pytest langkah 1.7.
2. Transkrip per perintah: jam, perintah (tanpa path pribadi), stdout/stderr, exit code.
3. Semua `*.jsonl` trace (sudah tersanitasi; cek ulang dengan `Select-String` di §7).
4. Semua baris `LANE_STATUS`, free_bytes F0/F1 per lane, output `restore`, `Get-FileHash` berkas restore.
5. `icacls` folder lane dengan SID disamarkan.
6. Tabel analisis §6 per peran per trace.

## 9. Kriteria

**PASS** (mekanisme recovery native) bila semua terpenuhi:
- Lane B: exit 75 → 76 → 75 → 0 (boleh diselingi penolakan `VersionChanged` yang terdokumentasi), status
  `TRANSFER_INCOMPLETE` → `UNCONFIRMED_REMOTE_COMPLETE` → `UPLOADED_NOT_PUBLISHED` → `PUBLISHED`; offset
  lanjutan sesuai §4; tanpa unggah ulang `multi-chunk` di B3/B4; F0 − F1 tepat; B6 dan B7 sesuai.
- Lane C: exit 0, trace sesuai §5, restore terverifikasi.
- Lane A: trace terkumpul dan pola §6 bisa ditentukan (termasuk NOT REPRODUCED). OA-NAT-03 tetap OPEN sampai
  engineering memutuskan perbaikan; PASS lane A berarti bukti lengkap, bukan defect tertutup.
- Tidak ada rahasia di trace.

**FAIL** bila salah satu: false success (exit 0 tanpa `PUBLISHED`, atau `PUBLISHED` dengan exit ≠ 0); duplikat
(F0 − F1 lebih besar, `unrecorded-remote`, `INCONSISTENT`); objek `remote-unpinned` diunggah ulang; target
restore yang sudah ada berubah; byte hasil restore tidak cocok; rahasia di trace.

**BLOCKED** bila prasyarat §1 tidak terpenuhi, OAuth/kuota/jaringan/proxy menghalangi sebelum langkah
pertama yang menulis, atau lane tidak bisa dibuat. Laporkan langkah terakhir yang berhasil dan status lane.

## 10. Sesudahnya

Folder Drive lane (±26 MiB tiap lane) dan folder lokal lane tetap ada sebagai bukti. Folder
`restore-oanat03-*` (25 MiB tiap lane) adalah kandidat cleanup, hanya dengan izin owner. Jangan menjalankan
lane lagi untuk "mengulang" hasil: lane yang sudah `PUBLISHED` menolak upload dan itu yang diharapkan.
