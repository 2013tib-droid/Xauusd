# Launch Acceleration A–F · 20 Desember 2026

Basis main `83a6aceda487620cdce389e6e2c5d51588e38df5` (#181). Owner menyampaikan prompt VPS Paket A sudah dikirim. Tidak ada akses host dari sesi ini, tidak ada gate ditutup, tidak ada deployment, backup transfer, akuisisi, pilot, backtest, holdout, order atau trading. Target 22 Des adalah sasaran, bukan komitmen kelulusan.

## Dua delivery berbeda

1. **Demo MVP sintetis privat**: sudah diimplementasi di [web/quantlab/private](../web/quantlab/private/README.md). UAT Windows owner masih PENDING; tidak butuh MT5, data broker atau kelulusan B22. Boleh disiapkan offline; jangan menjalankan di Helipod saat seri B22/L8 sensitif tanpa persetujuan operator. Jangan membuka port atau melakukan tunnel.
2. **Pilot Progres 8**: [runbook diagnostik dua jam](PROGRES8_PILOT_DEMO_HELIPOD_C_RUNBOOK_20261219.md), NO-GO sampai seluruh gate dan mandat tertulis. Read-only DEMO, bukan EA atau signal produksi. Fase riset terpisah.

## A — VPS native (DELEGATED)

Owner sudah mengirim prompt ke pelaksana VPS. Status mulai seri baru belum dikonfirmasi. #178: seri 24,13 jam 290 sampel AUTO-FAIL karena satu offset kosong; 289 terukur, maks 28,848 ms; tidak mengubah hasil lama. #179 sudah merged. Ikuti [rencana seri B22 baru](fase6_20261219/RENCANA_SERI_B22_BARU_20261220.md) dengan mandat owner: worktree alat terpisah, arsip bukti lama, CSV baru, reboot 1–3 jam sesudah mulai (target gap 480 s, batas 600 s), >=24 jam dan pernyataan tanpa resync manual. K2 `44b41c8` dan K4/K5 tetap. L8 HOLD sampai B22 diterima IQA dan owner. V3/V4 menurut runbook; 150 ms, idle 0/30, kontrol >=1/10 gagal, 0 worker yatim. Jangan rerun sampai hijau.

## B — Finalisasi PR repo

- [#182](https://github.com/2013tib-droid/Xauusd/pull/182) head `f7f04d3`: delta satu workflow, lima nama kasus wajib DEPLOY-S15-01, tolak skip/xfail. Job Linux khusus success, Situs & Uji masih berjalan pada snapshot. Tidak ada perubahan host; tunggu semua required CI dan keputusan merge owner.
- [#183](https://github.com/2013tib-droid/Xauusd/pull/183) head `d268ef6`: marker galat pemantau dicatat UTC, cleanup basetemp terbatas. Delta penilai `assess_wrapper` belum menangani `galat_pemantau`. Bila enumerasi proses gagal, absence of evidence bukan clean. [Komentar integrasi](https://github.com/2013tib-droid/Xauusd/pull/183#issuecomment-7884722582) meminta disposisi bukti/tes satu regresi sebelum pemakaian formal; jangan ubah ambang, jumlah run atau K2. CI masih berjalan. Tidak ada merge dilakukan sesi ini.

## C — S04c/S15 pasca-L8 (HANDOFF READY)

[#174](https://github.com/2013tib-droid/Xauusd/pull/174) dan [#177](https://github.com/2013tib-droid/Xauusd/pull/177) merged; #182 masih pending. O-8 menunda apply hingga sesudah L8. Rujukan: [INSTALL_RUNBOOK](../deployment/vps/docs/INSTALL_RUNBOOK.md), [DEPLOY-S15-01](../deployment/vps/tests/DEPLOY-S15-01.md), [rollback](../deployment/vps/docs/ROLLBACK_DECOMMISSION.md).
- Sesudah B22 dan V3/V4 diterima, minta approval SHA40 kandidat baru yang memuat perbaikan S04c; IQA harus menentukan transfer bukti lama, bukan otomatis. Simpan K2, worktree, venv, config, manifest, dan bukti lama.
- Sebelum Apply (persetujuan baru), gunakan checkout kandidat bersih/detached, backup config/current/tasks privat, ekspor kebijakan hak pengguna dengan `secedit /export /cfg <evidence> /areas USER_RIGHTS`. R3 tidak mencatat nilai hak batch sebelumnya sehingga perlu bukti ini untuk rollback terarah oleh owner. Jangan menerapkan policy penuh secara membabi buta. Collector.Enabled/Mt5.AutoStart tetap false, tanpa mandat; pastikan margin disk pasca-worktree/venv tetap >=42 GiB, batas preflight L8 40 tetap.
- Hanya sesudah otorisasi konfigurasi SHA kandidat baru, dry-run `Deploy-QuantLabVps.ps1 -ConfigPath $cfg -PlanOut <private plan>`. Periksa seluruh perubahan yang direncanakan. Jangan lanjut jika di luar cakupan. Kemudian dengan izin Apply: `-Apply -Only S04` (memuat S04c), `-Apply -Only S12,S13` (checkout/venv/current kandidat), ulang dry-run dan cek hak/disk, `-Apply -Only S15`. Tiap nonzero stop, simpan bukti; jangan rerun demi hijau.
- Penerimaan: dry-run penuh exit 0; semua SID hak batch sebelumnya tetap, hanya quantlab ditambahkan, privilege lain tidak berubah; task principal quantlab Limited dan action sesuai SHA/args, Health/LogRotate S4U enabled dengan output segar dua interval; Collector/MT5Terminal Interactive disabled, tidak meluncurkan proses. V0a/b bukan penerimaan final. V1–V8 dan review/mandat tetap berlaku. Rollback R1/R2 kanonik dengan owner, pertahankan bukti; jangan hapus raw atau memulihkan hak tanpa persetujuan.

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

## Keputusan owner minimum

1. Konfirmasi status/persetujuan seri baru dari pelaksana A, dan jendela reboot.
2. Merge #182 setelah CI/aturan repo, #183 setelah disposisi integrasi dan CI; review bukan izin host.
3. Pilih slot UAT Demo MVP tanpa mengganggu B22/L8 (atau Windows terpisah).
4. Setelah V3/V4 diterima, kandidat baru dan cakupan Apply S04/S12/S13/S15.
5. D: keputusan independensi/cap biaya/retensi dan scope terpisah; tidak ada pembelian/upload otomatis.
6. E: provider, kustodian, mandat metadata-only dan protokol B19; belum perlu harga.

Tidak ada pengujian native atau pengujian software baru di sesi integrasi dokumentasi ini. Hasil CI di atas snapshot GitHub, bukan hasil uji yang dijalankan sendiri.
