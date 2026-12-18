# Pre-VPS acceptance delta · 18 Desember 2026

Branch `claude/pre-vps-acceptance-delta`, dasar main `227c061` (#140). Sprint ini hanya memuat pekerjaan
yang bisa diselesaikan tanpa laptop owner dan tanpa VPS. Tidak ada pilot, MT5, OAuth/Drive, historical
backtest, trading, holdout atau data pasar aktual. Deadline 150 ms, gate L8 1c 0/30, ambang B22/V1b dan lock
44 paket tidak diubah. Master Log, `web/progres.html` dan matriks blocker **tidak disentuh**; pembaruannya
diserahkan ke integrator (usulan status di §8).

Semua hasil Windows di bawah adalah **runner hosted GitHub** (Windows Server 2022, sintetis). Tidak satu pun
diklaim sebagai lulus native laptop atau VPS.

## 1. Rekonsiliasi branch

Remote branch sudah berisi `237d5b3` dari sesi paralel (tanpa PR). Commit itu digabung, bukan ditimpa
(`6dc3abb`). Ditemukan satu pelanggaran: `237d5b3` menambah tes ke `tests/phase02b_int_iqa/test_iqa_adapters.py`,
padahal direktori itu dipatok `git diff --exit-code 4ce07f9…` oleh workflow Phase 02B low-storage. File itu
dikembalikan ke kanonis dan tesnya dipindah ke `tests/test_regresi_windows_tzdata.py`. Pemeriksaan
`git diff 4ce07f9 HEAD -- tests/data_pipeline tests/phase02b_int tests/phase02b_int_cal tests/phase02b_int_iqa`
kosong di head akhir. Sesi paralel kemudian menambah `85b293b` (`-TanpaRealtime` untuk CI hosted saja) dan
digabung dengan merge biasa (`7095b1d`). Perbaikan alias `history` di `ci_emergency_stop.ps1` dibuat bersamaan oleh kedua sesi; nama `Get-DeployHistory` dari sesi paralel dipertahankan (`4eb46a5`).

## 2. MIG-E-01: penerimaan independen sebelum S13

| Pemeriksaan | Hasil |
|---|---|
| 44 hash lock vs file yang diterbitkan PyPI | 44/44 cocok, semua cp312 win_amd64 / abi3 / py3-none-any, tidak ada yang yanked |
| `pip download --require-hashes` target win_amd64 cp312 | 44/44 terunduh dan terverifikasi |
| Resolusi independen dari 4 requirements + MT5 | 42 paket sama dengan lock; selisih hanya pywin32/colorama (marker Windows) dan `google-auth` |
| `google-auth` | resolver kini memilih 2.63.7, lock 2.63.6; dengan 2.63.7 `test_backup_receipt_dependencies_and_synthetic_signature` gagal. **Perbaikan**: pin `google-auth==2.63.6` di `requirements-drive-oauth.txt` agar requirements dan lock tidak bisa menyimpang lagi |
| Hash NuGet Python 3.12.10 (`0eb85c2d…`) | diunduh ulang, cocok |
| CI "VPS Python lock (Windows)" | sukses di `237d5b3`, `8670d96`, `81e33ed` dan head akhir |

Disposisi: **diterima sebagai engineering change** untuk dipakai S13. Penerimaan ini menyangkut keutuhan
lock dan provenance, bukan perilaku runtime di VPS (itu V2/V3).

## 3. #120 / DC-IQA-01

- Diff hanya mengubah jalur kirim di `sdk_worker.py`: request ditulis dari thread pemanggil **sebelum**
  thread pembaca dimulai, ditambah field log `generation`/`request`. Batas `MAX_REQUEST + 4 <= BUFSIZE`
  dikunci tes.
- `tests/realtime/test_phase_05c_l8_lifecycle.py`: 43 PASS Linux.
- Mutasi (kembali mengirim dari thread pembaca) gagal tepat di
  `test_request_reaches_child_before_reply_reader_thread_starts`; file dipulihkan.
- CI #120 head `5bf5241` hijau termasuk W-NAT 05c/lain windows-latest.

Disposisi: **diterima sebagai engineering change. Efektivitasnya di Windows TIDAK terbukti.** Bukti 15 Des
(kegagalan idle-dciqa-21/23/24) mendahului perbaikan; hanya V3 (30 run 1c di VPS) yang bisa memutuskan.
Catatan independensi: peninjau adalah sesi Claude lain, bukan sesi penulis, tetapi bukan manusia.

## 4. A9-WIN-01, L8-ANL-01, V1b

| Item | Bukti | Batas |
|---|---|---|
| A9-WIN-01 | owner pytest Windows hosted 3.12.10 dan 3.13: `test_fingerprint_third_time_per_os[nt]` dan kasus symlink PASS | hosted, bukan laptop |
| L8-ANL-01 | `tools/owner/tests/test_l8_log_powershell.py` baru: log pytest asli lewat `powershell`/`pwsh` `*>`; PS 5.1 menulis UTF-16 LE+BOM dan `analisis_l8_log` tetap membaca 7 admission, 1 timeout generation 1, verdict ADMISSION. Di CI wajib jalan (`XAUUSD_REQUIRE_PS=powershell,pwsh`), tidak boleh skip diam-diam | jalur redirect nyata, data log sintetis |
| V1b validator | kontrol mutasi sesi paralel (loose_target, gap_900, gap_600, boot_ahead) dipertahankan | — |
| V1b: risiko `URUTAN_BOOT_INVALID` palsu | `deployment/vps/tests/probe_boot_stability.ps1` di Windows Server 2022 hosted: CIM `LastBootUpTime` 30 sampel, distinct=1 (resolusi 0,5 s), tidak berubah setelah `Set-Date -Adjust +2s`, sementara boot turunan tick ikut bergeser. Validator **tidak diubah** | konsekuensi: kolom boot tidak mendeteksi resync manual, sesuai dokumen; perlu konfirmasi sekali di VPS (H2) |

## 5. Regresi Windows yang bisa direproduksi CI hosted

| Gejala (#139) | Akar masalah | Perbaikan | Kontrol |
|---|---|---|---|
| 1 FAIL tzdata `PermissionError` | di Windows membuka folder zona (`America`) menghasilkan `PermissionError`, di POSIX `IsADirectoryError` | `tools/phase02b_int/adapters.py`: zona harus berupa **file** di `tzdata.zoneinfo`, ketiga error dipetakan ke `ValueError("unknown source timezone")` | `tests/test_regresi_windows_tzdata.py`: emulasi PermissionError; kode lama gagal 3 tes, kode baru lulus; America/New_York, Europe/Athens, Etc/GMT-2 tetap diterima |
| 8 collection error `fcntl` | 8 modul memang POSIX-only (lock file `fcntl`) dan sebagian berada di direktori yang dipatok | `tests/conftest.py` + `tests/_posix_only.py`: di Windows ke-8 modul tidak dikoleksi **secara eksplisit**; ringkasan pytest mencetak `W-NAT-07: 8 modul POSIX-only tidak dikoleksi di Windows`, satu baris per modul, dan "Bukan PASS" | `XAUUSD_POSIX_ONLY_STRICT=1` mematikan isolasi; CI memastikan koleksi strict gagal **tepat 8 ERROR**. Tes subprocess tanpa `fcntl` memastikan daftar persis (mutan +1/−1 terbunuh) |
| 4 FAIL dist belum dibangun | `web/quantlab/dist` tidak dibangun sebelum pytest | workflow delta dan `uji_native_05c.ps1 -RegresiPenuh` menjalankan `npm ci && npm run build` dulu; conftest mencetak bagian "dist belum dibangun" bila tetap hilang | job delta: 4 tes dashboard dijalankan sesudah build |

W-NAT-07/B21 **tetap OPEN**: ke-8 modul tidak teruji di Windows. Isolasi ini membuat kegagalan lain terlihat,
bukan menutup gap. Keputusan B21 (port ke `msvcrt`/`portalocker` atau terima POSIX-only) tetap di owner.

## 6. Software baru untuk B8/B13 dan kesiapan VPS

| Komponen | Isi | Tes |
|---|---|---|
| `tools/owner/nilai_bukti_l8.py` | Penilai bukti V3/V4 read-only, stdlib: SHA256SUMS lengkap dan tanpa file asing; kelengkapan idle-lifecycle, idle-spawn-1..3, idle-dciqa-1..30 (`--ulang` < 30 ditolak), L1/L2-dciqa-1..5 bila ada; JUnit per run; `session_lost` dihitung dari seluruh baris log; V4: setiap kegagalan 1c/L wajib memuat `SDK_TIMEOUT` lalu `RECOVERY_SESSION_LOST`; worker yatim; konsistensi dengan `ringkasan.txt`; `pembungkus.txt` (kontaminasi, `uji_kering`, ref review/EDR, tautan folder). Verdict: `TIDAK_DAPAT_DINILAI` (2), `GAGAL` (1), `KANDIDAT_LULUS_MENUNGGU_IQA` (0). **Tidak pernah mengeluarkan PASS**: B8/B13 tetap butuh IQA manusia | 14 PASS, termasuk parsing `reports/native_delivery_20261215/bukti/l8_ringkasan.txt` asli (44 run, gagal 21/23/24) |
| S10b Node portable | `Deploy-QuantLabVps.ps1`: unduh `node-v22.24.0-win-x64.zip`, verifikasi SHA256 `4263b6f7…e3366` (dicek dari SHASUMS256 resmi dan unduhan 35.732.120 byte), ekstrak ke `C:\QuantLab\node\22.24.0`. Tanpa Node, langkah 3 L8 (build dashboard) tidak bisa jalan di VPS | deploy tests: RENCANA 24, idempoten sesuai=32, dua tes baru |
| `-Venv` / `-Node` | `uji_native_05c.ps1`, `uji_l8_native.ps1`, `l8_tanpa_agen.ps1`: langkah 3 memakai venv S13 (lock ber-hash) tanpa pip install; cek 3.12.10 AMD64 dan `pip check` tetap wajib | owner pytest; perilaku laptop berubah: langkah 3 kini memakai venv langkah 1 |
| `ci_emergency_stop.ps1` | uji `-Apply` emergency stop di runner hosted saja (menolak jalan tanpa `GITHUB_ACTIONS=true`). A: graceful Ctrl+C, task Disabled, HALT dipasang, start berikutnya ditolak `HALT_PRESENT`. B: SIGINT diabaikan → hard stop sesudah 15 s, tanpa HALT | lihat §7 |
| Dokumen | `deployment/vps/docs/HARI_PERTAMA_VPS.md` (baru), baris S10b di INSTALL_RUNBOOK, perintah V3 di ACCEPTANCE_CHECKLIST, README | — |

## 7. Hasil uji

Head kode yang diuji CI: `4eb46a50e537a90c1db7731fc67db81616b457cd`. Commit sesudahnya hanya memperbarui laporan ini.

Lokal Linux (Python 3.13.18, pwsh 7.7.1, dist dibangun): `tests tools/owner/tests deployment/vps/tests`
di `7095b1d` (sesudahnya hanya skrip CI PowerShell dan dokumen berubah) → **2697 passed, 20 skipped, 4 xfailed,
0 failed**, 26 subtests, 25 menit. Termasuk `deployment/vps/tests` dan `tools/owner/tests`. Ke-8 modul fcntl
dikoleksi dan lulus di Linux.

CI di head kandidat:

| Workflow / job | Hasil | Isi |
|---|---|---|
| [Regresi Windows delta](https://github.com/2013tib-droid/Xauusd/actions/runs/50201957952) · delta | sukses | koleksi Windows: 0 error, daftar W-NAT-07 tepat 8 modul; koleksi strict: tepat 8 `ERROR tests/…` fcntl; sesudah build dist: **56 passed, 2 xfailed** (dashboard, tzdata, isolasi, analisis L8, `tools/owner/tests` dengan PS 5.1 dan pwsh wajib) |
| · emergency-stop (PS 5.1) | sukses | **14/14 LULUS**: A graceful Ctrl+C, tugas Disabled, HALT, `HALT_PRESENT` menolak start, dry-run sesudahnya exit 0; B hard stop sesudah 19,0 s (batas 15 s), tanpa HALT |
| · boot-probe | sukses | `LastBootUpTime` distinct=1 dari 30 sampel sebelum dan sesudah `Set-Date -Adjust`; boot turunan tick distinct=30 |
| [VPS Python lock (Windows)](https://github.com/2013tib-droid/Xauusd/actions/runs/50201957932) | sukses | 44 paket ber-hash, import |
| [Main INT-CAL provenance](https://github.com/2013tib-droid/Xauusd/actions/runs/50201958000) · [Phase 02B INT-CAL](https://github.com/2013tib-droid/Xauusd/actions/runs/50201958057) | sukses | — |
| [Owner tools L8/CLK](https://github.com/2013tib-droid/Xauusd/actions/runs/50201958095) | sukses | owner pytest Windows 3.12.10 dan 3.13, powershell/pwsh, analisis-log; **regresi-windows** (`uji_native_05c.ps1 -RegresiPenuh -TanpaRealtime`, PS 5.1, dist dibangun): **1768 passed, 3 skipped, 4 xfailed, 0 failed, 0 error koleksi**, 8 modul W-NAT-07 dicantumkan "Bukan PASS". Tiga skip: `jsonschema` tidak terpasang di venv owner (`test_cloud4::test_schema`, `test_phase_03b::test_schema_validation`, `test_phase_03b_iqa::test_iqa_schema_reason_codes_and_registry`), sudah ada sebelum sprint |
| [Phase 02B low-storage](https://github.com/2013tib-droid/Xauusd/actions/runs/50201957945) | sukses | termasuk pin `git diff --exit-code 4ce07f9…` |
| [Situs & Uji](https://github.com/2013tib-droid/Xauusd/actions/runs/50201957939) | sukses | — |
| [Phase 05C W-NAT](https://github.com/2013tib-droid/Xauusd/actions/runs/50201957942) | 05c ubuntu/windows, lain ubuntu, owner-command sukses; `lain (windows-latest)` masih berjalan saat laporan ditulis; lihat PR | `tests/realtime` di Windows; regresi-windows melewatinya karena sudah dicakup di sini |

Dibandingkan #139 (2415 PASS, 5 FAIL, 8 collection error): kini 0 FAIL dan 0 collection error di Windows
hosted, dengan 8 modul POSIX-only tercantum eksplisit. Jumlah lulus tidak sebanding langsung karena
`tests/realtime` dijalankan di job W-NAT terpisah.

## 8. Blocker tersisa (usulan untuk integrator, belum dicatat di log)

| Blocker | Status sesudah sprint |
|---|---|
| B22 / V1b offset < 0,1 s, seri ≥ 24 jam + reboot | FAIL/NOT RUN: butuh VPS; validator siap, probe boot hosted stabil |
| L8 1c 0/30, deadline 150 ms | NOT RUN di VPS; #120 diterima sebagai engineering change, efektivitas belum terbukti |
| B8 / B13 | PIA: penilai bukti siap, IQA manusia wajib |
| B7 | NOT ESTABLISHED (tidak disentuh) |
| B21 / W-NAT-07 | OPEN, keputusan owner; kini terlihat eksplisit di setiap run Windows |
| DEP-C-01/02 | emergency stop lulus hosted (sintetis); native VPS belum |
| V0–V8 | belum terbukti; runbook, preflight, rollback dan emergency stop siap dipakai |
| MIG-E-01 | diterima (lock/provenance); runtime dibuktikan di V2/V3 |

## 9. Begitu VPS tersedia

Ikuti [HARI_PERTAMA_VPS.md](../deployment/vps/docs/HARI_PERTAMA_VPS.md). Ringkasnya:

1. Owner memutuskan K1 (instans), K2 (`Candidate.Sha` = merge PR ini di main) dan K4 (§2–3 laporan ini). Tanpa ketiganya, jangan mulai.
2. H1 (±3–5 jam): bootstrap, preflight, `Deploy-QuantLabVps.ps1` dry-run lalu `-Apply` S01–S15 (termasuk S10b), sinkronisasi waktu, lalu **mulai seri jam secepatnya**. Ini jalur kritis karena V1b butuh ≥ 24 jam dan satu reboot.
3. H2: reboot terencana, lalu V0–V2 dan validasi seri jam.
4. H3: dengan izin K5, V3 lewat `l8_tanpa_agen.ps1 -Venv … -Node …`, lalu `python tools/owner/nilai_bukti_l8.py <folder>`. Hasil terbaik adalah `KANDIDAT_LULUS_MENUNGGU_IQA`, bukan PASS.
5. Kegagalan di titik mana pun → berhenti, rollback atau emergency stop sesuai tabel di dokumen itu.
