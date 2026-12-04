# Arsitektur data historis XAUUSD

Raw → Normalized → Validated → Aggregated → Exported. Setiap operasi memakai satu
provider, satu instrumen dan cutoff UTC eksklusif. Dukascopy adalah kandidat primer.
HistData tetap pembanding independen. Data broker dipisah berdasarkan identitas feed.

Raw blobs dipartisi menurut provider/instrumen dan tahun/bulan/hari atau periode
arsip. Manifest raw menyimpan URL, status dan SHA-256. Bucket AWS Requester Pays
bukan default. Arsip lokal dapat diimpor dan diputar ulang.

Normalized, validated dan processed memakai Parquet/ZSTD. Parquet statistik
kualitas dan CSV kompatibilitas berada di direktori data privat. Dataset
mempunyai manifest JSON berisi hash config, kalender, kode pipeline dan daftar
partisi raw. Pemrosesan berbasis hari UTC agar agregasi H4 dan median spread
eksak dapat menggunakan tick dalam memori secara terbatas. Untuk run panjang,
partisi harian berada di dalam direktori provider, instrumen, timeframe, tahun
dan bulan.

Kalender berupa interval UTC yang disertai bukti. Interval yang belum memiliki
bukti berstatus unknown. Absennya file atau quote tidak mengubah jadwal.
Validasi struktural terjadi sebelum agregasi dan rekaman invalid dikarantina.
Deteksi statistik bersifat retrospektif dan dilaporkan di luar field candle.
Harga tetap disimpan saat hanya terindikasi anomali statistik.

Tidak ada perubahan loader atau engine. CLI masuk lewat `__main__.py`,
modul `storage.py` menyatukan Parquet dan provenance, dan `report.py` menyatukan
diagnostik serta format laporan. Workflow offline memakai fixture rekayasa
kecil. Pilot asli diputar ulang secara privat dengan checksum yang dipublikasikan.
