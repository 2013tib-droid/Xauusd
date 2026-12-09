# Menyiapkan data XAUUSD M5/M15

Backtester ini membaca CSV. Ia **tidak** mengunduh data sendiri — dan itu disengaja:
data gold yang gratis dari internet sering berbeda jauh dari feed broker tempat kamu
benar-benar trading (jam server beda, spread beda, bahkan harga beda beberapa dollar).
Backtest yang jujur harus memakai data dari broker yang akan kamu pakai.

## Cara 1 — Export dari MetaTrader 5 (paling disarankan)

1. Buka MT5 → menu **View → Symbols** (atau `Ctrl+U`).
2. Cari `XAUUSD` di daftar, pilih tab **Bars**.
3. Isi **Request**: periode `M15` atau `M5`, rentang tanggal sepanjang mungkin (minimal 2 tahun).
4. Klik **Request** → **Export Bars** → simpan sebagai CSV di folder `data/`.

Hasilnya berupa file tab-separated dengan kolom seperti ini:

```
<DATE>	<TIME>	<OPEN>	<HIGH>	<LOW>	<CLOSE>	<TICKVOL>	<VOL>	<SPREAD>
2026.01.02	00:00:00	4012.35	4014.80	4011.90	4013.55	842	0	21
```

Loader sudah mengenali format ini apa adanya — tidak perlu diedit.

### Konvensi feed dan timeframe

Gunakan data bid OHLC dengan stempel waktu pembukaan candle. Engine membuat
ask OHLC dengan menambahkan spread tetap ke setiap harga bid. Entry BUY memakai
ask dan exit BUY memakai bid. Entry SELL memakai bid dan exit SELL memakai ask.
Level SL dan TP dari sinyal dipakai sebagai harga order pada quote exit yang
sesuai. Invalidasi dan indikator tetap membaca feed bid.

Pilih timeframe CSV di dashboard atau dengan `--timeframe 5` atau `--timeframe 15`
di CLI. Annualization mengasumsikan 24 jam × 252 hari per tahun dan memakai
timeframe terpilih. Parameter strategi, durasi berbasis hitungan candle, dan
briefing mempertahankan konfigurasi M15 yang ada. Untuk M5, durasi 12 candle
berarti 60 menit.

## ⚠️ Zona waktu server: kesalahan paling mahal di sini

Kolom `<TIME>` memakai **jam server broker**, bukan UTC dan bukan WIB. Kebanyakan
broker forex memakai UTC+2 (musim dingin) / UTC+3 (musim panas).

Kalau kamu salah mengisi zona waktu, **seluruh filter sesi jadi ngawur** — engine akan
mengira sesi London padahal itu sesi Asia, dan hasil backtest-nya tidak berarti apa-apa.

Cara memastikan: di MT5 buka **Market Watch → Tick Chart**, bandingkan jam yang
tertera dengan jam WIB di HP-mu, lalu hitung selisihnya.

| Zona server | Isi `--source-tz` dengan |
|---|---|
| UTC+2 | `Etc/GMT-2` |
| UTC+3 (paling umum) | `Etc/GMT-3` |
| UTC / GMT | `UTC` |
| UTC+2 musim dingin, UTC+3 musim panas (ikut DST) | `Europe/Athens` |

Banyak broker (termasuk yang memakai GMT+2/GMT+3) **ikut DST**. Kalau begitu, offset tetap seperti
`Etc/GMT-3` akan menggeser data musim dingin 1 jam. Cara tahu: cek selisih jam sekarang
(Desember) — selisih 5 jam ke WIB berarti server sedang UTC+2; kalau brokermu juga menyebut
UTC+3 untuk musim panas, pakai `Europe/Athens`. Catatan: Athens pindah DST di tanggal Eropa,
broker sering di tanggal AS, jadi beberapa minggu per tahun masih bisa meleset 1 jam.
Backtester web hanya menerima offset tetap; untuk data ber-DST, CLI yang lebih akurat.

> Perhatikan tandanya terbalik: `Etc/GMT-3` berarti **UTC+3**. Ini konvensi POSIX,
> bukan salah ketik.

Verifikasi setelah export — satu perintah:

```bash
python3 -m xauusd.cekdata --data data/XAUUSD_M15.csv
```

