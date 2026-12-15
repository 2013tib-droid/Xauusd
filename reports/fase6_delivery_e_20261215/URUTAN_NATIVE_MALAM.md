# Urutan eksekusi native malam 16 Desember 2026 (disiapkan, TIDAK dijalankan)

Disusun Paket E (Release Engineer, sesi cloud) dari runbook yang berlaku di main
`5f17bab10745c31713286f3233167ffc75d9c3b6`. Dokumen ini **bukan izin**. Sesi ini tidak menjalankan satu pun
langkah di bawah, tidak menyentuh laptop owner, Drive, MT5, data pasar atau holdout.

Runbook sumber (yang mengikat bila ada beda dengan ringkasan ini):

| Runbook | Lokasi | Catatan rekonsiliasi |
|---|---|---|
| L8 / DC-IQA-01 | [docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md](../../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md) | §1 menyebut `git fetch origin claude/paket15-l8-closure`. Kode realtime di main identik dengan kandidat `e9d430e` (tanpa diff `xauusd/realtime`), sedangkan pembungkus `tools/owner/l8_tanpa_agen.ps1` hanya ada di main. Pakai SHA main yang dipatok |
| Pembungkus L8 tanpa agen | [tools/owner/l8_tanpa_agen.ps1](../../tools/owner/l8_tanpa_agen.ps1) | Baru uji kering. Menolak mulai bila VS Code atau Claude Code berjalan, atau bila `-ReviewRef`/`-EdrL8Ref` kosong |
| OA-NAT-03 lane A/B/C | [MAS-A §10](../XAUUSD_MAS_A_20261215.md#10-runbook-verifikasi-native-claude-laptop-setelah-kandidat-tersedia) di atas [runbook OA-NAT-03 §1–§9](../XAUUSD_OA_NAT_03_NATIVE_ACCEPTANCE_RUNBOOK.md) | Runbook lama §1.2 (branch `claude/drive-recovery-b7-20261214`) dan §1.7 (`40 passed, 1 xfailed`) **digantikan** MAS-A §10.0 (`107 passed`, tanpa xfail). Blob empat berkas Drive di main = blob kandidat `2217108` (diperiksa Paket E, lihat CHECKLIST) |
| B22 jam | [Round 2 §3](../XAUUSD_NATIVE_ROUND2_20261214.md) | Skrip `2_w32time_cek_setelah_restart.cmd` milik owner |

## 0. Gate sebelum malam dimulai (semua wajib, cek pukul 21.00 WIB)

Satu gate gagal → baris terkait **tidak dijalankan sebagai penerimaan**. Paling jauh berjalan sebagai
diagnosis bila owner menulis izin diagnosis, dan hasilnya tidak boleh dipakai untuk menutup kriteria.

| Gate | Bukti yang harus sudah ada | Pemilik | Kalau belum |
|---|---|---|---|
| G1 | Review independen P1-01/02 dan pembungkus diterima (laporan atau PR) | IQA realtime | L8 hanya diagnosis |
| G2 | Keputusan tertulis owner EDR-L8-01 (jam deadline) | owner | L8 hanya diagnosis. Pembungkus menolak `-EdrL8Ref` kosong |
| G3 | Review independen MAS-A (settle-before-pin + C1-11) diterima | IQA Drive/backup | Lane Drive hanya diagnosis dengan izin tertulis owner (MAS-A §10.0 butir 2) |
| G4 | Izin tertulis owner untuk sesi malam ini: L8 sintetis; lane Drive A (resume), B, C sintetis; restore ke folder baru | owner | Tidak ada langkah tulis |
| G5 | SHA dipatok. Usulan: RC `5f17bab10745c31713286f3233167ffc75d9c3b6`, atau SHA merge sesudahnya bila IQA menghasilkan perubahan kode (bukti lama untuk berkas terdampak batal) | Paket A + IQA | Tunda |

## 1. Urutan

Satu host, satu jalur dalam satu waktu. L8 dan lane Drive **tidak** dijalankan paralel karena L8 menuntut
mesin tenang tanpa agen, sedangkan lane Drive dijalankan oleh Claude Laptop.

| # | Langkah | Perintah atau tindakan | Kriteria lanjut | Berhenti bila |
|---|---|---|---|---|
| N0 | Kondisi fisik | Wi-Fi rumah (bukan GUEST), charger tercolok, tutup Chrome, VS Code, Claude, MT5. Proxy env kosong | semua terpenuhi | salah satu tidak bisa |
| N1 | B22 jam setelah restart | Restart, lalu `2_w32time_cek_setelah_restart.cmd`. `w32tm /query /status` dan `w32tm /stripchart` | Sumber bukan `Local CMOS Clock`, sinkron otomatis **tanpa** resync manual, offset absolut < 0,1 dtk | Butuh resync manual → B22 tetap OPEN. Catat. L8 tetap boleh lanjut ke N2 bila preflight lulus (gate preflight ≤ 2 dtk), tetapi B22 tidak tertutup |
| N2 | Worktree + venv | L8 runbook §1 dengan `$sha` = SHA G5; Python **3.12.10 AMD64**; `pip check` | bersih | `git status --porcelain` tidak kosong |
| N3 | Preflight | `tools\owner\preflight_native.ps1 -Venv … -Sha $sha` | exit 0 | gagal satu gate → berhenti, jangan "coba saja" |
| N4 | Uji kering pembungkus | `l8_tanpa_agen.ps1 -Sha $sha -Venv … -ReviewRef … -EdrL8Ref … -UjiKering` dari PowerShell biasa | exit 0, berkas bukti lengkap | exit 3 → perbaiki kondisi, bukan skrip |
| N5 | L8 | Perintah yang sama tanpa `-UjiKering`. Langkah 1a/1b/1c/2/3 sesuai L8 runbook §3 | 1c **0/30** gagal, 0 yatim, langkah 3 hijau penuh | satu kegagalan 1c = gagal, jangan diulang |
| N6 | Kontrol A/B | 10× DC-IQA-01 pada basis `060ab84` berselang-seling (`run_ab.ps1`) | kontrol gagal ≥ 1× | 0/10 → malam tidak diskriminatif, catat, jangan klaim |
| N7 | ENV-PWSH-01 | L8 runbook §3 blok `XAUUSD_TEST_POWERSHELL` | 5 `test_windows_*` + 8 pemilihan host lulus | — |
| N8 | Drive prasyarat | MAS-A §10.0 (worktree, `git hash-object` = `hash_kandidat.txt`, 107 tes) | `107 passed`, tanpa xfail | hasil lain → BLOCKED |
| N9 | Lane A | MAS-A §10.1 A6 → A7 → A8 (+10 menit) → A9 | `PUBLISHED` dua kali, restore 4 berkas terverifikasi, tanpa `.RESTORE_INCOMPLETE` | `VERSION_DRIFT` → R-MAS-A-2, berhenti, jangan ubah konstanta |
| N10 | Lane B lalu C | MAS-A §10.2 | B1–B4 `75 → 76 → 75 → 0`, C1 exit 0, **nol** `VersionChanged` | satu `VersionChanged` → berhenti, simpan trace |
| N11 | Sanitasi bukti | runbook OA-NAT-03 §7 `Select-String` pada semua trace | 0 rahasia | ada rahasia → jangan unggah, laporkan |
| N12 | Serah bukti | SHA, versi Python, sumber jam, preflight, folder bukti, SHA256SUMS ke IQA dan Paket A sebelum 22.00 WIB | — | — |

Yang **tidak** dijadwalkan malam ini karena belum ada izin atau runbook yang sah:

- **B8/B13** di luar paket L8: belum ada runbook penerimaan native terpisah untuk watermark, liveness dan
  bridge. Paket L8 langkah 3 (`uji_native_05c.ps1`) hanya memberi bukti suite. Penerimaan tetap butuh IQA.
- **B7 / C1-25 / N6 / C1-20**: memerlukan receipt backup data owner dan restore lintas mesin. Transfer data
  owner dan eviction tidak diotorisasi.
- Pilot realtime (L7), backtest historis, L5, akses holdout, MT5 trading, demo atau live.

## 2. Sesudah malam

Tidak ada kriteria native yang tertutup oleh run itu sendiri. Penutupan butuh review independen atas bukti
dan, untuk L8/DC-IQA-01, keputusan owner atas EDR-L8-05. Jangan hapus basetemp, folder lane atau bukti.
Folder `restore-*` adalah kandidat cleanup yang tetap butuh izin owner.
