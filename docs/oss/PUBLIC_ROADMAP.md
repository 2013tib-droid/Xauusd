# Peta jalan komunitas · usulan 90 hari

Hitung sejak owner menyetujui rencana. Target dapat bergeser mengikuti kapasitas review. Status operasional hanya mengikuti Master Log. Belum ada undangan atau isu yang diterbitkan oleh OSS-C.

| Hari | Hasil yang diusulkan |
|---|---|
| 7 | OSS-D menyelaraskan kandidat A/B/C, hak distribusi, kanal privat, log dan daftar Pages. Periksa lagi PR dan isu. Pilih satu tugas yang punya peninjau. |
| 30 | Uji alur kontribusi dari checkout bersih. Buat tutorial singkat membaca hasil paritas dengan fixture seed 7, 30.000 bar dan satu contoh salah tafsir. Tautkan contoh sintetis OSS-B hanya sesudah tersedia. |
| 60 | Setelah izin terpisah, undang sukarelawan di forum riset kuantitatif yang memperbolehkan diskusi teknis. Minta mereka mencoba instalasi bersih dan mengulang tutorial. Tanyakan langkah pertama yang gagal, OS dan versi alat tanpa identitas atau log. Sediakan pendamping untuk PR pertama. |
| 90 | Dengan persetujuan owner, terbitkan ringkasan perubahan, kegagalan replikasi, keterbatasan, waktu tanggapan aktual bila tersedia dan keputusan pratinjau. Bila tidak ada umpan balik, nyatakan demikian. Perbaiki panduan dari hambatan terkonfirmasi. |

Tidak ada target bintang, fork, volume isu atau klaim adopsi. Jangan menghubungi komunitas, mempromosikan proyek atau membuka isu tanpa mandat. Hindari pengiriman berulang.

## Draf tugas pemula

Setiap tugas hanya membuat satu dokumen di docs/oss sesuai nama di bawah. Gunakan checkout publik dan contoh rekaan saja. Tidak diperlukan atau diizinkan akses data privat. Jangan menyunting sumber, tes, workflow, jalur native atau dokumen kandidat lain. Periksa duplikasi kembali sebelum memberi label good first issue.

### 1. Membaca keluaran paritas · mudah

parity.mjs mencetak beberapa hitungan berbeda. Pembaca perlu membedakan kasus, trade dan bar. Di `PARITY_OUTPUT.md` petakan setiap hitungan ke sumbernya, jelaskan cakupan fixture tersimpan dan kapan menghentikan review bila hasil berbeda. Terima bila satu contoh sukses dan satu contoh selisih rekaan dibedakan jelas. Uji dengan `node web/tests/parity.mjs` dan cocokkan label tanpa regenerasi.

### 2. Memahami status GitHub · mudah

pages.yml menggabungkan tes dan deployment sehingga kontributor bisa menyangka deploy yang dilewati pada PR berarti gagal. Di `READING_CHECKS.md` buat tabel event PR dan push main untuk uji, build dan deploy. Tandai check wajib dan cara memeriksa SHA. Terima bila pembaca dapat membedakan skipped, pending dan failure. Uji dengan membandingkan kondisi YAML serta satu run publik tiap event.

### 3. Contoh laporan bug yang aman · mudah

Formulir bug meminta input minimal tanpa contoh isian. Di `BUG_EXAMPLE.md` isi semua bagian dengan skenario rekaan memakai angka sintetis dan gejala fiktif bertanda simulasi. Tunjukkan cara mengganti lokasi lokal dengan nama generik. Terima bila contoh bisa dipahami tanpa lampiran atau klaim bug nyata. Uji dengan mencocokkan setiap bagian ke bug.md dan membaca ulang dari sudut pandang peninjau.

### 4. Glosarium hasil uji dua bahasa · mudah

Keluaran no_lookahead.mjs dan istilah di CLAUDE.md menyulitkan pembaca lintas bahasa. Di `TEST_GLOSSARY.md` beri padanan Indonesia–Inggris, definisi dan rujukan untuk fixture, lookahead, bar close, next open, parity dan negative control. Terima bila satu contoh waktu rekaan membedakan sinyal dari eksekusi. Uji dengan membaca tests/test_no_lookahead.py dan menjalankan `node web/tests/no_lookahead.mjs`.

### 5. Peta tautan Pages · mudah–menengah

web/build.sh hanya menyalin sebagian pohon Git. Di `PAGES_LINK_MAP.md` bedakan target relatif situs dari tautan GitHub untuk rencana, DATA.md, CONTRIBUTING dan fixture. Terima bila tabel menjelaskan jalur /Xauusd/ dan dua contoh tautan yang tidak bisa dilayani situs. Uji dengan mencocokkan semua target ke perintah salin dan git ls-files, tanpa deploy.

### 6. Membaca tes dashboard · mudah–menengah

package.json memisahkan build dan test, sedangkan pages.yml memanggil build dashboard. Di `DASHBOARD_TESTS.md` jelaskan apa yang dijalankan tiap skrip dan beda cakupan dengan parity.mjs. Terima bila pembaca dapat menunjukkan tahap kompilasi dan tahap tes serta melaporkan kegagalan secara terpisah. Uji di checkout sementara dengan `npm ci --prefix web/quantlab` dan `npm test --prefix web/quantlab`. Catat versi dan hasil aktual tanpa mengubah lockfile.
