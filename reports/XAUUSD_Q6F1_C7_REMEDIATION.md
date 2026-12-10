# Remediasi Q6-F1 dan C7 (Q9-F1/Q9-F2) — laporan implementasi dan handoff QA independen

**Tanggal:** 10 Desember 2026. **Log:** v1.39. **Branch:** `claude/xauusd-quantlab-pr66-ru6vff`.
**Penulis:** sesi Claude Code `session_016CYgn11Bf22bcGQZ6QXtD6`. Sesi ini **bukan** peninjau Q6 (Codex), bukan
peninjau Q9 (`session_016CYgmz8JkoNXecxvfFWGCb`), dan bukan penulis C6 atau PR #55. Karena sesi ini menulis
perbaikannya, **laporan ini tidak memberi status PASS independen** untuk apa pun. Semua tes di sini adalah tes
penulis; verifikasi independen dijadwalkan sebagai **re-review Q6-F1** dan **Q10**.

Lingkup: hanya kode dan tes sintetis. Tidak ada data pasar, backtest historis, holdout, MT5, pilot, atau trading.
Phase 04 **BLOCKED**, pilot realtime **NO-GO**, profitabilitas **UNKNOWN**.

## 1. Provenance

| Peran | SHA |
|---|---|
| `main` saat preflight (PR #64, log v1.35) | `6a11d6fb7f04372ccb764216a8506d1e171cadfb` |
| PR #66 head (Codex Q6, draft, log v1.36), di-merge ke branch ini apa adanya | `a5b701da4d19a589473d015de5126ac47cb109da` |
| PR #55 head yang ditinjau Q6 | `e161f5184a9a6811866be35d9c0a8c939a5ee739` |
| Commit implementasi Q6-F1 + C7 | `7c5a248` (SHA lengkap di PR dan log §4) |

Status PR saat preflight (GitHub API, 10 Des): #63 dan #64 **merged**; #65 (Q7, log v1.36, `d1b0c76`) **open**,
`mergeable=false`; #66 (Q6, draft, log v1.36, base = branch #64 yang sudah merged) **open**; #67 (Q8, log v1.37,
`99f0699`) **open**. Setelah push pertama muncul #68 (Q3 Codex, draft, log v1.38, `5d31688`), dan #65 naik ke v1.38
(`8664224`). v1.36–v1.38 sudah diklaim PR terbuka (#66, #67, #65/#68), maka PR ini memakai **v1.39**.
PR ini membawa commit #66 (`a5b701d`) sebagai leluhur supaya probe Codex ikut menjadi bukti regresi; #65, #67 dan #68
tidak digabung dan tidak dicatat sebagai merged.

## 2. Q6-F1 — kontrak hasil publikasi replay

**Temuan (Q6):** `replay_ticks(..., replace=True)` mem-flush file staging, mengganti tujuan, lalu mem-flush direktori
induk. Kalau flush direktori gagal (EIO), pemanggil menerima `OSError` padahal tujuan sudah berisi replay baru.

**Perbaikan** (`xauusd/realtime/market_data/tick_journal.py`, `_commit_replay`):

1. **Preflight**: direktori tujuan di-flush **sebelum** tujuan disentuh. Direktori yang sudah tidak bisa di-flush
   ditolak dengan `OSError` biasa; tujuan tidak berubah dan staging dihapus.
2. **Publikasi** tetap memakai primitif yang sama (link no-clobber / `os.replace` di bawah `BEGIN EXCLUSIVE` /
   rename semantik POSIX Windows). Di POSIX, replay lama disimpan dulu sebagai hard link `previous.sqlite3` di folder
   staging, dicek identik (samestat) dengan tujuan yang diverifikasi.
3. **Flush sesudah publikasi gagal** → **rollback**: tujuan dipulihkan (`os.replace(previous, output)`, atau `unlink`
   untuk output baru), lalu flush direktori lagi. Error tidak pernah diabaikan: selalu dilempar
   `ReplayPublicationError` (subclass `OSError`, `errno` dan `__cause__` asli dipertahankan) dengan `outcome`:

| `outcome` | Isi tujuan | `published` | Staging |
|---|---|---|---|
| `ROLLED_BACK` | keadaan sebelum panggilan; pemulihan sudah di-flush | `False` | dihapus |
| `ROLLED_BACK_UNSYNCED` | keadaan sebelum panggilan di namespace; flush pemulihan juga gagal, sehingga setelah crash tujuan bisa memuat replay lama **atau** baru (keduanya lengkap dan lolos integritas) | `False` | dihapus |
| `ROLLBACK_FAILED` | replay baru, belum terbukti durable; replay lama di `preserved` | `True` | **dipertahankan** |
| `PUBLISHED_STAGING_LEFT` | replay baru, durable; hanya penghapusan staging yang gagal | `True` | `preserved` |

   Exception **lain** dari `replay_ticks`/`rebuild_quarantined` berarti tujuan **tidak disentuh**.
4. **Rollback hanya menyentuh file yang kita publikasikan.** Descriptor ke replay baru dipegang selama publikasi
   (inode tidak bisa dipakai ulang file lain) dan identitas + ukuran + mtime dicek. Tes penulis menemukan bahwa
   pengecekan `samestat` saja **tidak cukup**: pihak ketiga yang menghapus lalu menulis ulang tujuan bisa mendapat
   nomor inode yang sama, sehingga rollback akan menimpa file asing. Itu kini `ROLLBACK_FAILED` tanpa menyentuh file.
5. **`journal_rebuild`** (C4) memakai jalur commit yang sama (no-clobber). CLI-nya mencetak
   `status: GAGAL_PUBLIKASI` dengan `outcome`, `output_berisi_rebuild_baru` dan `disimpan_di` (exit 1).
   `tick_capture replay` sudah menangkap `OSError`; pesan log kini memuat outcome.

**Windows.** `fsync_directory` tetap no-op (batasan residual W-NAT-01), jadi langkah 3 tidak bisa gagal dan salinan
lama tidak dibuat; jalur Windows tidak mendapat operasi file baru. Ini belum diverifikasi native (L8).

**Tes yang diubah (bukan dilonggarkan):**
- `tests/realtime/test_phase_05c_q6_independent.py`: hanya penanda `xfail(strict=True)` probe Codex dilepas; **badan
  probe tidak diubah**. Probe lulus dengan `--runxfail` sebelum penanda dilepas.
- `tests/realtime/test_phase_05c_r2_delta_iqa.py::test_directory_sync_failure_*`: dulu mengunci perilaku cacat
  (assert `(2, 2)` setelah error). Kini assert tujuan tetap `(1, 1)` dan staging bersih — lebih ketat.

**Tes baru (penulis):** `tests/realtime/test_phase_05c_q6f1_remediation.py`, 8 kasus: rollback penggantian, rollback
tak ter-flush, rollback gagal (replay lama dipertahankan), tujuan ditukar pihak ketiga, output baru ditarik, preflight,
kegagalan hapus staging, dan kontrak yang sama di `journal_rebuild` CLI. Injeksi di level `os.fsync` terhadap
descriptor direktori tujuan (flush ke-n), bukan hanya monkeypatch fungsi pembungkus.

**Mutan (penulis):** tanpa preflight → 7 gagal; tanpa rollback → 6 gagal (suite Q6 + remediasi). File dipulihkan
setelah tiap mutan.

## 3. C7 — pemilihan zona waktu `cekdata` (Q9-F1, Q9-F2; menutup sisa Q1-F2)

**Temuan (Q9-F1, MEDIUM):** `_kunci = (offset salah, puncak gagal, minggu meleset)` menaruh cek jam puncak yang
kasar di atas satu-satunya pembeda Athens vs NY+7. Bila jam tersibuk zona yang benar jatuh tepat di luar 08–10 NY,
pasangan yang salah dipilih otomatis, lolos mode eksplisit, dan `diagnostik` berjalan.

**Perbaikan** (`xauusd/cekdata.py`), sesuai usulan peninjau Q9:
1. `_kunci = (offset salah, jumlah minggu meleset, puncak gagal)`: bukti celah lebih dulu.
2. Syarat pilih otomatis diperiksa eksplisit di `_cocok` (punya celah, offset benar, puncak sesuai), bukan dengan
   potongan tuple (`(False, 0) == (False, False)` bernilai benar di Python). `zona_seri` juga eksplisit.
3. **Fail-closed:** kalau peringkat teratas gagal cek jam puncak, mode otomatis keluar 1 dan **tidak** memilih kandidat
   di bawahnya. Data tanpa celah tidak pernah dipilih otomatis (±1 j tidak terperiksa); pemakai harus memberi
   `--source-tz` sesuai D-TZ, dan di sana hasilnya tetap CATATAN + ambigu seperti C6.
4. Pesan STOP "Zona lain lebih cocok" kini diikuti baris `Alasan peringkat:` (offset / lebih sedikit minggu meleset /
   hanya cek puncak), dan menyatakan bila zona yang unggul itu sendiri tidak lolos semua cek ("bukan rekomendasi").
5. **Q9-F2:** teks ambigu membedakan "tidak ada celah pasar" dan "celah ada, tetapi tidak ada minggu beda-DST di
   rentang ini (Maret, Oktober–November)"; zona beraturan identik (Q9-I1) tetap disebut tidak terbedakan.

**Yang tidak diubah:** jendela puncak 08:00–10:59 NY, ambang > 8 minggu meleset per tahun, daftar `KANDIDAT`, cara
menghitung celah/jeda/offset, dan gerbang `diagnostik` (hanya STOP yang menghentikan). Tidak ada ambang yang
disetel ke data, hasil backtest, atau holdout; satu-satunya masukan perbaikan adalah laporan Q9 dan data sintetis.

**Tes Q9 (peninjau):** lima `xfail(strict=True)` di `tests/test_cekdata_q9_review.py` lulus (XPASS) setelah
perbaikan; penandanya dilepas, **badan tes tidak diubah**. Q9 menyatakan penanda dihapus di PR perbaikan.

**Tes baru (penulis):** `tests/test_cekdata_c7.py`, 21 kasus: sapuan kontrol negatif kedua tepi jendela (11 vs 10 NY,
7 vs 8 NY) × selisih 0%/8%/15% × kedua kebenaran — pasangan salah tidak pernah dipilih dan selalu STOP dengan alasan
minggu meleset, zona benar tidak pernah disebut kalah dari pasangannya; mode otomatis tidak mengganti kandidat;
jebakan potongan tuple; tanpa celah tidak dipilih walau tunggal; urutan bukti; pesan "bukan rekomendasi"; sebab ambigu;
kontrol data normal; zona offset tetap (`Etc/GMT-2/-3`, `UTC`) STOP.

**Mutan (penulis):** urutan `_kunci` lama → 7 gagal (Q9 + C7); `_cocok` tanpa syarat puncak → 2 gagal.

## 4. Hasil tes (lokal, Linux, Python 3.13.18, pin `requirements*.txt`; bukan CI)

Suite penuh `tests/` pada `7c5a248`: **1866 passed, 4 failed, 5 skipped, 4 xfailed** (17 menit). Keempat kegagalan
adalah tes API dashboard yang butuh `web/quantlab/dist`; setelah `npm run build` keempatnya lulus (4 passed). Penyebab
lingkungan yang sama dengan yang dicatat Q9.

**CI hosted (PR #69).**

| Head | Kode produksi | `Situs & Uji` | W-NAT (Windows + Linux) |
|---|---|---|---|
| `218ab86` | = `7c5a248` | [48556505605](https://github.com/2013tib-droid/Xauusd/actions/runs/48556505605) success | [48556505554](https://github.com/2013tib-droid/Xauusd/actions/runs/48556505554) **success**: Windows 05C 319 passed / 12 skipped / 1 xfailed; Windows lain 336 passed; perintah owner PowerShell 319 passed; Linux 05C 326 passed / 5 skipped / 1 xfailed |
| `3a08afd` | = `7c5a248` (hanya dokumen + komentar tes) | [48556634572](https://github.com/2013tib-droid/Xauusd/actions/runs/48556634572) success | [48556634685](https://github.com/2013tib-droid/Xauusd/actions/runs/48556634685) **failure**: Windows 05C 1 failed / 318 passed (`test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts`, "collector exhausted restarts"); job lain success |

Kegagalan `3a08afd` adalah tes timing worker-restart di runner Windows hosted, di luar jalur publikasi yang diubah, dan
lulus di `218ab86` dengan kode identik. Ini dicatat sebagai ketidakstabilan timing Windows hosted yang relevan untuk
W-NAT-08/DC-IQA-01. Job itu **tidak** di-re-run demi hijau. Di Windows, tes Q6-F1 khusus POSIX dilewati sesuai desain;
probe guard Windows Codex, preflight, dan kegagalan hapus staging lulus.

| Rangkaian | Hasil |
|---|---|
| Q6 Codex + remediasi Q6-F1 + R2 delta + C4 rebuild | 35 passed |
| `test_cekdata.py` + `test_cekdata_q1_kontrol_negatif.py` + `test_cekdata_q9_review.py` + `test_diagnostik.py` | 68 passed (sebelum penanda Q9 dilepas: 63 passed + 5 XPASS strict) |
| `test_cekdata_c7.py` | 21 passed |
| Paritas JS ↔ Python | 9 kasus, 420 trade; no-lookahead 4308 cek; `make_fixture.py` tanpa diff |
| `check_secrets_tracked.py`, `check_dataset_commit.py` | OK |

Skrip `scripts/check_phase_05c*_freeze.py` mengunci sejarah linear branch Codex historisnya dan juga gagal di `main`;
workflow-nya hanya berjalan di branch tersebut. Tidak relevan untuk PR ini.

## 5. Batasan residual

- **Windows native belum diverifikasi** (L8, W-NAT-08). Flush direktori di Windows tetap no-op.
- Tes timing worker-restart gagal sekali di Windows hosted (run 48556634685) dan lulus di run lain dengan kode sama;
  W-NAT-08 tetap terbuka dan butuh artefak owner.
- `ROLLED_BACK_UNSYNCED` dan `ROLLBACK_FAILED` adalah hasil jujur, bukan jaminan durability: setelah EIO pada flush
  direktori, keadaan di disk tidak dapat dipastikan oleh proses. Keduanya meninggalkan replay lengkap yang lolos
  integritas, dan replay selalu bisa diulang dari journal sumber.
- Pembacaan SQLite yang membuka tujuan **di antara** publikasi dan rollback bisa melihat replay baru sesaat. Aturan
  single-writer di runbook tetap berlaku.
- Preflight membuat jalur Codex (EIO di setiap flush direktori) berakhir sebelum publikasi; jalur rollback diuji
  terpisah oleh tes penulis. Peninjau sebaiknya menyuntik kegagalan hanya sesudah publikasi.
- C7 tetap heuristik: tanpa minggu beda-DST (data hanya musim panas) Athens dan NY+7 tetap tidak bisa dibedakan dan
  ditolak sebagai ambigu. **BOLEH LANJUT dari `cekdata` tetap bukan kualifikasi data**, dan D-TZ tetap keputusan owner.
- Data tanpa celah kini tidak dipilih otomatis (lebih ketat dari C6); owner yang memakai data vendor 24/7 harus
  memberi `--source-tz` eksplisit.

## 6. Handoff QA independen

Peninjau harus sesi lain dari penulis ini (`session_016CYgn11Bf22bcGQZ6QXtD6`). Jangan memakai tes penulis sebagai
satu-satunya bukti; bangkitkan probe sendiri. Hanya data sintetis; tidak ada data pasar, holdout, MT5, atau pilot.

### 6.1 Re-review Q6-F1 (disarankan: Codex, peninjau Q6)
1. Pastikan probe Codex di `tests/realtime/test_phase_05c_q6_independent.py` identik dengan `a5b701d` kecuali
   penanda xfail (`git diff a5b701d -- tests/realtime/test_phase_05c_q6_independent.py`).
2. Suntik EIO **hanya** pada flush direktori sesudah publikasi (flush ke-2) dan pada flush sesudah rollback (ke-3);
   pastikan outcome dan isi tujuan sesuai tabel §2.
3. Coba gagal di `os.link` cadangan, di `os.replace` rollback, dan penukaran tujuan oleh pihak ketiga (termasuk reuse
   inode); pastikan file asing tidak pernah ditimpa dan replay lama tidak hilang.
4. Periksa bahwa tidak ada jalur yang menelan error fsync (cari `except OSError` di `tick_journal.py`,
   `journal_rebuild.py`, `durable.py`).
5. Jalankan matriks Windows hosted pada SHA head; jalur Windows tidak boleh berubah perilaku (probe guard Codex).
6. Verdict re-review menentukan status Q6-F1; L8 dan W-NAT-08 tetap milik owner.

### 6.2 Q10 — review C7
1. Kontrol negatif sendiri: kedua kebenaran (NY+7, Athens), kedua tepi jendela puncak, selisih range bervariasi,
   rentang 2021–2022 dan rentang lain dengan minggu beda-DST; pasangan salah harus STOP di mode eksplisit dan
   `diagnostik` (`DITOLAK_CEKDATA`), tidak pernah dipilih otomatis.
2. Validasi DST: zona tanpa DST (`Etc/GMT-2/-3`, `UTC`) dan pergeseran ±1 j/+7 j tetap STOP.
3. Ambiguitas: data hanya musim panas, data tanpa celah, zona beraturan identik di luar `KANDIDAT`
   (`Europe/Helsinki`). Periksa teks sebab ambigu.
4. Fail-closed: peringkat teratas gagal puncak → exit 1 tanpa pengganti; tanpa celah → tidak dipilih otomatis.
5. Pastikan tidak ada ambang yang berubah (`git diff 6a11d6f -- xauusd/cekdata.py`) dan tidak ada heuristik yang
   bergantung pada hasil backtest atau data nyata.
6. Konsistensi otomatis ↔ eksplisit: zona pilihan otomatis tidak pernah mendapat "Zona lain lebih cocok"/"Ambigu".

Gerbang tidak berubah: D-TZ dan L5 tetap memblokir backtest diagnostik; Phase 04 **BLOCKED / NOT AUTHORIZED**; data
historis **NOT QUALIFIED**; pilot **NO-GO**; profitabilitas **UNKNOWN**.
