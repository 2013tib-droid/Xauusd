# Serah terima Progres 8/9 untuk integrator tunggal

Main `5169d70d146d7a15f6621c1768999b5b0934be85` sudah memuat #138.
Tree identik dengan `37999a1`, basis bersama #140. Delta software
`78ed91f3304ddab16ec6a3e1be119444ba978d77` di atas kandidat #140
`0046dc5f322992dad5de5d0377d30cb40ab42df0` (Master Log v1.92).
Jika #140 di-squash atau berubah, ambil hanya commit delta setelah memeriksa diff.
Jangan membawa ulang perubahan owner dari basis #140.

## Integrasi

Workflow pages.yml menjalankan test_readiness satu kali terlebih dahulu.
PAKET_C_TEST_OUTPUT memakai berkas baru di runner.temp. Sisa pytest dan Node
membaca PAKET_C_JSON yang sama. Kegagalan generator menghentikan job.
Tidak ada laporan pasar atau unggahan JSON. Uji lokal terarah menggunakan
Python 3.12 dan Node 24, DOM tiruan. CI memakai Node 22.

- tests/test_paket_c.py menghasilkan laporan sintetis dan memeriksa penolakan R4.
- Dua tes laporan di tests/realtime/test_gladi_integrasi_fj.py mencocokkan
  kandidat F dan tangga I dengan sel R3 yang tetap BLOCKED.
- tests/research-readiness-ui.test.mjs membandingkan 432 baris dalam 36
  kombinasi filter dengan laporan, termasuk metrik tersensor dan SHA CI.
- tests/test_dev_evidence_requests.py mencakup empat kasus permintaan metadata.

## Lembar permintaan PVA-01

Setelah pemilik menetapkan identitas, revisi sumber, jenis, ukuran chunk dan
izin metadata Dev, contoh untuk rencana harian kedua jenis adalah

```sh
python -m scripts.dev_coverage_plan --evidence-metadata dev.json --chunk-minutes 1440 --kinds m1 tick --request-template
```

Gunakan parameter rencana sebenarnya. Keluaran privat memuat identitas.
Kode 3 berarti ada kebutuhan, 2 input ditolak, 0 pemetaan metadata tanpa
verifikasi. Gunakan request_template.requests sebagai lembar kerja terpisah.
Setiap key mengikuti [start, end) UTC di Dev 2020–2022. Kolom null belum
dijawab. Jangan impor lembar ini sebagai bukti.

1. Minta sumber independen mendokumentasikan asal, metode dan alasan
   independensi. Untuk setiap key observasi minta row_count positif dan
   sha256 atas CSV kanonik yang diharapkan. Jangan menyalin hasil ekspor
   yang sedang diuji. evidence adalah SHA-256 artefak pendukung yang
   dipetakan ke nama berkas di artifacts. Kedua hash berbeda fungsi.
2. Jika seluruh chunk tutup, minta bukti closure bertanggal mencakup
   seluruh interval sebagai pengganti cakupan observasi. Jangan simpulkan
   tutup dari nol baris atau isi kedua alternatif. Closure penuh tidak
   memerlukan peta jam untuk chunk itu.
3. Untuk observasi tanpa peta jam, minta interval UTC utuh, musim,
   offset sumber dan permintaan dalam menit serta rujukan artefak.
   Konsolidasikan interval identik. Kedua musim harus terdokumentasi,
   terurut tanpa tumpang tindih. Eskalasi transisi di tengah chunk.
4. Reviewer independen mencatat keputusan dan waktu UTC setelah memeriksa
   sumber, hak, hash dan cakupan. Kebutuhan yang belum terjawab tetap terbuka.
   Metadata yang sudah tercantum juga tetap membutuhkan verifikasi isi.

## Rekonsiliasi

Pertahankan hasil A–D v1.92. Progres 8 NO-GO (mandat, B22, L8, B8/B13,
preflight dan demo belum tuntas). Progres 9 0/16 VERIFIED, riset 0/11 READY.
PVA-01 OPEN. Hanya integrator memperbarui Master Log, progres.html dan
matriks setelah review delta Claude dan CI pada SHA gabungan.

Verifikasi lokal commit software 78ed91f berhasil, 1 generator + 2 lintas
paket + 4 template + 1 Node, tanpa skip pada seleksi. Ada peringatan
deprecation anyio dan Starlette. YAML terbaca dan git diff --check bersih.
CI #140 saat diperiksa memiliki tiga workflow sukses, [uji](https://github.com/2013tib-droid/Xauusd/actions/runs/50070570883)
dan [W-NAT](https://github.com/2013tib-droid/Xauusd/actions/runs/50070570831)
masih berjalan. Belum ada regresi baru yang terbukti. Regresi arsip Windows
5 FAIL dan 8 collection errors tetap terpisah dalam lingkup Claude.
