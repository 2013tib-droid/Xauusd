# Laporan eksekusi native · 15–16 Desember 2026

Pelaksana: Claude Laptop (Opus 5.5) bersama owner, laptop owner ASUS X412FL, Windows 11, Wi-Fi rumah.
Basis main dan kandidat: `963f084573564c11e21d97a2a9579061353c1d53` (PR #115, CI `uji`/`build`/`deploy`
success, nol PR terbuka saat mulai). Branch dokumen `claude/native-delivery-20261215`.
Bukti mentah ada di luar repo, `%USERPROFILE%\xauusd_evidence\final-963f084…`. Ringkasan hash ada di §7.

Tidak dijalankan: pilot, MT5, backtest historis, holdout, akuisisi data, trading, transfer data owner,
eviction, pembelian VPS.

## 1. Keputusan owner malam ini (dialog, 15 Des ±20:45 WIB)

| Ref | Keputusan |
|---|---|
| OWN-20261215-01 | Pin SHA kandidat `963f084…` |
| OWN-20261215-02 | **EDR-L8-01 disetujui**: deadline worker = `time.perf_counter_ns`. 150 ms tertulis tetap. Pelonggaran efektif ≤ 15,6 ms di Windows/3.12 diterima |
| OWN-20261215-03 | Drive OA-NAT-03: resume + restore lane A, lalu lane B dan C baru, fixture sintetis saja. Berhenti pada kegagalan pertama |
| OWN-20261215-04 | Urutan: L8 dulu (owner, tanpa agen, sesudah restart), lalu Drive |

Referensi review untuk pembungkus L8: review Codex P1-01/02 di #115
([Paket E](../XAUUSD_FASE6_DELIVERY_E_20261215.md)).

## 2. B22 · jam

**Status: FAIL (offset) · sinkron otomatis PASS.** B22 tetap terbuka.

| Waktu WIB | Kejadian | Bukti |
|---|---|---|
| 14 Des 22:40:42 → 15 Des 20:19:39 | Jam membeku selama laptop mati, lalu dikoreksi otomatis +77.936 s dalam hitungan detik setelah menyala (resume, bukan restart) | `b22_jam_20261215.txt` |
| 20:57:12 | Restart owner (boot baru) | `1_jam_preflight.txt` |
| 20:59:59 | W32Time (Automatic Delayed) aktif. Sumber `Local CMOS Clock` | `1_event_w32time_sejak_boot.txt` |
| 21:01 | Langkah 1: 10 sampel −0,63…−0,65 s, preflight FAIL (CPU 40%, W32Time) | `1_preflight.txt`, `1_stripchart.txt` |
| 21:17:05–21:17:19 | NtpClient menerima data (id 37), lalu sinkron otomatis ke pool.ntp.org (id 35). **Tanpa resync manual** | `1b_pantau_sinkron_otomatis.txt` |
| 21:18–21:43 | Koreksi bertahap −0,62 → −0,51 s (±0,0044 s/menit). < 0,1 s tidak tercapai dalam 45 menit sesudah boot | `1c_pantau_konvergensi.txt` |

Registry W32Time: `ResolvePeerBackoffMinutes=15`, `MaxPos/NegPhaseCorrection=54000`, `SpecialPollInterval=32768`,
server `time.windows.com,0x8 pool.ntp.org,0x8`. Penjelasan yang konsisten dengan data, tetapi belum dibuktikan:
layanan mulai sebelum Wi-Fi siap, resolusi peer gagal, lalu menunggu backoff ±15 menit. Sesudah sinkron, selisih
< MaxPhaseCorrection dikoreksi dengan slew lambat.

Keputusan owner OWN-20261215-05 (21:4x WIB): L8 dilanjutkan sesuai preflight (gerbang preflight = sumber NTP dan
selisih HTTP ≤ 2 s). Kriteria B22 < 0,1 s dicatat NOT MET. Tidak ada resync manual.

## 3. L8 · B20 · DC-IQA-01 · ENV-PWSH-01

**Status: L8 FAIL (tidak diulang).** B20/L8 dan DC-IQA-01 tetap terbuka. B8/B13: kegagalan fail-closed
terbukti di laptop, penerimaan IQA pending.

