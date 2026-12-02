# Phase 02B-ALT2 · Akuisisi pilot

| Kandidat | File pasar yang selesai diparse | Byte file tersebut | Hasil |
|---|---:|---:|---|
| A | 16 | 32.694.474 | Bid/ask M1 untuk tujuh bulan pilot dan Oktober 2026 sebagai probe freshness tambahan. November 2026 tetap MISSING. |
| B | 1 | 1.973.929 | JSON gzip M5 2023 publik, 70.629 record fisik dengan dua sisi OHLC. |
| C | 1 | 48.425.825 | Arsip publisher berisi enam CSV. ZIP ini unit distribusi terkecil yang memuat M1 yang ditemukan. |
| D | 0 | 0 | GET legacy menghasilkan 429, kemudian 503 pada probe berikutnya. GET candle dan tick untuk endpoint versi 1.51.1 memberi 202, nol byte, header `x-amzn-waf-action: challenge`. |

Empat GET awal URL katalog M1 tahunan B, tanpa autentikasi atau manipulasi akses, menghasilkan HTTP 200 dan 25.476.669 byte. Setelah ketentuan akun teridentifikasi, file ditempatkan di karantina privat dan parsing penuh dihentikan. Pemeriksaan awal hanya mengonfirmasi gzip/awalan JSON. URL itu dikecualikan dari downloader reproduksi. Tidak ada percobaan melewati challenge D.

Ledger mencatat 108.571.097 byte termasuk respons gagal yang terukur dan payload B yang dikarantina, sekitar 103,54 MiB. Akuisisi file pasar berjalan serial dalam setiap kelompok, dengan paling banyak tiga transfer berjalan bersamaan dan biaya USD 0. Direktori privat berada di luar checkout dengan mode 0700. Tidak ada raw payload di branch atau paket CI. Tarif, wall time per respons, ukuran, tipe konten dan alasan kegagalan ada di CSV. SHA-256 melekat ke snapshot yang diaudit. [Benchmark unduhan](phase_02b_alt2/download_benchmark.csv) · [Manifest](phase_02b_alt2/raw_checksums.json)
