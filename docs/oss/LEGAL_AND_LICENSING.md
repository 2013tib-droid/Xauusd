# Hak atas kode dan kewajiban distribusi

**Usulan untuk pemilik, 13 Desember 2026.** Dokumen ini tidak memberi lisensi, mengalihkan hak cipta, atau mengizinkan distribusi data.

## Batas kepemilikan

Pada main 47928d1, tidak ditemukan berkas lisensi proyek, NOTICE atau COPYING dengan nama standar. Pencarian penanda copyright dan SPDX pada sumber Python, JS, TS dan HTML yang diperiksa tidak menghasilkan kecocokan. Empat nama penulis unik dalam riwayat bukan bukti jumlah pemegang hak. Riwayat kontribusi juga tidak membuktikan asal cuplikan, komisi kerja, hak pemberi kerja atau kewenangan melisensikan ulang.

Petakan xauusd/, port web/js/, web/quantlab/, scripts/, pengujian dan dokumentasi secara terpisah. Untuk setiap kelompok catat revisi, asal, pemegang hak, persetujuan kontributor atau dasar kontraktual, pengecualian dan pemberitahuan yang harus dipertahankan. Periksa juga kontribusi berbantuan AI terhadap sumber dan syarat yang berlaku. Tahan bagian yang belum jelas. Akses publik ke GitHub saja tidak memberikan izin umum untuk redistribusi.

## Pilihan pemilik

