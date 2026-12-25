# Briefing pra-entry

Backtester (`xauusd.run`) menjawab *"strategi ini layak dipakai?"*.
Briefing (`xauusd.now`) menjawab pertanyaan yang berbeda: *"sekarang ada setup yang sah?"*

Ia **tidak** menaruh order, tidak terhubung ke broker, dan tidak menebak arah pasar.
Yang dilakukannya: mengumpulkan hal-hal yang seharusnya kamu cek manual sebelum entry —
bias H4/H1, level kunci, checklist tiga strategi, ukuran lot, window blackout, konteks
makro — lalu menaruhnya di satu halaman supaya tidak ada yang terlewat karena buru-buru.

## Cara pakai

```bash
python3 -m xauusd.now \
    --data data/XAUUSD_M15.csv --source-tz Etc/GMT-3 \
    --macro DXY=99.30:-0.25 --macro US10Y=4.12:1.8 --macro US20Y=4.61:1.4 \
    --news data/news.json --equity 1000 --out briefing.html --open
```

Akun utama owner (log v1.21, amandemen 01) adalah **USD 100 di akun cent/micro**.
Untuk akun itu tambahkan spesifikasi kontraknya:

```bash
python3 -m xauusd.now \
    --data data/XAUUSD_M15.csv --source-tz Etc/GMT-3 \
    --equity 100 --account-type cent \
    --contract-size 1 --min-lot 0.01 --lot-step 0.01 \
    --news data/news.json --out briefing.html
```

Angka `--contract-size/--min-lot/--lot-step` di atas hanya contoh — ambil dari
spesifikasi akun cent/micro broker (`tools/owner/export_mt5_symbol_spec.py`).

Lebih gampang: buka sesi Claude di repo ini dan ketik **`/brief`** — skill-nya akan
menanyakan yang perlu, mencarikan berita terkini, menjalankan perintah di atas, dan
menampilkan hasilnya.

## Argumen yang penting

| Argumen | Isi |
|---|---|
| `--data` | CSV M15 terbaru dari MT5. Export ulang tiap kali — lihat [DATA.md](DATA.md) |
| `--source-tz` | zona waktu server broker, mis. `Etc/GMT-3`. Salah isi = semua filter sesi meleset |
| `--macro` | boleh diulang. Format `SIMBOL=harga:perubahan_persen` |
| `--news` | berkas JSON kalender + judul berita (format di bawah) |
| `--equity`, `--risk` | untuk menghitung lot. Default $1.000 dan 1%. Equity selalu dalam **USD**, juga di akun cent |
| `--account-type` | preset kontrak: `standard` (default) atau `cent`. Lihat bagian *Spesifikasi kontrak* |
| `--contract-size` | oz per 1,00 lot, dinilai dalam USD. Menimpa preset |
| `--min-lot`, `--lot-step` | lot minimum dan kelipatan lot broker. Menimpa preset |
| `--commission` | komisi round-turn USD per 1,00 lot. Default $7 per 100 oz, diskalakan ke `--contract-size` |
| `--spread` | spread USD/oz. Default $0,25. Close M15 adalah harga bid, jadi entry BUY sebenarnya di ask: spread menentukan perkiraan entry, TP dan RR untuk BUY, dan ikut dianggarkan di risiko untuk kedua arah. Isi dari spread MT5 saat itu |
| `--undersized` | `skip` (default) atau `min`. `min` hanya menampilkan lot minimum yang dipaksakan — setup tetap dinyatakan **tidak terjangkau** |
| `--out`, `--json` | halaman HTML, dan opsional briefing mentah sebagai JSON |
| `--open` | langsung buka di browser |

## Spesifikasi kontrak dan keterjangkauan lot (§3.2)

Rumus lot bergantung pada berapa oz yang diwakili 1,00 lot. Di akun standar 1 lot =
100 oz; di akun cent 1 lot = 100 *cent*-oz, yang nilainya dalam USD setara 1 oz.
Briefing menghitung semuanya dalam USD:

| Preset `--account-type` | oz per lot (USD) | Lot min | Lot step | Komisi default / lot |
|---|---|---|---|---|
| `standard` | 100 | 0,01 | 0,01 | $7,00 |
| `cent` | 1 (**ilustrasi**) | 0,01 | 0,01 | $0,07 |

Preset `cent` adalah **ilustrasi** (amandemen 01 §2). Selama `--contract-size` tidak
diisi, halaman menampilkan peringatan supaya kamu mengambil angka sebenarnya dari
spesifikasi broker. Biaya akun cent (spread, komisi) juga bisa berbeda — isi
`--commission` kalau angkanya sudah ada.

Di kartu tiap setup, halaman menampilkan:

- **Lot dihitung** — lot sebelum dibulatkan, untuk risiko target.
- **Lot minimum** — dari spesifikasi kontrak.
- **Terjangkau** — *Ya* kalau lot hasil pembulatan ≥ lot minimum.
- **Lot dipakai** dan **Risiko** — hanya kalau terjangkau.
- **Risiko di min lot** — risiko nyata (USD dan % equity) kalau terpaksa memakai lot
  minimum. Untuk setup yang tak terjangkau angka ini **di atas** risiko target.

