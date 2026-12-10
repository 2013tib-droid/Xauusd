# Bukti owner — 10 Desember 2026 (L8, C3, D-TZ)

Dikumpulkan di laptop owner (Windows 11 Home 10.0.26300, Python 3.12.10, Node 22.23.4, PowerShell 5.1)
oleh sesi Claude Code lokal, pada `main` = `808c9b3feb00790fdf632f3b53744b4ba551c1a2`. Sesi ini hanya
mengumpulkan bukti: **tidak ada order, tidak ada data yang dihapus, tidak ada backtest, holdout tidak
dibuka**. Data pasar tidak ikut di folder ini; yang ada hanya log, ringkasan, dan spec.

Catatan awal: laptop semula berada di cabang `owner/cekdata-revisi` (tertinggal dari `main`, tanpa
`uji_native_05c.ps1`, `cekdata.py` versi lama). Semua bukti di bawah dibuat dari `origin/main` `808c9b3`.

## 1. Jam Windows (L8, bagian jam) — BELUM SELESAI

| Waktu (WIB) | Pengukuran | Hasil |
|---|---|---|
| 21:44:57 | `w32tm /query /status` | Source **Local CMOS Clock**, Leap 3 (*not synchronized*), Last Sync *unspecified* |
| 21:44:58 | `stripchart time.windows.com`, 5 sampel | +0,0146 … +0,0192 dtk |
| 21:45:07 | `stripchart pool.ntp.org`, 5 sampel | +0,0160 … +0,0209 dtk |
| 21:45:27 | `w32tm /resync /force` | **GAGAL — Access is denied (0x80070005)**; sesi tidak berjalan sebagai Administrator |
| 21:45:37 | `stripchart time.windows.com`, 5 sampel, **tanpa sinkronisasi** | +0,0160 … +0,0229 dtk |
| 21:58:24 | `ntp_baseline_pre_sync.txt` (lihat §5) | +0,0266 … +0,0347 dtk; status masih Local CMOS Clock |

Offset terukur di bawah ±0,1 dtk, tetapi **sinkronisasi NTP tidak terjadi**: jam masih berjalan dari
CMOS dan bisa melantur lagi (9 Des: +0,93 dtk). Antara 21:45 dan 21:58 offset naik dari ±0,02 ke
±0,03 dtk. Pengukuran dengan Zscaler menyala tidak dilakukan (proses Zscaler tidak terdeteksi).
Langkah yang tersisa untuk owner, di PowerShell **as Administrator**:

```
w32tm /config /manualpeerlist:"time.windows.com,0x9 pool.ntp.org,0x9" /syncfromflags:manual /update
w32tm /resync /force
w32tm /query /status /verbose
w32tm /stripchart /computer:time.windows.com /samples:5 /dataonly
```

## 2. W-NAT native re-run (L8) — FAIL (exit 1), penyebab terdiagnosis sebagian

Perintah: `powershell -ExecutionPolicy Bypass -File tools\owner\uji_native_05c.ps1 -Sha 808c9b3feb00790fdf632f3b53744b4ba551c1a2 -Branch main`
(suite lengkap). SHA sengaja head `main`, bukan head PR #55: PR #55 sudah ada di `main`, dan dengan begitu
C1 (`75dd179`) juga berjalan native untuk pertama kali.

| Suite | Tes | Gagal | Error | Skip | Waktu |
|---|---|---|---|---|---|
| `05c` | 358 | **2** | 0 | 7 | 394,5 dtk |
| `lain` (05A, dashboard) | 336 | 0 | **2** | 0 | 1370,5 dtk |

Angka diambil dari JUnit XML. Di akhir **kedua** suite pytest juga mencetak traceback
`PermissionError: [WinError 5] Access is denied: ...\pytest-of-<user>\pytest-current` dari
`pytest_sessionfinish` (pembersihan symlink tmp pytest), sehingga ringkasan `-rfE` tidak tercetak.
Itu masalah lingkungan tmp pytest di Windows, bukan tes.

