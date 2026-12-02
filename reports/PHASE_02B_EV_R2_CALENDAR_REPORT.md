# Phase 02B-ALT2-R2 · Kalender dan denominator

**Kalender feed historis EV: NOT VERIFIED.** EV mendeklarasikan Unix seconds UTC, cap waktu pada open, dan grid H4 UTC 00/04/08/12/16/20. UTC tidak berubah saat DST. Penempatan jam sesi dalam UTC berubah saat acuan New York berpindah offset. [Katalog EV](https://evtradelabs.com/data)

Dukascopy mendokumentasikan XAU/USD sebagai gold terhadap USD dan mengutip jumlah dalam ounce pada dokumentasi JForex. Dokumen sesi JForex4 menempatkan kelompok XAU pada 18:00–17:00 `America/New_York`. Pengumuman peluncuran XAU/USD menyatakan jeda harian satu jam di settlement. Untuk jadwal reguler itu, jeda setara 21:00–22:00 UTC saat EDT dan 22:00–23:00 UTC saat EST. Swap overnight merupakan kondisi pembiayaan dan diperiksa terpisah dari interval quote. Metadata presisi tick arsip yang dipakai EV dan kebijakan pembulatan belum terverifikasi. [Sesi JForex4](https://wiki.dukascopy.com/en/manuals/jforex4-desktop/trading-sessions/) · [Peluncuran XAU/USD](https://www.dukascopy.com/swiss/english/about/ournews/-dbl194921/) · [FAQ Dukascopy](https://www.dukascopy.com/swiss/english/about/faq/) · [Dokumentasi arsip tick](https://wiki.dukascopy.com/en/development/data-export/)

Surat edaran bank mengonfirmasi summer schedule XAU/USD mulai 12 Maret 2023 dan winter schedule bullion mulai 5 November 2023. Pengumuman Easter, Thanksgiving, Christmas/New Year serta Independence Day membuktikan adanya pengecualian. Jadwal umum JForex dan pengumuman tersebut belum menghasilkan ledger open/close per menit XAU/USD sepanjang 2023, apalagi sepanjang target. [DST Maret](https://www.dukascopy.com/swiss/english/about/ournews/change-to-daylight-saving-time-2023-in-the-us/) · [DST November](https://www.dukascopy.com/swiss/cz/about/ournews/daylight-savings-time-ends-in-us-dbl202679/) · [Easter dan Independence Day](https://www.dukascopy.com/europe/english/about/ournews/?page=8) · [Thanksgiving](https://www.dukascopy.com/europe/english/about/ournews/thanksgiving-day-in-the-us-dbl202684/) · [Christmas/New Year](https://www.dukascopy.com/europe/russian/about/ournews/market-closures-on-christmas-and-new-year-dbl202761/)

JForex `IHistory` menyediakan beberapa filter candle datar. Dokumentasi arsip daily BI5 menjelaskan hari tanpa tick dapat tidak memiliki objek. Kebijakan candle EV untuk menit tanpa tick, perubahan satu sisi, proses deduplikasi, volume dan urutan tick dengan timestamp sama belum didokumentasikan. Ketiadaan bar dalam data EV tidak cukup untuk menyimpulkan penutupan atau menit tanpa quote. [JForex IHistory](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/IHistory.html) · [Dokumentasi arsip](https://wiki.dukascopy.com/en/development/data-export/) · [Katalog EV](https://evtradelabs.com/data)

## Aturan rekonsiliasi

Setelah timestamp M1 tersedia, ledger harus mencakup seluruh `[2023-01-01T00:00Z, 2024-01-01T00:00Z)`, termasuk gap di tepi tahun. Interval yang melintasi perubahan status perlu dipecah. Bukti minimum per kelas:

| Kelas | Bukti |
|---|---|
| Weekend, jeda settlement atau holiday/early close | Jadwal historis upstream khusus XAU/USD yang memuat interval UTC dan aturan kalender EV. |
| Active, no upstream ticks | Jam arsip terverifikasi utuh tanpa tick pada menit itu plus kebijakan publikasi EV untuk menit kosong. |
| Missing EV while active | Tick upstream valid pada menit ekspektasi atau insiden provider yang terdokumentasi. |
| Upstream outage | Catatan insiden/manifest upstream yang membedakan kegagalan arsip dari ketiadaan quote. |
| UNKNOWN | Bukti interval belum memadai. HTTP 429, ketiadaan bar di Sepaul, atau pola waktu saja tidak menetapkan kelas. |

Denominator adalah jumlah slot M1 yang wajib dipublikasikan menurut kalender dan kebijakan upstream/EV yang terverifikasi. Numerator adalah selisih himpunan antara slot tersebut dan open candle M1 EV valid yang diterima. Rasio keseluruhan memakai jumlah numerator dibagi jumlah denominator. Seluruh 12 rasio bulanan pilot dan rasio keseluruhan berstatus `null` pada JSON. Grid 24/7 di skrip diagnostik hanya menginventarisasi ketidakhadiran. ZIP belum tersedia, sehingga jumlah dan klasifikasi gap EV belum diperoleh. [Ringkasan JSON](phase_02b_ev_r2/diagnostic_summary.json)
