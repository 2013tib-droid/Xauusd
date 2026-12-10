# Review independen Q8 (review kedua, "Q8B") — C4 `journal_rebuild`

**Tanggal:** 10 Desember 2026. **Basis:** `main` = `6a11d6f` (merge PR #64). Modul yang direview tidak berubah sejak
PR #61 (`5b784f1`). **Branch review:** `claude/q8-c4-journal-rebuild-review-r99haq`. **Lingkup:** log §2a Q8, yaitu
[laporan C4](PHASE_05C_C4_REBUILD_RETENSI.md) §1–3: aturan potong prefix, sumber tetap read-only, publikasi tanpa menimpa,
dan inventaris yang tidak pernah membuka journal yang mungkin aktif. **Kode produksi tidak diubah.** Yang ditambahkan hanya
laporan ini, satu berkas tes (`tests/realtime/test_phase_05c_q8_review.py`), dan pembaruan catatan proyek (log v1.39,
blocker matrix B13, `web/progres.html`).

**Independensi.** Peninjau adalah sesi Claude Code cloud terpisah (`session_016CYgmzLwmXT6z2hY5GkpXp`). Penulis C4 adalah
`session_016CYgn2eqLuQyMPWopGSegE` (trailer commit `640f81a`). Peninjau **bukan manusia** dan berasal dari keluarga model
yang sama, jadi independensinya hanya independensi sesi dan bukti. Semua journal **sintetis** dan sekali pakai. Tidak ada
broker, MT5, data pasar, pilot, backtest, atau penghapusan. Review ini tidak mengotorisasi apa pun.

**Hubungan dengan PR #67.** Saat versi log dipilih, PR #67 (sesi lain, `claude/lucid-hawking-sb1hyd`, log v1.37) sudah
terbuka dengan review Q8 sendiri. Probe dan temuan di laporan ini dibuat sebelum PR #67 dibaca; sesudahnya hanya
pemetaannya yang ditambahkan (§5). Jadi ini **review Q8 kedua yang independen**, bukan pengganti PR #67. ID temuan diberi
awalan `Q8B-` supaya tidak bertabrakan dengan `Q8-F1..F9` di PR #67.

## 1. Ringkasan

| Item | Verdict |
|---|---|
| **C4** | **DITERIMA DENGAN TEMUAN.** `rebuild` lolos untuk aturan prefix dan sumber read-only. Publikasi tidak pernah menimpa **berkas utama**, tetapi tidak memeriksa sidecar SQLite di sekitarnya (Q8B-F1). Inventaris tidak memanggil SQLite untuk journal dengan `-wal` berisi atau `-journal`, tetapi aturan "mungkin aktif" itu tidak menangkap writer yang baru membuka journal atau journal di balik symlink (Q8B-F2). |
| **Q8B-F1** | **MEDIUM.** Cek no-clobber hanya melihat nama berkas utama. (a) `-wal` basi dari database lain di nama output tidak ditolak. Rebuild melapor sukses, lalu pembukaan biasa pertama atas artefak itu menerapkan WAL asing: isinya berganti jadi database lain, dan `integrity_check` tetap `ok`. (b) Output bernama sidecar sumber (`capture.db-journal` / `capture.db-wal`) diterima. Sumber lalu terbaca `MUNGKIN_AKTIF`, rebuild berikutnya gagal (`-journal`), dan artefaknya **dihapus diam-diam oleh SQLite** begitu sumber dibuka baca-tulis. |
| **Q8B-F2** | **LOW.** "Mungkin aktif" hanya dinilai dari ukuran `-wal` dan keberadaan `-journal` di samping **nama link**. (a) Writer yang sudah membuka journal tetapi belum menulis (WAL 0 B + `-shm`) dibuka `immutable=1` dan dilabeli `JOURNAL_TERTUTUP` + `TERCADANG`. (b) Symlink ke journal aktif dibuka juga, karena sidecar target tidak diperiksa. Kasus (a) sama dengan Q8-F1 di PR #67. |
| **Q8B-F3** | **LOW.** Kontrak CLI (exit 0/1/2 + JSON) bocor menjadi traceback. (a) Satu `rebuild_provenance` kosong membuat **seluruh** inventaris berhenti dengan `TypeError`. (b) `FileExistsError` dari `os.link` saat tujuan muncul di tengah jalan tidak ditangkap. Isi tujuan tetap aman. Bagian (b) tumpang tindih dengan Q8-F4 di PR #67. |
| **Q8B-I1** | **INFO.** `rebuild` membuka sumber yang oleh inventaris akan disebut `MUNGKIN_AKTIF` (`-wal` berisi) dan membuat `-shm` baru di folder sumber. Byte db/WAL tidak berubah. |
| **Q8B-I2** | **INFO.** Dua mutan lolos dari 9 tes penulis: `cutoff = pending[-1]`, dan guard prefix kosong (`if not kept`) dibuang. Keduanya terbunuh oleh kontrol Q8B. |

Gerbang tidak berubah: pilot realtime **NO-GO**, Phase 04 **BLOCKED / NOT AUTHORIZED**, native Windows **NOT VERIFIED**,
backup **NOT ESTABLISHED**, profitabilitas **UNKNOWN**. **Tidak ada keputusan retensi atau penghapusan yang boleh
bersandar pada `inventaris` sebelum temuan ini diperbaiki dan direview.**

## 2. Apa yang diperiksa

1. Kode: `xauusd/realtime/market_data/journal_rebuild.py` (317 baris), serta jalur yang dipakainya di `tick_journal.py`
   (`append(_replay=True, _stored=…)`, `_publication_pending`, `_install_publication_guard`, `_publish_replay`,
   `replay_ticks`) dan `storage_limits.open_readonly`. Jalur resume collector di `tick_capture.py:178-217`.
2. Tes penulis: `tests/realtime/test_phase_05c_c4_rebuild.py` (9 tes), runbook §5.4–5.5.
3. Probe peninjau (skrip sementara di scratchpad, lalu dikunci di `tests/realtime/test_phase_05c_q8_review.py`).
   SQLite 3.53.1, Python 3.13.18, Linux.

## 3. Klaim C4 yang dikonfirmasi

| Klaim (§1–3 laporan C4) | Hasil peninjau |
|---|---|
| Prefix = input dengan id < marker pertama | **Terkonfirmasi** dengan oracle yang berbeda dari tes penulis: snapshot **live** milik collector tepat sebelum BATCH ke-3 (seed 41, 4 poll, `CAPTURE_COMMIT_OVERRUN`), bukan `replay_ticks` atas snapshot itu. Baris `inputs` dan sembilan tabel turunan (`state`, `ticks`, `candles`, `quality`, `corrections`, `coverage_intervals`, `coverage_reads`, `clock_trust`, `reconciliation`) identik. |
| Marker pertama yang menentukan | **Terkonfirmasi.** Dengan marker kedua yang dipaksa di id 4, cutoff tetap 3. Bentuk karantina lama R5.1/R5.2 (settings tanpa `publication_unconfirmed`) diterima, dan manifest mencatat `settings_bergerbang_r51_iqa_02 = false`. |
| Input yang dikarantina dan sesudahnya dikecualikan dan dicatat | **Terkonfirmasi.** Semua input sesudah marker adalah FAULT (trigger `block_unconfirmed_capture`), dan manifest mendaftar id-nya. |
| Penolakan: karantina di input pertama, celah id | **Terkonfirmasi**: `TIDAK_ADA_INPUT_SAH` dan `ID_INPUT_TIDAK_BERURUTAN`, tanpa output dan tanpa sisa staging. Tes penulis tidak mencakup keduanya (lihat Q8B-I2). |
| Sumber dibuka baca-saja, marker tidak dibersihkan | **Terkonfirmasi.** SHA-256 semua berkas di folder sumber tidak berubah, marker tetap, dan `replay_ticks` tetap menolak dengan `CAPTURE_PUBLICATION_UNCONFIRMED`. Satu catatan: lihat Q8B-I1. |
| Output yang ada tidak pernah ditimpa | **Terkonfirmasi untuk berkas utama**, termasuk saat tujuan muncul **sesudah** cek `OUTPUT_SUDAH_ADA` (`os.link` menolak dengan `FileExistsError`, isi milik owner utuh, tanpa sisa staging). Tidak berlaku untuk sidecar (Q8B-F1). |
| Inventaris tidak membuka journal dengan `-wal` berisi atau `-journal` | **Terkonfirmasi** dengan spy pada `sqlite3.connect`: tidak ada panggilan untuk berkas-berkas itu, `-journal` kosong pun dianggap aktif, dan semua pembukaan lain memakai `immutable=1`. Aturannya sendiri belum cukup (Q8B-F2). |

## 4. Temuan

### Q8B-F1 (MEDIUM) — publikasi tidak memeriksa namespace sidecar SQLite

`rebuild_quarantined` hanya menolak `output.exists()` dan `output == source`; `_publish_replay(…, replace=False)` hanya
memanggil `os.link`. SQLite memperlakukan `<nama>-wal`, `<nama>-shm` dan `<nama>-journal` sebagai bagian dari database
`<nama>`, jadi ada dua cara artefak yang "terbit dengan sukses" ternyata tidak bertahan.

**(a) Sidecar basi di nama output** (`test_q8b_f1_sidecar_basi_di_nama_output_ditolak`). Ada `rebuild.db-wal` dari database
WAL lain (misalnya sisa berkas lama yang dihapus lewat Explorer tanpa sidecar-nya), sementara `rebuild.db` belum ada.

```
before   [('capture.db', 106496), ('rebuild.db-wal', 37112)]
published rebuild.db                          # rebuild_quarantined sukses, manifest ditulis
inventory {'capture.db': 'DIKARANTINA', 'rebuild.db': 'MUNGKIN_AKTIF'}
tables   ['junk']                              # sesudah satu sqlite3.connect(rebuild.db) biasa
integrity [('ok',)]
artefact bytes changed by an ordinary open: True   [('rebuild.db', 28672)]
```

Artefak rebuild hilang dan digantikan database asing, sementara `integrity_check` tetap `ok`, jadi tidak ada tanda rusak.
Untuk `-journal` panas yang basi, PR #67 (Q8-F5) melaporkan efek serupa sebagai LOW. Peninjau menilai MEDIUM karena
varian `-wal` mengganti isi tanpa jejak, dan tujuan alat ini justru menyelamatkan data karantina.

**(b) Output bernama sidecar sumber** (`test_q8b_f1_output_bernama_sidecar_sumber_ditolak[-journal|-wal]`).

```
-journal published; source sha same: True ['capture.db', 'capture.db-journal']
  inventory: {'capture.db': 'MUNGKIN_AKTIF'}
  rebuild again: OperationalError attempt to write a readonly database
  sesudah sqlite3.connect(capture.db) baca-tulis: artefak hilang, byte sumber dan marker tetap
-wal published; ... inventory: {'capture.db': 'MUNGKIN_AKTIF'}; artefak hilang sesudah pembukaan baca-tulis
```

Byte dan marker sumber tidak berubah, tetapi keadaan efektifnya berubah: sumber terbaca "mungkin aktif", jalur baca-saja
(`open_readonly`) gagal di varian `-journal`, dan artefak terhapus begitu ada yang membuka sumber baca-tulis (collector
saat start memanggil `sqlite3.connect(path)` biasa, `tick_capture.py:180`). Pemicunya salah ketik nama output, jadi
kemungkinannya rendah, tetapi akibatnya kehilangan data tanpa pesan.

**Arah perbaikan (untuk C10, bukan peninjau):** tolak bila salah satu `output-wal/-shm/-journal` ada, dan tolak nama output
yang berakhiran `-wal`, `-shm` atau `-journal`. Pemeriksaan sebaiknya diulang sesudah `os.link`. Jalur no-clobber yang sama
dipakai `replay_ticks(replace=False)`, jadi kelemahan ini **sudah ada sebelum C4**. `replace=True` sudah menolak sidecar.

### Q8B-F2 (LOW) — "mungkin aktif" tidak mencakup writer yang belum menulis dan symlink

`_classify` menganggap journal aktif hanya bila ada `-journal` atau `-wal` berukuran > 0, keduanya dicek di samping
`folder/<nama>`. `-wal` 0 B ditambah `-shm` sengaja dianggap sisa pembaca (misalnya `replay_ticks`).

**(a) Writer yang baru membuka journal** (`test_q8b_f2_writer_terbuka_tanpa_tulisan_tetap_mungkin_aktif`). Collector
yang melanjutkan journal yang sama (`resumed`, `tick_capture.py:178-217`) membuat `-wal` 0 B dan `-shm`, dan konstruktor
`TickJournal` tidak menulis apa pun ke journal yang sudah lengkap. Dalam keadaan itu:

```
sidecars while writer open: capture.db-shm 32768, capture.db-wal 0
status: JOURNAL_TERTUTUP TERCADANG       # dibuka immutable=1, dilabeli kandidat arsip/backup
```

Jendelanya sempit di collector saat ini: `attest`/`RECONNECT` langsung menulis sesudah konstruktor. Tetapi itu justru
kasus yang dijanjikan tertangkap, dan labelnya adalah saran retensi. Temuan ini sama dengan Q8-F1 di PR #67 (yang
menilainya MEDIUM). Kedua review sepakat ini cacat; bedanya hanya bobot.