**05c — 2 FAILED**, `test_phase_05c_q7_c1_independent.py::test_q7_limitation_unreopened_old_quarantine_is_exported_by_r5[r5_1]`
dan `[r5_2_polos]`: `OSError: [Errno 9] Bad file descriptor` di `<4bd6979:tick_journal.py>:678`. Baris itu
pada kode **historis** R5 (`4bd6979`, dimuat dari git oleh tes Q7) adalah `os.fsync(handle.fileno())` pada
handle `"rb"` — kelas cacat W-NAT-01 yang memang gagal di Windows dan sudah diperbaiki di kode produksi.
Jadi kegagalan ini ada di tes independen Q7 yang tidak portabel ke Windows, **bukan** regresi kode
produksi `main`. Diagnosis ini dari membaca baris tersebut; belum diverifikasi dengan perbaikan tes.

**lain — 2 ERROR (setup)**, `test_phase_05a_writer_integration.py::test_writer_never_releases_a_rejected_checkpoint[queue]`
dan `[clock-untrusted]`: `ReconciliationError: v2 observed recovery budget exhausted`
(`xauusd/realtime/storage.py:164`). Hipotesis (belum diverifikasi): anggaran waktu recovery terlampaui
di laptop yang lambat, keluarga W-NAT-09. Di CI hosted Windows suite ini 336 passed.

Semua hash di `wnat/SHA256SUMS.txt` (dibuat skrip) dicocokkan ulang dan sama.

## 3. Ekspor spec MT5 akun Standard (bahan C3) — SELESAI

`.venv\Scripts\python.exe tools\owner\export_mt5_symbol_spec.py --out ... --symbol GOLD` →
`SPEC_EXPORTED symbol=GOLD mode=DEMO checks=OK`, diekspor 2026-12-10T14:46:54Z, terminal build 6380.

USD, leverage 1000, stop-out 20 % (mode persen), margin call 50 %; kontrak 100, digits 2, point 0,01,
tick value 1,0; lot min 0,01, **step 0,001**, max 50; stops/freeze level 0; spread float (54 point saat
ekspor); swap long −74,75 / short +16,53 (mode 1, triple hari ke-3); margin 0,01 lot = 3,79 USD.

Batasan: API hanya menunjukkan `trade_mode=DEMO`, bukan jenis akun. Konfirmasi "Standard" berasal dari
pernyataan owner di Members Area XM (`mt5/xm_account_type_confirmation.txt`, lihat §5); tautan akun ↔
ekspor belum terbukti dari berkas. Komisi dan slippage `null`; spec `qualified: false`. Izin data broker
tetap NOT VERIFIED. `mt5.initialize()` membuka terminal MT5; terminal tidak ditutup oleh sesi ini.

## 4. `cekdata` tanpa `--source-tz` (bahan D-TZ) — SELESAI

`data/XAUUSD_M15.csv` (sha256 `df7bcb698fe7464d7c1d11476380ec19b12de68aa254571c52dc11673d77a022`,
92.934 bar, 2023-01-03 01:00 → 2026-12-08 17:15 jam server):

| Zona | Minggu meleset | Puncak |
|---|---|---|
| Europe/Athens | 0 | 09:00 NY |
| NY+7 | 15 | 09:00 NY |
| Etc/GMT-2 | 85 | 10:00 NY |
| Etc/GMT-3 | 85 | 09:00 NY |
| UTC | 85 | 12:00 NY **TIDAK sesuai** |

Pemeriksaan v1.35: Athens dan NY+7 sama-sama "puncak … NY" tanpa "TIDAK sesuai". Verdikt BOLEH LANJUT;
11 lonjakan (termasuk 2026-01-29 17:15, bar holdout L3). **D-TZ tidak diputuskan di sini** — itu keputusan
tertulis owner (L2). Ekspor 2020–2022 tidak dijalankan ulang. Perintah backtest yang disarankan
`cekdata` di akhir output **tidak** dijalankan.

## 5. Berkas yang tidak ditulis sesi ini

