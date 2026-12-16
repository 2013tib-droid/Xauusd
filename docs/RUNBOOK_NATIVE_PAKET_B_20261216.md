# Runbook native Paket B · L8 & jam (16 Desember 2026, malam)

Dijalankan **owner sendiri** di laptop, dari Windows PowerShell 5.1 biasa. VS Code dan Claude ditutup
selama langkah 3 dan 5. Sintetis saja: **tanpa MT5, pilot, trading, backtest historis, holdout, data pasar,
upload, atau menghapus berkas.** Dasar: [laporan Paket B](../reports/DELIVERY_B_REALTIME_20261216.md).

Aturan tetap: satu gagal = catat, **jangan ulang sampai lulus**. Tidak ada `w32tm /resync`. Tidak ada
perubahan registry/layanan kecuali langkah 6, dan langkah 6 hanya dengan keputusan owner tertulis.
Kontrak tidak berubah: deadline 150 ms, empat slot, startup 10 dtk, stop sesi fail-closed.

| Langkah | Isi | Mengubah sistem? | Butuh keputusan owner? | Waktu |
|---|---|---|---|---|
| 0 | Worktree + venv kandidat Paket B | tidak (folder baru) | tidak | 15 mnt |
| 1 | Analisis log L8 15 Des yang sudah ada | tidak | tidak | 2 mnt |
| 2 | Tes skrip owner (PS 5.1) | tidak | tidak | 1 mnt |
| 3 | Jam sesudah restart, diagnosis read-only 2× | tidak | tidak | 30 mnt |
| 4 | Pembungkus uji kering (cek L8-WRAP-01) | tidak | tidak | 5 mnt |
| 5 | A/B DC-IQA-01 basis vs kandidat, 10 pasang | tidak | **ya: OWN-20261216-01** | 12 mnt |
| 6 | Profil W32Time (opsional) | **ya** | **ya: OWN-20261216-02, terpisah** | 40 mnt |

Isi `<…>` sebelum mulai. `<SHA_B>` = HEAD PR Paket B (lihat PR, 40 karakter). `<SHA_MAIN>` = `963f084573564c11e21d97a2a9579061353c1d53`.

## 0. Siapkan worktree dan venv kandidat

```powershell
$shaB = '<SHA_B>'
$repo = "$env:LOCALAPPDATA\QuantLab\final-963f084573564c11e21d97a2a9579061353c1d53"   # worktree 15 Des (basis)
$wtB  = "$env:LOCALAPPDATA\QuantLab\paketb-$($shaB.Substring(0,12))"
git -C $repo fetch origin delivery/20261216-b-realtime
git -C $repo worktree add --detach $wtB $shaB
py -3.12 -m venv "$wtB\.venv"
& "$wtB\.venv\Scripts\python.exe" -m pip install -r "$wtB\requirements-data.txt" -r "$wtB\requirements-realtime.txt" -r "$wtB\requirements-drive-oauth.txt" pytest
& "$wtB\.venv\Scripts\python.exe" -m pip check
git -C $wtB rev-parse HEAD     # harus = $shaB
git -C $wtB status --porcelain # harus kosong
```

Berhenti bila `pip check` tidak bersih atau HEAD berbeda.

## 1. Analisis log L8 15 Des (read-only, tanpa run baru)

```powershell
$l8 = "$env:USERPROFILE\xauusd_evidence\l8_20261215-215548-883ebb"
& "$wtB\.venv\Scripts\python.exe" "$wtB\tools\owner\analisis_l8_log.py" $l8 --json "$env:USERPROFILE\xauusd_evidence\analisis_l8_20261215.json" |
  Tee-Object "$env:USERPROFILE\xauusd_evidence\analisis_l8_20261215.txt"
```

Harapan: 6 baris `SDK_TIMEOUT recovery` (idle 21/23/24, L1 1/3, L2 1). Salin bagian itu ke laporan.
Cara membaca:

| Verdict mayoritas | Arti |
|---|---|
| `ADMISSION menghabiskan slack` / `dominan admission` | Konsisten dengan perbaikan Paket B (pengiriman tanpa thread baru). Lanjut ke langkah 5 bila owner setuju |
| `EKSEKUSI molor` / `dominan eksekusi` | Perbaikan Paket B **tidak menyasar** penyebab ini. Catat. Langkah 5 tetap boleh sebagai data, tetapi DC-IQA-01 masuk keputusan EDR-L8-05 |

Baris `Timeout pada recovery PERTAMA generasi: x/6` juga dicatat (cloud memperkirakan 4/6 dari JUnit).

## 2. Tes skrip owner (PowerShell 5.1)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$wtB\tools\owner\tests\uji_l8_proses.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -File "$wtB\tools\owner\tests\uji_diagnosa_jam.ps1"
```

Keduanya harus diakhiri `Semua tes lulus` (exit 0). Gagal = berhenti, kirim keluaran.

## 3. Jam sesudah restart (B22 / CLK-BOOT-01, read-only)

1. Tutup semua aplikasi, **Restart** (Start → Power → Restart). Charger tercolok, Wi-Fi rumah.
2. Login, jangan jalankan resync. Tunggu ±3 menit, lalu:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "$wtB\tools\owner\diagnosa_jam_boot.ps1"
   ```