**(b) Symlink** (`test_q8b_f2_symlink_ke_journal_aktif_tidak_dibuka`, dilewati di Windows). `pilot/live.db` adalah symlink
ke `lain/live.db` yang sedang ditulis (`-wal` berisi di `lain/`). Inventaris memeriksa `pilot/live.db-wal`, yang tidak
ada, lalu membuka target dengan `immutable=1` (hasil di data uji: `BUKAN_JOURNAL`, karena halaman masih di WAL).

**Arah perbaikan:** resolve symlink sebelum cek sidecar (atau tolak symlink), dan bedakan pembaca basi dari koneksi hidup
tanpa membuka database. Contohnya memeriksa kunci DMS pada `-shm`, atau memperlakukan setiap `-shm` sebagai mungkin aktif
lalu memastikan `replay_ticks` tidak meninggalkan sidecar. Opsi terakhir ini juga yang diusulkan PR #67.

### Q8B-F3 (LOW) — kontrak CLI bocor menjadi traceback

- **(a)** `test_q8b_f3_inventaris_tahan_provenance_rusak`: artefak rebuild dengan tabel `rebuild_provenance` kosong →
  `TypeError: 'NoneType' object is not subscriptable` di `_classify`, yang tidak ditangkap di sana maupun di `main`.
  Satu berkas rusak menghentikan seluruh inventaris tanpa JSON. Gagal-tertutup, tetapi melanggar kontrak "exit 1 +
  JSON `DITOLAK`" dan tidak menyebut berkas mana yang rusak.