Kalau tidak ada setup yang terjangkau, verdikt di atas halaman berbunyi
**"ADA SETUP, TAPI TIDAK TERJANGKAU — JANGAN ENTRY"**. Itu berlaku juga dengan
`--undersized min`: memaksa lot minimum berarti menaikkan risiko, dan briefing tidak
pernah memperlakukannya sebagai setup yang sah.

Semua angka lot dan risiko berasal dari `engine.size_position` — fungsi yang sama
dengan backtester. Parameter `contract_size` di fungsi itu default 100, jadi backtester
dan port web tidak berubah.

Contoh dari tes: setup dengan SL ±$3,63, risiko 1%, equity $100.

| Akun | Lot dihitung | Terjangkau | Risiko di min lot |
|---|---|---|---|
| Standar (100 oz/lot) | 0,0027 | ❌ | $3,70 = **3,70%** |
| Cent (1 oz/lot) | 0,27 | ✅ (0,27 lot, risiko ≈ $1,00) | $0,04 = 0,04% |

## Entry, TP dan RR: dihitung dari perkiraan harga entry

Briefing dibuat sebelum bar berikutnya dibuka, jadi harga entry-nya masih perkiraan:

| Arah | Entry yang ditampilkan |
|---|---|
| BUY | close bar terakhir + `--spread` (harga ask) |
| SELL | close bar terakhir (harga bid) |

TP dan RR dihitung dari entry itu oleh `engine.plan_entry`, fungsi yang sama dengan backtester:

- **breakout** dan **trend**: TP mengikuti entry, minimal 1,5 × jarak SL. Trend memakai swing kalau lebih jauh.
- **smc**: TP adalah level tetap. Sesudah spread, RR untuk BUY bisa turun di bawah 1,5.

Setup yang RR-nya di bawah 1,5 dari entry itu tetap ditampilkan, tetapi ditandai **lewati**
dan tidak pernah menjadi verdikt BUY atau SELL. Contoh BUY dengan close 4.000, SL 3.990, TP
level 4.015 dan spread 0,25: RR-nya bukan 1,50 melainkan 14,75 / 10,25 = 1,44, jadi dilewati.

Harga dibulatkan ke 0,01, angka yang kamu ketik di MT5 dan jurnal. RR dihitung ulang dari
harga bulat itu, sehingga sama dengan RR yang dihitung `xauusd.forward` dari jurnalmu.

### Saat entry: kalau harga sudah bergeser

Tiap setup yang boleh dipakai punya bagian **Saat entry** di halaman, terminal dan JSON
(`entry_rules`). Aturannya sama dengan backtester:

| Strategi | Harga bergeser | TP |
|---|---|---|
| breakout, trend | Masuk hanya bila **bid** di MT5 masih dalam 0,3 × ATR dari close, dua arah. Di luar itu lewati | Dihitung ulang dari entry nyata: 1,5 × jarak entry ke SL. Trend memakai swing kalau lebih jauh |
| smc | Tanpa batas gap | Level tetap, jangan digeser. Hitung ulang RR dari entry nyata, lewati kalau di bawah 1,5 |

- **Lewati juga kalau harga bergerak mendekati SL melebihi batas itu.** RR-nya memang terlihat
  makin bagus, tetapi setup seperti itu tidak diambil backtester.
- **SL tidak ikut digeser.** Entry yang lebih jauh dari SL berarti risiko lebih besar. Untuk
  breakout dan trend, briefing menyebut lot yang aman sampai ujung rentang. Untuk smc, hitung
  ulang lotnya.
- **Entry nyata** adalah harga di MT5 saat order terisi. Spread yang melebar dan slippage sudah
  ikut di harga itu, tetapi tidak ikut di lot yang ditampilkan.

Aturan untuk breakout dan trend adalah keputusan owner 25 Des 2026. `docs/TRADING_PLAN.md` belum
memuat batas gap; penyelarasannya dibahas di review bulanan.

## Angka makro diisi manual — kenapa

Skrip ini sengaja tidak mengambil DXY dan yield dari internet. Alasannya:

1. Untuk konfirmasi arah, yang dibutuhkan cuma **naik/turun dan seberapa kencang**.
   Presisi empat desimal tidak mengubah keputusan apa pun.
2. Sumber data gratis sering berbeda dari chart yang kamu lihat, dan perbedaan diam-diam
   lebih berbahaya daripada mengetik angka sendiri.
3. Mengetik angkanya memaksamu **melihat** chart-nya. Itu bukan kerugian.

Simbol yang dikenal: `DXY`, `US02Y`, `US10Y`, `US20Y`, `US30Y`, `DE10Y`, `USDJPY`,
`SPX`, `VIX`. Simbol lain tetap diterima dan diperlakukan berkorelasi terbalik dengan gold.

## Cara skor makro dihitung

Tiap instrumen dinilai dari perubahan hariannya, memakai ambang yang berbeda per jenis —
DXY bergerak 0,3% itu besar, yield 2% masih rutin:

