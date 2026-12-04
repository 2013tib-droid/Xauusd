# Kualifikasi sumber data historis XAUUSD

Tanggal pemeriksaan 2026-12-01 UTC. Cutoff permintaan adalah 2026-12-01
00:00 UTC, akhir hari UTC terakhir yang telah selesai saat preflight.
Tanggal batas sumber di bawah mengacu pada bukti yang diperoleh dalam sesi ini.

| Properti | Dukascopy · primer | HistData · pembanding | MT5/XM · broker | OANDA · opsional |
|---|---|---|---|---|
| Instrumen | XAU/USD pada JForex, kandidat kode BI5 XAUUSD | XAU/USD, `XAUUSD` terkonfirmasi pada ZIP dan formulir | XM memasarkan Gold. Simbol, sufiks dan server belum dikonfirmasi pada terminal | `XAU_USD` kandidat. Daftar instrumen akun belum diperoleh |
| Tick, M1, sisi harga | Export resmi menyebut tick hingga candle; JForex mendukung bid/ask. Tidak ada tick valid yang diperoleh | Tick Generic ASCII memiliki bid/ask berpasangan. M1 Generic ASCII adalah bid-only. Kedua format diperoleh | `copy_ticks_range` mendukung bid/ask. `copy_rates_range` menyediakan M1 jika tersedia pada terminal. Candle basis dan riwayat XM belum terbukti | API mendokumentasikan candle M1 bid, ask, midpoint. Pricing stream live tersampel dan tidak membuktikan akses riwayat tick |
| Presisi dan skala | Dokumen BI5 memperlihatkan record 20 byte, big-endian, LZMA dan offset ms. Skala XAUUSD tidak disahkan oleh contoh yang dikomentari. Perlu pencocokan timestamp dan harga aktual dengan export resmi | Desimal harga tekstual dalam USD/oz. Tidak ada pembagi integer. Tick melaporkan ms, M1 open menit. Placeholder volume 0 dipetakan ke null | Gunakan `symbol_info` untuk digits/point dan verifikasi bid/ask aktual. Tick millisecond dan snapshot rate perlu audit broker | Harga string desimal. Presisi `displayPrecision` dan `pipLocation` dari metadata akun belum dibaca |
| Clock | JForex dapat mengekspor GMT. Offset BI5 relatif terhadap awal partisi. Layout hourly memakai kandidat bulan 0-based, belum dicocokkan terhadap data XAUUSD | Fixed EST UTC−05:00 tanpa DST, dibuktikan spec provider dan replay. Label M1 adalah waktu bar mulai | Docs Python menyebut UTC. Epoch dan CSV server clock XM harus dibandingkan dengan referensi UTC historis dan perubahan DST sebelum impor | Bar timestamps mengikuti awal interval, menggunakan RFC3339 UTC atau Unix sesuai header, M1 minute aligned |
| Jadwal | Dokumentasi sekarang menyebut 18:00–17:00 America/New_York untuk XAU. Jadwal libur, early close dan aturan historis belum diverifikasi | Status/gap per file tersedia melalui UI. Tidak ditemukan jadwal aktif historis lengkap untuk menentukan closure atau missing M1 | Jam terkait akun, simbol dan broker. Jadwal historis, maintenance dan DST belum diverifikasi | Jam instrumen dan divisi account-specific; jadwal historis belum diverifikasi |
| Akses dan biaya | Widget CSV gratis. JForex bergantung akses platform. Jalur S3 resmi Requester Pays memerlukan AWS dan berbiaya. HTTP BI5 hourly belum menjadi jalur stabil atau disahkan | Form unduh web gratis tanpa akun pada pilot. Opsi FTP/SFTP dan otomatisasi berbayar tersedia dan tidak digunakan | Terminal yang cocok dan login broker biasanya diperlukan. Biaya riwayat XM tidak terverifikasi | Akun v20 dan bearer token diperlukan. Practice account ditawarkan gratis, ketentuan produk bergantung divisi |
| Rate limit | Tidak terverifikasi untuk endpoint hourly. Setelan pipeline bukan batas provider | Tidak ada kuota HTTP resmi yang ditemukan. Pipeline memakai satu request per detik secara default | Batas terminal, broker dan riwayat tersimpan belum diukur | Panduan REST menyebut 120 request/detik, batas koneksi dan praktik reuse. Endpoint candle menyebut maksimum 5.000 candle per permintaan |
| Hak penggunaan | Ketentuan situs membatasi otomasi tanpa izin tertulis. Akses gratis atau dokumentasi kode tidak menetapkan hak redistribusi | FAQ mengizinkan unduh untuk penggunaan pengguna, tanpa grant redistribusi yang ditemukan. Arsip tetap privat | Ketentuan broker dan divisi berlaku. Hak redistribusi belum diverifikasi | Ketentuan akun dan hak penggunaan data perlu verifikasi. Hak redistribusi belum diverifikasi |
| Bukti unduh | Dua HTTP 503 dari endpoint hourly. Widget resmi HTTP 200, iframe menampilkan `Widget is temporary unavailable` sebelum dan sesudah reload. Tanggal data awal/akhir dan missing periods belum diketahui | Empat pilot M1 dan satu ZIP tick dianalisis. Metadata batas arsip dan daftar gap berada dalam laporan. Interval tanpa quote dengan kalender unknown tidak membuktikan outage | Tidak tersedia terminal XM terautentikasi, sehingga identifier aktual, cakupan awal/akhir dan missing periods belum diuji | GET practice tanpa token memberi HTTP 401. Cakupan awal/akhir dan missing periods belum diuji |

