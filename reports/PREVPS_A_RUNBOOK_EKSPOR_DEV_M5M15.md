# Runbook owner · Ekspor development M5/M15 (Pre-VPS Paket A)

Alat: `python -m xauusd.kualifikasi ekspor-dev` dan `verifikasi-dev`
(`xauusd/kualifikasi/ekspor_dev.py`). Alat ini menurunkan M1 development yang **sudah ada** menjadi
CSV M5/M15 per bulan dengan manifest SHA-256. Alat ini tidak menghubungi broker, tidak mengunduh,
tidak menjalankan backtest, dan tidak pernah menandai data sebagai qualified.

**Belum boleh dijalankan pada data asli.** Prasyaratnya:

1. PR Paket A sudah direview independen dan di-merge.
2. Ada mandat tertulis owner untuk pemrosesan development (ID mandat dan referensi hak simpan).
3. Untuk jalur `mt5-sdk`, PR #117 (tahap Dev) sudah di-merge dan ada akuisisi Dev yang berizin.
   Setiap chunk harus berstatus `OBSERVED`, `CALENDAR_CLOSED`, `EMPTY_UNCLASSIFIED`, `SDK_NO_HISTORY`
   atau `STABLE_COVERAGE_UNKNOWN`. Chunk `CLOCK_UNVERIFIED`, `HISTORY_UNSTABLE` dan kegagalan capture
   lainnya ditolak.

## Batas yang dikunci di kode

| Hal | Perilaku |
|---|---|
| Partisi | Hanya `[2020-01-01T00:00Z, 2023-01-01T00:00Z)`. Jika ada satu stempel di luar rentang itu, berkas ditolak sebelum direktori keluaran dibuat. Kolom harga di luar jendela tidak dibaca. |
| Berkas tersegel | `XAUUSD_M15.csv` serta nama yang memuat holdout, sealed, mixed atau validation ditolak sebelum berkas dibuka. |
| Zona | `--zona` wajib diisi dan tidak punya nilai bawaan. `--sha256-masukan` mengikat zona ke SHA dataset yang sudah diputuskan. Jam DST ambigu dibuang dan dihitung. |
| Duplikat | Duplikat yang identik dibuang dan dihitung. Duplikat yang bertentangan atau urutan mundur membuat berkas ditolak. |
| Gap | Gap tidak diisi. Bucket tanpa M1 tidak diterbitkan. Setiap baris membawa status `LENGKAP`, `PARSIAL` atau `TERPOTONG` beserta `n_m1`/`n_diharapkan`. |
| Masukan | Masukan dibaca read-only. SHA-256 dihitung ulang setelah selesai. Jika berubah, `MANIFEST.json` tidak diterbitkan. |
| Resume | Satu checkpoint per bulan. `--lanjut` hanya berlaku untuk identitas run yang sama (masukan, zona, mandat dan SHA alat). Berkas bulan yang berubah ditolak. |
| Storage | Admisi ruang sebelum menulis: 35% ukuran masukan ditambah `--cadangan-mib` (bawaan 512). Hanya satu bulan berada di memori dan tidak ada salinan M1. |
| `qualified` | Selalu `false`. |

Pengukuran sintetis 3 tahun (1,08 juta bar M1, 132 MB): 24,5 detik, RSS 133 MiB, keluaran 19 MB.

## Persiapan (PowerShell, sekali)

```powershell
cd C:\path\ke\Xauusd
git fetch origin main
git checkout --detach <SHA merge yang sudah direview>
py -3.12 -m pip install "tzdata==2026.6"   # zoneinfo di Windows butuh paket tzdata
```

## A. M1 terminal yang sudah ada (`XAUUSD_M1_2020_2022.csv`, a5d935ee…)

Keputusan D-TZ `Europe/Athens` hanya berlaku untuk SHA ini (`configs/historical_readiness.json`).
Simpan keluaran di luar repo, misalnya di drive data.