3. Ulangi perintah yang sama ±25 menit sesudah boot.

Catat dari kedua `analisis.txt`: baris `boot->…`, `H-POLL`, `H-BACKOFF`, `H-NET`, `H-RTC`, `H-SLEW`, dan
`offset_stripchart … B22(<0,1 s)=…`. Bukti pertama 15 Des: `w32time->ntp_pertama ≈ 1.026 dtk ≈ 2^10`. Skrip
**tidak** mengubah apa pun. Bila `stripchart` gagal (error `0x800705B4`), catat; bukan alasan resync.

## 4. Pembungkus uji kering (L8-WRAP-01)

Dengan **Chrome atau Edge masih terbuka**:

```powershell
Set-Location $wtB
powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\l8_tanpa_agen.ps1 -Sha $shaB -Venv "$wtB\.venv" `
  -ReviewRef 'BELUM DIREVIEW - uji kering Paket B' -EdrL8Ref 'OWN-20261215-02' -TungguTenang 5 -UjiKering
```

Harapan: baris `DITOLAK: proses terlarang peramban: chrome=… (pid …)` lalu `exit_pembungkus=0` (uji kering).
Tutup semua peramban, VS Code, Claude dan Python lain, ulangi: tidak ada baris `proses terlarang`. Bila
`msedge` tetap muncul sesudah semua jendela ditutup, matikan Edge "Startup boost" dan "Continue running
background extensions" (Settings → System), atau akhiri lewat Task Manager.

## 5. A/B DC-IQA-01 basis vs kandidat (diagnostik, butuh OWN-20261216-01)

Mulai **hanya** bila owner menulis keputusan, misalnya:
`OWN-20261216-01 Izin A/B diagnostik DC-IQA-01 10 pasang 963f084 vs <SHA_B>, bukan penerimaan L8.`
Syarat: langkah 3 menunjukkan sumber NTP (bukan `Local CMOS Clock`), tidak ada proses terlarang,
preflight lulus:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$wtB\tools\owner\preflight_native.ps1" -Venv "$wtB\.venv" -Sha $shaB -Repo $wtB
```

Lalu tutup VS Code/Claude (bila sempat dibuka) dan jalankan:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$wtB\tools\owner\ab_dciqa.ps1" `
  -BasisWorktree $repo -BasisSha 963f084573564c11e21d97a2a9579061353c1d53 `
  -KandidatWorktree $wtB -KandidatSha $shaB -Venv "$wtB\.venv" -Pasangan 10
```

Satu venv untuk kedua lengan (dependency identik). Jangan sentuh laptop ±12 menit. Exit 3 = ditolak
sebelum mulai (baca `DITOLAK`). Exit 4 = proses terlarang muncul di tengah run, hasil **bukan** data
yang bersih. Catat `RINGKAS basis_gagal=…/10 kandidat_gagal=…/10` dan isi `analisis_basis.txt`,
`analisis_kandidat.txt`.

Cara membaca (ditetapkan sebelum run):

| Basis | Kandidat | Arti |
|---|---|---|
| ≥ 1 gagal | 0 gagal, admission p99 kandidat < basis | Perbaikan terlihat native. **Belum** penerimaan: butuh review independen, merge, lalu run L8 resmi baru dengan izin owner |
| ≥ 1 gagal | ≥ 1 gagal | Perbaikan tidak cukup. Lihat verdict timeout kandidat; masuk keputusan EDR-L8-05 |
| 0 gagal | apa pun | Malam itu tidak diskriminatif. Catat, jangan klaim |

Jangan menjalankan `uji_l8_native.ps1` resmi pada `<SHA_B>` malam ini: kandidat belum direview dan belum
di-merge. Run resmi L8 berikutnya butuh izin owner tersendiri.

## 6. Profil W32Time (opsional, mengubah sistem, butuh OWN-20261216-02)

Hanya bila owner memutuskan secara tertulis, misalnya
`OWN-20261216-02 Izin ubah W32Time profil poll-cepat di laptop owner, cadangan reg wajib.`
PowerShell **Run as Administrator**:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$wtB\tools\owner\diagnosa_jam_boot.ps1" -Ubah -Profil poll-cepat -Persetujuan 'OWN-20261216-02 <teks keputusan>'
```

Skrip meminta kalimat `UBAH W32TIME poll-cepat`, mengekspor cadangan `cadangan_w32time.reg` ke folder
bukti, lalu mengubah `MinPollInterval=6`, `MaxPollInterval=10`. Tidak ada resync atau restart otomatis.
Sesudahnya: Restart, ulangi langkah 3 (dua kali), bandingkan `w32time->ntp_pertama_s`. Kembalikan dengan
`-Pulihkan <folder bukti>\cadangan_w32time.reg -Persetujuan '<ref>'` (juga sebagai Administrator).
Profil `akurasi-tinggi` dan `trigger-jaringan` **tidak** untuk malam ini.

## 7. Yang dikirim ke cloud sesudahnya

Folder `analisis_l8_20261215.*`, dua folder `clk_*`, folder `l8run_*` uji kering, folder `ab_*` (bila
langkah 5 jalan), dan teks keputusan owner. Jangan kirim token, `.venv`, basetemp, atau data pasar.
