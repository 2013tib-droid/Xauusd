# Progres 7 · Rekonsiliasi bukti laptop 9–15 Desember 2026

Kandidat malam ini `963f084573564c11e21d97a2a9579061353c1d53`. Satu baris = satu kelompok pekerjaan native.
Status memakai lima kelas: **PASS**, **FAIL**, **BLOCKED**, **NOT RUN**, **PENDING INDEPENDENT ACCEPTANCE**
(disingkat PIA). PASS lama tidak di-reset. Bila buktinya dibuat pada SHA lama, kolom SHA menyebutnya, dan
baris itu tidak otomatis berlaku untuk kandidat.

| # | Pekerjaan | Bukti terakhir (log) | SHA bukti | Status | Yang kurang |
|---|---|---|---|---|---|
| 1 | Setup Windows, Python 3.12.10 AMD64, venv per tugas | v1.28 (9 Des); ulang 15 Des, venv kandidat + kontrol, `pip check` bersih, freeze identik | `963f084` | **PASS** | — |
| 2 | MT5 + akun demo XM, trading terkunci, spec `GOLD` | v1.74 N4 (14 Des) | lingkungan | **PASS** | komisi UNKNOWN (B17, bukan native) |
| 3 | Kelayakan USD 100 pada spec GOLD | v1.45, v1.61, v1.74 (12/12 TOLAK_MIN_LOT) | lingkungan | **PASS** (sebagai bukti; hasilnya: modal tidak cukup) | — |
| 4 | UAT dashboard desktop 12/12, mobile 5 halaman | v1.28 (9 Des) | SHA 9 Des | **PASS** pada SHA lama · NOT RUN pada `963f084` | ulang hanya bila dashboard berubah |
| 5 | B22 jam (sinkron otomatis, offset < 0,1 s) | v1.45–47 PASS WITH LIMITATIONS → v1.76 FAIL (+0,43 s sesudah resync manual) → 15 Des [README §2](README.md) | — | **FAIL** — sinkron otomatis PASS (21:17, +20 menit sesudah boot), offset < 0,1 s NOT MET dalam 45 menit | konvergensi < 0,1 s sesudah restart, atau keputusan owner atas kriteria |
| 6 | Preflight resmi `preflight_native.ps1` | v1.74 5× (2 lulus); 15 Des pertama FAIL (CPU 40%, W32Time Local CMOS) | `963f084` | **PASS** — lulus 21:50 (owner) dan 23:00 (sesudah browser ditutup) | browser harus ditutup |
| 7 | L8 / B20 suite W-NAT 05C | v1.28 FAIL 33 tes; v1.45–49 FAILED; v1.74 BLOCKED di preflight | `963f084` | **FAIL** — 1a/1b lulus, 1c 3/30, langkah 3 tidak jalan | perbaikan DC-IQA-01 + run baru |
| 8 | DC-IQA-01 (30×, beban L1/L2) | v1.47 A/B 3.12 6/10 gagal; v1.49 dilokalisasi | `963f084` | **FAIL** — 3/30 idle; L1 2/5, L2 1/5 fail-closed, 0 yatim | engineering + EDR-L8-05 |
| 9 | ENV-PWSH-01 di host owner (PS 5.1) | hanya CI hosted | `963f084` | **PASS** — 15 passed native PS 5.1 | — |
| 10 | B8/B13 recovery, watermark, liveness, bridge | DC-IQA-01 MAS-B | — | **PIA** sesudah L8 | penerimaan IQA |
| 11 | OAuth Drive authorize/inspect | v1.41 (10 Des) | `1664e26` | **PASS** | grant ±17 Des |
| 12 | OA-NAT-01 provision root | v1.45 (11 Des) `PRIVATE_ROOT_PINNED` | main 11 Des | **PASS** (diterima terbatas §2a) | — |
| 13 | OA-NAT-02 upload + restore sintetis | v1.49 (12 Des) `SYNTHETIC_SHA256_VERIFIED`, `RESTORE_SHA256_VERIFIED` | `9e8a188` / `3da96a4` | **PASS** | — |
| 14 | OA-NAT-03 lane A | v1.74 N3: H1 5/5, berhenti di `UPLOADED_NOT_PUBLISHED` | `963f084` | **PIA** — A6–A9 PASS native, menunggu review trace | review independen |
| 15 | OA-NAT-03 lane B dan C | belum pernah | `963f084` | **PIA** — B1–B7 dan C1–C3 PASS native, F0−F1 tanpa duplikat | review independen |
| 16 | B7 / C1-25 backup independen | MAS-A, P7-01 sintetis | — | **BLOCKED** | receipt N6/C1-20, manifest, restore lintas mesin (izin terpisah) |
| 17 | Ekspor data development M1/M15 2020–2022 | v1.28 (9 Des), ukuran cocok 15 Des (metadata) | lingkungan | **PASS** (ada) · data NOT QUALIFIED | D-TZ M15, D-02 |
| 18 | Inventaris tick MT5 | v1.75 T2 60/60 bulan | lingkungan | **PASS** (metadata) | — |
| 19 | Ekspor development dev-only | v1.75 T3 | — | **BLOCKED** | tahap Dev belum ada; HIST-EXP-01 |
| 20 | B19 screenshot candle 2026 | v1.47 | lingkungan | **PASS** (bukti visual) | B19-2026 tetap tersegel |
| 21 | Matriks riset + gladi sintetis di Windows | 15 Des: gladi exit 0; matriks exit 2 pada checkout standar (WIN-PIN-01) | `963f084` | **PASS** gladi · **FAIL** checkout standar | `.gitattributes` + review |
| 22 | Pilot realtime 2 jam | — | — | **NOT RUN** (NO-GO) | izin tertulis, L8 PASS |

**Hitungan 22 baris:** PASS 13 · FAIL 3 (B22, L8, DC-IQA-01) · PENDING INDEPENDENT ACCEPTANCE 3 (B8/B13,
OA-NAT-03 lane A, lane B/C) · BLOCKED 2 (B7/C1-25, ekspor dev-only) · NOT RUN 1 (pilot). Baris 4 dan 21 dihitung
PASS dengan catatan di kolom status. Tidak ada PASS lama yang di-reset.
