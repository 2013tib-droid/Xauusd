# Kalender U3 untuk riset H1

25 Des 2026, diperbarui 26 Des · Diunduh atas [izin owner](https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-8068809525) · [Review independen](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078554235) atas `354214e`: PASS WITH CONDITIONS, semua syarat terpenuhi · Tidak ada data harga yang dibuka

Kalendernya ada di [`xauusd/riset_h1/kalender_2010_2026.json`](../../../xauusd/riset_h1/kalender_2010_2026.json), mencakup 1 Jan 2010 sampai 30 Nov 2026. Aturan §2–§5 rencana tidak diubah.

## Jumlah hari yang dilewati

Hanya Senin–Kamis yang dihitung, karena H1 tidak trading di hari Jumat. Satu tahun berisi sekitar 209 hari seperti itu.

| Tahun | Dilewati | Di antaranya karena libur AS atau blackout saja |
|---|---|---|
| 2010 | 27 | 21 |
| 2011 | 28 | 21 |
| 2012 | 30 | 21 |
| 2013 | 21 | 13 |
| 2014 | 23 | 16 |
| 2015 | 20 | 12 |
| 2016 | 20 | 14 |
| 2017 | 20 | 14 |
| 2018 | 23 | 15 |
| 2019 | 26 | 18 |
| 2020 (tidak dipakai) | 26 | 19 |
| 2021 (tidak dipakai) | 24 | 18 |
| 2022 (tidak dipakai) | 23 | 15 |
| 2023 | 20 | 12 |
| 2024 | 24 | 15 |
| 2025 | 23 | 15 |
| 2026, sampai 30 Nov | 14 | 9 |

Kolom terakhir adalah yang diperkirakan 15 hari per tahun di §2.6 rencana. Rata-rata 2010–2025 ternyata 16, jadi perkiraan jumlah trade di sana tidak perlu diubah.

Sesudah 30 hari pemanasan tiap tahap dikeluarkan, yang dilewati adalah 237 dari 2.070 hari di penemuan, 42 dari 401 di validasi, dan 34 dari 381 di holdout. Angka ini keluar dari `python -m xauusd.riset_h1.kalender`. Sebelum empat hari di butir 2 di bawah ditambahkan, penemuan 233; validasi dan holdout tidak berubah.

- **Acara mendadak yang tidak dilewati: 0.** Tidak ada sumber yang membuktikan sebuah acara baru diumumkan di hari yang sama.
- **Acara yang bertabrakan tetapi waktu pengumumannya tidak jelas: 152,** termasuk tahun yang tidak dipakai. Isinya semua acara Ketua Fed dan pernyataan FOMC di luar jadwal pada Maret 2020. Sesuai rencana, semuanya dianggap sudah diumumkan, jadi harinya dilewati.

## Sumber

Kecuali empat hari di butir 2 di bawah, semua isi kalender berasal dari 642 berkas resmi. Berkas itu tercatat di [`SUMBER.json`](SUMBER.json) dengan URL, waktu unduh (UTC), ukuran dan SHA-256. Berkas mentahnya (52 MB) tidak di-commit.

| Isi | Sumber | Cara membacanya |
|---|---|---|
| CPI, NFP, PPI | bls.gov | Jadwal per tahun, dicocokkan dengan daftar rilis yang benar-benar terbit. Tidak ada selisih. |
| Retail Sales | census.gov | Tabel tanggal rilis resmi, pukul 08.30 |
| PCE | bea.gov | Jam di setiap siaran pers. Sebelas rilis terbit pukul 10.00. |
| FOMC | federalreserve.gov | 2010–2015 dari notulen rapat, sesudahnya dari siaran pers |
| Pidato dan kesaksian Ketua Fed | federalreserve.gov | Sampai 3 Mar 2017 dari sampul naskah ("For release on delivery"), sesudahnya dari kalender Fed |
| Libur bank Inggris | gov.uk, legislation.gov.uk, thegazette.co.uk | 2021 ke atas dari daftar gov.uk. Sebelumnya dari undang-undang tahun 1971 dan proklamasi. |
| Libur dan tutup lebih awal bursa AS | Rilis NYSE di ir.theice.com, pengumuman NYSE Liffe U.S. di ice.com | 2014 ke atas dari NYSE, 2010–2013 dari NYSE Liffe U.S. |

## Yang perlu diketahui reviewer

