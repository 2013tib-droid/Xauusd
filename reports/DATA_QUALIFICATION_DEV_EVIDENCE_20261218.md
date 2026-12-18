# Progres 9 — bukti metadata provider dan B3 FOMC development · 18 Des 2026

Basis main 7002e6c17c2f96fdb8816ff57eab06af01176b96 (#149), #152 masih draft saat pemeriksaan. **PVA-01 OPEN, B19-2021 PENDING, B3 NOT_QUALIFIED, 0/16 VERIFIED.** Tidak ada status gate berubah. Tidak ada market-data acquisition, akses file owner, holdout, historical backtest, collector, pilot, trading, pembelian atau izin baru. Tidak mengulang tes #149. Laporan kecil ini berdiri sendiri agar tidak mengubah CI/berkas log yang dipegang integrator #152. Integrator merujuk laporan ini dalam update log berikut setelah review.

## 1. Permintaan provider siap dikirim (belum dikirim)

Gunakan kontak resmi [XM](https://www.xm.com/support) melalui entitas akun owner, dan [Dukascopy](https://www.dukascopy.com/swiss/english/about/contact/?from=hp). Dokumen [XMGlobal §46.7](https://www.xm.com/assets/pdf/new/terms/XMGlobal-Client-Agreement-Terms-and-Conditions-of-Business.pdf) membatasi penggunaan/distribusi, sehingga hak untuk penelitian privat, retensi, dan reviewer perlu konfirmasi tertulis sesuai entitas akun. [Dokumentasi JForex IHistory](https://wiki.dukascopy.com/en/development/strategy-api/historical-data/overview-historical-data/) menunjukkan akses historis ticks/bars dan membedakan feed historis dari feed realtime demo. Bukan bukti cakupan XAU/USD 2020–2022 atau lisensi. [Historical Data Export resmi](https://www.dukascopy.com/swiss/english/marketwatch/historical/) adalah kandidat, bukan otorisasi. Jangan gunakan datafeed otomatis/mirror tanpa hak. Tidak ada klaim provider qualified.

### XM — PVA-01, B18, B17

Subject: XAUUSD/GOLD historical data coverage and private research permission (2020–2022)

Hello XM Support,

I use an XM MT5 demo account and am preparing a private reproducible XAUUSD research project. Before obtaining any additional data, could you please confirm in writing:

1. The exact GOLD/XAUUSD instrument identity, applicable demo server/account type, feed origin and historical dataset revision (or revision policy).
2. Historical coverage in UTC from 2020-01-01 inclusive to 2023-01-01 exclusive, separately for M1 BID bars and BID/ASK ticks, with gaps, trading breaks and server-time-zone/DST rules, including winter/summer and transition dates.
3. Whether XM can provide an independently generated coverage manifest or authoritative counts and canonical hashes by requested time chunk, including documented closures. If available, please describe the canonical ordering/format and how the metadata is independently derived. If not available, please explicitly state which fields cannot be supplied.
4. Whether private research, local retention, private backup, derived M5/M15 bars and independent verification are allowed; please identify the applicable terms and any restrictions including on sharing derived summaries without raw prices.
5. For the relevant GOLD demo/account specifications, please provide the commission, execution/slippage policy (including whether any historical empirical execution-cost evidence is available), contract size, minimum lot, lot step, spread and swap calculation, with effective dates if available.

Please send metadata and applicable terms only, not raw price histories, account credentials or a paid offer acceptance. Unknown/unavailable fields are fine. No live orders are requested.

### Dukascopy — B19-2021/XSRC

Subject: XAU/USD independent historical feed coverage and private research permission

Hello Dukascopy Support,

I am evaluating an independent XAU/USD reference feed for a private research data-quality investigation. Before downloading any data, please confirm:

1. Exact instrument, historical source/feed identity, revision or revision policy, and whether the source is independent of XM MT5.
2. Whether both BID and ASK M1 observations are available within 2021-08-08 22:00 UTC to 2021-08-09 00:00 UTC, including the complete neighboring bars around 22:45–23:00 UTC, and the source timestamp convention.
3. Whether the official JForex historical-data interface or manual Historical Data Export may be used for this bounded private noncommercial research; the terms applicable to the chosen access route; permission to retain a private local copy, compute hashes/derived metrics and allow independent verification, and whether only non-price summary results may be published.
4. If available, source lineage, dataset revision, metadata counts or provider manifest/hash for that window, including any known closures or gaps. Please disclose any limits. No raw price data, account credentials, purchase or live orders are requested at this stage.

Could you also confirm whether the historical source used through demo is the same as the historical feed documented for JForex, and what terms specifically apply to that historic export?

## 2. B3 development FOMC release-index evidence

**29 official release pages checked (23 regular meeting statements, 3 unscheduled/notation FOMC statements, 3 other notation-vote releases pending classification).** Source index for 2020: [Fed historical materials 2020](https://www.federalreserve.gov/monetarypolicy/fomchistorical2020.htm); for 2021/2022, dates of regular meetings cross-checked against Fed meeting calendar search extracts restricted to the two development years and each statement's own release page. The 2020 March 17–18 meeting is explicitly cancelled in the index, not a release; March 2 meeting statement published March 3. No prices, contents of economic outcomes, or 2023+ events collected.

Times below are the printed release time, converted with its explicitly printed EST = UTC−05 or EDT = UTC−04 (no inference of prior availability). This is an evidence index, **not** an importable point-in-time calendar: `known_at` remains unknown for scheduled events until a contemporaneous schedule can be verified. For unscheduled releases, actual publication is the earliest candidate known_at, pending reviewer. No invented pre-release lead time; other notation vote scope and 2021/22 unscheduled/cancellation census still require verification. Do not mark months LENGKAP, non-event days CLEAR, or B3 VERIFIED from this index. Store UTC dates/shifts and exact provenance after review; no automatic ingestion.

| Release date | Time printed (New York) | UTC same date | Category candidate | Primary release |
|---|---|---|---|---|
| 2020-01-29 | 14:00 EST | 19:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200129a.htm) |
| 2020-03-03 | 10:00 EST | 15:00Z | unscheduled meeting (March 2) | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200303a.htm) |
| 2020-03-15 | 17:00 EDT | 21:00Z | unscheduled meeting | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200315a.htm) |
| 2020-03-19 | 09:00 EDT | 13:00Z | notation vote / liquidity arrangement; classification pending | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200319b.htm) |
| 2020-03-23 | 08:00 EDT | 12:00Z | notation vote / FOMC statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200323a.htm) |
| 2020-03-31 | 08:30 EDT | 12:30Z | notation vote / repo facility; classification pending | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200331a.htm) |
| 2020-04-29 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200429a.htm) |
| 2020-06-10 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200610a.htm) |
| 2020-07-29 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200729a.htm) |
| 2020-08-27 | 09:10 EDT | 13:10Z | notation vote / policy framework; classification pending | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200827a.htm) |
| 2020-09-16 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200916a.htm) |
| 2020-11-05 | 14:00 EST | 19:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20201105a.htm) |
| 2020-12-16 | 14:00 EST | 19:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20201216a.htm) |
| 2021-01-27 | 14:00 EST | 19:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20210127a.htm) |
| 2021-03-17 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20210317a.htm) |
| 2021-04-28 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20210428a.htm) |
| 2021-06-16 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20210616a.htm) |
| 2021-07-28 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20210728a.htm) |
| 2021-09-22 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20210922a.htm) |
| 2021-11-03 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20211103a.htm) |
| 2021-12-15 | 14:00 EST | 19:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20211215a.htm) |
| 2022-01-26 | 14:00 EST | 19:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220126a.htm) |
| 2022-03-16 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220316a.htm) |
| 2022-05-04 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220504a.htm) |
| 2022-06-15 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220615a.htm) |
| 2022-07-27 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220727a.htm) |
| 2022-09-21 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220921a.htm) |
| 2022-11-02 | 14:00 EDT | 18:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20221102a.htm) |
| 2022-12-14 | 14:00 EST | 19:00Z | regular statement | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20221214a.htm) |

