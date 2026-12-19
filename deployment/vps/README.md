# Deployment Windows VPS QuantLab (Paket C)

Paket persiapan deployment. **Tidak ada VPS yang dibeli, disewa atau diaktifkan.** Isi folder ini dipakai
sesudah owner memutuskan menyewa VPS, agar instalasi berjalan tanpa merancang ulang sistem.
Laporan lengkap (kebutuhan, perbandingan arsitektur, biaya, dependensi): [`reports/DELIVERY_C_VPS_20261216.md`](../../reports/DELIVERY_C_VPS_20261216.md).

Repo ini tetap **bukan bot**. Tidak ada skrip di sini yang login ke broker, menaruh order, mengaktifkan
Algo Trading, menjalankan pilot atau backtest, atau mengunggah data nyata.

## Isi

| Berkas | Fungsi |
|---|---|
| `config/vps.config.example.psd1` | Template config (acuan kunci `CONFIG_MISSING_KEYS`). Tanpa kredensial; config berpola rahasia ditolak |
| `config/vps.config.volume-tunggal.example.psd1` | Profil host satu disk tanpa D: (keputusan owner 19 Des 2026): sama dengan template kecuali folder data di C: dan dua ambang ruang |
| `pins/requirements-vps-win-py312.lock.txt` | Lock 44 paket Python (win_amd64, cp312) dengan hash SHA-256 |
| `scripts/QuantLabVps.psm1` | Fungsi bersama: dry-run/apply, fakta sistem, ACL, JSON atomik, riwayat |
| `scripts/Deploy-QuantLabVps.ps1` | Provisioning idempotent S01–S15 (dry-run default) |
| `scripts/Start-QuantLabCollector.ps1` | Pembungkus ber-gate untuk collector **yang sudah ada** (`tick_capture mt5-batch`) |
| `scripts/Stop-QuantLabServices.ps1` | Penghentian: nonaktifkan tugas, Ctrl+C, hard stop tercatat, latch HALT |
| `scripts/Watch-QuantLabHealth.ps1` | Monitoring tiap 5 menit: disk + proyeksi penuh, jam, collector, terminal, latch, reboot |
| `scripts/Invoke-QuantLabLogRotation.ps1` | Rotasi `Logs` saja (zip terverifikasi, retensi hari/jumlah) |
| `scripts/New-QuantLabManifest.ps1`, `Test-QuantLabManifest.ps1` | Manifest SHA-256 (format `sha256sum -c`) untuk restore lintas mesin |
| `scripts/Measure-QuantLabClock.ps1` | Seri offset jam ≥ 24 jam untuk V1/B22 |
| `scripts/Test-QuantLabVpsAcceptance.ps1` | Bagian otomatis checklist penerimaan (V0–V2) |
| `scripts/Remove-QuantLabVps.ps1` | Rollback SHA, pengembalian nilai sistem, decommission |
| `docs/INSTALL_RUNBOOK.md` | Langkah instalasi dari VPS kosong sampai siap uji penerimaan |
| `docs/OAUTH_RESTORE.md` | Grant OAuth baru di VPS, restore lintas mesin, verifikasi manifest |
| `docs/ACCEPTANCE_CHECKLIST.md` | Checklist V0–V8 dipetakan ke L8/B20, B22, B8/B13, B4, B7/C1-25, B17 |
| `docs/ROLLBACK_DECOMMISSION.md` | Tingkat rollback, penghentian darurat, decommission |
| `docs/HARI_PERTAMA_VPS.md` | Urutan hari pertama: keputusan owner, durasi, titik berhenti, V3 dengan `-Venv/-Node` |
| `tests/ci_emergency_stop.ps1`, `tests/probe_boot_stability.ps1` | Uji `-Apply` emergency stop dan probe `LastBootUpTime` di runner Windows hosted saja (bukan VPS-native) |
| `tests/test_vps_deployment.py` | Uji sintetis (simulasi fakta + dry-run) |

## Prinsip

1. **Dry-run default.** Skrip yang mengubah sesuatu hanya bertindak dengan `-Apply`. Dry-run mencetak
   `[SESUAI]`, `[RENCANA]` atau `[GAGAL]` per langkah. Kode keluar 10 = ada rencana perubahan.
2. **Idempotent.** Setiap langkah membaca keadaan dulu, mengubah hanya yang belum sesuai, lalu memeriksa
   ulang. Menjalankan `-Apply` dua kali tidak mengubah apa pun pada kali kedua.
3. **Tanpa kredensial.** Password user Windows diketik owner saat `-Apply`; login MT5 diketik owner di
   terminal; grant OAuth dibuat owner di peramban. Tidak ada yang disimpan skrip.
4. **Gate keselamatan yang sudah berlaku tidak diubah.** `preflight_native.ps1`, `uji_l8_native.ps1`,
   `l8_tanpa_agen.ps1`, kontrak 150 ms dan ambang 25% dipakai apa adanya.
5. **Reboot tidak menyalakan apa pun diam-diam.** Collector hanya jalan dengan mandat tertulis yang masih
   berlaku untuk SHA yang aktif, jam tersinkron, dan tanpa latch HALT.
6. **Satu implementasi.** Collector, Drive, preflight dan L8 memakai modul repo yang ada. Paket ini hanya
   menambahkan provisioning, orkestrasi dan monitoring di sekitarnya.

## Mulai dari VPS kosong

Ikuti [runbook owner §1–7](docs/INSTALL_RUNBOOK.md) dengan
[profil standar](config/vps.config.example.psd1) (RAM 8 GB, D: terpisah) atau [profil volume tunggal](config/vps.config.volume-tunggal.example.psd1) dan satu entrypoint
[Deploy-QuantLabVps.ps1](scripts/Deploy-QuantLabVps.ps1). Pertahankan collector dan autostart MT5
nonaktif. Simulasi tidak memenuhi [acceptance native V0–V8](docs/ACCEPTANCE_CHECKLIST.md).

## Uji

```bash
python3 -m pytest deployment/vps/tests -q
```

Tes PowerShell butuh `pwsh` (PowerShell 7). Skrip ditulis untuk Windows PowerShell 5.1; tes sintaks
menolak konstruksi khusus PowerShell 7. Semua tes bersifat sintetis: perilaku native Windows Server
(Task Scheduler, ACL, W32Time, Ctrl+C lintas konsol) **belum terverifikasi** sampai V0–V8 dijalankan di VPS.
