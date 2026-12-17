# Pre-VPS Final Acceleration · Paket C · Progres 9 · 17 Desember 2026

Basis main: `4b26c2a71eae2a701b86b503c922658322066fb6` (merge #137). 
Paket #117 dan #122 sudah membangun jalur akuisisi Dev dan ekspor M1→M5/M15;
#124 menambah gladi riset sintetis. PR #139 tidak memodifikasi jalur Dev, maka
pekerjaan ini bukan pengulangan ekspor atau strategi.

## Deliverable: daftar kerja bukti cakupan independen PVA-01

`scripts/dev_coverage_plan.py` memakai `jobs()`, `clock_for()` dan `contains()`
dari alat yang ada. CLI menghasilkan jumlah chunk Dev serta daftar key tepat
yang masih memerlukan bukti coverage independen atau peta jam. Batas tetap
[2020-01-01T00:00Z, 2023-01-01T00:00Z). Chunk ditentukan persis seperti
akuisisi Dev (ukuran 60–1440 menit, jenis m1/tick). Artefak pendukung, data
harga dan broker tidak disentuh; metadata yang menyertakan key/rentang di
luar Dev ditolak. Duplikasi JSON, extent tidak sah, referensi artefak yang
hilang, dan konflik coverage dengan closure juga ditolak.

Penggunaan setelah tersedia **metadata JSON khusus Dev yang berizin**:
```powershell
py -3.12 -m scripts.dev_coverage_plan --evidence-metadata <Dev-evidence.json> --chunk-minutes 1440 --kinds m1
```
Input mengikuti struktur metadata `scripts/hdr2_evidence.py` skema 1. Pilih
chunk dan jenis sama persis dengan rencana akuisisi yang nantinya disetujui.
Untuk penggunaan pada bukti sesungguhnya, review independen dan mandat
kustodian tetap wajib; perintah di atas bukan perintah akuisisi.

- Exit 0: seluruh job memiliki metadata yang dipetakan, **METADATA_MAPPED_UNVERIFIED**.
- Exit 3: **METADATA_GAPS**, daftar `missing_coverage` dan/atau `missing_clock`.
- Exit 2: metadata ditolak.
- Selalu `qualified=false`, `acquisition_performed=false`,
  `authorization_granted=false`, `artifact_content_verified=false` dan
  `independence_verified=false`. Tidak ada integrasi ke gate publisher atau
  penulisan `coverage` sintetis ke rencana aktual.

Kustodian masih harus memperoleh bukti row count dan SHA independen yang
sesuai per chunk, serta mengajukan sumber dan hak simpan untuk penerimaan.
Dua pembacaan SDK yang sama tidak membuktikan independensi. Alat inventaris
metadata ini **tidak menutup PVA-01**, tidak menjadikan status akuisisi
COMPLETE, dan tidak memberi otorisasi membuka data.

## Uji terarah

Linux, CPython 3.12.16; subset sumber tiga modul yang dibaca dari main
terpatok, ditambah dua berkas baru. 
`python -m pytest -q tests/test_dev_coverage_plan.py` **13 passed** (0,13 s);
peringatan deprecation plugin pytest tidak memengaruhi hasil.
Fixture sintetis mencakup seluruh 1.096 chunk harian M1, metadata lengkap
namun tetap tidak qualified, konflik closure, row count tidak sah, hash/ref
rusak, key di luar Dev, ukuran chunk dan jenis invalid, rentang campuran,
serta CLI yang menolak duplikasi JSON. Artefak referensi sengaja tidak ada
secara lokal untuk membuktikan tidak dilakukan pembacaan artefak.

Full regression, hosted CI, review independen dan native belum dilakukan.
Tidak ada akuisisi, data pasar, holdout, backtest, pilot, Drive maupun trading.
Status tetap Progres 9 **BLOCKED, data 0/16 VERIFIED**, matriks 0/11 READY,
Phase 04 NO-GO. Master Log/dashboard/matriks diserahkan ke integrator Paket D.