Run resmi owner tanpa agen, pembungkus `l8_tanpa_agen.ps1`, mulai 21:53:45 WIB, paket 21:55:46–22:16:30
(1.244 s), `paket_l8_exit=1`. Bukti: `l8run_20261215-215345-d5825e` (pembungkus) dan
`l8_20261215-215548-883ebb` (paket). Uji kering sebelumnya `l8run_20261215-215126-8527f1`: DITOLAK=0, exit 0.
`l8run_20261215-205112-cfd834` adalah uji skrip oleh Claude (DITOLAK karena agen aktif), **bukan bukti L8**.

| Langkah | Hasil | Kriteria | Verdict |
|---|---|---|---|
| Preflight (paket) | 0 syarat gagal. RAM 2,40 GiB, CPU 17%, NTP, HTTP 0,8 s | lulus | PASS |
| 1a lifecycle 1× | exit 0, `sdk_deadline=8`, `session_lost=1`, 0 yatim | semua lulus, 0 yatim | PASS |
| 1b spawn 3× | 3/3 exit 0, 0 yatim | semua lulus | PASS |
| 1c DC-IQA-01 30× | **3/30 gagal** (run 21, 23, 24). Tiap kegagalan `sdk_deadline=2`, fase `execution`, `session_lost=2`, 0 yatim. CPU sampel 22/30/37% | 0/30 | **FAIL** |
| 2 L1 (4 burner, BelowNormal) | 2/5 gagal, semuanya `SDK_TIMEOUT` + `RECOVERY_SESSION_LOST`, 0 yatim | gagal harus fail-closed, 0 yatim | PASS (keselamatan) |
| 2 L2 (7 burner, Idle) | 1/5 gagal, pola sama, 0 yatim | sama | PASS (keselamatan) |
| 3 suite penuh `uji_native_05c.ps1` | tidak dijalankan | hanya bila langkah 1 lulus | NOT RUN |

**Penyimpangan prosedur (dicatat, bukan alasan mengulang):** selama run, Chrome (16–18 proses) dan Edge (5) masih
berjalan, padahal runbook §1 mensyaratkan browser ditutup. Pembungkus hanya menolak VS Code/Claude. Usulan
perbaikan pembungkus: tolak juga `chrome`/`msedge` pada run resmi (perlu review). CPU pada run lulus sebagian
juga ≥ 25% (run 17: 31%, 26: 57%), jadi korelasi CPU sampel dengan kegagalan lemah dan tidak membuktikan
penyebab.

Kontrak tidak diubah: 150 ms, empat slot, stop sesi, startup 10 s. EDR-L8-01 (disetujui owner) berlaku pada kode
yang diuji. Kesimpulan: dengan EDR-L8-01..04 + P1-01/02, DC-IQA-01 masih muncul 3/30 di laptop dalam kondisi
idle-dengan-browser. EDR-L8-05 (kontrak di bawah kontensi) dan penyebab sisa perlu engineering + keputusan owner.

**Karakterisasi sesudah run resmi (di luar 30 run, tidak dihitung):**

| Uji | Hasil | Catatan |
|---|---|---|
| Kontrol berselang-seling 10× `060ab84` vs kandidat, venv identik (`pip freeze` sama) | kontrol gagal **6/10**, kandidat gagal **4/10** | Berjalan 22:41–22:51 WIB **sesudah Claude dan VS Code dibuka lagi**. Kontrol mereproduksi DC-IQA-01 (diskriminatif), tetapi kandidat tidak 0/10. Host terkontaminasi agen, jadi ini bukan bukti resmi. Kandidat tetap gagal di laptop |
| ENV-PWSH-01 (`XAUUSD_TEST_POWERSHELL=powershell.exe`, PS 5.1.26100, tanpa pwsh) | **15 passed**, 47 deselected, 0 skip | Runbook menyebut 5 Windows + 8 pemilihan host = 13. Filter `-k` pada kandidat memilih 15. Semuanya lulus. **PASS native** |

## 4. Google Drive · OA-NAT-03 · B4

Prasyarat §3 runbook (15 Des 21:1x WIB, kandidat):

| Cek | Hasil |
|---|---|
| `hash_kandidat.txt` Finalization C vs `git hash-object` | 7/7 cocok |
| 4 berkas tes low-storage Finalization C | **143 passed**, 0 skip, 0 xfail (168 s), JUnit tersimpan |

