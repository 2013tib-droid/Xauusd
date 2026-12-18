# Paket C · Rekonsiliasi PVA-01

Basis main ebd7429, lanjutan #122, #140 dan #141 sesuai #148 §C.
PVA-01 OPEN · Progres 9 0/16 VERIFIED · 0/11 READY. Tidak ada izin baru.

## Kontrak privat

Gunakan metadata awal schema 1 dan keluaran JSON **utuh** CLI #141 dengan
`--request-template`. Simpan keduanya sebagai acuan tepercaya. Potongan
`requests` sendiri tidak mengikat ukuran chunk atau jenis ketika tidak ada gap.
Jawaban JSON memuat tepat `chunk_minutes`, `kinds` dan `metadata`. Yang terakhir
adalah snapshot schema 1 kumulatif dengan identity dan revision yang sama.
Pertahankan entri lama dan tambahkan hanya jawaban yang tersedia. Jangan
mengimpor worksheet, mengisi hash sementara atau memakai hasil ekspor sendiri.

```sh
python -m scripts.dev_evidence_response --baseline awal.json --worksheet permintaan.json --response jawaban.json
```

Hanya tiga dokumen metadata JSON lokal. Hasil ke stdout. Kode 2 menolak input
termasuk konflik closure dengan observasi, referensi hilang atau drift.
Kode 3 menyisakan missing_coverage atau missing_clock. Kode 0 maksimal
METADATA_MAPPED_UNVERIFIED. coverage_mapped, clock_mapped dan closure_mapped
memisahkan jawaban baru per exact key Dev [2020-01-01, 2023-01-01) UTC.
requests_mapped memuat key yang semua kebutuhannya sudah terpetakan.
Closure baru harus mencakup job utuh berurutan yang diminta. Closure penuh
menghapus kebutuhan jam. Peta jam mengikuti syarat dua musim #141, boleh
mencakup banyak job dan harus mencakup sedikitnya satu permintaan jam.
Review independen tetap wajib untuk seluruh inventaris, termasuk entri lama.
Tidak ada pemeriksaan isi, autentikasi sumber, kualifikasi, otorisasi atau akuisisi.

## Keputusan dan bukti yang masih diperlukan

- PVA-01 — owner dan kustodian menetapkan provider, identitas instrumen/server,
  revisi, hak penggunaan dan penyimpanan, mandat Dev terpisah, jenis dan chunk.
  Minta asal, metode dan dasar independensi, jumlah baris dan SHA-256 kanonik
  per job atau kalender penutupan bertanggal. Minta D-TZ kedua musim, offset
  sumber dan permintaan serta bukti transisi. Reviewer independen mencocokkan
  artefak dengan digest, cakupan dan hak, lalu mencatat nama, UTC dan keputusan.
- B19-2021 PENDING — owner membekukan protokol dan toleransi sebelum perbandingan,
  mengungkap bukti berita terdahulu dan memastikan hak serta independensi feed.
  Perlu provenance bid/ask, hash dan waktu UTC untuk jendela 8 Agustus 2021
  22.00–9 Agustus 00.00 UTC, M15 sisi sama 22.45–23.00 beserta tetangga lengkap
  dan review independen. Jangan ubah candle. B19-2026 tetap tersegel.

## Bukti uji sintetis

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_dev_coverage_plan.py tests/test_dev_evidence_requests.py tests/test_dev_evidence_response.py
```

32 passed dalam 1,18 detik (Python 3.12, pytest 9.2.0). Termasuk pengulangan
CLI identik, jawaban parsial dan lengkap, drift, konflik, key di luar Dev,
duplikasi, nonfinite, referensi hilang dan regresi offset. Tidak ada data
pasar, holdout, akses provider atau pengulangan pipeline. Integrator A
mencatat hasil setelah review.