| Jenis | Datar (0) | Sedang (1) | Kuat (2) |
|---|---|---|---|
| Dollar (DXY, USDJPY) | < 0,15% | 0,15–0,40% | > 0,40% |
| Yield (US10Y, US20Y, …) | < 0,80% | 0,80–2,00% | > 2,00% |
| Lainnya | < 0,30% | 0,30–1,00% | > 1,00% |

Nilainya diberi tanda sesuai arah, lalu **dibalik** untuk instrumen yang berkorelasi
terbalik dengan gold. Jumlah seluruhnya = skor makro. Positif berarti konteks mendukung
buy, negatif mendukung sell.

Kalau skor melawan arah setup dan besarnya ≥ 2, briefing memunculkan peringatan.
**Peringatan itu tidak membatalkan setup** — korelasi gold dengan dollar dan yield itu
nyata tapi berubah-ubah menurut rezim, dan sering putus total saat ada arus safe-haven.
Anggap ia alasan untuk menuntut checklist yang benar-benar bersih, bukan veto.

Semua ambang di atas ada di `xauusd/macro.py` dan boleh kamu ubah kalau tidak setuju.

## Format berkas berita

```json
{
  "calendar": [
    {"when_utc": "2026-08-12 12:30", "event": "US CPI (data Juli)", "impact": "high"},
    {"when_utc": "2026-09-16 18:00", "event": "FOMC + SEP", "impact": "high",
     "before_min": 30, "after_min": 60}
  ],
  "headlines": [
    {"title": "Gold holds near $4,000 as traders await CPI",
     "source": "Reuters", "time": "2 jam lalu", "url": "https://..."}
  ]
}
```

`when_utc` **harus UTC** — bukan WIB, bukan waktu server broker. Window blackout default
15 menit sebelum dan sesudah (TRADING_PLAN §7); `before_min`/`after_min` menimpanya untuk
event yang butuh window lebih lebar seperti FOMC.

Judul berita ditampilkan apa adanya. Alat ini tidak menyimpulkan bullish/bearish dari
berita, dan itu disengaja: menerjemahkan headline jadi arah adalah bagian yang paling
sering salah.

### Hubungannya dengan `news/`

`news.json` adalah masukan sekali pakai untuk satu briefing — judul dan kalender hari
ini. Ia **bukan** hasil agen `gold-news`, dan tidak dibangkitkan darinya.

Agen `gold-news` mengerjakan hal yang berbeda: riset mingguan yang mendalam (real yield,
aliran ETF, pembelian bank sentral), hasilnya `news/YYYY-MM-DD-gold.md`. Brief itu berguna
sebagai **latar** saat menyusun `news.json` — tema penggerak minggu ini dan kalender yang
sudah terkumpul di sana tidak perlu dicari ulang.

Pembagiannya sederhana: `news/` menjawab "apa yang sedang menggerakkan emas minggu ini",
`news.json` menjawab "apa yang rilis dalam beberapa jam ke depan". Jangan menjalankan
riset mingguan di tengah persiapan entry — bar M15 berikutnya tidak menunggu.

## Yang dijamin dan yang tidak

Dijamin — dikunci oleh `tests/test_brief.py`:

- Sinyal hanya dievaluasi pada bar M15 yang **sudah close**. Bar berjalan dibuang.
- Ukuran lot dihitung fungsi yang sama persis dengan backtester (`engine.size_position`),
  jadi angka yang kamu lihat sebelum entry = angka yang diuji.
- TP dan RR dihitung dari perkiraan harga entry dengan rumus backtester (`engine.plan_entry`),
  dan RR-nya sama dengan yang dihitung `xauusd.forward` dari jurnal dengan harga yang sama.
- Setup dengan RR di bawah 1,5 dari perkiraan entry tidak pernah menjadi verdikt BUY atau
  SELL. Kalau muncul, tandanya **lewati**.
- Rentang bid dan aturan TP di **Saat entry** memberi keputusan dan TP yang sama dengan backtester.
- Setup yang lot-nya di bawah minimum broker tetap ditampilkan, tapi ditandai tidak
  terjangkau — bukan disembunyikan — lengkap dengan risiko nyata di lot minimum.
  `--undersized min` tidak mengubah status itu.
- Opsi kontrak (`--account-type`, `--contract-size`, `--min-lot`, `--lot-step`) masuk
  ke `engine.size_position`, bukan ke rumus tersendiri. Tanpa opsi itu hasilnya sama
  dengan sebelumnya (kontrak standar).
- Judul berita dari luar di-escape; URL non-`http(s)` tidak dijadikan tautan.

Tidak dijamin:

- **Bahwa setup-nya akan profit.** Briefing memotret kondisi, bukan meramal.
- **Bahwa tidak ada setup berarti pasar akan diam.** Artinya cuma: tidak ada yang lolos
  checklist rulebook-mu.
- **Bahwa korelasi makro akan bertahan.** Ia berubah menurut rezim.
- **Bahwa berita yang ditampilkan lengkap.** Selalu ada rilis yang tidak terjaring.

Halaman ini tidak menggantikan checklist di TRADING_PLAN §5. Kalau checklist gagal,
setup tidak sah — walaupun briefing menampilkannya.