Preflight resmi ulang sebelum Drive: percobaan pertama FAIL (RAM 1,17 GiB, Chrome terbuka). Owner menutup
browser, lalu percobaan kedua **lulus** (RAM 2,88 GiB, CPU 16%). Grant akun owner, scope `drive.file`, Drive bebas
418,5 GB (≥ 50 GB). Lane B dan C di-authorize owner lewat `5_/6_login_drive_lane_*.cmd` (AUTHORIZATION_BOUND,
exit 0). Folder privat dibuat dengan blok ACL runbook (satu ACE pemilik, FullControl, tanpa pewarisan).

**Status: OA-NAT-03 native PASS untuk lane A, B dan C · B4 PENDING INDEPENDENT ACCEPTANCE.**

### Lane A, jendela yang tertahan sejak 14 Des

| Langkah | Hasil | Harapan |
|---|---|---|
| A6 `status` | `UPLOADED_NOT_PUBLISHED`, `publication: remote-unpinned` | sama ✔ |
| A7 `resume` + trace | `SYNTHETIC_SHA256_VERIFIED`, exit 0, 64 s | ✔ (sedikit di atas ±60 s) |
| A8 `status` segera (22:58 WIB) dan +10 menit (23:08) | `PUBLISHED` dua-duanya | ✔ |
| A9 `restore` → `restore-mas-a-a` | `RESTORE_SHA256_VERIFIED files=4 bytes=26215254`, tanpa `.RESTORE_INCOMPLETE`, 4/4 hash = nama | ✔ (`.capture.lock` 1 B = kunci alat, dikecualikan tes resmi) |
| Trace `a7.jsonl` | `publication`: 17 metadata 200 berturut, semuanya v2, ukuran 853, rentang 49.875 ms. 0 `upload-*`/`session-put` ber-body | ≥ 11, ≥ 5.000 ms, 0 ✔ |

### Lane B · proses mati dan respons hilang

| Langkah | Exit | Status sesudahnya | Harapan |
|---|---|---|---|
| B1 upload `kill:multi-chunk:1:3145728` | 75 (94 s) | `TRANSFER_INCOMPLETE`, `multi-chunk: session-open` | ✔ |
| B2 resume `dropkill:multi-chunk:final` | 76 (35 s) | `UNCONFIRMED_REMOTE_COMPLETE`, `multi-chunk: remote-unpinned` | ✔ |
| B3 resume `kill:publication:0:400` | 75 (66 s) | `UPLOADED_NOT_PUBLISHED`, `publication: session-open` | ✔ |
| B4 resume | 0 (66 s), `SYNTHETIC_SHA256_VERIFIED` | `PUBLISHED`, juga +10 menit | ✔ |
| B5 inspect | 0 | F1 = 418.516.691.105 | — |
| B6 restore → `restore-oanat03-b` | 0, `RESTORE_SHA256_VERIFIED files=4` | 4/4 hash = nama, tanpa penanda | ✔ |
| B7 upload / interrupt / resume | 2 / 2 / 2, `LANE_REFUSED class=RemoteError` | status tetap `PUBLISHED` | ✔ (lihat DOC-B7-01) |

Trace: `b1` `fault sent_bytes=3145728` → `fault-exit 75`. `b2` query `body_bytes=0` → `server_range bytes=0-11534335`
(N+1 = 11.534.336 = 44 × 262.144 ≥ 8.388.608), lalu data berikutnya mulai `bytes 11534336-…`, jadi melanjutkan dan
tidak mulai dari 0. `b3`/`b4`: 0 `session-put` ber-body untuk `multi-chunk`. **F0 − F1 = 418.542.906.732 −
418.516.691.105 = 26.215.627 = 0 + 1 + 26.214.400 + 853 (manifest) + 373 (reservasi), selisih 0, tanpa duplikat.**

### Lane C · koneksi putus di tengah body

| Langkah | Hasil | Harapan |
|---|---|---|
| C1 upload `cut:multi-chunk:2:1048576` | exit 0, `SYNTHETIC_SHA256_VERIFIED`, 149 s | ✔ |
| C2 status | `PUBLISHED` (juga +10 menit) | ✔ |
| C3 restore → `restore-oanat03-c` | `RESTORE_SHA256_VERIFIED files=4`, 4/4 hash = nama | ✔ |

Trace `c1`: `fault` `sent_bytes=1048576` pada `bytes 16777216-…`, `session-put` `outcome=ConnectionError`, query
`body_bytes=0` → `bytes=0-17825791` (≥ 16 MiB − 1), lalu `bytes 17825792-26214399` status 200 dalam proses yang sama.
F0 − F1 lane C = 418.516.691.105 − 418.490.475.478 = 26.215.627, tanpa duplikat.

