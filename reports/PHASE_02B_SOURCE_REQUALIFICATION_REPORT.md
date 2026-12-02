# Phase 02B · Source Requalification

Pemeriksaan ulang 1–2 Desember 2026 UTC. Old candidate
`46444ee36e05b630dedeea3fc158b972adfa3fe9`, revised candidate
`6410c619bb7219bf0172dfec108078dfc139a9c1`.
QA-02B-01 dan QA-02B-02 **OPEN**. Historical dataset **NOT VERIFIED** dan
pipeline **REVISION REQUIRED** sampai bukti sumber dan kalender tersedia.
[GitHub Actions kandidat](https://github.com/2013tib-droid/Xauusd/actions/runs/46775618574)

## QA-02B-01 · Dukascopy dan evaluasi HistData

| Kanal | Bukti |
|---|---|
| Historical Data Export resmi | Halaman publik HTTP 200, 5.922 byte HTML. Iframe resmi HTTP 200, 12.428 byte HTML. Chrome menampilkan `Widget is temporary unavailable` sebelum dan sesudah satu reload. Tidak ada quote yang dapat diunduh melalui widget saat pengujian. [Widget resmi](https://www.dukascopy.com/api/data/get/historical-data-export) |
| Halaman marketwatch historis | Permintaan mengikuti redirect ke homepage. HTTP 200, 307.331 byte HTML tanpa berkas tick. [Halaman resmi](https://www.dukascopy.com/swiss/english/marketwatch/historical/) |
| Legacy HTTP BI5 | Dua probe HTTP 503 tercatat dalam handoff sebelumnya. Jalur ini tetap dinonaktifkan. Pemeriksaan ulang memakai UI resmi dan respons halaman publik. [Evidence sebelumnya](PHASE_02B_SOURCE_QUALIFICATION_REPORT.md) · [Ketentuan situs](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/) |
| JForex dan S3 | JForex adalah opsi jika tersedia akses resmi yang berizin dan dapat menghasilkan tick referensi. S3 resmi membutuhkan AWS dan skema Requester Pays. S3 tidak digunakan. [JForex tick history](https://wiki.dukascopy.com/en/development/strategy-api/historical-data/history-ticks/) · [Requester Pays](https://wiki.dukascopy.com/en/development/data-export/) |

Skala integer BI5 XAUUSD, kesetaraan decoder dengan quote asli, UTC aktual,
batas timestamp dan historical coverage primer tetap belum terverifikasi.
Uji decoder fixture menunjukkan fungsi teknis dengan scaling yang disuplai
oleh tes. Untuk menutup temuan, ambil quote XAU/USD dari kanal Dukascopy
berizin, cocokkan timestamp, bid, ask, urutan dan skala dengan BI5 dari
kanal yang sama atau pasangan ekspor resmi yang sepadan. Catat provenance,
zona waktu, contoh lintas perubahan DST, dan extent per partisi. Bukti
dukungan XAUUSD atau harga berformat desimal belum menetapkan pembagi BI5.

HistData merupakan alternatif teknis yang layak untuk dinilai. Arsip
Generic ASCII menyediakan tick bid/ask dan M1 bid. Lima pilot bisa diputar
ulang secara lokal. ZIP M1 pada probe batas tercantum mencakup observasi
awal 2009-03-15 22:00 UTC dan observasi akhir 2026-11-13 21:58 UTC dalam
arsip yang diuji. Cakupan kontinu dan calendar completeness belum
terverifikasi. Belum ada bukti kesetaraan feed dan persyaratan hak penggunaan
untuk mengangkat HistData menjadi primer. Dukascopy tetap sumber primer.
Perubahan feed memerlukan persetujuan pengguna dan GPT. [Manifest pilot](PHASE_02B_PILOT_MANIFEST.json) · [Spesifikasi HistData](https://www.histdata.com/f-a-q/data-files-detailed-specification/)

## QA-02B-02 · Kalender dan denominasi coverage

Dukascopy mendokumentasikan sesi XAU 18:00–17:00 America/New_York dan break
reguler 21:00–22:00 UTC pada summer time serta 22:00–23:00 UTC pada winter
time. Pemberitahuan 8 Maret 2020 menyertakan XAU/USD dalam perubahan ke
summer time. Aturan hari libur AS serta pemberitahuan Christmas/New Year
2022 dan Thanksgiving 26–27 November 2026 menunjukkan perlunya kalender
per tanggal. Kedua pemberitahuan mengarah ke Trading Breaks Calendar. Sumber
yang diperiksa tidak memberikan set interval historis yang dapat dicocokkan
dengan dataset primer maupun satu bulan penuh feed HistData.
[Sesi JForex](https://wiki.dukascopy.com/en/manuals/jforex4-desktop/trading-sessions/)
· [Maintenance dan aturan libur](https://www.dukascopy.com/swiss/english/forex/forex-trading-accounts/link/)
· [DST 2020](https://www.dukascopy.com/swiss/english/about/ournews/change-to-daylight-saving-time-2020/)
· [Christmas/New Year 2022](https://www.dukascopy.com/europe/english/about/ournews/market-closures-during-x-mas-and-new-year/)
· [Thanksgiving 2026](https://www.dukascopy.com/europe/english/about/ournews/thanksgiving-day-in-the-us-2026/)
· [Trading Breaks Calendar](https://www.dukascopy.com/swiss/english/marketwatch/trading-breaks-calendar/)

HistData mendokumentasikan timezone tetap UTC−05:00 tanpa DST pada
timestamp file. Informasi itu menetapkan konversi timestamp. Kalender
sesi, maintenance, holiday, dan early close khusus feed masih belum
terverifikasi. Absennya quote dibiarkan sebagai interval kalender belum
terverifikasi. [FAQ HistData](https://www.histdata.com/f-a-q/)

| Rentang UTC | M1 teramati HistData | Menit kalender belum terverifikasi | Expected active minutes yang dapat diverifikasi | Missing ratio |
|---|---:|---:|---:|---:|
| Pilot 2020-03-08 hingga 2020-03-15 eksklusif | 6.891 | 10.080 | 0 menit terverifikasi | null |
| Bulan penuh 2020-03-01 hingga 2020-04-01 eksklusif | 30.324 | 44.640 | 0 menit terverifikasi | null |

Bulan penuh diimpor, dinormalisasi, divalidasi, diagregasi dan diverifikasi
dari arsip 2020 dengan SHA-256 tercatat. Row counts unik 30.324 dengan
0 record invalid. Report mengembalikan exit 1 dan `NOT VERIFIED`.
Cakupan observasi aktual dimulai 1 Maret 23:00 UTC dan berakhir di cutoff
1 April 00:00 UTC. Perhitungan model sesi reguler Dukascopy tanpa koreksi
hari libur menghasilkan 6.900 menit untuk pilot dan 30.480 untuk Maret
2020. Angka tersebut bersifat referensi jadwal reguler Dukascopy. Perhitungan
missing ratio HistData memerlukan denominator kalender HistData.

Replay pemeriksaan bulanan memakai ZIP 2020 dari manifest:

```bash
qa_month=$(mktemp -d)
hist_raw=/path/private/zips/HISTDATA_COM_ASCII_XAUUSD_M1_2020.zip
month=(--provider histdata --instrument XAUUSD --kind m1 --layout yearly
       --start 2020-03-01T00:00:00Z --end 2020-04-01T00:00:00Z --data-root "$qa_month" --offline)
python -m xauusd.data_pipeline ingest "${month[@]}" --input "$hist_raw" --partition 2020 \
  --expected-sha256 4942ba4cc97b85b8fa3ec62a6a35925632722910eeb5478b1a87d728d62a3d11
for action in normalize validate aggregate verify; do
  python -m xauusd.data_pipeline "$action" "${month[@]}"
done
python -m xauusd.data_pipeline report "${month[@]}"
```
