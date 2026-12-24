# Riwayat perubahan perangkat lunak

## Belum dirilis

**DRAF · v0.1.0-preview.1** — usulan pratinjau produk pertama, sintetis saja. Belum ada SHA rilis yang dipilih owner, tag yang dibuat oleh sprint ini, publikasi release atau izin distribusi baru. Versi Master Log dan fase engineering bukan versi produk.

Cakupan usulan:

- Contoh candle M15 buatan yang memeriksa kesinambungan, interval dan waktu ketersediaan.
- Pemeriksaan paritas Python/JavaScript dan no-lookahead berbasis fixture sintetis.
- Panduan instalasi/reproduksi, batas penelitian dan kontribusi. Tidak ada klaim profitabilitas atau kesiapan operasi.

Bukti historis yang membantu menelusuri pekerjaan (bukan perubahan sejak rilis terdahulu):

- [#81](https://github.com/2013tib-droid/Xauusd/pull/81) · `246a858` mengintegrasikan rancangan isolasi holdout dan uji batas ketersediaan M15. Holdout tetap terkunci.
- [#80](https://github.com/2013tib-droid/Xauusd/pull/80) · `47928d1` mengintegrasikan pekerjaan native ronde kedua termasuk pembatasan pemindaian manifest B7 tersegel.
- [#91](https://github.com/2013tib-droid/Xauusd/pull/91) · integrasi OSS-D menyatukan dokumentasi dan bukti sintetis dalam lingkup yang diuji, dengan hak distribusi masih diblokir.
- [#199](https://github.com/2013tib-droid/Xauusd/pull/199) · rekonsiliasi dokumentasi operasional v2.19; bukan bukti pilot atau rilis produk.

Kandidat integrasi Fase 6 terdahulu (draf, **tanpa tag**, belum disetujui owner): main `5f17bab` mencakup #105, #107–#110. Isi, batasan dan cara kembali ada di [catatan rilis draf](reports/fase6_delivery_e_20261215/RELEASE_NOTES.md). Kandidat engineering itu berbeda dari pratinjau produk ini.

Lihat [usulan kebijakan rilis](docs/oss/RELEASE_POLICY.md) dan [draf catatan rilis serta checklist OSS-G/H](reports/oss/OSS_GH_PREVIEW_AND_COMMUNITY_20261222.md). Verifikasi kembali hak, versi/tag, SHA kandidat final, reproducibility, CI, review independen dan persetujuan owner sebelum publikasi. Phase 04, holdout, pilot, sinyal, demo dan live trading tetap tidak diotorisasi.
