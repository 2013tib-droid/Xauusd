# Phase 04 — Matriks critical path dan prosedur eksekusi Q10

**Basis** `a2c1f48fbedab52a78e252d1a3b31f6b468ca140`, 11 Desember 2026. Pembaruan operasional atas matriks 9 Desember. **Phase 04 BLOCKED / NOT AUTHORIZED. Backtest diagnostik BLOCKED. Data historis NOT QUALIFIED. Holdout terkunci.**

| Jalur | Status dan bukti | Tindakan penutup |
|---|---|---|
| B2, tick bid/ask | BLOCKED. CSV M15 MT5 yang dilaporkan owner adalah bid OHLC awal untuk diagnostik. Tick Jan 2020–Nov 2026, lisensi, depth dan semantik cap waktu belum qualified. | Owner meminta bukti akses dan hak simpan/audit, semantik timestamp, quote bid/ask dan coverage per bulan kepada broker/vendor. Setelah izin akuisisi, bekukan snapshot dan lakukan IQA independen untuk missing sessions, duplikasi, urutan, bid > ask, tick stale, spread dan agregasi bar. Holdout dipisahkan oleh kustodian sesuai otorisasi. |
| B3, kalender | UNQUALIFIED. Kandidat publik dapat dibuka dari cloud kecuali dokumentasi MT5 pada probe. Belum ada inventaris lengkap, clock as-of atau lisensi yang diperiksa penuh. | Owner menyetujui sumber dan hak pakai. Engineering/IQA menjalankan kualifikasi per famili/bulan dan menguji blackout, revisi, delay, pembatalan serta status UNKNOWN. |
| B18, zona | C7 diterima dengan batasan sintetis. Revisi cekdata yang dahulu lokal sudah ada di main. Bukti pada data owner belum direproduksi. | Owner L2 memberi bukti jam server, broker/simbol/build, dan perbandingan minimal dua peristiwa bertimestamp resmi dalam minggu beda-DST, di Maret dan Oktober–November bila tersedia pada development. Tuliskan pilihan D-TZ, cakupan historis dan bukti. Jangan mengadopsi pilihan default dari contoh CLI. |
| B19, candle | OPEN. Candle 29 Jan 2026 17:15 server, range sekitar USD 282, belum diverifikasi. Tanggal ini berada di interval holdout terkunci. | Owner/kustodian menetapkan tindak lanjut terpisah dengan cakupan yang eksplisit. Jika kelak diizinkan, bandingkan M15 beserta dua bar tetangga, M1/tick broker dan sumber kedua dengan cap waktu UTC yang diverifikasi. Catat bukti dan disposisi. Jangan buka partisi ini untuk L5 atau menyunting candle. |
| D-TZ / L5 | Otorisasi belum tercatat. L5 hanya diagnostik 2020–2022. | Owner menetapkan zona, simbol, hash sumber development, batas UTC, cakupan L5, disposisi isu yang relevan, dan izin tertulis. Bila B19 tetap menjadi gerbang kebijakan, minta keputusan tertulis tentang apakah L5 pada partisi fisik terpisah boleh menunggu atau berjalan. |
| Provenance dan reproduksi | Mekanisme SHA-256 data dan hasil, identitas Git serta verifikasi manifest tersedia untuk diagnostik. Readiness Phase 04 memeriksa flag dan hash berkas, sehingga bukti sumber, identitas reviewer, pembatasan partisi dan scope otorisasi harus dibuktikan secara terpisah. | Catat provider, alat/versi, metode ekspor, waktu UTC, simbol, zona/tzdata, coverage, jumlah record, alasan gap, hash raw/normalized dan konfigurasi. Gunakan file read-only dan non-holdout. Hindari manifest yang merujuk ke partisi holdout atau jalur di luar staging. Pelihara jejak perubahan tanpa mengubah raw. |
| Leakage / holdout | Guard 03C menolak sumber aktual dan holdout. Pemisahan fold memakai ketersediaan informasi, embargo, warmup dan censoring pada cut. Diagnostik membaca CSV sebelum slicing. Holdout historis 2025–Nov 2026 bersifat konfirmatori saja berdasarkan protokol v2. | Kontrol filesystem dengan input development terpisah. Untuk Phase 04 uji cutoff pada candle/quote, news known-at, order/exposure terbuka, rerun prefix dan data setelah cut. Simpan holdout di luar mount. |
| Walk-forward dan protokol | 8 fold UTC, train 12 bulan/test 3 bulan, embargo satu hari di setiap sisi, warmup fitur 7 hari, 10 kandidat beku, minimum 30 trade train. 03C sintetis tersedia; kriteria marked equity dan bootstrap expectancy berpasangan masih gate. | Owner D5/B5 menyetujui kandidat protokol/re-freeze. Engineering mendelta registry untuk perubahan `replay.py` dan `phase03c/execution.py` terhadap pin `8259d01a3839943541da0aa0b7fed82d6fc0bb94`, melengkapi metrik formal dan jembatan pemenang fold setelah izin. Verifikasi independen sebelum membuka sumber aktual, tanpa melonggarkan guard holdout. |
| Biaya dan spec | Biaya diagnostik berupa spread konstan dan stress skenario. Kalender blackout tidak diterapkan di L5. Spec broker, tick spread riil, komisi, slippage/latensi, swap/rollover, margin, lot minimum dan stop-out belum qualified. | Owner memberikan spec dari broker (C1–C3/B17), D-B16-1..3 termasuk peta skip D-B16-2. Bekukan basis biaya dan aturan stress 1,5× sebagai re-simulasi; uji tanpa double-count spread/komisi antara replay dan simulator. |
| Engine / otorisasi formal | P1–P6 BLOCKED; P7 lock aktif. Phase 04 CLI readiness dan jembatan sintetis ada. B1 CLOSED WITH LIMITATIONS sesuai penerimaan owner; bias P&L DATA_GAP tetap keterbatasan. | Owner memberi B5 tertulis dengan scope development/rolling validation. Engineering menyelesaikan P6 sebagai perubahan terpisah dan manual menyetujui otorisasi/bukti. Jalur historis aktual menunggu semua PASS dan review independen. |

