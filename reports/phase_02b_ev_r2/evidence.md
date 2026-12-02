# Register bukti EV Phase 02B-ALT2-R2

Tanggal observasi 2 Desember 2026 UTC. Payload sumber disimpan di luar Git. Hash HTML berlaku atas respons yang diperiksa pada tanggal tersebut.

## EV Trading Labs

| ID | Sumber | Observasi dan identitas |
|---|---|---|
| E1 | [Katalog EV](https://evtradelabs.com/data) | HTML SHA-256 `34dc84d1d7d952c3711cfae818e479080691ad341d654d5a4259a9264ef728fd`. Deklarasi Dukascopy, bid/ask, open UTC, skema, atribusi dan gate akun. Embedded XAUUSD M1 2023 mencatat 352.887 baris. Row 2026 berhenti 22 November 23:59 UTC. |
| E2 | [Statistik XAUUSD](https://evtradelabs.com/stats/XAUUSD) | HTML SHA-256 `1431a21c2ecfde98368c00ecbbea6920d0473b3a57e5c1f000083e44b046d4b8`. Halaman statistik publisher tentang feed XAUUSD. |
| E3 | [Terms EV](https://evtradelabs.com/terms) | HTML SHA-256 `87b3f121da70638e94e672b39afc58d56f0d322157db89f614b9476915e93f7e`. Revisi 8 April 2026. |
| E4 | [EV M5 XAUUSD 2023](https://evtradelabs.com/api/simulator/data/XAUUSD/M5/2023.json.gz) | Gzip publik, 1.973.929 byte, SHA-256 `daeb8c165ad07c7c7a4a7e313e75bcbf0efb012cf524dc489fe898e6221d53cd`. |
| E5 | `evtradelabs-data-2026-12-02.zip` | Tidak ditemukan di workspace, Library Files atau direktori unduhan tugas. Hash, CRC dan isi belum diperoleh. |

## Tick dan kalender

| ID | Sumber | Observasi |
|---|---|---|
| T1 | [Dukascopy 3 Januari 2023 12:00 UTC](https://datafeed.dukascopy.com/datafeed/XAUUSD/2023/00/03/12h_ticks.bi5) | HTTP 429 dan JSON 109 byte, tanpa tick yang dapat didekode. |
| T2 | [Dukascopy 14 Juni 2023 14:00 UTC](https://datafeed.dukascopy.com/datafeed/XAUUSD/2023/05/14/14h_ticks.bi5) | HTTP 429 dan JSON 109 byte, tanpa tick yang dapat didekode. |
| T3 | [Historical Price Data](https://wiki.dukascopy.com/en/development/data-export/) · [IHistory](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/IHistory.html) | Format dan jalur daily BI5 S3 Requester Pays, akses tick/bars dan filter flats JForex. |
| C1 | [JForex4 Trading Sessions](https://wiki.dukascopy.com/en/manuals/jforex4-desktop/trading-sessions/) · [Peluncuran XAU/USD](https://www.dukascopy.com/swiss/english/about/ournews/-dbl194921/) | Gold dan jeda jadwal reguler, dengan sesi New York. |
| C2 | [DST Maret 2023](https://www.dukascopy.com/swiss/english/about/ournews/change-to-daylight-saving-time-2023-in-the-us/) · [DST November 2023](https://www.dukascopy.com/swiss/cz/about/ournews/daylight-savings-time-ends-in-us-dbl202679/) | Pemberlakuan jam summer/winter pada 2023. |
| C3 | [Easter dan Independence Day](https://www.dukascopy.com/europe/english/about/ournews/?page=8) · [Thanksgiving](https://www.dukascopy.com/europe/english/about/ournews/thanksgiving-day-in-the-us-dbl202684/) · [Christmas/New Year](https://www.dukascopy.com/europe/russian/about/ournews/market-closures-on-christmas-and-new-year-dbl202761/) | Pengumuman penyesuaian historis, tanpa lampiran ledger menit lengkap. |
| L1 | [Dukascopy Terms of Use](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/) | Ruang lingkup penggunaan website dan pembatasan redistribusi. Kontrak upstream EV belum tersedia. |

## Kontrol dan pengujian

| ID | Sumber | Observasi |
|---|---|---|
| S1 | [Arsip pinned](https://raw.githubusercontent.com/sepaulresearch/market-datasets/8a133f5bf704babc4633ed76afb4e9a85aa184ae/data/xauusd/xauusd_raw_spread_multitf.zip) · [Checksum publisher](https://github.com/sepaulresearch/market-datasets/blob/8a133f5bf704babc4633ed76afb4e9a85aa184ae/CHECKSUMS.sha256) | 48.425.825 byte, SHA-256 `ef24df726a5bf132f2e481bbb2b68a0a2fc446399a4129607ada50f1252dc2c8`. |
| S2 | [Sepaul README](https://github.com/sepaulresearch/market-datasets/blob/8a133f5bf704babc4633ed76afb4e9a85aa184ae/README.md) · [Lisensi](https://github.com/sepaulresearch/market-datasets/blob/8a133f5bf704babc4633ed76afb4e9a85aa184ae/LICENSE) | Spot Gold CFD OTC, bid, timestamp UTC yang dideklarasikan, broker anonim, klaim CC BY 4.0. |
| V1 | [Ringkasan JSON](diagnostic_summary.json) · [Laporan tes](../PHASE_02B_EV_R2_TEST_REPORT.md) | Angka kontrol, gate, metode dan hasil eksekusi regresi. |