`jam/ntp_baseline_pre_sync.txt` (21:58) dan `mt5/xm_account_type_confirmation.txt` (22:03) muncul di
folder bukti lokal saat uji W-NAT berjalan, ditulis owner atau sesi lokal lain. Isinya dibaca sebelum
disertakan, dan hash-nya cocok dengan `SHA256SUMS.txt` milik penulisnya. Nomor akun di dalamnya sudah
disamarkan oleh penulisnya.

Log pytest dan konsol memuat path lokal dengan nama pengguna Windows; isinya tidak diedit supaya hash
tetap sah.

## 6. Daftar berkas dan SHA-256

| Berkas | Byte | SHA-256 |
|---|---|---|
| `dtz/cekdata_XAUUSD_M15_tanpa_source_tz.txt` | 3237 | `806b19d50e32fa8dbe352a49ed3f5c1eeacf3e5574b350246d4e99ec5706c400` |
| `jam/clock_before.txt` | 1333 | `31f1a668d77db19a1e5557b019d857a7e97434df26561758320665f5fb43bdec` |
| `jam/clock_resync_attempt.txt` | 582 | `c34d207d1c6e0044757e431488561d25eda84891c0247e71ef887df2038ae75e` |
| `jam/clock_after_no_admin.txt` | 365 | `8b0273e430a515bbb66927880abe041a6092e52f71a70dd8b7056125acaf68c6` |
| `jam/ntp_baseline_pre_sync.txt` | 607 | `f03c33f2167376c9cbc641bbac29ed640af50f16b556340e157cd6accd2ce4a2` |
| `mt5/mt5_symbol_spec.json` | 1259 | `4f57be8c62d1920f6c799134bc9b40811f5347952e5263e5cbbc40d6e11c070d` |
| `mt5/smallcap_spec.draft.json` | 482 | `08721f72fcb9e8d8a191d1233b923bce86df1e4de79f5e37a556fd4dd4b78ac6` |
| `mt5/mt5_export_console.txt` | 242 | `f9db6a621d74d6ad1bdba99596f9189c8feede3f3ca274f65fde3044af11df84` |
| `mt5/xm_account_type_confirmation.txt` | 800 | `ab9210b261eeecbdc27b94f1b68b276532cd8304275e4a544a301e91edca4db3` |
| `wnat/environment.txt` | 305 | `1b05b0978e27ac83de6f2b063c01df8de1473b7f03c024d82007e0ff9d3ff15a` |
| `wnat/pip-check.txt` | 64 | `6326999b2d47daff6338070efad9139a62dd802f33019eab621859ade33fc907` |
| `wnat/pip-freeze.txt` | 520 | `20942a024ae48be654bf7eddca0a0a0fbc589421ba705bcc12c709788079ddf6` |
| `wnat/pytest-05c.txt` | 100256 | `d4c01ec4c53c7a07a1263859838420e54c8b63754b2bb9fb4a51d3a97ce2c1cb` |
| `wnat/pytest-05c.xml` | 58720 | `6bd121aa81c63d626ef297e5f4b9a1789691dedca4b46daa61460755f027c62e` |
| `wnat/pytest-lain.txt` | 98436 | `89aaffbe689b5b1b83bd3c85ce38ada5fbcc7b9bd887e25986b21e046692d5f7` |
| `wnat/pytest-lain.xml` | 56893 | `b37a60f829fa59cfb746870ce9531384991be711a28eedaab372aec9dd8c980b` |
| `wnat/ringkasan.txt` | 40 | `52a623a8d140fe977c02f79f47c0005941f4aa098513c067cb2aab49371abfc4` |
| `wnat/SHA256SUMS.txt` | 657 | `d9fab89c51000b7206f28d1144dd147b0fd7eef37e14e2e5aaa93d8da4778557` |
| `wnat/uji_native_console.txt` | 103630 | `b1bfea4292c374b9ae35c530a33475df52feb968c2f7e5f0a13160a5d9b3518d` |
