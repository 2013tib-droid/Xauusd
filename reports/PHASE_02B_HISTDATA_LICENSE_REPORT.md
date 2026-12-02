# Phase 02B-SQ · Provenance dan hak penggunaan HistData

**Verdict hak penggunaan · UNRESOLVED.** Pemeriksaan dilakukan pada 2 Desember 2026 UTC. Evaluasi ini menggunakan form unduh publik HistData untuk pilot dan menyimpan ZIP secara privat. Klarifikasi tertulis dari HistData diperlukan sebelum penggunaan operasional dan penyimpanan jangka panjang.

## Fakta terverifikasi

| Pokok | Bukti resmi |
|---|---|
| Distribusi dan simbol | HistData mencantumkan XAU/USD dan memakai kode arsip `XAUUSD`. HistData menyediakan Generic ASCII M1 dan tick dalam ZIP. FAQ menjelaskan bahwa data dibagikan untuk membantu pengguna menguji sistem trading. [FAQ](https://www.histdata.com/f-a-q/) · [About Us](https://www.histdata.com/about-us/) · [Unduh](https://www.histdata.com/download-free-forex-data/) |
| Clock | Waktu file adalah EST tetap tanpa penyesuaian DST. Normalisasi menambahkan lima jam ke UTC. Generic ASCII M1 memakai presisi menit dengan detik `00`. Generic ASCII tick mencatat waktu hingga milidetik. [Spesifikasi](https://www.histdata.com/f-a-q/data-files-detailed-specification/) |
| Basis harga | M1 adalah bid OHLC, dengan pemisah titik koma. Tick Generic ASCII memakai koma dan memuat bid serta ask pada baris yang sama. HistData menyatakan volume broker dikeluarkan. Contoh format memakai placeholder 0. Pipeline memperlakukan volume sebagai tidak tersedia. [FAQ](https://www.histdata.com/f-a-q/) · [Spesifikasi](https://www.histdata.com/f-a-q/data-files-detailed-specification/) |
| Kanal dan pembatasan akses | Unduh web gratis melalui form per arsip. FTP/SFTP memerlukan akun dan biaya akses. Google Drive menawarkan pembaruan berbayar. Halaman tersebut menyebut perubahan data dan pembaruan berkala. Pilot memakai form yang ditampilkan situs dengan jeda minimal dua detik antarpanggilan HistData pada tiap rangkaian. [Unduh](https://www.histdata.com/download-free-forex-data/) · [FTP/SFTP](https://www.histdata.com/download-by-ftp/) · [Automatic Updates](https://www.histdata.com/automatic-updates-forex-historical-data/) |
| Jaminan kualitas | HistData menyatakan tidak memberi garansi atau sertifikasi dan menyediakan laporan gap per file. [FAQ](https://www.histdata.com/f-a-q/) |
| Ketersediaan yang diiklankan | Katalog XAUUSD mencantumkan 2009 hingga November 2026 pada saat pemeriksaan. Periode yang tersedia secara aktual dibatasi oleh bukti di laporan coverage. [M1](https://www.histdata.com/download-free-forex-data/?/ascii/1-minute-bar-quotes/xauusd) · [Tick](https://www.histdata.com/download-free-forex-data/?/ascii/tick-data-quotes/xauusd) |

## Inferensi yang masuk akal

- Kode XAU/USD dan skala harga desimal konsisten dengan kuotasi emas dalam USD per troy ounce. Dokumen HistData yang diperiksa tidak mendefinisikan unit kontrak, venue, atau klasifikasi spot/CFD untuk XAUUSD secara eksplisit. [FAQ](https://www.histdata.com/f-a-q/)
- Penyebutan backtesting dan form unduh bebas akun mendukung interpretasi bahwa evaluasi lokal dan uji historis adalah kegunaan yang dimaksud. Klausul eksplisit tentang hak menyimpan salinan immutable, pengembangan signal, dan penggunaan komersial belum ditemukan. [FAQ](https://www.histdata.com/f-a-q/) · [Unduh](https://www.histdata.com/download-free-forex-data/)
- Arsip berjalan dapat berubah. Layanan pembaruan dan pengumuman update memberikan bukti adanya perubahan. Kebijakan revisi formal, stabilitas tahun lampau, dan retensi versi sebelumnya masih belum jelas. [Automatic Updates](https://www.histdata.com/automatic-updates-forex-historical-data/) · [Pengumuman update](https://www.histdata.com/2022/11/28/3rd-data-update-for-november-2022/)

## Informasi yang belum diketahui

- Asal quote, broker/venue/liquidity providers, metode pengumpulan, market clock hulu, identitas dan periode perubahan feed, pembentukan dan penyaringan M1, hubungan metodologi antara publikasi M1 dan tick, serta definisi kontrak/unit.
- Izin unduh terotomasi atau bulk, kuota/respons rate limit yang resmi, SLA publikasi, kebijakan koreksi, id versi arsip dan checksum terbitan provider. `robots.txt` dibaca sebagai kebijakan perayapan. Scope izin otomasi dataset tetap perlu konfirmasi. [Robots](https://www.histdata.com/robots.txt)
- Hak kontraktual atas private research, retensi ZIP/Parquet, penggunaan internal untuk pengembangan dan distribusi signal, penggunaan komersial, redistribusi raw/derived data, dan berbagi data atau contoh dengan pihak QA eksternal. HistData juga menawarkan jasa transformasi untuk perusahaan. Ketentuan jasa tersebut tidak menyediakan grant untuk QuantLab pada kanal unduh publik. [Data Transformation](https://www.histdata.com/data-transformation-services/)

Minta konfirmasi tertulis mengenai use case tersebut, entitas dan kewenangan pemberi lisensi, format keluaran yang aman dibagikan, serta kuota dan jalur unduh yang disetujui. Minta identitas feed dan kebijakan revisi bersamaan agar jawaban dapat dikaitkan ke arsip. Draft ini mendokumentasikan pertanyaan untuk provider. [HistData Support](https://www.histdata.com/support/)