- **(b)** `test_q8b_f3_cli_balapan_tujuan_exit_ditolak`: `FileExistsError` dari `os.link` keluar sebagai traceback. Isi
  tujuan tetap aman. Ini kasus khusus dari Q8-F4 di PR #67 (`OSError` umum).

### Q8B-I1 (INFO) — rebuild membuka sumber yang "mungkin aktif"

Sumber dengan `-wal` berisi tanpa `-shm` (salinan sesudah crash) tetap di-rebuild lewat `open_readonly` (`mode=ro`).
Hasilnya benar: 5 input terbaca termasuk yang ada di WAL, dan byte db/WAL tidak berubah. Tetapi folder sumber mendapat
`capture.db-shm` baru, sementara inventaris pada folder yang sama menyebut sumber itu `MUNGKIN_AKTIF` ("Jangan
disentuh"). Rebuild tidak memakai aturan inventaris untuk sumbernya sendiri. Runbook §5.4 sebaiknya menyebut "hentikan
collector dulu" (PR #67 F7 menyarankan hal yang sama). Tidak dikunci sebagai xfail karena ini pilihan desain, bukan klaim
yang dilanggar.

### Q8B-I2 (INFO) — celah mutasi di tes penulis

Mutan dijalankan manual pada salinan modul, lalu berkas dipulihkan (`git diff` kosong):

| Mutan | Tes penulis (9) | Tes Q8B |
|---|---|---|
| `cutoff = pending[0]` → `pending[-1]` | **9 lolos** (mutan hidup) | 2 gagal |
| guard `if not kept:` dimatikan | **9 lolos** (mutan hidup) | 1 gagal |
| cek `MUNGKIN_AKTIF` dimatikan | 1 gagal | 1 gagal |

## 5. Pemetaan ke PR #67 (review Q8 pertama, belum merge)

| PR #67 | Q8B | Catatan |
|---|---|---|
| Q8-F1 MEDIUM (writer baru membuka journal) | Q8B-F2a LOW | Sama-sama dikonfirmasi; bobot berbeda. |
| Q8-F2 MEDIUM (artefak replay rusak tetap membuat `TERCADANG`) | — | Tidak diuji ulang oleh peninjau ini. |
| Q8-F3 LOW (settings tidak dibandingkan) | — | Tidak diuji ulang. |
| Q8-F4 LOW (`OSError` → traceback) | Q8B-F3b | Tumpang tindih. |
| Q8-F5 LOW (`-journal` panas basi di nama output) | Q8B-F1a MEDIUM | Q8B memakai varian `-wal`: isi diganti diam-diam, `integrity_check` tetap `ok`. |
| — | Q8B-F1b, Q8B-F2b, Q8B-F3a | **Baru**: output bernama sidecar sumber, symlink, provenance kosong. |

Jika PR #67 merge lebih dulu, perbaikan C9 (di PR #67) dan C10 (di sini) bisa dikerjakan dalam satu PR. Xfail yang
tumpang tindih di kedua berkas tes harus dilepas bersamaan, karena `strict=True` membuat XPASS gagal.

## 6. Bukti

- `tests/realtime/test_phase_05c_q8_review.py`: 6 lolos, 7 `xfail(strict=True)`. Dengan `--runxfail` ketujuhnya gagal
  karena alasan yang dimaksud (`DID NOT RAISE RebuildError` ×2, `{'asing'}` alih-alih tabel artefak,
  `JOURNAL_TERTUTUP`/`BUKAN_JOURNAL` alih-alih `MUNGKIN_AKTIF`, `TypeError`, `FileExistsError`).
- `tests/realtime/test_phase_05c_c4_rebuild.py`: 9 lolos (tidak diubah).
- Suite penuh `tests/`: 1839 lolos, 5 skip, 16 xfail (7 Q8B, 5 Q9, 4 lama). Paritas JS ↔ Python 9 kasus / 420 trade; `check_secrets_tracked.py` OK; `check_dataset_commit.py` exit 0.
- Lokal, Linux, Python 3.13.18, SQLite 3.53.1, dashboard dibangun (`npm run build` di `web/quantlab`). Ini bukan pin CI
  dan bukan Windows native: perilaku `immutable=1`, `os.link` dan sidecar di NTFS belum diuji.

## 7. Tidak dilakukan

Tidak ada perubahan kode produksi, tidak ada data pasar, pilot, backtest, holdout, atau penghapusan. Tidak menguji
Windows native. Tidak menilai rotasi (sengaja tidak dibuat, R5.2 §5).