Tanpa `--source-tz`, skrip ini membandingkan `Europe/Athens`, `Etc/GMT-2`, `Etc/GMT-3`,
dan `UTC`, lalu memilih yang cocok. Acuannya jadwal pasar emas yang mengikuti CME:
jeda harian 17:00–18:00 jam New York, tutup Jumat 17:00, buka Minggu 18:00, sepanjang
tahun. Kalau zona benar, celah-celah itu jatuh di jam New York yang sama di musim panas
dan musim dingin. Offset tetap pada server yang ikut DST akan meleset 1 jam di salah satu
musim, dan itu langsung terlihat. Sebagai cek kedua, jam paling ramai (range rata-rata
per jam) harus jatuh di 08:00–10:59 New York: rilis data AS 08:30, pembukaan saham 09:30,
rilis 10:00. Dulu cek keduanya "sesi Asia paling sepi", tapi sejak 2025 Asia sering lebih
ramai dari London sehingga cek itu menolak zona yang benar.

Selain zona waktu, skrip ini memeriksa:
- rentang tanggal: kurang dari 3 bulan berarti berhenti, kurang dari 12 bulan diberi catatan
- stempel ganda dan baris yang terbuang saat parsing
- celah: libur, riwayat bolong, lubang kecil
- bar dengan OHLC tidak konsisten
- lonjakan harga
- spread di kolom `<SPREAD>`

Exit code 1 (`JANGAN LANJUT`) berarti hasil backtest di atas data itu tidak bisa dipercaya.

Dengan `Europe/Athens`, wajar muncul catatan ±4 minggu per tahun yang bergeser 1 jam:
broker konvensi "NY close" pindah DST di tanggal AS, Athens di tanggal Eropa.

Untuk menguji alur ini tanpa data riil, `tests/mt5_palsu.py` membuat export MT5 tiruan
(UTF-16, jam server = New York + 7). Harganya acak dan hasil backtest-nya tidak berarti.

## Cara 2 — CSV dari sumber lain

Loader menerima pemisah koma/titik koma/tab dan mengenali nama kolom yang umum
(`Date`, `Time`, `Datetime`, `Gmt time`, `Open`, `High`, `Low`, `Close`, `Volume`).
Minimum yang dibutuhkan: satu kolom waktu + empat kolom OHLC.

Contoh yang valid:

```csv
Datetime,Open,High,Low,Close,Volume
2026-01-02 00:00:00,4012.35,4014.80,4011.90,4013.55,842
```

## Berapa banyak data yang dibutuhkan?

| Periode | Perkiraan bar M15 | Cukup untuk |
|---|---|---|
| 3 bulan | ~6.000 | uji jalan saja, sampel terlalu kecil untuk kesimpulan |
| 1 tahun | ~25.000 | evaluasi awal Strategi B (trend) |
| 2–3 tahun | ~50.000–75.000 | ambang 100+ trade untuk ketiga strategi |

Strategi A (breakout) dan C (SMC) sangat selektif — sekitar **1 setup per 1–2 minggu**.
Untuk mengumpulkan 100 trade dari keduanya, kamu butuh data **2–3 tahun**. Ini bukan
kelemahan backtester; memang setup berkualitas itu jarang.

Usahakan rentang datanya mencakup lebih dari satu regime pasar (tren naik, tren turun,
dan range). Strategi yang hanya diuji di satu regime akan mengejutkanmu saat regime-nya
berganti.

## Batasan yang harus kamu ketahui

Engine memakai bar OHLC, jadi ada hal-hal yang **tidak** bisa dimodelkan dengan jujur:

- **Urutan di dalam bar.** Kalau satu bar menyentuh SL dan TP sekaligus, engine
  menganggap SL yang kena. Ini pesimis, dan disengaja.
- **Slippage.** Tidak dimodelkan. Saat rilis berita, slippage gold bisa $1–5 —
  inilah salah satu alasan aturan blackout berita ada.
- **Spread mengambang.** Engine memakai spread tetap. Spread riil melebar tajam saat
  rollover dan saat rilis data. Untuk estimasi konservatif, pakai `--spread 0.40`.
- **Requote dan gap.** Gap akhir pekan muncul di data, tapi eksekusi di tengah gap
  tidak dimodelkan.

Artinya: **hasil live akan sedikit lebih buruk daripada backtest.** Kalau sebuah strategi
hanya menang tipis di backtest, di dunia nyata ia rugi.
