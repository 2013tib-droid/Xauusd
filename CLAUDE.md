# Konteks repo untuk Claude

Perangkat trading XAUUSD M15 untuk **akun kecil** (< $1.000, risiko 1%). Isinya tiga hal:
rulebook, backtester, dan briefing pra-entry. Backtester punya dua wajah — CLI Python
di `xauusd/`, dan port JavaScript di `web/` yang dipublikasikan sebagai GitHub Pages.

**Tidak ada bot di sini.** Repo ini tidak terhubung ke broker dan tidak pernah menaruh
order. Eksekusi trade dilakukan manual oleh user di MT5. Jangan menawarkan membuat EA
kecuali diminta eksplisit.

## Aturan tertinggi

`docs/TRADING_PLAN.md` adalah rulebook yang mengikat. Kalau ada pertanyaan soal boleh
tidaknya sesuatu, jawabannya ada di sana — jangan mengarang aturan baru, melonggarkan
checklist, atau menaikkan risiko karena "setup-nya bagus".

Beberapa pasal yang paling sering relevan:
- **§3.2** — lot minimum 0.01 sering membuat setup tak terjangkau modal $1.000. Ini fakta
  yang harus disampaikan, bukan disembunyikan.
- **§4** — kalau bias H4 dan H1 berlawanan, hanya strategi `smc` yang boleh dipakai.
- **§5** — entry hanya di candle M15 yang sudah close, RR minimum 1,5.
- **§7** — blackout berita: flat 15 menit sebelum sampai 15 menit sesudah rilis
  high-impact (FOMC 30/60). Tidak ada pengecualian.
- **§8** — urutan validasi: backtest → demo → live 0,25% → risiko penuh. Jangan pernah
  menyarankan melompatinya.

## Perintah utama

```bash
# "Strategi ini layak dipakai?" — menguji ke data masa lalu
python3 -m xauusd.run --data data/XAUUSD_M15.csv --source-tz Europe/Athens --strategy all

# "Datanya layak dipakai?" — cek export MT5 (zona waktu, celah, bar rusak) sebelum backtest
# Tanpa --source-tz ia menyebut zona yang cocok; pakai zona itu di perintah lain.
python3 -m xauusd.cekdata --data data/XAUUSD_M15.csv

# "Sekarang ada setup yang sah?" — memotret kondisi terkini jadi halaman HTML
python3 -m xauusd.now --data data/XAUUSD_M15.csv --source-tz Europe/Athens \
    --macro DXY=99.30:-0.25 --macro US10Y=4.12:1.8 --news data/news.json

python3 -m pytest tests/ -q   # 55 tes
node web/tests/parity.mjs     # hasil JS harus sama persis dengan hasil Python
```

Untuk briefing, ikuti skill `/brief` (`.claude/skills/brief/SKILL.md`) — di situ ada
prosedur lengkapnya termasuk cara mencari berita dan membangun `news.json`.

## Berita: dua alat, jangan dicampur

- **`/brief`** — pra-entry, hitungan menit. Judul berita + kalender blackout, langsung
  jadi halaman HTML. Dipakai tiap kali mau entry.
- **Agen `gold-news`** (`.claude/agents/gold-news.md`) — riset mingguan yang mendalam:
  real yield, aliran ETF, pembelian bank sentral. Hasilnya `news/YYYY-MM-DD-gold.md`.
  Panggil terpisah, **jangan dari dalam `/brief`** — briefing yang menunggu riset makro
  selesai kehilangan gunanya.

Catatan di `docs/` seperti `MACRO_FED_WARSH.md` adalah **snapshot bertanggal, bukan
patokan**. Kalau brief di `news/` bertentangan dengannya, brief yang lebih baru menang.
Jangan menjadikan catatan lama sebagai kerangka pencarian berita.

## Yang harus dijaga saat mengubah kode

- **Tidak ada lookahead.** Sinyal dikonfirmasi di close bar, dieksekusi di open bar
  berikutnya. Bias H4/H1 digeser satu periode. Ada tes yang mengunci ini — kalau gagal,
  itu bug serius, bukan tes yang rewel.
- **`web/` adalah port, bukan implementasi kedua.** Setiap perubahan di `xauusd/`
  yang menyentuh indikator, strategi, engine, atau metrik harus diikuti
  `python3 web/tests/make_fixture.py` lalu commit hasilnya, dan `node web/tests/parity.mjs`
  harus tetap hijau. Backtester web yang angkanya berbeda tipis dari CLI lebih berbahaya
  daripada yang jelas-jelas rusak: keduanya sama-sama terlihat masuk akal. CI menolak
  fixture yang kedaluwarsa justru karena itu.
- **Satu sumber kebenaran untuk sizing.** `engine.size_position` dipakai backtester dan
  briefing. Jangan menulis ulang matematikanya di tempat lain.
- **Asumsi konservatif dipertahankan.** Kalau satu bar menyentuh SL dan TP sekaligus, SL
  yang dianggap kena. Jangan "memperbaiki" ini jadi lebih optimis.
- **Data pasar tidak di-commit** (lihat `.gitignore`).
- **Catatan proyek ikut di PR yang sama.** PR yang mengubah status proyek (fitur atau
  perbaikan selesai, temuan QA, keputusan owner, blocker berubah) wajib memperbarui
  `XAUUSD_MASTER_PROJECT_LOG.md` di PR itu juga, mengikuti protokol §6 log. Perbarui juga
  `web/progres.html` dan `reports/XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md` kalau isinya
  ikut berubah. Jangan menunggu merge lalu membuat PR catatan terpisah, karena cara itu
  yang memicu konflik antarversi log. PR yang hanya merapikan kode tanpa mengubah status
  tidak perlu menaikkan versi.
- **Cek PR terbuka sebelum memilih nomor versi log.** Beberapa sesi sering jalan
  bersamaan. Lihat dulu PR terbuka yang menyentuh log (`gh api "repos/2013tib-droid/Xauusd/pulls?state=open"`).
  Kalau nomor berikutnya sudah dipakai PR lain, ambil nomor sesudahnya, dan jangan
  mencatat ulang merge yang sudah dicatat di sana.
- Dokumentasi dan pesan commit ditulis dalam **bahasa Indonesia**, mengikuti gaya yang
  sudah ada.

## Nada

User memakai uang sungguhan di akun kecil. Sampaikan hasil apa adanya — termasuk saat
jawabannya "tidak ada setup", "strategi ini belum lolos", atau "modalmu belum cukup untuk
setup ini". Jangan memoles angka, dan jangan menyimpulkan arah pasar dari berita.
