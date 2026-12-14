# Usulan kebijakan rilis riset

Rilis pratinjau berarti pembaca dapat mengulang contoh sintetis pada revisi tertentu. Rilis tidak menyatakan kesiapan trading, keuntungan, kelayakan data atau izin pilot. Keputusan operasi tetap mengikuti Master Log dan §8 TRADING_PLAN.

## Versi

Setelah owner menyetujui kontrak publik, gunakan [SemVer 2.0.0](https://semver.org/). Usulan kontrak awal mencakup opsi CLI terdokumentasi, skema masukan sintetis dan arti metrik keluaran. Daftarkan pengecualian eksperimental secara eksplisit. Contoh calon pertama adalah `v0.1.0-preview.1`. Naikkan nomor preview untuk revisi berikut pada target yang sama. Selama 0.x dokumentasikan setiap perubahan yang memutus kompatibilitas, naikkan minor dan berikan migrasi. Setelah 1.0, major untuk perubahan inkompatibel, minor untuk fitur kompatibel dan patch untuk koreksi kompatibel. Jangan gunakan versi log sebagai versi produk.

## Keputusan per kandidat

1. Pengelola memilih SHA main yang lolos PR terproteksi. Catat rentang commit, kontrak, perubahan perilaku, batasan dan cara kembali ke revisi sebelumnya di CHANGELOG. Untuk rilis pertama sebutkan cakupan awal tanpa mengarang versi pendahulu.
2. Owner memeriksa hak distribusi, kebijakan pelaporan privat dan daftar berkas yang boleh keluar. Periksa juga arsip sumber otomatis dan salinan docs oleh Pages. Hentikan jika hak, privasi atau provenance belum jelas.
3. Rekam versi alat, dependensi, perintah dan hasil CI per SHA. Bangun dua kali dari checkout bersih. Bandingkan daftar berkas dan SHA-256 keluaran. Jelaskan selisih dan tahan kandidat bila belum terselesaikan. Ulangi simulasi sintetis, pytest, paritas, regenerasi fixture tanpa diff, no-lookahead dan pengujian dashboard. Tampilkan tes dilewati serta batas platform.
4. QA independen mengulang kontrol relevan dan memeriksa bukti pada SHA yang sama. Rekonsiliasi status sesuai §6 sebelum integrasi. Perubahan kandidat membatalkan bukti yang terdampak. Owner memberi persetujuan publikasi terpisah untuk tag, catatan dan setiap artefak. Tanpa itu, berhenti di draf.
5. Bila disetujui kelak, verifikasi tag bertanda tangan terhadap SHA, publikasikan sebagai pre-release dengan checksum dan batas dukungan, lalu periksa unduhan dari lingkungan bersih. Paket memerlukan keputusan distribusi tersendiri. Bila cacat ditemukan, tandai versi terdampak, hentikan rekomendasi penggunaan dan terbitkan koreksi berversi setelah review ulang. Jangan memindahkan tag atau mengungkap detail sensitif.
