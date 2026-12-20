# Rencana seri B22 baru di Helipod (usulan, belum dijalankan)

**Status: menunggu persetujuan owner.** Disusun 20 Desember 2026 setelah IQA menyetujui AUTO-FAIL B22 (#178) dan mewajibkan seri baru 24 jam. Semua waktu dalam UTC. Belum ada perintah di dokumen ini yang dijalankan di host. L8 HOLD. Pilot, historical backtest dan trading tetap NO-GO.

## 1. Memasang perbaikan #179 tanpa mengganti K2 dan tanpa S04c

**Bisa, tanpa K2 baru.**

- Seri B22 tidak berjalan dari K2. Proses seri yang sekarang (PID 7116) menjalankan `C:\QuantLab\wt-fase6\deployment\vps\scripts\Measure-QuantLabClock.ps1`, yaitu worktree alat di `509e2f1`. K2 `44b41c81c2172cb1db05a3d9117e4f86cee7ca30` ada di `wt-s03` dan di instalasi `C:\QuantLab\wt\44b41c81c217`. Keduanya tidak disentuh.
- Rentang `44b41c8..main` tidak mengubah `Measure-QuantLabClock.ps1` maupun `QuantLabVps.psm1`. Jadi, kedua berkas di merge #179 sama dengan versi K2 ditambah diff #179 saja (blob `52d9d6b2…` dan `0339c77c…` di `4945b83`).
- Pasang sebagai worktree alat baru `C:\QuantLab\wt-b22b`, detached di commit merge #179 di main (sekitar 19 MB). Dari worktree ini hanya pengukur dan modulnya yang dijalankan. `Deploy-QuantLabVps.ps1` berisi S04c, tetapi tidak pernah dijalankan: tidak ada `-Apply` dan tidak ada perubahan pada tugas atau hak logon. Karena itu S04c tidak terpasang di host.
- Dampak ke L8: tidak ada. Kandidat tetap 44b41c8, dan pernyataan K4 OWN-20261219-K4 tetap berlaku. Satu catatan untuk IQA: runtime K2 (`Start-QuantLabCollector` langkah 7, `Watch-QuantLabHealth`, V1a) masih memakai parser lama. Parser lama itu fail-closed. Collector mengulang tiap 30 detik sampai `ClockWaitMinutes`, lalu menolak dengan `CLOCK_NOT_READY`. Health mencatat offset "tidak terukur". Jadi, offset kosong tidak membuat K2 berjalan dengan jam yang tidak valid.
- Kalau IQA justru menuntut agar pengukur seri berasal dari pohon kandidat yang sama, perlu K2 baru di atas main. Dampaknya: kandidat L8 berubah, perlu pernyataan K4 baru, dan S04c ikut terpasang, padahal tes Apply Linux-nya belum dijalankan (keputusan O-8: S04c baru dipasang sesudah L8). Rencana ini tidak memilih jalur itu.

## 2. Seri lama (PID 7116 dan cek silang PID 2156, `-Hours 26`, berakhir ±10:15 UTC)

Seri lama tidak wajib dihentikan, karena seri baru menulis ke folder dan CSV baru. Ada dua kendala. Peluncur menolak berjalan selama proses `Measure-QuantLabClock` atau `Cek-SilangJam` mana pun masih hidup. Selain itu, dua pengukur yang berjalan bersamaan mempersulit pembacaan jeda.

- **Usulan:** biarkan seri lama selesai sendiri (±10:16 UTC = 17:16 WIB). #179 masih draft dan perlu merge, jadi waktu ini kemungkinan besar tidak menunda seri baru.
- Jika #179 sudah merge dan diverifikasi sebelum 10:15, owner boleh memilih menghentikan PID 7116 dan 2156 saja (blok B opsi 2). Data sesudah 03:31:59 tidak dinilai, jadi menghentikannya tidak mengubah hasil.
- Arsip bukti dibuat sesudah kedua proses berhenti. Salin seluruh berkas tingkat atas ke `arsip-final-<UTC>`, buat SHA256SUMS, lalu buktikan bahwa salinan penilaian 03:33 adalah awalan byte-persis dari CSV final (tanpa koreksi). Terakhir, set semua berkas menjadi read-only. Folder `bukti-20261220T033326Z` dan isinya tidak diubah. Salinannya ada di repo (#178, commit `418ec90`).

## 3. Urutan perintah (Windows PowerShell, sesi RDP Administrator)

Jalankan blok demi blok. Berhenti pada galat pertama.

### Blok A: prasyarat (read-only)

```powershell
$ErrorActionPreference = 'Stop'
$git = 'C:\Program Files\Git\cmd\git.exe'
$K2  = '44b41c81c2172cb1db05a3d9117e4f86cee7ca30'
$M   = '<SHA commit merge #179 di main>'
& $git -C C:\QuantLab\dev fetch origin main
& $git -C C:\QuantLab\dev merge-base --is-ancestor 4945b83fc262b5d03ae3c4fb824e8fa785476a07 $M; if ($LASTEXITCODE) { throw '#179 tidak ada di M' }
& $git -C C:\QuantLab\dev merge-base --is-ancestor $M origin/main; if ($LASTEXITCODE) { throw 'M bukan bagian main' }
if ((& $git -C C:\QuantLab\wt-s03 rev-parse HEAD).Trim() -ne $K2) { throw 'wt-s03 bukan K2' }
& $git -C C:\QuantLab\wt-s03 status --porcelain   # harus kosong
Get-FileHash -Algorithm SHA256 C:\QuantLab\wt\44b41c81c217\deployment\vps\scripts\*.ps* |
    Export-Csv -NoTypeInformation "$env:TEMP\k2-sebelum.csv"   # dibandingkan lagi di blok D
```

### Blok B: seri lama

```powershell
$lama = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -match 'Measure-QuantLabClock|Cek-SilangJam' }
$lama | Select-Object ProcessId, CreationDate, CommandLine | Format-List
# Opsi 1 (usulan): ulangi perintah di atas sampai kosong, sesudah ±10:16 UTC.
# Opsi 2 (hanya atas keputusan owner): hentikan tepat dua PID itu, setelah baris CommandLine-nya dicek.
#   Stop-Process -Id 7116, 2156
#   "{0} dihentikan PID 7116/2156 (seri lama AUTO-FAIL, keputusan owner, sebelum seri baru)" -f [DateTime]::UtcNow.ToString('o') |
#       Add-Content C:\QuantLab\evidence\b22-20261219\jalan.log
```

### Blok C: arsip bukti lama tanpa koreksi

```powershell
$ev = 'C:\QuantLab\evidence\b22-20261219'
if (Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -match 'Measure-QuantLabClock|Cek-SilangJam' }) { throw 'proses masih jalan' }
$arc = Join-Path $ev ('arsip-final-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ'))
New-Item -ItemType Directory -Path $arc | Out-Null
Get-ChildItem -LiteralPath $ev -File | Copy-Item -Destination $arc
$sums = Get-ChildItem -LiteralPath $arc -File | Sort-Object Name |
    ForEach-Object { '{0}  {1}' -f (Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash.ToLower(), $_.Name }
[IO.File]::WriteAllText((Join-Path $arc 'SHA256SUMS'), (($sums -join "`n") + "`n"), (New-Object Text.UTF8Encoding($false)))
foreach ($p in @(@('b22-clock-series.csv', "clock-series-$env:COMPUTERNAME.csv"), @('b22-clock-crosscheck.csv', 'clock-crosscheck.csv'))) {
    $a = [IO.File]::ReadAllBytes((Join-Path $ev "bukti-20261220T033326Z\$($p[0])"))
    $b = [IO.File]::ReadAllBytes((Join-Path $arc $p[1]))
    if ($b.Length -lt $a.Length -or -not [Linq.Enumerable]::SequenceEqual([byte[]]$a, [byte[]]$b[0..($a.Length - 1)])) { throw "BUKAN_AWALAN $($p[1])" }
    "OK awalan byte-persis: $($p[1]) ($($a.Length) dari $($b.Length) byte)"
}
Get-ChildItem -LiteralPath $ev -Recurse -File | ForEach-Object { $_.IsReadOnly = $true }
Get-Content (Join-Path $arc 'SHA256SUMS')
```

### Blok D: worktree alat #179, konfigurasi dan folder bukti baru

```powershell
$wt  = 'C:\QuantLab\wt-b22b'
& $git -C C:\QuantLab\dev worktree add --detach $wt $M
foreach ($f in 'deployment/vps/scripts/Measure-QuantLabClock.ps1', 'deployment/vps/scripts/QuantLabVps.psm1') {
    $x = (& $git -C $wt rev-parse "4945b83fc262b5d03ae3c4fb824e8fa785476a07:$f").Trim()
    $y = (& $git -C $wt rev-parse "HEAD:$f").Trim()
    $z = (& $git -C $wt hash-object $f).Trim()
    if ($x -ne $y -or $y -ne $z) { throw "versi terpasang $f bukan #179" }
    "OK $f blob $y"
}
$old = Import-Csv "$env:TEMP\k2-sebelum.csv"
$new = Get-FileHash -Algorithm SHA256 C:\QuantLab\wt\44b41c81c217\deployment\vps\scripts\*.ps*
if (Compare-Object $old.Hash $new.Hash) { throw 'instalasi K2 berubah' }
$cfg0 = 'C:\QuantLab\config\vps.config.b22.psd1'
$cfg  = 'C:\QuantLab\config\vps.config.b22-20261220.psd1'
$ev2  = 'C:\QuantLab\evidence\b22-20261220'
$t = [IO.File]::ReadAllText($cfg0)
if (([regex]::Matches($t, [regex]::Escape("'C:\QuantLab\evidence\b22-20261219'"))).Count -ne 1) { throw 'Evidence tidak unik' }
if (Test-Path $cfg) { throw 'konfigurasi sudah ada' }
[IO.File]::WriteAllText($cfg, $t.Replace("'C:\QuantLab\evidence\b22-20261219'", "'$ev2'"), (New-Object Text.UTF8Encoding($false)))
New-Item -ItemType Directory -Path $ev2 | Out-Null
Copy-Item $cfg $ev2
Get-FileHash -Algorithm SHA256 $cfg, (Join-Path $wt 'deployment\vps\scripts\Measure-QuantLabClock.ps1'), (Join-Path $wt 'deployment\vps\scripts\QuantLabVps.psm1') |
    Export-Csv -NoTypeInformation (Join-Path $ev2 'alat-hash.csv')
$R = 'origin/main'   # sesudah #178 merge; sebelum itu: origin/claude/b22-penilaian-20261220
& $git -C C:\QuantLab\dev fetch origin
$isi = (& $git -C C:\QuantLab\dev show "${R}:reports/fase6_20261219/Mulai-SeriJam-20261220.ps1") -join "`r`n"
[IO.File]::WriteAllText('C:\QuantLab\tools\Mulai-SeriJam-20261220.ps1', $isi + "`r`n", (New-Object Text.UTF8Encoding($false)))
Get-FileHash -Algorithm SHA256 C:\QuantLab\tools\Mulai-SeriJam-20261220.ps1 | Export-Csv -NoTypeInformation -Append (Join-Path $ev2 'alat-hash.csv')
```

Hanya `Paths.Evidence` yang berbeda dari konfigurasi B22 lama: ambang 0,1 detik dan `NtpServers` time1–5 tidak berubah. Konfigurasi produksi `vps.config.psd1` tidak disentuh.

### Blok E: mulai seri baru (CSV baru)

```powershell
& C:\QuantLab\tools\Mulai-SeriJam-20261220.ps1 -Worktree $wt -ConfigPath $cfg -Evidence $ev2 -Hours 30 -Baru
Start-Sleep -Seconds 90
Get-Content (Join-Path $ev2 "clock-series-$env:COMPUTERNAME.csv")   # baris 1 header, baris 2: synced True, offset numerik
Test-Path (Join-Path $ev2 "clock-series-$env:COMPUTERNAME.csv.errors.log")   # diharapkan False
```

Catat `utc` baris data pertama (= awal rentang). Peluncur menolak berjalan bila CSV sudah ada, bila folder bukti tidak cocok dengan konfigurasi, atau bila masih ada proses seri lain. Ini uji native Windows pertama untuk kode #179. Jika baris pertama tidak valid, hentikan proses dan laporkan ke IQA. Jangan memperbaiki CSV.

### Blok F: reboot terjadwal di dalam seri (syarat perubahan boot)

Jadwalkan 1–3 jam sesudah blok E, di luar jendela Windows Update. Kalau jeda reboot gagal, kerugiannya kecil dan seri bisa diulang lebih awal atas disposisi IQA.

```powershell
$csv2 = Join-Path $ev2 "clock-series-$env:COMPUTERNAME.csv"
$n = (Get-Content $csv2).Count
while ((Get-Content $csv2).Count -eq $n) { Start-Sleep -Seconds 5 }   # tunggu sampel baru, lalu langsung reboot
$last = (Import-Csv $csv2)[-1].utc
"reboot_terjadwal_B22b perintah_utc={0} sampel_terakhir={1} batas_sampel_berikut={2}" -f [DateTime]::UtcNow.ToString('o'), $last,
    ([DateTimeOffset]::Parse($last).AddSeconds(600).UtcDateTime.ToString('o')) | Add-Content (Join-Path $ev2 'jalan.log')
shutdown.exe /r /t 0 /c "B22b reboot terjadwal"
```

Sesudah boot, login RDP secepatnya. Jangan menjalankan `w32tm /resync`. Pemeriksaan read-only boleh: `w32tm /query /status`. Lalu jalankan:

```powershell
$wt = 'C:\QuantLab\wt-b22b'; $cfg = 'C:\QuantLab\config\vps.config.b22-20261220.psd1'; $ev2 = 'C:\QuantLab\evidence\b22-20261220'
& C:\QuantLab\tools\Mulai-SeriJam-20261220.ps1 -Worktree $wt -ConfigPath $cfg -Evidence $ev2 -Hours 26
```

Sampel pertama sesudah boot harus tercatat paling lambat 600 detik sesudah sampel terakhir. Targetkan peluncuran paling lambat 480 detik, karena satu ulangan #179 bisa menambah 60 detik. Pada B22 lama jedanya 415,8 detik. Sampel `synced=False` tetap AUTO-FAIL, jadi jangan meluncurkan sebelum `Source` menunjuk time1–5.tencentyun.com. Kalau batas 600 detik tidak terpenuhi, catat dan laporkan ke IQA. Jangan menyusun ulang CSV.

### Blok G: penilaian (paling cepat pada awal rentang + 24 jam)

Gunakan blok 1 [PERSIAPAN_PENILAIAN_B22.md](PERSIAPAN_PENILAIAN_B22.md) dengan `$ev = $ev2`, `$cfg = $cfg` dan `$test = "$wt\deployment\vps\scripts\Test-QuantLabVpsAcceptance.ps1"`. Ganti pemeriksaan baris pertama dengan `utc` yang dicatat di blok E. Salin juga `*.csv.errors.log` bila ada. Kriteria AUTO-PASS #173 tidak berubah. Validator di M sama dengan versi #173, karena #179 tidak mengubah validator. Baris `OFFSET_UNMEASURED` ditolak V1b. Blok 2 (dry-run dan preflight) tetap menunggu izin cakupan dari owner. Penutupan B22 memerlukan pernyataan owner "tanpa resync manual" untuk rentang baru dan tinjauan IQA.

## Risiko

- Sign out Administrator menghentikan proses WMI. Gunakan Disconnect.
- Reboot oleh Windows Update di luar jadwal: catat dan ikuti blok F bagian sesudah boot.
- Kode #179 baru diuji di PowerShell Linux. Blok E adalah uji native pertama, dan jalur ulangan (offset tak terukur) belum pernah terjadi di host.