| Opsi | Manfaat | Batas dan kewajiban |
|---|---|---|
| [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) | Permisif, hibah paten eksplisit dari kontributor untuk klaim yang tercakup, aturan kontribusi jelas | Sertakan teks lisensi, tandai berkas yang diubah, pertahankan pemberitahuan yang berlaku dan teruskan atribusi NOTICE yang relevan bila ada. Ada ketentuan penghentian lisensi paten dalam litigasi tertentu. Tidak memberikan hak merek umum. |
| [MIT](https://opensource.org/license/mit) | Ringkas, mudah dipakai ulang termasuk dalam produk tertutup | Sertakan pemberitahuan hak cipta dan izin dalam salinan atau bagian substansial. Tidak memuat hibah paten eksplisit. |
| [MPL-2.0](https://www.mozilla.org/MPL/2.0/) | Cocok bila pemilik menghendaki perubahan berkas tercakup tetap terbuka | Saat mendistribusikan bentuk eksekusi, sediakan sumber berkas tercakup beserta perubahannya menurut MPL dan informasikan cara mendapatkannya. Perlu pelacakan batas berkas. |

Rekomendasi bersyarat adalah Apache-2.0 untuk kode yang haknya sudah dibuktikan. Hibah paten dan aturan atribusinya berguna untuk penggunaan ulang lintas proyek. MIT lebih sederhana bila beban pemberitahuan menjadi pertimbangan utama. Keduanya memungkinkan modifikasi tertutup. Apache-2.0 umumnya dapat digabung dengan MIT dan BSD selama syarat masing-masing tetap dipenuhi. Untuk karya gabungan GPLv3, distribusi keseluruhan mengikuti GPLv3. Jangan mengasumsikan kompatibilitas dengan GPLv2-only. Tinjau cara penggabungan sebelum mengemas.

## Inventaris dependensi

Lima requirements*.txt menyebut 21 nama unik. requirements.txt memberi batas minimum untuk numpy, pandas dan pytest. Empat daftar khusus mematok versi, termasuk pywin32 khusus Windows. Berikut hasil pembacaan metadata lokal dan kelompok yang masih memerlukan pemeriksaan.

| Bukti | Paket dan lisensi |
|---|---|
| Versi lokal cocok dengan pin | PyYAML dan fastapi (MIT), Pygments (BSD-2-Clause), python-dateutil, httpx dan uvicorn (BSD-3-Clause), tzdata (Apache-2.0), cryptography (Apache-2.0 OR BSD-3-Clause) |
| Versi lokal berbeda dari pin khusus | numpy dan pandas (tinjau BSD dan komponen bawaan), packaging (Apache-2.0 OR BSD-2-Clause), pydantic (MIT), starlette (BSD-3-Clause). Konfirmasi ulang pada versi tujuan. |
| Metadata lokal tidak tersedia | pytest, iniconfig, pluggy, pyarrow, duckdb, google-auth-oauthlib, pywin32 dan PyNaCl. Hak artefak belum terverifikasi. |

Metadata paket utama belum mencakup seluruh dependensi transitif, pustaka native dalam wheel, data zona waktu dan variasi sistem operasi. Untuk setiap distribusi, rekam resolusi versi per platform, hash, teks lisensi dan pemberitahuan dari artefak sebenarnya. Periksa syarat data bawaan dan komponen biner secara terpisah. Bila ada pilihan lisensi, dokumentasikan pilihan yang dipakai.

web/quantlab/package.json menyatakan zod 4.6.7 untuk runtime, esbuild 0.28.2 dan typescript 5.9.3 untuk pengembangan. package-lock.json mencatat 29 entri selain akar, 28 MIT termasuk zod, esbuild dan paket platform opsional, serta satu Apache-2.0 untuk TypeScript. Entri opsional tidak selalu terpasang. Karena build.mjs membuat bundle dan sumber mengimpor zod, periksa keluaran yang dikirim dan sertakan teks MIT beserta hak cipta untuk bagian yang disalin. Bedakan alat build dari kode yang dikirim. Pertahankan syarat, penafian dan larangan dukungan nama yang berlaku untuk BSD, termasuk dalam materi distribusi biner.

Tidak ditemukan jalur vendor/ atau berkas .min.js, .woff, .woff2, .ttf, .otf, .ico dan .svg pada inventaris nama. Ikon inline, cuplikan salinan, aset eksternal dan tangkapan layar masih memerlukan pemeriksaan asal. Jangan menyimpulkan hak dari nama berkas.

Sebelum aktivasi, pemilik perlu menyetujui cakupan, pemegang hak, pengecualian, teks lisensi dan daftar atribusi berdasarkan artefak final. Jangan membuat NOTICE kosong sebagai pengganti bukti. Pisahkan [hak data](DATA_DISTRIBUTION_POLICY.md) dari izin kode.

## Pembaruan 22 Desember 2026

Bagian di atas adalah potret 13 Desember. Untuk versi dan lisensi paket, pakai [inventaris atribusi terbaru](APACHE_2_READINESS.md) (EN), yang dibaca dari artefak unduhan dan juga mengisi baris "metadata lokal tidak tersedia". Status lisensi tetap **BLOCKED**.

- **Rantai hak belum terbukti.** Dari 805 commit di main `cc38eb8`, 220 berasal dari akun GitHub kedua yang terpisah dari akun pemilik. Akun itu terakhir menyentuh sekitar 48% baris `xauusd/` dan 49% baris `web/`. Pada 23 Desember 2026 pemilik menyatakan akun itu miliknya. Pemilik juga menyatakan tidak ada klaim pihak lain dan semua sesi AI memakai akunnya sendiri. Ini pernyataan, bukan bukti yang diperiksa terpisah. Yang masih terbuka: syarat layanan AI dan cuplikan pihak ketiga tanpa penanda.
- **Distribusi sumber saja** tidak membawa paket pihak ketiga, jadi belum memerlukan NOTICE atas dasar itu.
- **Bundle dashboard** menyalin kode Zod tanpa teks lisensi MIT. Bundle ini tidak dilacak Git dan tidak terbit di Pages. Sertakan teksnya sebelum bundle dibagikan.
- **Usulan cakupan dari pemilik:** kode, tes dan `docs/`. Dikecualikan: `reports/`, `qa/`, `news/`, data historis dan bukti operasional.
- **Nama pemegang hak cipta:** `2013tib-droid`.
- **Kanal keamanan:** pelaporan privat GitHub, belum aktif saat dicek 23 Desember 2026.

Persetujuan final lisensi belum diberikan. Rincian keputusan pemilik tercantum di [bagian 5](APACHE_2_READINESS.md#5-owner-decisions).
