# Phase 02B · Batasan

- **Primer Dukascopy belum qualified.** Widget resmi tidak dapat dipakai di
  sesi ini. HTTP BI5 503 pada dua sampel. Skala XAUUSD dan layout hourly belum
  dicocokkan dengan quote asli. Dukascopy tetap primer. S3 Requester Pays
  memiliki biaya dan belum dipakai.
- **Kalender 2020–2026 belum terverifikasi.** Interval yang belum memiliki bukti
  berbeda maknanya dari outage. Pilot HistData mengukur observasi, bukan
  kelengkapan jadwal. Monthly 0,5% belum dapat dinilai untuk interval unknown.
- **Full history tertahan.** Kapasitas lokal sekitar 7,9 GiB pada saat
  preflight. Footprint, throughput dan runtime skala multi-tahun belum diukur.
  Pemrosesan tick memakai memori satu hari UTC dan median eksak. HistData M1
  yearly dan monthly memakai run terpisah.
- **Cross-provider nyata belum dijalankan.** Aligned comparator DuckDB
  diuji pada fixture. MT5/XM menunggu terminal dan bukti clock broker.
  OANDA menunggu token dan verifikasi instrumen. Import CSV MT5 hanya
  menggunakan bentuk input yang dinyatakan runbook.
- **Kelengkapan quote dalam setiap menit tidak diketahui dari satu file.**
  Trigger statistik tidak menghapus outlier. MAD harian, distribusi spread
  close M1 dan stale/gap tick adalah diagnostik retrospektif; batas UTC
  bisa memisah rangkaian stale close antarhari. Volume size broker nullable.
- **Praktik penyimpanan.** Transfer terputus diulang per partisi. File Parquet
  hanya dinyatakan reproduktif secara logis. Pipeline membutuhkan local
  filesystem dengan atomic rename/link dan flock. S3-compatible deployment
  serta hak redistribusi belum diuji. Evidence publik berisi metadata dan
  checksum tanpa bar atau tick mentah.
- **Paritas dengan batasan Phase 02A.** Loader menerima CSV UTC, sedangkan
  model fill tetap memakai spread konstan. Ekspor accepted pilot memerlukan
  kalender yang terverifikasi.
