# Phase 02B-SQ · Kualifikasi kalender historis HistData

**Verdict · NOT VERIFIED.** Pada 2 Desember 2026 UTC, dokumentasi yang diperiksa mendukung konversi timestamp feed dengan UTC−05:00 tetap. Denominator menit aktif historis XAUUSD pada 2020–2026 masih belum diketahui. [Spesifikasi HistData](https://www.histdata.com/f-a-q/data-files-detailed-specification/)

| Komponen kalender | HistData XAUUSD | Dasar |
|---|---|---|
| Pembukaan mingguan | UNKNOWN | Jadwal quote dan batas periode berlakunya belum ditemukan. |
| Penutupan mingguan | UNKNOWN | Jam tutup/XAUUSD dan perubahannya per tahun belum diketahui. |
| Daily maintenance break | UNKNOWN | FAQ menyebut jeda umum sebagai kemungkinan penyebab gap. Identitas interval XAUUSD belum tersedia. |
| DST AS | UNKNOWN | UTC−05:00 tetap terverifikasi sebagai aturan representasi waktu file. Pergeseran sesi perdagangan di sekitar perubahan DST belum terverifikasi. |
| Public holidays | UNKNOWN | Belum tersedia kalender historis yang dapat diatribusikan ke feed. |
| Christmas dan New Year | UNKNOWN | Belum tersedia pengecualian per tanggal/tahun. Pilot Desember 2022 hanya mengukur observasi. |
| Thanksgiving | UNKNOWN | Tidak ada pemberitahuan jadwal HistData yang dapat dikaitkan ke periode pilot November. |
| Early market close | UNKNOWN | Belum tersedia daftar early close per feed dan tahun. |
| Interupsi luar biasa | UNKNOWN | Belum ada insiden dengan interval dan keterangan feed yang dapat dibuktikan. |
| Kalender metals Dukascopy dan jam akun XM | REFERENCE ONLY | Atribusi terbatas pada provider/broker masing-masing. [Dukascopy trading sessions](https://wiki.dukascopy.com/en/manuals/jforex4-desktop/trading-sessions/) · [XM Metals](https://www.xm.com/precious-metals) |

Laporan gap HistData mendokumentasikan selang antar-observasi. FAQ menyatakan bahwa jeda pasar dapat menjelaskan sebagian gap. Setup kandidat memakai kalender kosong, sehingga seluruh menit pilot berstatus belum terverifikasi. Selang minimal lima menit ditandai untuk investigasi. Penjelasan yang mungkin mencakup sesi reguler, holiday/early close, publikasi parsial atau kehilangan quote. Tidak ada bukti kesetaraan kalender HistData dengan Dukascopy, XM, OANDA, atau kalender futures CME. [HistData FAQ](https://www.histdata.com/f-a-q/)

Lima laporan status melalui form resmi berhasil diambil dengan HTTP 200. Laporan M1 2022 (18.522 bytes), M1 November 2026 (661 bytes), dan tick November 2026 (660 bytes) memberikan waktu jeda tanpa label market state. M1 tahunan 2021 dan 2023 juga tidak memberikan atribusi market state. Contoh kedua laporan November mencatat jeda sekitar satu jam dari 21:59:59 ke 23:00:00 UTC pada 2 November 2026. Ini adalah pola observasi yang dapat dipakai untuk menguji hipotesis maintenance. [Riwayat dan checksum probe](PHASE_02B_HISTDATA_INVENTORY.json)

## Temuan investigasi berdasarkan quote

| Interval absen pada M1 UTC | Menit | Pertanyaan untuk verifikasi |
|---|---:|---|
| 6 Maret 2020 22:00 – 8 Maret 2020 22:01 | 2.881 | Batas minggu di sekitar DST musim semi. Pada minggu berikutnya gap mulai Jumat 21:00 UTC dan berakhir Minggu 22:00 UTC. Pola berubah lagi pada minggu terakhir pilot. |
| 25 November 2021 17:59–23:18 | 319 | Uji jadwal Thanksgiving. Gap berikutnya mulai Jumat 26 November 18:44 UTC dan berakhir Minggu 23:00 UTC. |
| 23 Desember 2022 21:59 – 26 Desember 2022 23:00 | 4.381 | Uji pengecualian Christmas. Akhir tahun juga menghasilkan interval tanpa bar hingga cutoff pilot, sehingga perlu jadwal tertanggal. |
| 7 Maret 2023 19:00 – 8 Maret 2023 00:00 | 300 | Periksa jeda berulang lintas hari kerja dan kemungkinan pergeseran sesi, feed, atau kehilangan publikasi. |
| 1 November 2024 21:00 – 3 November 2024 23:00 | 3.000 | Uji perubahan DST musim gugur. Pada minggu berikutnya gap mulai Jumat 22:00 UTC dan berakhir Minggu 23:00 UTC. |
| 29 November 2024 19:44 – 1 Desember 2024 00:00 | 1.696 | Uji early close setelah Thanksgiving. Interval terpotong oleh cutoff pilot. |
| 13 November 2026 21:59 – 1 Desember 2026 00:00 | 24.601 | Eskalasi kesegaran publikasi. ZIP terbaru yang diambil berakhir pada 13 November. |

Rentang memakai start inklusif dan end eksklusif. Semua baris berstatus UNKNOWN dan perlu atribusi feed untuk menyimpulkan closure, outage, atau expected active minutes. [Gap analysis](PHASE_02B_HISTDATA_GAP_ANALYSIS.json)

## Bukti yang dapat menutup QA-02B-02

- Minta jadwal weekday, jam minggu buka/tutup, maintenance, DST, holiday/early-close dan log insiden untuk XAUUSD pada seluruh interval target. Minta zona waktu, semantics interval, tanggal efektif perubahan, identitas feed, dan konfirmasi apakah dokumen berlaku untuk kedua produk Generic ASCII. [HistData Support](https://www.histdata.com/support/)
- Jika dokumentasi HistData tidak tersedia, gunakan jadwal historis hulu hanya setelah hubungan sumber, produk, periode, dan pengecualian XAUUSD dapat diatribusikan dan dibuktikan. Pemberitahuan operasional terarsip atau log insiden yang dapat dirujuk dapat memverifikasi interval tertentu. Klasifikasikan interval sisanya UNKNOWN.
- Impor hanya interval UTC yang punya bukti, non-overlap, dengan scope `histdata` dan `XAUUSD`, lalu versikan kalender dan ulangi coverage serta preflight. Bandingkan pola quote pada hari DST, holiday dan jadwal normal sebagai investigasi. Kalender empiris saja tidak cukup untuk menentukan menit aktif terverifikasi. [Runbook](../docs/DATA_PIPELINE_RUNBOOK.md)
