# Paket 14 · Serah terima Q25 ke QA independen

[Draft PR #105](https://github.com/2013tib-droid/Xauusd/pull/105) · `codex/paket14-q25-remediation` · 14 Desember 2026

Basis setelah fetch ialah `14996406dca721c70412deb3ca5213c5a0c98a1a` (#104, log 1.70).
Setelah [QA #100](XAUUSD_Q25_HISTORICAL_INDEPENDENT_QA_20261214.md), #102 (DQA), #103 (P7-01) dan #104 (B19) tidak mengubah alat Q25. Comparator #104 memakai pemeriksa provenance yang sama.
Kandidat kode dan tes ialah `673541c00faedb85a0d10a500591371dbab6f519`. SHA kepala PR termasuk catatan proyek ada di deskripsi PR. Reviewer perlu memeriksa selisih keduanya dan mengulang tes pada kepala tersebut.

**Q25 OPEN.** Engineering lulus secara sintetis. Penerimaan independen menunggu reviewer terpisah. Data NOT QUALIFIED, L5 ditunda, Phase 04 BLOCKED. Tidak ada keputusan D-TZ baru, akses data asli, holdout atau otorisasi operasional.

## Disposisi dan uji penerimaan

Pada basis, Paket 2 + kedua modul independen dengan `--runxfail` memberi 82 lulus dan 10 gagal. Semua F1–F8 tereproduksi. Untuk F9, paket Python 2026.6 terpasang tetapi basis yang dipilih sistem adalah 2026c. Versi lama mengembalikan versi paket. Setiap baris di bawah lulus pada kandidat dan masih memerlukan putusan IQA.

| ID | Bukti dan hasil yang harus diulang |
|---|---|
| F1 | `test_bukti_pit`, `test_pit_terlambat_dan_sensus_ganda`. Sensus akhir tak menggantikan bukti jadwal yang sama paling lambat saat jendela dimulai. Tanpa bukti, sel belum terverifikasi. Tidak ada pengecualian otomatis untuk acara tak terjadwal. |
| F2 | `test_satu_sel`, `test_kualifikasi_hanya_bila_semua_lengkap`, `test_kosong_bahkan_di_luar_sesi`. Hanya 664 kunci tepat (8 keluarga, Jan 2020–Nov 2026), lengkap dan karantina kosong dapat menuju IQA. Fixture 3 bulan tetap diuji negatif, kontrol positif diperluas. Event kosong tidak memberi CLEAR. |
| F3 | `test_inventaris`, `test_gate_tidak_bisa_diturunkan`. Skema v1 mengunci 15 gate dan L5 non-gate dengan boolean ketat. Evaluasi langsung juga memblokir dokumen cacat. G1 memperjelas syarat L5 termasuk Paket 8 C, B19 dan kedua pemeriksaan cekdata. |
| F4 | `test_hak`, `test_hak_positif_dan_rujukan`. Data asli memerlukan hak boolean true dan referensi lisensi. Kontrol positif Paket 2 kini memakai true, string “ref” diuji negatif. Konvensi khusus fixture sintetis B19 dipertahankan. Verifikasi hukum atas dokumen tetap tugas reviewer. |
| F5 | `test_menit_salah`, `test_bucket_di_jeda_harian_tidak_lengkap`. Himpunan stempel harus identik dengan menit sesi. M1 kosong gagal juga saat pasar tutup. |
| F6 | `test_mandat_id_tidak_boleh_keluar_dari_direktori_keluaran`, `test_nama_sebelum_hash`, `test_digest_keluaran_diperiksa_sebelum_manifest`. Nama lokal aman saja, publikasi tanpa overwrite melalui hard link, digest dibaca ulang. Oracle lama memasukkan CSV korban yang sudah ada sebagai keluaran baru sehingga tetap gagal setelah penolakan. Kini wajib ada penolakan eksplisit, isi korban tetap dan seluruh daftar path identik. |
| F7 | `test_claims_tanpa_bukti_rilis_tidak_clear`. Pada 13.30 tanpa bukti rilis hasil UNKNOWN. Sebelum dan sesudah konfirmasi tetap KETATKAN_SL di jendela. |
| F8 | `test_timeframe_mandat_lebih_kecil_dari_data`, `test_m5_dengan_bukti_jarak_dan_versi`. Batas dan bar harus sejajar. Untuk M1/M5 wajib ada pasangan berjarak tepat sesuai mandat. Seri jarang tanpa pasangan ditolak. Jarak tidak membuktikan asal dataset atau menyingkirkan campuran resolusi sepenuhnya. |
| F9 | `test_versi_sistem_diutamakan_atau_ditolak`. Versi diambil dari tzdata.zi yang melayani zona atau paket bila zona tidak ada di sistem. Metadata sistem hilang ditolak. UTC tetap tidak memerlukan DST. |

## Reproduksi

Linux, Python 3.12, pytest 9.2.0, UTC, autoload plugin dimatikan. Jalankan perintah A–G di §2 laporan QA #100 tanpa mengubah filter. A 63, B/C 12 masing-masing, D/E 17 masing-masing, F 30 (22 tidak dipilih), G 144. Tidak ada xfail Q25. Hitungan saling tumpang tindih.

```bash
python -m pytest -q tests/test_q25_closure.py tests/test_b19_2021_banding.py
PYTHONTZPATH="" python -m pytest -q tests/test_kualifikasi_*.py tests/test_q25*.py
```

Tambahan 22 regresi dan 9 tes konsumen B19. Ulang dengan paket zona saja mencakup 114 tes. Lihat Checks PR untuk suite repositori dan CI pada SHA akhir. Jangan menganggap hasil lokal sebagai CI atau penerimaan independen.

Gunakan hanya fixture sintetis. Nama berkas tidak membuktikan mandat. Pemisah tetap membaca seluruh byte untuk hash sumber, dan periksa-m1 membaca seluruh input. Jangan gunakan berkas campuran atau data owner. Publikasi memerlukan dukungan hard link. Windows native belum diuji.