Remaining B3: confirm source/rights and archive schedule timestamps as known at each event; confirm 2021/22 unscheduled action census; complete source family×month coverage for CPI, NFP, PPI, retail sales, PCE, Fed Chair, jobless claims only in development now (8 families × 36 months = 288 cells; full B3 83 months remains blocked). No fabricate dates, known_at or no-event assertions. Do not proceed into 2023–2026 without separately approved scope.

## 3. Next evidence, not new audit

- Kustodian owner: submit the above provider messages if authorized; keep originals private. For PVA-01 use exact chunk keys and the complete #141 worksheet with #149 response schema, not sampled counts or a self-generated hash as independent evidence. A provider reply is not automatically qualification. M1 a5d935ee has owner D-TZ decision but independent reproduction outstanding; M15 335d2db9 specifically needs D-TZ, 2020-W23 and parity; M5 can be derived from qualified M1 only after method approval and gates.
- B19 protocol remains PROPOSED (no approval assumed); [comparison protocol](../configs/b19_2021_comparison_protocol.json) existing tolerances and prior news disclosure require explicit owner decision before acquisition/comparison, rights and independent evidence. B19-2026 remains sealed.
- Claude Cloud: obtain official point-in-time archives for the remaining development calendar families, add source IDs, dates, UTC, contemporaneous evidence/known_at and unresolved cells. Use source family definitions and frozen policy from configs/historical_calendar_sources.json; do not infer complete coverage. No market acquisition.
- Codex: targeted review/normalization of provider answers and B3 evidence only after they exist; no code needed while documents are missing. No rerunning passed synthetic suites.
- Claude VPS: no qualified-host operations, no OAuth or real data on Helipod. Wait for K1, other prerequisites and separately written mandate.
- Full checklist [historical_readiness.json](../configs/historical_readiness.json) remains 0/16 VERIFIED. Runbook requires qualified host, rights, review and authorization before Dev acquisition; all safety restrictions remain.