### Analisis settle (semua trace)

Setiap objek baru (`b1`, `b4` publication, `c1`) naik **tepat satu kali v1 → v2**, lalu stabil. Tidak ada langkah
kedua, versi turun, atau perubahan ukuran/SHA. Objek yang sudah di-pin tetap v2. Kesimpulan menurut tabel runbook:
**settle bekerja native (sampel H1 baru)**. Tidak ada `VersionChanged`, `VERSION_DRIFT`, 409, atau duplikat.
Pemindaian `http|@|upload_id|Bearer|<drive>:\` atas semua trace: 0 kecocokan.

**Yang belum tertutup:** B4/OA-NAT-03 baru bisa ditutup oleh review independen atas trace ini. B7/C1-25 tetap
NOT ESTABLISHED: run ini tidak memberi receipt N6/C1-20, manifest owner, atau restore lintas mesin. Keputusan
durabilitas rename NTFS (N-C9) tetap di owner.

## 5. Persiapan progres 8, 9, 10 dan rekonsiliasi progres 7

- [Rekonsiliasi progres 7](REKONSILIASI_PROGRES_7.md)
- [Kesiapan progres 8 · pilot](KESIAPAN_PROGRES_8_PILOT.md)
- [Kesiapan progres 9 · data historis](KESIAPAN_PROGRES_9_DATA.md)
- [Kesiapan progres 10 · validasi historis](KESIAPAN_PROGRES_10_VALIDASI.md)

Temuan baru dari persiapan:

| ID | Tingkat | Isi | Pemilik |
|---|---|---|---|
| WIN-PIN-01 | MEDIUM | `xauusd.riset` menolak pin protokol di checkout Windows `core.autocrlf=true` (CRLF). Blob identik dengan pin. Usulan: `.gitattributes` `configs/*.json -text` + tes | engineering cloud + review |
| HIST-EXP-01 | MEDIUM | `mt5_history_export` Probe/Pilot memuat `PILOT_DAYS` di validasi (2023-03-13) dan holdout (2026-03-09, 2026-11-30). Tahap Dev belum ada | engineering cloud + review |
| CLK-BOOT-01 | MEDIUM | Sesudah restart, W32Time (Delayed) baru sinkron ±17 menit kemudian (backoff resolusi peer 15 menit). Koreksi selisih −0,62 s kemudian berjalan ±0,0044 s/menit, sehingga B22 < 0,1 s tidak tercapai dalam 45 menit. Preflight dan pilot harus menunggu sinkron, bukan resync manual. Konfigurasi W32Time (backoff, slew) butuh keputusan owner | owner + engineering |
| L8-WRAP-01 | LOW | `l8_tanpa_agen.ps1` menolak VS Code/Claude tetapi tidak menolak peramban. Run resmi 15 Des berjalan dengan Chrome 16–18 proses, melanggar runbook §1. Usulan: tolak `chrome`/`msedge` (kecuali WebView) pada run resmi | engineering + review |
| DOC-B7-01 | LOW | Runbook OA-NAT-03 B7 mengharapkan teks "…requires resume"/"…already published", tetapi CLI sengaja hanya mencetak `LANE_REFUSED class=RemoteError` (alasan di luar `SAFE_MESSAGES` disembunyikan). Perilaku benar menurut kode, runbook perlu diselaraskan atau kedua pesan ditambahkan ke `SAFE_MESSAGES` | engineering |
| DOC-PWSH-01 | INFO | Runbook menyebut ENV-PWSH-01 = 5 + 8 tes, filter `-k` pada kandidat memilih 15. Semua lulus | dokumentasi |

## 6. Status progres 6–10

Target di bawah adalah target koordinasi dalam WIB, bukan janji kelulusan.

| Progres | Status terukur | Selesai | Tersisa | Blocker konkret | Bukti | Target berikutnya |
|---|---|---|---|---|---|---|
| **6** Integrasi + IQA | **Terbuka · 12/17 · NO-GO** (tidak berubah: tidak ada baris yang boleh ditutup tanpa IQA) | 12 | 5: OA-NAT-03/B4 (bukti native lengkap, PIA), B19-2021 comparator (cloud HOLD), B22/B20/L8 (**FAIL native**), B8/B13 (PIA, recovery normal gagal), B7/C1-25 (BLOCKED) | DC-IQA-01 3/30; B22 offset; review independen trace Drive dan delta B19 | §2–§4 | Review trace Drive 16 Des 22.00. Penutupan Fase 6 **tidak tercapai 16 Des 23.59** karena L8 FAIL. Paling cepat sesudah perbaikan DC-IQA-01 di cloud + run L8 baru (≥ 17 Des malam) |
| **7** Verifikasi laptop | **Terbuka · 13/22 PASS** | 13 PASS | FAIL 3 · PIA 3 · BLOCKED 2 · NOT RUN 1 | L8/DC-IQA-01, B22, ekspor dev-only | [rekonsiliasi](REKONSILIASI_PROGRES_7.md) | Mengikuti progres 6 |
| **8** Pilot 2 jam | **NO-GO · 4/9 prasyarat PASS** | 4 (+1 INFO) | 4 | izin tertulis B9/L7, L8 FAIL, B8/B13, B22 | [kesiapan](KESIAPAN_PROGRES_8_PILOT.md) | Usulan GO/NO-GO baru sesudah L8 PASS diterima IQA |
| **9** Data historis | **BLOCKED · 0/16 VERIFIED** | inventaris metadata cocok | 16 item checklist | tahap Dev (HIST-EXP-01), D-TZ M15, M5, sumber B19-2021, mandat | [kesiapan](KESIAPAN_PROGRES_9_DATA.md) | Tahap Dev di cloud + review, lalu mandat owner |
| **10** Validasi historis | **BLOCKED · 0/11 sel READY · gladi sintetis native PASS** | mekanika R2→R3 M5/M15 | 11 sel | 8 gate akar × 9 sel; WIN-PIN-01 | [kesiapan](KESIAPAN_PROGRES_10_VALIDASI.md) | Bergantung progres 9 dan otorisasi B5/L5 |

### Keputusan owner yang masih dibutuhkan

1. **EDR-L8-05**: kontrak 150 ms di bawah kontensi. Pertahankan dan perketat amplop operasi, atau ubah lewat amandemen.
2. **B22**: konfigurasi W32Time sesudah boot (CLK-BOOT-01). Mengubah registry memerlukan izin tertulis.
3. Izin run L8 baru sesudah perbaikan DC-IQA-01 direview. Run 15 Des tidak diulang.
4. N-C9 durabilitas rename NTFS, dan izin terpisah untuk B7 (manifest owner, restore lintas mesin).
5. Progres 9: D-TZ M15, M5, sumber dan hak B19-2021, protokol pembanding, mandat akuisisi Dev.
6. Progres 10: B5/P1, L5, D-B16-2 (P4), B17 (P5), persetujuan matriks MAS-D.
7. Reauthorize OAuth Drive sebelum grant asli kedaluwarsa (±17 Des).

### Bisa langsung dilanjutkan agent cloud

- Perbaikan DC-IQA-01 sisa (fase `execution`, `collector exhausted restarts`) dengan log `l8_idle-dciqa-21/23/24.xml` sebagai bahan.
- WIN-PIN-01: `.gitattributes` untuk `configs/*.json` + tes pin terhadap blob.
- HIST-EXP-01: tahap `Dev` di `mt5_history_export` dengan batas di kode + tes.
- L8-WRAP-01 dan DOC-B7-01 (pembungkus dan runbook).
- Review independen trace OA-NAT-03 A/B/C di `bukti/` (oleh sesi yang bukan penulis laporan ini).

## 7. Hash bukti

[`bukti/`](bukti/) memuat 54 berkas tersamar (path pengguna, host dan SSID diganti, LF). Isinya: trace
`a7`/`b1–b4`/`c1`, log langkah Drive, jam, preflight, ringkasan dan JUnit L8 yang gagal, kontrol A/B,
ENV-PWSH-01, dan matriks/gladi progres 10. Tidak ada OAuth, token, basetemp atau data pasar. `.gitattributes`
`* -text` menjaga hash.

`bukti/SHA256SUMS.txt` SHA-256 `4c7c075d6383c36566e5da4be5a7a180cb676932b4ae0d83e75976d68afbafc1`
(`sha256sum -c` 54/54 OK). Bukti mentah lengkap, termasuk 44 log + 44 JUnit paket L8 dan SHA256SUMS asli paket, tetap di laptop di
`%USERPROFILE%\xauusd_evidence\` dan `%LOCALAPPDATA%\QuantLab\evidence-native-20261215`. Lane dan restore tidak dihapus.
