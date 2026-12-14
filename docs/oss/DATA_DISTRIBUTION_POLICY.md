# Kebijakan distribusi data

Jika asal, kewenangan atau izin untuk tujuan tertentu belum terbukti, tahan distribusi. Kebijakan ini melengkapi DATA.md, DATA_SOURCE_QUALIFICATION.md dan DATA_PIPELINE_RUNBOOK.md. Semua gerbang akuisisi, retensi, riset dan operasi tetap berlaku.

| Kelas | Perlakuan sebelum publikasi |
|---|---|
| Kode generator | Periksa hak kode menurut [kajian lisensi](LEGAL_AND_LICENSING.md). Tetapkan izin keluaran secara tersendiri. |
| Contoh sintetis | Catat generator, revisi, seed, parameter, masukan, hash dan tujuan. Pastikan tidak ada baris asli, pengenal atau rekonstruksi sumber terbatas. Tandai sintetis dan nyatakan syarat penggunaan setelah disetujui. |
| Riwayat harga, tick, spread, kalender, berita dan spesifikasi broker | Tahan data mentah, ekspor MT5, cache, arsip, versi terkonversi dan sampel sampai ada izin yang sesuai untuk tiap sumber. Akses gratis, akun sah atau perubahan format tidak cukup. |
| Turunan dan agregat | Periksa hak derivasi, publikasi dan risiko rekonstruksi, termasuk tabel cakupan, ringkasan dan grafik. Jika meragukan gunakan contoh sintetis yang ditinjau. |
| Bukti pemilik | Simpan terbatas. Jangan sertakan akun, tangkapan layar asli, jurnal terisi, log, arsip Drive, cadangan, holdout atau riset privat dalam paket publik. |

## Bukti dan batasnya

web/tests/make_fixture.py memanggil synthetic dengan seed 7 untuk web/tests/fixture.csv.gz. Ini membuktikan rancangan generator. Kecocokan keluaran saat ini belum diuji ulang. Pengecualian pada scripts/check_dataset_commit.py hanya mengatur pemeriksaan Git. Periksa asal setiap fixture lain, termasuk contoh JForex dan XM, secara terpisah.

Lima laporan PHASE_02B_*LICENSE_REPORT.md di reports/ menjadi rujukan keputusan terdahulu. ALT dan HISTDATA belum memberi dasar redistribusi umum untuk HistData, Massive, Twelve Data atau data akun broker. ALT2, ALT2Q dan EV_R2 membedakan tawaran katalog EV, pembatasan Dukascopy dan klaim CC BY 4.0 atas koleksi Sepaul. Pemberi lisensi hanya dapat memberi hak yang dikuasainya. Jika CC BY 4.0 benar-benar berlaku, pertahankan atribusi, sumber, tautan lisensi, pemberitahuan yang diwajibkan serta keterangan perubahan. Atribusi saja tidak menyelesaikan rantai hak upstream.

## Catatan persetujuan privat

Rekam penyedia dan entitas kontrak, produk, kanal, periode, versi syarat saat perolehan, bukti kewenangan upstream, batas retensi dan wilayah, hak non-display, penggunaan komersial, derivasi, redistribusi, audiens, atribusi, peninjau, keputusan pemilik dan tanggal tinjau ulang. Cocokkan dengan daftar berkas dan hash keluaran. Tinjau ulang bila syarat, sumber atau tujuan berubah. Izin riset internal tidak otomatis mencakup publikasi.
