# Phase 05C — C4: rebuild journal karantina dan inventaris retensi

Tanggal: 10 Desember 2026 · Basis: `main` = `75dd179` (sesudah C1, PR #60) · Status: **IMPLEMENTED — AWAITING INDEPENDENT QA** (sintetis, Linux)

Tugas C4 di papan kerja log §2a: "Tick-journal retention/rotation and quarantine rebuild tool".
Asal kebutuhannya: rekomendasi QA independen R5.1 untuk R51-IQA-01 ("Write an owner-authorized
runbook that rebuilds a new journal from eligible inputs, and never clear the marker in place"),
temuan IQA-R3-07 (pertumbuhan storage tanpa retensi), dan catatan
[integrasi C1](PHASE_05C_R51_IQA_INTEGRATION.md) §3 bahwa alat rebuild belum ada.

## 1. Yang dibuat

Modul baru `xauusd/realtime/market_data/journal_rebuild.py`, offline: tidak menghubungi broker, MT5
atau jaringan, dan tidak menghasilkan sinyal atau order.

### 1.1 `rebuild`: journal dikarantina → artefak baru

- **Sumber dibuka baca-saja** dalam satu snapshot transaksi (`open_readonly`). Marker
  `capture_publication_pending` tidak disentuh, jadi sumber tetap dikarantina. Rebuild **bukan
  clearance**.
- **Batas yang dipakai: prefix.** Semua input dengan `id` lebih kecil dari marker pertama di-replay.
  Input yang dikarantina dan semua input sesudahnya tidak ikut. Sesudah karantina, trigger
  `block_unconfirmed_capture` hanya mengizinkan FAULT, jadi sisanya biasanya FAULT
  `CAPTURE_COMMIT_OVERRUN`/`CAPTURE_ACK_FAILED`. Id, jenis, waktu UTC dan alasan FAULT dicatat di
  manifest. Batas ini konservatif: BATCH yang dikarantina bisa saja tepat waktu (kasus ACK gagal),
  tetapi publikasinya tidak pernah terkonfirmasi, jadi tidak diterbitkan.
- **Settings.** Kunci gerbang R51-IQA-02 (`publication_unconfirmed`) dilepas, lalu sisanya harus
  tepat `binding`, `origin_ms`, `closures`. Kunci lain ditolak (`SETTINGS_TIDAK_DIKENAL`).
- **Replay** memakai jalur yang sama dengan `replay_ticks`: `TickJournal.append(..., _replay=True,
  _stored=payload)` yang menyalin teks payload apa adanya.
- **Verifikasi sebelum terbit.** Digest SHA-256 baris input hasil replay harus identik dengan prefix
  sumber (`REPLAY_TIDAK_IDENTIK`). Tidak boleh ada marker (`REPLAY_MENINGGALKAN_MARKER`).
  `PRAGMA integrity_check` harus `ok`.
- **Publikasi** sama dengan `replay_ticks`: staging privat `.tick-replay-*`, WAL difinalisasi ke
  `DELETE`, `fsync_file` (jalur W-NAT-01), lalu `os.link` no-clobber dan `fsync` direktori. Output
  yang sudah ada tidak pernah ditimpa (`OUTPUT_SUDAH_ADA`). Kegagalan apa pun tidak meninggalkan
  output.
- **Hasil read-only.** Tabel `replay_complete` (konstruktor `TickJournal` menolaknya) dan
  `rebuild_provenance` berisi manifest: digest seluruh input sumber, cutoff, digest prefix, daftar
  input yang dikecualikan, dan state hasil.
- Penolakan lain: sumber tidak dikarantina (`TIDAK_DIKARANTINA`, pakai `replay_ticks`), sumber
  adalah artefak replay, marker tanpa input (`MARKER_TANPA_INPUT`), id input tidak berurutan, dan
  prefix kosong.

### 1.2 `inventaris`: dasar keputusan retensi, tanpa menghapus

Berkas `*.sqlite3`, `*.sqlite`, `*.db` di satu folder digolongkan:

| Status | Arti |
|---|---|
| `MUNGKIN_AKTIF` | Ada `-wal` berisi atau `-journal`. Berkas **tidak dibuka sama sekali**. |
| `JOURNAL_TERTUTUP` + `TERCADANG` | Digest input identik dengan `ARTEFAK_REPLAY` di folder yang sama. Kandidat arsip/backup. |
| `JOURNAL_TERTUTUP` + `BELUM_TERCADANG` | Belum ada replay yang cocok. Jalankan replay dulu. |
| `DIKARANTINA` (+ `rebuild_tersedia`) | Simpan apa adanya. `rebuild_tersedia` bila ada artefak rebuild dari sumber dengan digest yang sama. |
| `ARTEFAK_REPLAY` / `ARTEFAK_REBUILD` | Hasil replay/rebuild (read-only). |
| `BUKAN_JOURNAL` | Bukan SQLite atau tanpa tabel journal. |

Journal tertutup dibuka dengan `immutable=1`, jadi folder pilot tidak mendapat berkas pendamping
baru. `-wal` kosong atau `-shm` sisa koneksi baca (misalnya sisa `replay_ticks`) dicatat sebagai
`sidecar_kosong_tersisa` dan tidak dianggap aktif. Keluaran selalu memuat
`"penghapusan": "TIDAK DILAKUKAN …"`.

### 1.3 Runbook

`docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md` mendapat §5.4 (rebuild) dan §5.5 (inventaris). Manifest
dan inventaris masuk daftar bukti yang boleh dikirim balik, karena tidak memuat harga.

## 2. Yang sengaja tidak dibuat

- **Rotasi segmen journal aktif.** Alasannya tetap seperti di [R5.2 §5](PHASE_05C_R5_2_STORAGE.md):
  replay adalah fold penuh, dan state lintas segmen (coverage PENDING/DEFERRED, `clock_trust`, epoch
  writer, guard publikasi) belum bisa dibuktikan byte-identik. Kebijakan yang berlaku: satu journal
  per sesi pilot.
- **Penghapusan otomatis atau pemangkasan `inputs`.** Ini merusak replay, dan penghapusan data butuh
  otorisasi tertulis owner.
- **Clearance karantina di tempat.** Dilarang oleh rekomendasi QA R5.1.
- **Lock file satu-writer tingkat OS** (rekomendasi QA R5.1 yang lain). Ini bukan bagian C4.
  Aturan satu writer dan satu checkout di runbook §1.3 tetap berlaku.

## 3. Bukti (lokal, Linux, Python 3.13, sintetis)

`tests/realtime/test_phase_05c_c4_rebuild.py`: 9 tes lolos. Suite penuh `tests/` (dashboard dibangun): 1801 lolos, 5 skip, 4 xfail.

- **Oracle.** Journal dikarantina di BATCH kedua lewat dua jalur nyata: `CAPTURE_COMMIT_OVERRUN`
  (deadline lewat di dalam COMMIT) dan `CAPTURE_ACK_FAILED` (lock pesaing di antara COMMIT dan ACK).
  Snapshot SQLite diambil tepat sebelum BATCH itu. Hasil rebuild harus sama dengan `replay_ticks`
  atas snapshot itu: baris `inputs`, `state`, `ticks`, `candles`, `quality`, `corrections`,
  `coverage_intervals`, `coverage_reads`, `clock_trust` dan `reconciliation` identik.
- **Sumber.** SHA-256 berkas sumber tidak berubah, marker tetap, `replay_ticks` tetap menolak.
- **Penolakan.** Journal tidak dikarantina, output sudah ada (isi owner tidak tersentuh), marker
  tanpa input (tanpa sisa staging), settings tidak dikenal, dan replay yang menjatuhkan satu input
  (`REPLAY_TIDAK_IDENTIK`, tanpa output).
- **Inventaris.** Semua status dan kedua label retensi muncul pada folder campuran, dan SHA-256 semua berkas di folder
  tidak berubah (tidak ada `-shm` baru).
- **CLI.** Exit 0/1/2 dan manifest JSON.
- **Mutasi manual.** Tiga mutan dicoba, dan tiga-tiganya terbunuh oleh tes: prefix `<` → `<=`
  (2 tes gagal), pemeriksaan digest dimatikan (1 gagal, sesudah tes replay-cacat ditambahkan), dan
  `MUNGKIN_AKTIF` dimatikan (1 gagal).

Batasan bukti: hanya Linux, data sintetis, dan dibuat penulisnya sendiri. Perilaku `immutable=1`
dan `os.link` di Windows native belum diuji. Jalur tulisnya sama dengan `replay_ticks` yang sudah
hijau di Windows hosted lewat W-NAT, tetapi itu bukan bukti native.

## 4. Status dan langkah berikutnya

- C4: **AWAITING** QA independen (Q8 di papan log §2a) dan uji di Windows native bersama uji ulang
  W-NAT.
- Tidak ada gerbang yang berubah: pilot realtime **NO-GO** tanpa izin tertulis, Phase 04
  **BLOCKED**, profitabilitas **UNKNOWN**.