## Keputusan

Kualifikasi **Dukascopy belum lulus**. Gunakan ekspor resmi JForex/GMT untuk
sampel kecil dari setiap minggu pilot dan cocokkan quote dengan BI5 yang
didapat melalui kanal berizin. Konfirmasi pembagi XAUUSD, layout dan timestamp
offset untuk masing-masing kanal. S3 Requester Pays memerlukan persetujuan
biaya terpisah dan pengecekan prefix instrumen. Jalur hourly raw tetap
dinonaktifkan dalam konfigurasi default. Endpoint tersebut tidak memiliki
jaminan stabilitas yang ditemukan, sehingga status 503 tidak menetapkan
ketersediaan arsip atau jadwal pasar.

Pertahankan HistData untuk validasi independen. Jika jalur primer tetap tidak
tersedia, evaluasi HistData sebagai perubahan policy yang eksplisit setelah
menuntaskan audit jadwal, akses dan gap. XM berguna untuk verifikasi broker
target bila terminal dan referensi clock tersedia. OANDA merupakan pembanding
candle opsional setelah akses akun tersedia.

Dokumentasi sumber:

- [Dukascopy export](https://www.dukascopy.com/api/data/get/historical-data-export), [BI5 dan Requester Pays](https://wiki.dukascopy.com/en/development/data-export/), [JForex tick history](https://wiki.dukascopy.com/en/development/strategy-api/historical-data/history-ticks/), [sesi metals](https://wiki.dukascopy.com/en/manuals/jforex4-desktop/trading-sessions/), [ketentuan situs](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/).
- [HistData unduh](https://www.histdata.com/download-free-forex-historical-data/), [spesifikasi ASCII](https://www.histdata.com/f-a-q/data-files-detailed-specification/), [FAQ](https://www.histdata.com/?area=faq), [FTP/SFTP](https://www.histdata.com/download-by-ftp/).
- [MT5 tick](https://www.mql5.com/en/docs/python_metatrader5/mt5copyticksrange_py), [MT5 rate](https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesrange_py), [metadata simbol MT5](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolinfo_py), [XM Gold](https://www.xm.com/precious-metals).
- [OANDA instrument](https://developer.oanda.com/rest-live-v20/instrument-ep/), [pricing](https://developer.oanda.com/rest-live-v20/pricing-ep/), [limits](https://developer.oanda.com/rest-live-v20/development-guide/), [akun/practice](https://developer.oanda.com/rest-live-v20/introduction/).

Lihat [hasil kualifikasi aktual](../reports/PHASE_02B_SOURCE_QUALIFICATION_REPORT.md).