```powershell
$Keluar = "D:\xauusd_dev\m5m15_$(Get-Date -Format yyyyMMdd)"
py -3.12 -m xauusd.kualifikasi ekspor-dev --sumber mt5-tab `
  --data data\XAUUSD_M1_2020_2022.csv --zona Europe/Athens `
  --sha256-masukan a5d935ee118f752645eaba647e347f98c6a5a9c0514e59d23b6b8548eee625a2 `
  --keluar $Keluar `
  --mandat-id "<ID mandat tertulis>" --hak-simpan-ref "<ref hak simpan>" `
  --bukti-zona "D-TZ M1 #77 v1.47"
echo "exit=$LASTEXITCODE"
```

Pembandingan dengan M15 `335d2db9…` **hanya setelah owner memutuskan D-TZ M15** (B18-M15 masih
PENDING). Setelah itu, tambahkan argumen berikut:

```powershell
  --m15-referensi data\XAUUSD_M15_2020_2022.csv --zona-m15 <D-TZ M15> `
  --sha256-m15 335d2db9ca2f2c432e2843437f8b93192ebe9b887143ab823ecf611bbd481943
```

## B. Akuisisi Dev SDK (setelah #117 di-merge dan akuisisi berizin)

```powershell
py -3.12 -m xauusd.kualifikasi ekspor-dev --sumber mt5-sdk `
  --data <direktori akuisisi Dev> --keluar $Keluar `
  --mandat-id "<ID mandat>" --hak-simpan-ref "<ref>" --bukti-zona "<revisi bukti jam>"
```

Jangan mengisi `--zona` di jalur ini. Offset jam diambil dari bukti di `plan.json` per chunk.
Setiap berkas `raw/` diverifikasi terhadap SHA-256 di `acquisition_summary.json`.

Tanpa bukti `coverage` independen per chunk, #117 menghasilkan `EVIDENCE_REQUIRED`
(`STABLE_COVERAGE_UNKNOWN`). Turunan tetap dibuat, tetapi `cakupan_akuisisi_terverifikasi=false`
dan status selalu `SELESAI_DENGAN_TEMUAN` (exit 3).

## Jika proses terputus

Jalankan ulang perintah **yang sama persis** dengan tambahan `--lanjut`. Bulan yang sudah selesai
diverifikasi ulang lalu dilewati. Jika alat menolak dengan `RESUME: identitas run berubah`, ada
masukan, zona, mandat atau kode yang berubah. Buat direktori keluaran baru. Jangan menyunting checkpoint.

## Verifikasi

```powershell
py -3.12 -m xauusd.kualifikasi verifikasi-dev --keluar $Keluar
Get-Content "$Keluar\SHA256SUMS" | ForEach-Object {
  $s, $p = $_ -split '  ', 2
  if ((Get-FileHash -Algorithm SHA256 (Join-Path $Keluar $p)).Hash.ToLower() -ne $s) { "BEDA $p" }
}
```

## Exit code

| Kode | Arti |
|---|---|
| 0 | Selesai tanpa temuan (tanpa gap, tanpa PARSIAL, tanpa DST dibuang, dan referensi cocok) |
| 3 | Selesai **dengan temuan**. Artefak sah, tetapi gap, PARSIAL, DST atau selisih harus ditinjau |
| 2 | Ditolak (`HOLDOUT`, `MASUKAN`, `ZONA`, `PROVENANCE`, `STORAGE`, `RESUME`, `INTEGRITAS` …). Manifest tidak diterbitkan |

Data riil hampir pasti menghasilkan exit 3 karena libur pasar belum dimasukkan ke daftar
`--penutupan` berbukti. Itu bukan kegagalan alat. Laporkan `cakupan` dan daftar `gap` apa adanya.

## Struktur keluaran

```
<Keluar>/identitas.json          identitas run + SHA alat + provenance
<Keluar>/M5/YYYY-MM.csv          timestamp_utc,open,high,low,close,n_m1,n_diharapkan,status
<Keluar>/M15/YYYY-MM.csv
<Keluar>/checkpoint/YYYY-MM.json ringkasan bulan (cakupan, gap, SHA berkas)
<Keluar>/MANIFEST.json           ditulis terakhir; qualified=false
<Keluar>/SHA256SUMS
```

Yang dilaporkan ke log adalah `identitas_sha256`, SHA `MANIFEST.json`, `status` dan `cakupan`.
Data pasar tidak di-commit. Keluaran ini juga tidak membuka L5 dan Phase 04.
