# Phase 05C — Runbook pilot diagnostik dua jam (owner, Windows, akun DEMO)

> Status pilot **NO-GO**. Sebelum persetujuan tertulis §1.1, lengkapi [checklist native B20](../reports/XAUUSD_B20_WINDOWS_READINESS.md#5-checklist-claude-laptop).

**Pernyataan tegas.** Collector tick ini diagnostik dan read-only. Ia **tidak mengirim order, tidak
membuka posisi, dan tidak menghasilkan sinyal trading** — tidak ada jalur kode dari journal tick ke
strategi atau eksekusi, dan semua view journal menandai `qualified = 0` dan `execution_allowed = 0`.
Hasil pilot adalah angka kapasitas (kepadatan tick, ukuran storage, stabilitas jam), **bukan**
alasan untuk entry. Urutan validasi `docs/TRADING_PLAN.md` §8 (backtest → demo → live 0,25% →
risiko penuh) tidak tersentuh oleh pilot ini.

Tujuan pilot: mengganti angka SINTETIS di `reports/PHASE_05C_R5_2_STORAGE.md` dengan angka
**DIUKUR DARI JOURNAL** dari terminal MT5 demo milikmu: tick per detik/menit per jam UTC, celah antar
tick, byte per tick, proyeksi storage, dan stop reason yang benar-benar terjadi.

## 1. Prasyarat — semua wajib, tanpa pengecualian

### 1.1 Persetujuan tertulis owner

Tulis (atau salin) teks ini ke berkas privat `persetujuan-pilot.txt` di folder privat (§2), isi, dan
simpan **sebelum** collector dijalankan. Tanpa berkas ini pilot tidak boleh dimulai.

```text
Saya, owner, mengizinkan satu pilot diagnostik read-only Phase 05C.
Tanggal (UTC)            : ____-__-__
Jendela waktu (UTC)      : __:__ sampai paling lambat __:__ (maksimum 2 jam)
Akun                     : DEMO (bukan akun real), broker: ______
Simbol (persis Market Watch): ______
Commit terpatok (40 hex) : ________________________________________
Folder privat / volume   : ______
--journal-budget-mib / --min-free-mib : ____ / ____
Saya memahami: tidak ada order, tidak ada sinyal; data tidak di-commit ke GitHub;
pilot berhenti pada kriteria abort §4 tanpa diulang di sesi yang sama.
Tanda tangan/nama        : ______
```

### 1.2 Akun DEMO dan terminal

- Terminal MT5 terbuka dan login ke akun **DEMO**. Collector menolak akun selain demo
  (`MT5_ACCOUNT_MODE_MISMATCH`) dan hanya menerima `--environment "DEMO LIVE"`.
- **Algo Trading OFF.** Di *Tools → Options → Expert Advisors*, centang **Disable automatic trading
  via external Python API**. Collector menolak jalan bila opsi ini tidak aktif
  (`MT5_PYTHON_TRADING_ENABLED`).
- Satu terminal, satu akun, untuk seluruh sesi. Simbol emas terlihat di Market Watch; catat nama
  persisnya (bisa `XAUUSD`, `GOLD`, atau dengan sufiks — pakai yang tertulis di terminal).
- Pakai terminal khusus untuk pilot bila bisa. Perilaku Job Object Windows (apakah penggantian worker
  ikut mematikan terminal) **belum diverifikasi** (IQA-R3-10); catat bila terminal tertutup sendiri.

### 1.3 Satu checkout terpatok (R51-IQA-02)

- Tepat **satu** clone repo di mesin pilot, di-checkout *detached* ke commit 40-hex yang ditulis di
  persetujuan. Commit itu harus berisi `xauusd/realtime/market_data/tick_density.py`.
- Jauhkan checkout lain dari journal pilot. Pastikan hanya checkout terpatok yang digunakan untuk
  collector dan replay. Pembaca pra-R5.1 dapat melewati karantina lama yang belum dibuka ulang C1.
- `git status --porcelain` harus kosong (tidak ada perubahan lokal).

### 1.4 Batasan yang diketahui dan masih terbuka

Baca `reports/PHASE_05C_R5_3_DENSITY_PILOT_PREP.md` §1. Yang relevan untuk operasi:
- **R51-IQA-01/02/03** diterima dengan batasan oleh Q7 dalam lingkup sintetis. Kegagalan ACK
  menghentikan publikasi dan mempertahankan karantina. Tabel mentah dan pembaca historis tetap
  memerlukan kontrol operasional. Jalankan **satu collector** dan jauhkan DB Browser, pemindaian
  manual, serta sinkronisasi OneDrive dari journal aktif.
- **DC-IQA-01** masih terbuka. Commit recovery terikat deadline publikasi; batas recovery
  150 ms masih memerlukan bukti di Windows native.

### 1.5 Host

- Windows x64, Python 3.12.10 x64 untuk bukti B20, venv di checkout. Paket terminal yang dipatok
  untuk pilot adalah `MetaTrader5==5.0.6231`; checklist native B20 memakai fixture sintetis.
- Jam host tersinkron (`w32tm /query /status`). Host bisa menjangkau langsung
  `https://www.google.com/generate_204` dan `https://www.cloudflare.com/cdn-cgi/trace` tanpa proxy
  yang memotong TLS. Keduanya wajib setuju; satu saja gagal menghentikan collector (by design).
- Folder privat di volume NTFS lokal, **di luar checkout** dan di luar folder yang disinkronkan ke
  cloud. PC tidak boleh sleep/hibernate selama sesi; tunda Windows Update.
- Ruang kosong volume ≥ `required_free_at_start_mib` dari §2.3.

## 2. Persiapan (PowerShell)

Jalankan di PowerShell 7 (`pwsh`) bila ada. Windows PowerShell 5.1 juga bisa, tetapi baris stderr
di log diberi hiasan `NativeCommandError`; **jangan** set `$ErrorActionPreference = 'Stop'` di jendela
collector.

### 2.1 Variabel dan checkout

```powershell
$repo    = "$env:USERPROFILE\QuantLab\Xauusd"           # satu-satunya clone di mesin ini
$sha     = "<SHA-40-HEX-DARI-PERSETUJUAN>"
$private = Join-Path $env:LOCALAPPDATA "QuantLabPrivate\pilot05c"
$stamp   = (Get-Date).ToUniversalTime().ToString("yyyyMMdd'T'HHmm'Z'")
$journal = Join-Path $private "pilot-$stamp.sqlite3"    # berkas BARU untuk setiap sesi
$log     = Join-Path $private "collector-$stamp.log"
$symbol  = "XAUUSD"                                      # ganti dengan nama persis di Market Watch

# Clone pertama kali saja:
#   git clone https://github.com/2013tib-droid/Xauusd.git $repo
git -C $repo fetch origin
git -C $repo checkout --detach $sha
if ((git -C $repo rev-parse HEAD) -ne $sha) { throw "Checkout tidak sama dengan commit di persetujuan" }
if (git -C $repo status --porcelain) { throw "Checkout punya perubahan lokal" }

Set-Location $repo
if (-not (Test-Path .\.venv)) { py -3.12 -m venv .venv }
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-data.txt -r requirements-realtime.txt
& $py -m pip install MetaTrader5==5.0.6231
New-Item -ItemType Directory -Force $private | Out-Null
```

### 2.2 Cek alat (offline, tidak menyentuh broker)

```powershell
& $py -m xauusd.realtime.market_data.tick_capture mt5-batch --help
& $py -m xauusd.realtime.market_data.tick_density --help
```

Pastikan `mt5-batch` hanya menawarkan `--environment {DEMO LIVE}` dan mewajibkan
`--min-free-mib` serta `--journal-budget-mib`.

### 2.3 Sizing awal

Densitas asli belum diketahui, jadi pakai angka sintetis **terburuk** R5.2 (random 20 tick/s,
13.813 B/poll) dengan margin 2× untuk 2 jam:

```powershell
& $py -m xauusd.realtime.market_data.tick_capture sizing --bytes-per-poll 13813 --hours 2
```

Keluaran yang diharapkan (SINTETIS): `journal_budget_mib` 350, `min_free_mib` 700,
`required_free_at_start_mib` 1178. Cek ruang kosong:

```powershell
$free = [System.IO.DriveInfo]::new((Split-Path -Qualifier $private)).AvailableFreeSpace / 1MB
"Ruang kosong: {0:N0} MiB" -f $free     # harus >= 1178
```

Bila kurang dari 1.178 MiB, jangan mulai; kosongkan ruang atau pindah volume dulu.

## 3. Menjalankan — maksimum dua jam

1. Catat waktu mulai UTC, lalu jalankan collector di jendela PowerShell pertama:

```powershell
(Get-Date).ToUniversalTime().ToString("o") | Out-File (Join-Path $private "mulai-$stamp.txt")
& $py -m xauusd.realtime.market_data.tick_capture mt5-batch `
    --db $journal --symbol $symbol --environment "DEMO LIVE" `
    --min-free-mib 700 --journal-budget-mib 350 2> $log
"Exit code: $LASTEXITCODE"
```

   Flag lain dibiarkan default: `--poll-seconds 1.0`, `--reattest-seconds 300`, provider UTC default.
   Jangan pakai `--reconcile-bid` di pilot ini.

2. Pantau dari jendela PowerShell kedua (hanya membaca log, tidak membuka journal):

```powershell
Get-Content $log -Wait -Tail 20
```

   Normal: `utc_providers=...`, `clock_trust=TRUSTED`, lalu `batch_committed ...` kira-kira tiap detik,
   dan `clock_trust=TRUSTED renewal=true` tiap ~5 menit. `storage reason=None {...}` muncul tiap menit
   dengan ukuran db/wal/shm.

3. **Batas waktu.** Pasang alarm di jam selesai pada persetujuan (≤ 2 jam sejak mulai). Saat alarm
   berbunyi, klik jendela collector dan tekan **Ctrl+C** satu kali. Ini jalur berhenti bersih
   (stop event, journal ditutup). Tunggu prompt kembali dan catat `Exit code`. `mt5-batch` tidak punya
   flag durasi; batas waktu adalah tanggung jawab operator.

4. Bila Ctrl+C tidak menghentikan proses dalam 60 detik, itu kondisi abort (§4). Hentikan paksa hanya
   sebagai jalan terakhir, catat bahwa berhentinya **paksa**, dan jangan menghapus berkas apa pun:

```powershell
Get-Process python | Where-Object { $_.Path -like "$repo*" } | Stop-Process -Force
```

## 4. Kriteria abort — tekan Ctrl+C dan akhiri sesi

Hentikan segera, **jangan** dijalankan ulang di sesi yang sama, dan catat alasannya bila:

1. Ada tanda aktivitas trading apa pun di terminal: order, posisi, dialog trade, Algo Trading menyala,
   atau akun ternyata bukan demo.
2. Collector berhenti sendiri (`collector_stopped ...`, `Batch collector stopped: ...`, exit code 1).
   Alasan yang mungkin: `CLOCK_*` (jam/attestation), `STORAGE_FREE_SPACE`, `STORAGE_JOURNAL_BUDGET`,
   `CAPTURE_STALE`, `CAPTURE_ACK_OVERRUN`, `CAPTURE_COMMIT_OVERRUN`, `CAPTURE_CURSOR_LAG_LIMIT`,
   `RECOVERY_BACKLOG_LIMIT`, `RECOVERY_SESSION_LOST`, `MT5_*`. Semuanya fail-closed; itu bukti, bukan
   sesuatu yang harus "diakali".
3. Muncul `database is locked` atau `OperationalError` (jalur R51-IQA-01).
4. Tidak ada `batch_committed` selama 5 menit berturut-turut, atau `worker_exhausted=true` berulang.
5. Host akan sleep, restart, kehabisan baterai, atau ruang kosong turun di bawah `min_free_mib` + 128 MiB.
6. Ada program lain yang membuka journal, atau ada collector kedua.
7. Batas waktu persetujuan tercapai (ini akhir normal, bukan kegagalan).

Setelah abort: biarkan journal, sidecar (`-wal`, `-shm`), dan log apa adanya. **Jangan** menghapus
`capture_publication_pending`, mengedit journal, atau mengulang di berkas yang sama.

## 5. Sesudah berhenti — pengukuran offline

Jalankan hanya setelah proses collector benar-benar selesai:

```powershell
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$repo*" }  # harus kosong
Get-ChildItem $private | Select-Object Name, Length
Get-FileHash $journal -Algorithm SHA256 | Format-List
```

### 5.1 Kepadatan tick (alat R5.3)

```powershell
$dens = Join-Path $private "densitas-$stamp.json"
& $py -m xauusd.realtime.market_data.tick_density --db $journal --json $dens `
    --journal-budget-mib 350 --min-free-mib 700 | Tee-Object (Join-Path $private "densitas-$stamp.txt")
"Exit code: $LASTEXITCODE"
```

- Exit 0: berhasil. Baris pertama harus `[DIUKUR DARI JOURNAL]`. Bila tertulis `[SINTETIS]`, journal
  tidak berbentuk pilot (lihat `alasan_label`); laporkan apa adanya.
- Exit 1: fail-closed (journal rusak, tidak konsisten, atau dikarantina
  `CAPTURE_PUBLICATION_UNCONFIRMED`). Jangan mencoba memperbaiki; kirim JSON kegagalannya.
- Exit 3: journal kosong (tidak ada BATCH atau tick; misalnya pasar tutup). Pilot tidak menghasilkan
  angka densitas.

Alat ini membuka journal baca-saja (`mode=ro`; `immutable=1` bila tidak ada sidecar) sehingga tidak
membuat berkas baru di folder privat, dan menolak menimpa `--json` yang sudah ada.

### 5.2 Sizing dari journal asli

```powershell
& $py -m xauusd.realtime.market_data.tick_capture sizing --from-journal $journal --hours 2 `
    | Tee-Object (Join-Path $private "sizing-$stamp.json")
```

### 5.3 Replay (bukti durabilitas, disarankan)

Butuh ruang kosong ≥ 2 × ukuran journal + 128 MiB di volume yang sama.

```powershell
& $py -m xauusd.realtime.market_data.tick_capture replay --db $journal `
    --output (Join-Path $private "pilot-$stamp-replay.sqlite3")
"Exit code: $LASTEXITCODE"
```

Replay memverifikasi sendiri bahwa state hasil rekonstruksi sama dengan sumber; exit 0 berarti cocok.
Journal yang dikarantina ditolak (`CAPTURE_PUBLICATION_UNCONFIRMED`) — itu perilaku yang benar.

### 5.4 Journal dikarantina: rebuild ke file baru (C4, opsional)

Bila replay menolak dengan `CAPTURE_PUBLICATION_UNCONFIRMED`, **jangan** membersihkan marker,
mengedit, atau menghapus journal itu. Untuk menyelamatkan data yang publikasinya sudah terkonfirmasi
sebelum karantina, bangun artefak baru dari prefix input yang sah:

```powershell
& $py -m xauusd.realtime.market_data.journal_rebuild rebuild --source $journal `
    --output (Join-Path $private "pilot-$stamp-rebuild.sqlite3") `
    --json (Join-Path $private "rebuild-$stamp.json")
"Exit code: $LASTEXITCODE"
```

- Yang di-replay hanya input **sebelum** marker karantina pertama. Input yang dikarantina dan
  semua input sesudahnya (biasanya FAULT) tidak ikut; id, jenis, waktu dan alasan FAULT-nya tercatat
  di manifest.
- Sumber dibuka baca-saja dan **tetap dikarantina**. Rebuild bukan clearance dan tidak membuat
  journal bisa dipakai capture lagi; sesi berikutnya tetap memakai journal baru.
- Hasilnya artefak read-only (`replay_complete` + `rebuild_provenance`). Output yang sudah ada tidak
  pernah ditimpa (exit 1, `OUTPUT_SUDAH_ADA`).
- Manifest `rebuild-*.json` boleh dikirim balik (tanpa harga). Artefaknya sendiri tidak.

### 5.5 Inventaris retensi (C4, baca-saja)

```powershell
& $py -m xauusd.realtime.market_data.journal_rebuild inventaris --folder $private `
    --json (Join-Path $private "inventaris-$stamp.json")
```

Jalankan inventaris setelah collector berhenti, saat folder tidak sedang berubah. Pada kandidat C9,
`MUNGKIN_AKTIF` mencakup semua sidecar SQLite, termasuk WAL kosong, dan perubahan terdeteksi saat
pembacaan. `TERCADANG` mensyaratkan input dan settings identik dengan replay selesai yang lulus
`integrity_check` di folder yang sama. Status lain adalah `BELUM_TERCADANG`, `DIKARANTINA`
(dengan `rebuild_tersedia`), `ARTEFAK_REPLAY`, `ARTEFAK_REBUILD`, dan `BUKAN_JOURNAL`. Pakai SHA yang telah diperiksa dan konfirmasikan bukti native sebelum
memakai label untuk retensi. Penghapusan manual tetap memerlukan otorisasi
tertulis owner. Nama laporan JSON harus baru.
Rotasi segmen journal aktif sengaja tidak ada: satu file journal per sesi pilot.

## 6. Apa yang diukur dan cara membacanya

Dari `densitas-*.json` (semua agregat, tanpa harga dan tanpa login/server):

| Bagian JSON | Isi | Dibandingkan dengan |
|---|---|---|
| `tick_per_detik`, `tick_per_menit` | median, p95, p99, max (nearest-rank; detik tanpa tick dihitung 0) | densitas sintetis 1/4/10/20 tick/s di laporan R5.2 |
| `per_jam_utc[]` | statistik yang sama per jam UTC | jam likuid vs sepi |
| `celah_antar_tick.terpanjang` | 5 celah terpanjang beserta waktunya | ambang `UNEXPLAINED_GAP` 20 s per menit |
| `storage.byte_per_tick_journal`, `byte_per_poll` | ukuran tersimpan per tick dan per poll | 3.668–13.813 B/poll sintetis R5.2 |
| `storage.proyeksi_mib_2j`, `proyeksi_mib_24j` | proyeksi linier dari laju terukur | budget yang dipakai |
| `anggaran.rekomendasi`, `anggaran.dibandingkan` | budget/min-free yang disarankan vs yang dipakai | `--journal-budget-mib 350 --min-free-mib 700` |
| `kesehatan`, `input.fault_per_alasan` | clock trust, status recovery, alasan kualitas menit, FAULT | kriteria abort §4 |

Pilih jendela dua jam yang **likuid** (mis. tumpang-tindih London–New York, sekitar 12:00–16:00 UTC
pada hari kerja) agar p95/p99 mewakili beban puncak. Sesi di akhir pekan akan menghasilkan journal
kosong (exit 3).

## 7. Bukti yang dikirim balik

**Boleh dikirim** (agregat, tanpa data mentah):
1. `persetujuan-pilot.txt` (boleh disamarkan namanya), dan commit SHA yang dipakai.
2. `densitas-*.json` dan `densitas-*.txt`, `sizing-*.json`.
3. SHA-256 journal (dari `Get-FileHash`), daftar berkas folder privat (nama + ukuran).
4. Waktu mulai/selesai UTC, exit code collector, cara berhenti (Ctrl+C atau paksa), alasan abort bila ada.
5. Potongan log collector yang relevan: baris `collector_stopped`, `Batch collector stopped`,
   `batch_retry`, `recovery_degraded`, `capture_degraded`, `clock_trust`, `collector_shutdown`, dan
   hitungan baris `batch_committed`. Ganti path yang memuat nama user Windows dengan `<private>`.
6. Versi: Windows, Python, paket `MetaTrader5`, build terminal MT5, nama broker (tanpa nomor akun).
7. Hasil replay (exit code) bila dijalankan.
8. Manifest rebuild `rebuild-*.json` dan `inventaris-*.json` bila dijalankan (tanpa harga).

**Jangan pernah dikirim atau di-commit ke GitHub:** journal SQLite, sidecar `-wal`/`-shm`, hasil
replay, tick atau harga mentah, login/password/investor password, nomor akun, nama server bila
mengidentifikasi akun, dan screenshot yang memperlihatkan semua itu. Data broker tetap di mesin owner
dan mengikuti syarat lisensi broker.

## 8. Yang tidak dicapai pilot ini

- Tidak mengkualifikasi feed, tidak membuat data `qualified`, dan tidak membuka jalur ke sinyal atau
  eksekusi.
- Tidak menutup DC-IQA-01 (timing recovery native butuh runbook delta tersendiri), R51-IQA-01/02/03,
  maupun IQA-R3-10. Angkanya menjadi masukan untuk audit independen berikutnya.
- Tidak mengubah status trading apa pun: setiap keputusan trading tetap mengikuti
  `docs/TRADING_PLAN.md`.