1. **Sumber libur bursa AS bukan CME.** Rencana menulis "bursa AS (CME)", tetapi situs CME menolak unduhan otomatis. Yang dipakai adalah NYSE dan NYSE Liffe U.S., bursa berjangka AS yang juga memperdagangkan emas. Label di kode diganti dari `CME_…` menjadi `BURSA_AS_…`. Jadwal CME bisa sedikit berbeda. **Disetujui owner 25 Des 2026**, dan ditegaskan lagi 26 Des 2026: NYSE dan NYSE Liffe U.S. diterima menggantikan CME ([persetujuan tertulis](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078551353)).
2. **Empat hari bursa AS bukan dari berkas resmi:** 3 Jul 2012 (tutup lebih awal), 29 dan 30 Okt 2012 (badai Sandy), dan 5 Des 2018 (hari berkabung). Sumber resmi yang bisa dibuka tidak mencantumkannya; tanggalnya dari pengetahuan umum penyusun. Di berkas kalender, kolom `sumber`-nya diawali "bukan dari berkas resmi". **Owner memutuskan 26 Des 2026 untuk melewati keempatnya**, menggantikan keputusan 25 Des yang membiarkannya, karena rencana melewati libur dan tutup lebih awal bursa AS dan keempatnya benar-benar terjadi. Keputusan ini dibuat sebelum data harga dibuka. Semuanya ada di tahap penemuan.
3. **Hari Ketua Fed tanpa jam mulai: 36 hari dilewati,** semuanya sebelum 2018. Umumnya itu sidang hari kedua, atau acara yang naskah PDF-nya tidak tersedia. Jam di daftar JSON Fed tidak dipakai untuk mengisi, karena pada 2010–2012 beberapa di antaranya berbeda berjam-jam dari sampul naskah. "For release at 8:30" juga bukan jam mulai, melainkan jam naskahnya terbit.
4. **Acara Ketua Fed 2010 sampai awal 2017 bisa kurang lengkap.** Yang tercatat hanya acara yang punya naskah, jadi wawancara atau tanya jawab tanpa naskah bisa terlewat. Rencana sudah menyebut celah ini.
5. **Konferensi pers sesudah FOMC tidak dicatat sebagai pidato.** Jamnya 14.15 atau 14.30 New York, sesudah H1 menutup posisi.
6. **Yang sengaja tidak dimasukkan:** pernyataan tertulis Bernanke 20 Apr 2011 (tidak ada acaranya), sidang konfirmasi Yellen 14 Nov 2013 (saat itu masih Wakil Ketua), pengumuman FOMC 9 Mei 2010 (Minggu) dan 11 Okt 2019 (Jumat), serta pembaruan data PCE 23 Des 2025 (bukan rilis bulanan, dan terbit pukul 08.30).
7. **Good Friday dan Natal sebelum 2021** tidak berlabel libur Inggris, karena undang-undangnya memang tidak menyebutnya. Harinya tetap dilewati: Good Friday jatuh di hari Jumat, dan Natal adalah libur bursa AS.
8. **Salah tulis di sumber:** halaman PCE Maret 2018 menulis "Thursday, April 30, 2018", padahal hari itu Senin. Tanggalnya yang dipakai. Daftar kesaksian Fed menulis "Chiarman Ben S. Bernanke" untuk 21 Jul 2011, sehingga sidang Senat pukul 10.00 itu sempat terlewat. Review menemukannya, dan harinya sekarang dilewati. Semua naskah 2010–2026 di daftar Fed sudah diperiksa: tidak ada salah ketik jabatan lain, dan yang berikutnya menghentikan penyusunan.
9. **Satu pidato tidak ada di daftar JSON Fed:** Yellen, 19 Des 2016 pukul 13.30 New York. Pidato itu diambil dari arsip tahunan Fed. Jamnya sesudah H1 menutup posisi, jadi jumlah hari yang dilewati tidak berubah. Arsip pidato dan kesaksian 2010–2026 sudah dicocokkan dengan JSON; tidak ada naskah Ketua lain yang hilang.

## Memeriksa ulang

```bash
cd reports/riset_strategi_baru_20261225/kalender_u3
python susun_kalender.py ambil <folder>   # unduh, lalu catat waktu dan SHA-256 baru di SUMBER.json
python susun_kalender.py susun <folder>   # tulis ulang berkas kalender
```

Halaman BLS dan rilis ICE (bertanda `manual`) harus disimpan lewat browser. Unduhan pertama dilayani, tetapi unduhan ulang kedua situs itu ditolak sebagai pengunduh otomatis, dan penolakan itu tidak diakali. SHA-256 halaman web bisa berubah walaupun isinya sama. Yang harus sama adalah `kalender_2010_2026.json` yang dihasilkan.

Empat hari di butir 2 ditambahkan pada 26 Des dengan fungsi yang sama di `susun_kalender.py`, langsung ke berkas kalender yang sudah ada. Entri lain tidak berubah. Sesudahnya, sesi penyusun kalender menyusun ulang semuanya dari berkas mentah dengan skrip di `354214e`, dan SHA-256-nya sama: `5d44321a45dc53cff6b6c8232e62b10081ec28b7a99255fb652c469beb41bb18`.
