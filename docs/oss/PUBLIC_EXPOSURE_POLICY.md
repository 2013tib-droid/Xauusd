# Pemeriksaan sebelum publikasi

Anggap setiap isi Git, diff, pesan commit, PR, log CI, artefak, rilis, dan halaman situs dapat dibaca di luar tim. Jangan gunakan repositori sebagai tempat menampung bukti privat sementara.

1. Inventarisasi isi dan tujuan publikasi. web/build.sh menyalin seluruh docs/ ke _site bersama halaman web, CSS dan web/js/. Dokumen yang tidak ditautkan tetap bisa ikut terbit. Periksa daftar berkas keluaran, termasuk lampiran. Di luar _site, berkas terlacak masih bisa terlihat melalui Git.
2. Gunakan data sintetis. Singkirkan dari calon publikasi semua kredensial, token API dan OAuth, pengenal akun atau server MT5, tautan dan ID Drive, nama, email pribadi, jalur lokal, identitas perangkat, rincian riset privat dan data tanpa izin. Gunakan label netral yang tidak dapat dibalik.
3. Untuk log, pilih hanya hasil agregat yang diperlukan. Untuk gambar, buat ulang dengan contoh sintetis, periksa teks, tab, notifikasi, metadata dan pratinjau. Jangan mengandalkan lapisan penutup yang dapat dilepas. Periksa pula arsip, riwayat perubahan dan keluaran otomatis.
4. Jalankan pemeriksaan dataset dan rahasia yang sudah ada. Tinjau manual artefak final terhadap [kebijakan data](DATA_DISTRIBUTION_POLICY.md). Simpan catatan persetujuan secara privat. Hentikan publikasi bagian yang meragukan.
5. Tinjau izin efektif per pekerjaan CI, pisahkan pengujian dari hak penerbitan, batasi akses ke lingkungan penerapan dan verifikasi asal dependensi serta tindakan pihak ketiga. Periksa versi terkunci dan advisori yang berlaku sebelum membagikan paket.

## Bila ada dugaan pengungkapan

Hentikan penyebaran lanjutan dan laporkan lewat jalur privat dalam SECURITY.md di akar repositori. Catat secara terbatas waktu, revisi, jenis materi dan saluran terdampak. Jangan menyalin nilai atau mencoba akses. Minta pemilik menilai pembatasan akses, pencabutan atau rotasi bila relevan, serta kewajiban pemberitahuan. Perubahan visibilitas, penghapusan, rotasi dan penulisan ulang riwayat memerlukan persetujuan eksplisit. Periksa juga salinan, cache dan artefak lama sebelum menyatakan penanganan selesai.
