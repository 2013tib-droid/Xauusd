# Launch Acceleration A–F · 20 Desember 2026

**Pembaruan setelah #189.** Status PR dan seri di A/B serta daftar keputusan lama adalah riwayat. #182, #183, #184, #185, #187–189 sudah merged. Jangan mengulang B22b atau gladi. Ikuti [B22c](fase6_20261219/RUNBOOK_B22C.md), lalu [L8](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md) dengan alat yang disetujui termasuk koreksi #189. L8 HOLD, deployment dan pilot NO-GO. Untuk O-8 gunakan C di bawah.

Basis main `83a6aceda487620cdce389e6e2c5d51588e38df5` (#181). Owner menyampaikan prompt VPS Paket A sudah dikirim. Selama sprint berjalan, #184 (OPEN) melaporkan hasil native terbaru dan mengubah Master Log/progres.html v2.12; PR handoff ini hanya menyentuh laporan agar tidak konflik, tidak menimpa bukti #184. Tidak ada akses host dari sesi ini, tidak ada gate ditutup, tidak ada deployment, backup transfer, akuisisi, pilot, backtest, holdout, order atau trading. Target 22 Des adalah sasaran, bukan komitmen kelulusan.

## Dua delivery berbeda

1. **Demo MVP sintetis privat**: sudah diimplementasi di [web/quantlab/private](../web/quantlab/private/README.md). UAT Windows owner masih PENDING; tidak butuh MT5, data broker atau kelulusan B22. Boleh disiapkan offline; jangan menjalankan di Helipod saat seri B22/L8 sensitif tanpa persetujuan operator. Jangan membuka port atau melakukan tunnel.
2. **Pilot Progres 8**: [runbook diagnostik dua jam](PROGRES8_PILOT_DEMO_HELIPOD_C_RUNBOOK_20261219.md), NO-GO sampai seluruh gate dan mandat tertulis. Read-only DEMO, bukan EA atau signal produksi. Fase riset terpisah.

## A — VPS native (RUNNING menurut PR #184; host tidak diakses sesi ini)

Owner sudah mengirim prompt ke pelaksana VPS. [#184](https://github.com/2013tib-droid/Xauusd/pull/184) melaporkan seri baru di wt-b22b merge #179 05e4685, baris pertama 20 Des 09:37:25Z (16:37 WIB), 6/6 sinkron hingga 10:02Z, |offset| ≤ 4,5 ms, tanpa errors.log. Reboot dijadwalkan 11:00Z (18:00 WIB), paling awal penilaian 21 Des 09:37:25Z (16:37 WIB) jika bukti tetap valid. C: 45,9 GiB, alat 83a6ace bersih, kontrol 060ab84 bersih dan pip check OK. #184 masih OPEN, bukti host dilaporkan pelaksana, bukan diukur sesi ini. #178: seri 24,13 jam 290 sampel AUTO-FAIL karena satu offset kosong; 289 terukur, maks 28,848 ms; tidak mengubah hasil lama. #179 sudah merged. Ikuti [rencana seri B22 baru](fase6_20261219/RENCANA_SERI_B22_BARU_20261220.md) dengan mandat owner: worktree alat terpisah, arsip bukti lama, CSV baru, reboot 1–3 jam sesudah mulai (target gap 480 s, batas 600 s), >=24 jam dan pernyataan tanpa resync manual. K2 `44b41c8` dan K4/K5 tetap. L8 HOLD sampai B22 diterima IQA dan owner. V3/V4 menurut runbook; 150 ms, idle 0/30, kontrol >=1/10 gagal, 0 worker yatim. Jangan rerun sampai hijau.

## B — Finalisasi PR repo

- [#182](https://github.com/2013tib-droid/Xauusd/pull/182) head `f7f04d3`: delta satu workflow, lima nama kasus wajib DEPLOY-S15-01, tolak skip/xfail. Job Linux khusus success, Situs & Uji masih berjalan pada snapshot. Tidak ada perubahan host; tunggu semua required CI dan keputusan merge owner.
- [#183](https://github.com/2013tib-droid/Xauusd/pull/183) head `d268ef6`: marker galat pemantau dicatat UTC, cleanup basetemp terbatas. Delta penilai `assess_wrapper` belum menangani `galat_pemantau`. Bila enumerasi proses gagal, absence of evidence bukan clean. [Komentar integrasi](https://github.com/2013tib-droid/Xauusd/pull/183#issuecomment-7884722582) meminta disposisi bukti/tes satu regresi sebelum pemakaian formal; jangan ubah ambang, jumlah run atau K2. CI masih berjalan. Tidak ada merge dilakukan sesi ini.

## C — S04c/S15 pasca-L8 · O-8 menunggu owner

[Hasil sebelumnya](fase6_20261219/LAPORAN_O3_O10_20261219.md) menunjukkan hak batch belum ada. S04 user dan S14 sudah dikerjakan. #174/#177/#182 menyediakan implementasi dan uji [DEPLOY-S15-01](../deployment/vps/tests/DEPLOY-S15-01.md). Jangan ulang instalasi awal.

**Keputusan privat sebelum perubahan.** Owner catat nama, UTC, host, jendela, pelaksana dan referensi PASS formal B22c serta V3/V4 pada K2 lama. IQA nyatakan per gate apakah bukti berlaku pada kandidat atau perlu validasi ulang, lalu owner terima disposisinya. Antara dua SHA di bawah tidak ada delta di xauusd, requirements* dan deployment/vps/pins. Skrip deployment dan pengukuran jam berubah. Kesamaan runtime tidak memindahkan PASS. Jika perlu uji ulang, tahan tahap yang bergantung padanya sampai diterima. Owner tetapkan SHA40 baru, izin checkout/config, cakupan Apply per tahap dan rollback yang diizinkan. Jika ditolak, ditunda atau SHA lain dipilih, STOP dan rekonsiliasi ulang. B9/L7 dan V7 terpisah.

**Operator Administrator**, PowerShell dari checkout alat terpisah, bersih dan detached di merge #189. Jangan gunakan bootstrap lama. Jalankan satu tahap per persetujuan dalam sesi yang sama, simpan transkrip privat, exit dan UTC tiap langkah. Jangan jalankan tahap berikut saat syarat belum terpenuhi.

~~~powershell
$ErrorActionPreference = 'Stop'
$old = '44b41c81c2172cb1db05a3d9117e4f86cee7ca30'
$sha = 'e120a91f73011d4dcba9078798b8dc88ac9197a1'
$head = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $head -ne $sha) { throw 'SHA alat' }
$dirty = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Checkout alat' }
git symbolic-ref -q HEAD
if ($LASTEXITCODE -ne 1) { throw 'Harus detached' }
$scripts = (Resolve-Path .\deployment\vps\scripts).Path
$d = Join-Path $scripts 'Deploy-QuantLabVps.ps1'
$cfg = 'C:\QuantLab\config\vps.config.psd1'
$c = Import-PowerShellDataFile $cfg
$current = Join-Path $c.Paths.State 'current.json'
if ($c.Candidate.Sha -ne $old -or (Get-Content $current -Raw | ConvertFrom-Json).sha -ne $old -or $c.Collector.Enabled -or $c.Mt5.AutoStart) { throw 'Baseline berbeda' }
$ev = Read-Host 'Path absolut folder bukti privat baru di luar repo'
New-Item -ItemType Directory -Path $ev | Out-Null
Copy-Item $cfg,$current -Destination $ev
Get-ScheduledTask | Where-Object TaskPath -eq '\QuantLab\' | ForEach-Object {
    Export-ScheduledTask -TaskPath $_.TaskPath -TaskName $_.TaskName | Out-File (Join-Path $ev ($_.TaskName+'.xml'))
}
secedit /export /cfg "$ev\before.inf" /areas USER_RIGHTS
if ($LASTEXITCODE -ne 0) { throw 'Ekspor hak gagal' }
~~~

Konfirmasi inventaris tugas termasuk yang belum ada, cadangan, manifest, K2 dan venv lama utuh, tanpa mandat/proses aktif. Pastikan margin C: ≥42 GiB juga sesudah alokasi checkout dan venv. Dengan izin config ubah **hanya** Candidate.Sha di file produksi menjadi nilai literal $sha. Verifikasi diff, profil C: dan NTP tetap. Exit dry-run 10 hanya untuk rencana yang disetujui, 0 berarti sesuai (lewati perubahan yang sudah sesuai). Exit lain, GAGAL, drift atau Apply nonzero berarti STOP dan simpan bukti, tanpa rerun demi hijau.

~~~powershell
$c = Import-PowerShellDataFile $cfg
if ($c.Candidate.Sha -ne $sha -or $c.Collector.Enabled -or $c.Mt5.AutoStart -or (Get-PSDrive C).Free -lt 42GB) { throw 'Config/disk' }
& $d -ConfigPath $cfg -PlanOut "$ev\awal.txt"
$LASTEXITCODE
~~~

Hanya S04c, S12, S13/S13b dan S15 boleh direncanakan. S04 dan S04b wajib sudah sesuai karena filter S04 mencakup ketiganya. Setelah persetujuan Apply masing-masing tahap berikut, periksa hasil sebelum lanjut.

~~~powershell
& $d -ConfigPath $cfg -Apply -Only S04
if ($LASTEXITCODE -ne 0) { throw 'S04' }
secedit /export /cfg "$ev\after.inf" /areas USER_RIGHTS
if ($LASTEXITCODE -ne 0) { throw 'Ekspor hak gagal' }
(Get-LocalUser quantlab).SID.Value
Compare-Object (Get-Content "$ev\before.inf") (Get-Content "$ev\after.inf")
~~~

Semua SID lama tetap, hanya SID quantlab ditambahkan ke SeBatchLogonRight. Hak lain dan grup tetap. Jika ada deny efektif atau GPO membatalkan hak, STOP.

~~~powershell
& $d -ConfigPath $cfg -Apply -Only S12,S13
if ($LASTEXITCODE -ne 0) { throw 'S12/S13' }
& $d -ConfigPath $cfg -PlanOut "$ev\pra-s15.txt"
$LASTEXITCODE
~~~

S01–S14 sesuai, termasuk S03 ≥42 GiB, hak batch, HEAD bersih, pip check dan current.json kandidat. Hanya S15 boleh tersisa. Gunakan skrip worktree kandidat seperti [instalasi §6](../deployment/vps/docs/INSTALL_RUNBOOK.md), batasi Apply ke S15 dengan izin khusus. Tetapkan $d dahulu. Jika sudah sesuai, lewati blok Apply.

~~~powershell
$target = Join-Path $c.Paths.Worktrees $sha.Substring(0,12)
$d = Join-Path $target 'deployment\vps\scripts\Deploy-QuantLabVps.ps1'
~~~

~~~powershell
& $d -ConfigPath $cfg -Apply -Only S15
if ($LASTEXITCODE -ne 0) { throw 'S15' }
~~~

~~~powershell
& $d -ConfigPath $cfg -PlanOut "$ev\akhir.txt"
if ($LASTEXITCODE -ne 0) { throw 'V0a' }
Get-ScheduledTask -TaskPath '\QuantLab\' | Format-List TaskName,State,Principal,Actions,Triggers
Get-ScheduledTask -TaskPath '\QuantLab\' | Get-ScheduledTaskInfo
$csv = Read-Host 'Salinan CSV B22c diterima dan terverifikasi'
& "$scripts\Test-QuantLabVpsAcceptance.ps1" -ConfigPath $cfg -ClockCsv $csv
$LASTEXITCODE
~~~

Operator ekspor XML sesudahnya ke folder terpisah, cocokkan principal quantlab Limited, executable, working directory, argumen SHA/path config dan trigger dengan S15. Health dan LogRotate S4U aktif. Simpan dua interval sukses masing-masing (health-latest.json dan health JSONL sesuai Health.IntervalMinutes, LogRotate harian 00.15 waktu host dengan riwayat scheduler, LastTaskResult 0 dan hasil rotasi). Mulai observasi saat registrasi. Collector dan MT5Terminal Interactive disabled, tanpa proses. IQA periksa [V0–V8](../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md), ringkasan, preflight dan SHA256SUMS. Owner catat keputusan sebelum [pilot](PROGRES8_PILOT_DEMO_HELIPOD_C_RUNBOOK_20261219.md). V0a/b saja belum cukup.

**Rollback dengan persetujuan owner** sesuai [R1/R2](../deployment/vps/docs/ROLLBACK_DECOMMISSION.md). Gunakan skrip dari checkout alat terpisah yang masih sehat, bukan worktree gagal. Simpan kondisi gagal. R1 hentikan dan nonaktifkan tugas terdampak. Untuk R2 hentikan semua tugas, pastikan nol proses, arsipkan mandat di luar State dan pulihkan config lama terverifikasi dengan kedua flag false. Jalankan tiap dry-run dahulu, periksa rencana, lalu hanya Apply yang diizinkan.

~~~powershell
& "$scripts\Stop-QuantLabServices.ps1" -ConfigPath $cfg -All -IncludeTerminal -Latch -Reason 'O-8 rollback'
if ($LASTEXITCODE -notin 0,10) { throw 'Rencana stop gagal' }
~~~

~~~powershell
# Setelah review dan izin stop
& "$scripts\Stop-QuantLabServices.ps1" -ConfigPath $cfg -All -IncludeTerminal -Latch -Reason 'O-8 rollback' -Apply
if ($LASTEXITCODE -ne 0) { throw 'Stop' }
~~~

~~~powershell
# Setelah verifikasi stop dan pemulihan config K2 lama
& "$scripts\Remove-QuantLabVps.ps1" -ConfigPath $cfg -Mode Rollback -ToSha $old
if ($LASTEXITCODE -notin 0,10) { throw 'Rencana R2 gagal' }
~~~

~~~powershell
# Hanya bila B01–B03 sesuai dan R2 disetujui
& "$scripts\Remove-QuantLabVps.ps1" -ConfigPath $cfg -Mode Rollback -ToSha $old -Apply
if ($LASTEXITCODE -ne 0) { throw 'R2' }
~~~

R2 mengubah current.json saja. Verifikasi config/current/HEAD/venv lama dan tugas terhadap inventaris awal. Bila S15 sebelumnya belum terpasang, biarkan tugas baru nonaktif dan laporkan selisih. Registrasi ulang hanya jika baseline memerlukannya, hak batch sah dan owner mengizinkan `& $d -ConfigPath $cfg -Apply -Only S15` dengan target lama dan $d dari checkout alat sehat. Dry-run penuh dan catat sisa rencana. Pertahankan HALT. R3 tidak merekam hak batch lama. Pemulihan terarah oleh admin hanya dengan izin owner dan pembandingan ekspor terbaru terhadap before/after, tanpa impor policy penuh, tanpa menimpa perubahan pihak lain. Jangan hapus bukti atau raw.

## D — B7 backup independen (HANDOFF READY; BLOCKED eksekusi)

Rujukan [OAUTH_RESTORE](../deployment/vps/docs/OAUTH_RESTORE.md) §3, [native handoff](XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md) §N6, [B7 acceptance](XAUUSD_CLOUD1_DRIVE_REVIEW_B7_20261212.md) §8.2. B4 laptop diterima terbatas bukan B7. Drive utama; S3 kandidat, belum ada persetujuan pembelian.
- Owner pilih account S3 independen, region, cap biaya, retensi, MFA, bucket private/versioned, IAM no-delete/overwrite, mesin/account verifier berbeda dan tanpa akses ke primary Drive; izin terpisah untuk scope manifest, hak broker/transfer. G1-SEALED, mixed holdout dan PII excluded.
- Setelah mandat metadata-only privat: `python -m scripts.low_storage.owner_backup --dry-run --root <private-dev-root> --bucket <approved-bucket>` hanya inventaris pin G1-DEV, bukan upload/approval. Existing library backup/restore terbatas dua file G1; bukan writer N6. SDK AWS/IAM/writer arsip N6 masih gap C1-25; jangan memasang SDK ad hoc.
- Manifest: `New-QuantLabManifest.ps1 -Root <approved-folder> -Output <outside>\asal.SHA256SUMS`; simpan SHA di kanal owner independen. Setelah restore berizin di mesin lain, `Test-QuantLabManifest.ps1 -Root <restored-folder> -Manifest asal.SHA256SUMS -ExpectedManifestSha256 <owner-hash>` → exit 0, extra=0. Untuk receipt verifier S3, perintah kanonik `python -m scripts.low_storage.backup_attest --inventory <exact-provider-derived-inventory.json> --bucket <bucket> --account <12digits> --region <region> --key <verifier-only-raw-Ed25519-private-key> --primary-access-disabled-evidence <owner-ref>` hanya setelah mandat independen dan dependensi terverifikasi. Jangan log kunci.
- B7 tetap NOT ESTABLISHED sampai custody satu hari penuh, Parquet/manifest restore/replay, count/source/trust/isolation, dua siklus operasional sukses, dan review independen. Eviction dilarang. Jangan memblokir delivery viewer sintetis dengan jalur ini.

## E — PVA-01/B19 (HANDOFF READY; BLOCKED bukti provider)

Tidak perlu kode baru. [Permintaan siap teruskan §1](GATE_UNLOCK_PVA_B19.md) menunggu owner memilih provider/kustodian dan mandat metadata-only Dev [2020-01-01, 2023-01-01) UTC. Minta referensi hak metadata vs harga, feed/revisi/independensi, exact-key manifest atau full closure, D-TZ kedua musim, B19-2021 ketersediaan M1 BID/ASK independen [2021-08-08T22:00Z,2021-08-09T00:00Z) tanpa harga. No raw, akun, ekspor atau holdout. Provider Dukascopy/JForex hanya kandidat; hak belum terbukti.
- Pesan pengantar: Mohon konfirmasi tertulis riset privat XAUUSD Dev 2020–2022 UTC, metadata saja, mengikuti §1 dokumen tersebut. Mohon referensi dokumen resmi, versi/tanggal berlaku dan batas hak. Detail worksheet hanya disalurkan privat oleh kustodian bila berizin. Mohon konfirmasi ketersediaan M1 BID/ASK independen untuk B19-2021 tanpa nilai harga. Jika tidak tersedia, nyatakan tidak tersedia; jangan ekspor atau kirim harga, kredensial, data campuran ataupun holdout.
- Owner juga memilih approve/revise/defer protokol B19 v1 sebelum melihat harga, akui risiko bias berita terdahulu; keputusan sumber/hak/reviewer terpisah. Tidak mengubah status PROPOSED. Rekonsiliasi #149 per [kontrak](continuation_pva01.md): setelah baseline/worksheet/jawaban privat sah, `python -m scripts.dev_evidence_response --baseline awal.json --worksheet permintaan.json --response jawaban.json`; exit 2 konflik stop, 3 minta exact keys, 0 maksimal METADATA_MAPPED_UNVERIFIED. PVA-01 OPEN, B19-2021 PENDING, B19-2026 tersegel. Hak dan izin Dev tetap terpisah. Permintaan belum dikirim.

## F — Launch MVP dan progres (HANDOFF READY)

[README viewer](../web/quantlab/private/README.md) menentukan satu revisi bersih tiga file owner.py, fixture.json, viewer.html; tempatkan di folder privat C:\QuantLabDemo hanya setelah koordinasi operator VPS dan di luar jendela uji sensitif. Di Edge dalam server, `py -3.12 -I owner.py start`, status, buka 127.0.0.1:8765; M5 BUY dan M15 SELL sintetis, dua jurnal UTC, entry/SL/TP, grafik; binding hanya 127.0.0.1; stop melalui UI, status STOPPED, restart/stop CLI dan simpan bukti SHA/UTC. Tidak perlu MT5, data nyata, firewall terbuka atau akses admin. Jangan menjalankan saat L8, jangan mengubah host gate, jangan klaim hasil finansial. UAT Windows belum dilakukan. Jika gagal, stop dan gunakan rollback README; jangan matikan aplikasi lain.
- Prioritas waktu: A terus berjalan; B selesai CI/disposisi; C baru sesudah L8; D/E menunggu keputusan terpisah; F bisa UAT di Windows lain berizin atau slot Helipod yang tidak mengganggu A. Jangan mengganti target pilot menjadi demo trading tanpa otorisasi.
- Hitungan tetap Fase 6 14/17; Progres 7 15/22; 8 NO-GO; 9 0/16 VERIFIED; 10 0/11 READY. Tidak ada penutupan blocker; deployment/pilot/trading tidak diotorisasi.

## Keputusan owner minimum (snapshot sebelum #189, lihat pembaruan di atas)

1. Ikuti enam keputusan #184: pilihan alat L8 (tetap 83a6ace atau sesudah #183 diterima), hentikan seri hanya setelah salinan Blok G dan sebelum L8, izin Blok 2 dan pernyataan tanpa resync manual setelah rentang selesai, jendela firewall O-5 dan L8 bersih, persetujuan kandidat/deploy baru setelah L8, dan izin pilot terpisah. Jangan mendeklarasikan pernyataan untuk rentang yang belum selesai.
2. Merge #182 setelah CI/aturan repo, #183 setelah disposisi integrasi dan CI; review bukan izin host.
3. Pilih slot UAT Demo MVP tanpa mengganggu B22/L8 (atau Windows terpisah).
4. Setelah V3/V4 diterima, kandidat baru dan cakupan Apply S04/S12/S13/S15.
5. D: keputusan independensi/cap biaya/retensi dan scope terpisah; tidak ada pembelian/upload otomatis.
6. E: provider, kustodian, mandat metadata-only dan protokol B19; belum perlu harga.

Master Log/progres.html diperbarui oleh jalur VPS pada #184; setelah merge #184, integrator dapat mencatat tautan laporan ini pada perubahan berikutnya. Tidak ada pengujian native atau pengujian software baru di sesi integrasi dokumentasi ini. Hasil CI di atas snapshot GitHub, bukan hasil uji yang dijalankan sendiri.