## B3 — pemeriksaan akses dan jalur kualifikasi

Probe HTTP 11 Desember hanya mengambil halaman dokumentasi/indeks publik. Cakupan penuh 83 bulan dan hak arsip tidak dibuktikan oleh respons HTTP.

| Sumber | Akses, coverage dan clock | Revisi dan lisensi |
|---|---|---|
| Fed, [FOMC](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm), [pidato/testimoni](https://www.federalreserve.gov/newsevents/speeches-testimony.htm) | HTTP 200. Kandidat primer FOMC/SEP dan pidato Ketua. Jam publikasi perlu ditelusuri melalui pernyataan/arsip per item, termasuk aksi darurat. | Jadwal saat ini tidak menetapkan kapan revisi diketahui. Simpan versi yang diizinkan dan periksa hak materi pihak ketiga. |
| [BLS](https://www.bls.gov/bls/news-release/), [BEA](https://www.bea.gov/news/schedule), [Census](https://www.census.gov/economic-indicators/), [DOL](https://oui.doleta.gov/unemploy/claims.asp) | HTTP 200. Gabungkan CPI/PPI/NFP, PCE, Retail Sales, dan Claims bila aturan yang disetujui menggunakannya. Arsip dan timestamp asli perlu direkonsiliasi per famili. Claims mempunyai perlakuan khusus di §7. | [Ketentuan BLS](https://www.bls.gov/bls/linksite.htm) tersedia. Verifikasi reuse tiap instansi/dokumen dan bukti schedule-as-of terpisah dari revisi nilai ekonomi. |
| [Trading Economics](https://docs.tradingeconomics.com/economic_calendar/country/) | HTTP 200 dokumentasi. Kandidat vendor tunggal, entitlement dan format historis akun belum diuji. | Minta kontrak retensi audit, hak penggunaan turunan, zona timestamp, revisi schedule-as-of, jam efektif, ID stabil dan cakupan event per bulan. |
| [MT5](https://www.mql5.com/en/docs/calendar/calendarvaluehistory) | HTTP 403 dari cloud. Fallback terminal menggunakan jam server menurut dokumentasi repo sebelumnya. | Perlu ekspor owner yang diizinkan, cakupan historis, hak arsip dan peninjauan, plus peta offset historis yang independen. |

Sebagai sampel jam resmi sebelum cut development, rilis CPI 13 Des 2022 dan Employment Situation 2 Des 2022 mencantumkan 08:30 ET. Pernyataan FOMC 14 Des 2022 mencantumkan 14:00 untuk publikasi. Sampel ini membuktikan ketersediaan clock pada dokumen tersebut. [CPI](https://www.bls.gov/news.release/archives/cpi_12132022.htm) · [Employment Situation](https://www.bls.gov/news.release/archives/empsit_12022022.htm) · [FOMC](https://www.federalreserve.gov/newsevents/pressreleases/monetary20221214a.htm).

Mulai dari [rencana kualifikasi kalender](XAUUSD_HISTORICAL_NEWS_CALENDAR_RECOMMENDATION.md), dengan daftar famili yang dibekukan dari TRADING_PLAN §7. Bekukan event ID, jam asli/zonanya, scheduled-at, effective-at, known-at, hash sumber dan riwayat revisi. Uji blackout 15/15 dan FOMC 30/60, status flat di batas, delay dan agenda yang berubah. Kalender yang tidak diketahui atau tidak tercakup harus memblokir eksekusi formal. Arsip aktual yang direvisi tidak boleh menyisipkan informasi masa depan ke keputusan historis.

## Prosedur setelah gate

1. Siapkan checkout bersih pada SHA yang disetujui, dependensi yang dipin, dan lokasi privat. Kustodian menyiapkan CSV development fisik dengan batas UTC **[2020-01-01, 2023-01-01)** menggunakan D-TZ yang tercatat dan mencatat hash. Jangan berikan CSV campuran ke `cekdata`, `diagnostik` atau `--verify`. Simpan semua input/output di luar Git.
2. Jalankan `cekdata` otomatis dan eksplisit pada CSV development yang sama. STOP, parse/DST drop yang tidak terdokumentasi, atau konflik bukti menghentikan L5. Simpan kedua log. Cocokkan D-TZ, hash, timeframe, coverage, OHLC dan anomali; minta klarifikasi bila `CATATAN` relevan belum didisposisi.
3. **Setelah izin tertulis L5**, jalankan contoh di bawah dengan nilai keputusan owner. Catat asumsi spread tetap, stress biaya, tanpa blackout, satu eksekusi tiap konfigurasi bawaan, ringkasan tahunan deskriptif. Verifikasi ulang dengan SHA, dependensi, UTC acuan dan file yang sama. Bagikan manifest melalui kanal owner yang disetujui, tanpa CSV. L5 tidak memberi hasil Phase 04.
   `--verify` memanggil ulang diagnostik. Berlakukan izin dan batas partisi yang sama.
4. **Untuk Phase 04**, jalankan checker pada manifest partisi non-holdout. Exit 3 berarti berhenti. Setelah bukti dan B5 disetujui, PR engineering terpisah menyelesaikan adapter aktual, metrik formal dan delta freeze. Peninjau selain penulis memverifikasi mitigasi leakage, biaya, pembatasan akses dan reproduksi. Lakukan development/rolling OOS sesuai registry yang disetujui dan simpan ledger seluruh trial. Pertahankan holdout terkunci.

```bash
python -m xauusd.cekdata --data "$CSV_DEV" --now "$NOW_UTC_DATE"
python -m xauusd.cekdata --data "$CSV_DEV" --source-tz "$OWNER_TZ" --now "$NOW_UTC_DATE"
# Hanya setelah izin tertulis L5 dan dua hasil cek diperiksa
python -m xauusd.diagnostik --data "$CSV_DEV" --source-tz "$OWNER_TZ" \
  --since 2020-01-01 --until 2023-01-01 --now "$NOW_UTC_DATE" --timeframe 15 --out "$DIAG_OUT"
python -m xauusd.diagnostik --data "$CSV_DEV" --verify "$DIAG_OUT/manifest.json"

# Checker tanpa harga. Manifest menyebut hanya snapshot non-holdout.
python -m xauusd.phase04 kesiapan --otorisasi "$AUTH" --data-manifest "$TICK_MANIFEST" \
  --kalender-manifest "$CAL_MANIFEST" --skip-map "$SKIP_MAP" --spec "$SPEC" --json "$READINESS_JSON"
```

Rujukan: [log master](../XAUUSD_MASTER_PROJECT_LOG.md) · [blocker matrix](XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md) · [protokol v2](XAUUSD_PHASE04_PROTOCOL_REFREEZE.md) · [checker Phase 04](../docs/PHASE_04_INTEGRATION.md).
