# Checklist pemindahan laptop → Windows VPS

Urut dari atas. Satu baris selesai bila buktinya tersimpan. Bila keluaran berbeda dari harapan, **berhenti dan
catat**. Jangan "coba saja" dan jangan mengulang sampai lulus. Kolom "Siapa": O = owner, R = reviewer independen.
Agen hanya membantu baca-saja dan tidak menjalankan langkah yang butuh izin.

Rujukan: [PROSEDUR_MIGRASI.md](PROSEDUR_MIGRASI.md), [OAUTH_GRANT_VPS.md](OAUTH_GRANT_VPS.md),
[INSTALL_RUNBOOK.md](../../deployment/vps/docs/INSTALL_RUNBOOK.md),
[ACCEPTANCE_CHECKLIST.md](../../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md).

## A. Keputusan sebelum mulai

| ✓ | Butir | Siapa | Bukti |
|---|---|---|---|
| [ ] | Sewa VPS disetujui tertulis: penyedia, region, kelas, anggaran USD/IDR (#118 §12) | O | catatan keputusan `OWN-…` |
| [ ] | SHA40 kandidat dipatok dan tersedia di main | O | keputusan `OWN-…` |
| [ ] | MIG-E-01 selesai: lock dibuat ulang mencakup `requirements-low-storage-backup.txt`, direview, SHA baru | engineering + R | PR + review |
| [ ] | Sumber `client.oauth.json`: (a) / (b) / (c) | O | keputusan |
| [ ] | Model sesi: ManualLogon (default) / AutoLogon | O | keputusan |
| [ ] | `Time.ApplyBootTuning` VPS (CLK-BOOT-01) | O | keputusan |
| [ ] | Mandat transfer bukti kelas M (opsional) dan status 25 berkas kelas K | O | mandat |
| [ ] | Tidak termasuk checklist ini: mandat data pasar, mandat collector, izin L8 baru, izin lane V5, izin V6/B7 | — | — |

## B. Laptop, sebelum pemindahan (read-only)

| ✓ | Butir | Harapan |
|---|---|---|
| [ ] | `w32tm /query /status` sesudah menyala | `Last Successful Sync Time` sesudah waktu menyala. Bila belum, tunggu (CLK-BOOT-01), jangan resync manual |
| [ ] | Verifikasi manifest bukti (PROSEDUR §5 langkah 1) | `RESTORE_MANIFEST_VERIFIED files=280`, exit 0, hash `9ad2f9d4…`; `files=1`, hash `c4bfbfc8…` |
| [ ] | Folder `DriveOAuth*`, `restore-*` dan lane A/B/C ada dan tidak diubah | ada, tanggal ubah ≤ 15 Des |
| [ ] | MT5 laptop ditutup | `Get-Process terminal64` kosong |
| [ ] | Tidak ada rahasia di set transfer | manifest tanpa `*.dpapi`/`client*.json`/`token*.json`; kelas K tidak ikut |
| [ ] | Tidak ada yang dihapus atau dibersihkan di laptop | — |

## C. VPS, provisioning (runbook §1–5)

| ✓ | Butir | Harapan |
|---|---|---|
| [ ] | Instans non-burstable, Windows Server 2022/2025, C: + D:, RDP hanya dari IP owner | sesuai runbook §1 |
| [ ] | Patch, `tzutil /s "UTC"`, baseline `Get-ComputerInfo` dan `w32tm /query /status` | build 20348/26100 |
| [ ] | Git resmi, SHA-256 installer dibandingkan; clone `core.autocrlf=false`, checkout `--detach <SHA40>` | `rev-parse HEAD` = SHA40 |
| [ ] | Config dari template; `Collector.Enabled=$false`, `Mt5.AutoStart=$false`; tanpa rahasia | Deploy tidak `CONFIG_REFUSED_SECRET_PATTERN` |
| [ ] | Dry-run → review → `-Apply -Only S01…S13` | exit 0; S14 boleh gagal sampai MT5 dipasang |

## D. MT5 (PROSEDUR §1, runbook §6)

| ✓ | Butir | Harapan |
|---|---|---|
| [ ] | Installer dari situs broker, `Get-AuthenticodeSignature` | `Valid`, MetaQuotes |
| [ ] | Pasang ke `C:\QuantLab\mt5`, jalankan `/portable` sebagai `quantlab` | data dir di dalam folder instalasi |
| [ ] | Owner login demo `XMGlobal-MT5 2` dengan mengetik sendiri | tidak ada `config\`/`accounts.dat` dari laptop |
| [ ] | Algo Trading OFF, *Disable automatic trading via external Python API*, GOLD di Market Watch | — |
| [ ] | Build dicatat | bukti V0 |
| [ ] | Dry-run Deploy | S01–S14 `[SESUAI]`, hanya S15 direncanakan |

## E. Python (PROSEDUR §2)

| ✓ | Butir | Harapan |
|---|---|---|
| [ ] | S10 Python 3.12.10 NuGet | SHA-256 `0eb85c2d…` cocok |
| [ ] | S13 venv dari lock (yang sudah memuat perbaikan MIG-E-01) | `pip check` bersih |
| [ ] | Bandingkan `pip freeze` VPS dengan `bukti/dependensi_laptop_vs_lock_vps.txt` | setiap selisih tercatat di bukti V0 |
| [ ] | `python -c "import nacl, cryptography"` di venv VPS | berhasil (gagal = MIG-E-01 belum selesai, berhenti) |

## F. Konfigurasi collector (PROSEDUR §3)

| ✓ | Butir | Harapan |
|---|---|---|
| [ ] | `Deploy -Apply` penuh (S15), lalu dry-run | exit 0; Health/LogRotate aktif, Collector/MT5Terminal nonaktif |
| [ ] | Collector nonaktif dan tidak ada `state\mandat-collector.json` | `Start-QuantLabCollector.ps1` tanpa `-Apply` → `COLLECTOR_DISABLED` (gate pertama), exit 0; berkas mandat tidak ada |
| [ ] | `health-latest.json` segar sesudah 2 interval | tanpa CRIT selain yang dijelaskan |

## G. Google Drive OAuth (OAUTH_GRANT_VPS.md)

| ✓ | Butir | Harapan |
|---|---|---|
| [ ] | Klien sesuai keputusan A, JSON diunduh dari peramban VPS | tidak lewat salinan |
| [ ] | Folder privat `quantlab` + ACL | `icacls` satu ACE pemilik |
| [ ] | `preflight` → `authorize` → `inspect` dari RDP interaktif sebagai `quantlab` | `OFFLINE_PREFLIGHT_OK`, `AUTHORIZATION_BOUND`, `READ_ONLY_OK … folder=pending` |
| [ ] | Bukti V0c (OAUTH §4) | semua berkas store dibuat sesudah provisioning |
| [ ] | Berhenti. `provision` dan lane V5 menunggu izin tersendiri | — |

## H. Jam VPS (runbook §7, V1)

| ✓ | Butir | Harapan |
|---|---|---|
| [ ] | `Measure-QuantLabClock.ps1 -Hours 26`, dengan satu reboot terjadwal di tengah, tanpa resync manual | CSV ≥ 24 jam, max \|offset\| < 0,1 s, semua sampel sinkron |

## I. Transfer bukti (opsional, mandat; PROSEDUR §5)

| ✓ | Butir | Harapan |
|---|---|---|
| [ ] | Staging di laptop hanya berisi entri manifest | `files=280 extra=0` |
| [ ] | Transfer lewat kanal di mandat | — |
| [ ] | Verifikasi di VPS dengan `-ExpectedManifestSha256` dari laporan | `RESTORE_MANIFEST_VERIFIED files=280 extra=0` |

## J. Penerimaan otomatis dan berhenti

| ✓ | Butir | Harapan |
|---|---|---|
| [ ] | MT5 dan IDE/agen ditutup, `QUANTLAB_VPS_FACTS` tidak diset, `Test-QuantLabVpsAcceptance.ps1` | exit 0 untuk V0a/b, V1a/b, V2 |
| [ ] | Simpan `Evidence\vps-acceptance-*` + SHA256SUMS | — |
| [ ] | **Berhenti.** V3 (L8), V4, V5, V6, V7, V8 masing-masing dengan izin sendiri | — |

## K. Sesudah pemindahan

| ✓ | Butir |
|---|---|
| [ ] | Laptop tetap utuh sebagai cadangan. Tidak ada penghapusan tanpa keputusan tertulis |
| [ ] | Keputusan grant laptop (biarkan kedaluwarsa atau reauthorize) dicatat (MIG-E-06) |
| [ ] | Hasil diserahkan ke penulis log (Paket D) dengan host disebut eksplisit: bukti VPS adalah kelas **VPS-native**, tidak menutup kegagalan laptop |
