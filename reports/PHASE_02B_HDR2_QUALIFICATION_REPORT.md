# Phase 02B-HDR2 qualification

**NO QUALIFIED PROVIDER. Phase 04 remains unauthorized.** The target remains XAUUSD from 2020-01-01 through 2026-11-30 inclusive, with M5/M15 research outputs and observed bid/ask required for two-sided analysis. The HDR dependency is provisional pending independent QA.

## Mandatory gate matrix

| Gate | XM | Dukascopy | HistData evidence still relevant |
|---|---|---|---|
| G01 Provenance and instrument | NOT VERIFIED | NOT VERIFIED | Upstream identity, generation and linkage of tick and M1 products open. |
| G02 Rights | NOT VERIFIED | NOT VERIFIED | Applicable acquisition, storage and internal quantitative research grant open. |
| G03 Complete target | NOT VERIFIED | NOT VERIFIED | FAILED on pinned November snapshots ending November 13. |
| G04 UTC and unambiguous records | NOT VERIFIED | NOT VERIFIED | FAILED on unresolved conflicting published M1 timestamps and sequence disorder. |
| G05 Structural integrity, zero conflicts and synthetic prices | NOT VERIFIED | NOT VERIFIED | FAILED on M1 price conflicts. A documented correction and replay are needed. |
| G06 Dated calendar and missingness | NOT VERIFIED | NOT VERIFIED | UNKNOWN gaps. Monthly and aggregate active missingness must each be ≤0.5%. Investigate gaps of at least five minutes. |
| G07 Independent comparison and attribution | NOT VERIFIED | NOT VERIFIED | The Sepaul comparison shows a discrepancy. Upstream independence remains open. |
| G08 Deterministic, no-lookahead M5/M15 without unresolved active gaps | NOT VERIFIED | NOT VERIFIED | Diagnostic prefix and replay evidence exists. The calendar and coverage remain open. |
| G09 Execution realism and side parity | NOT VERIFIED | NOT VERIFIED | Paired quotes permit spread diagnostics. Target-broker costs, fills, stop treatment and price parity remain open. |
| G10 Manifest, reproducibility and accepted export guard | NOT VERIFIED | NOT VERIFIED | Diagnostic hashes and guard tested. Full accepted replay remains open. |

Tests establish engineering behavior on synthetic fixtures. Neither broker has a captured raw snapshot available for historical integrity or gate assessment. All original ALT, ALT2-Q, EV R2, SQ and HDR criteria apply. All candidate statuses are preserved unless evidence supports promotion. [Inherited gate definitions and provider verdicts](../reports/phase_02b_hdr/qualification_gates.json) · [HDR2 gate evidence](phase_02b_hdr2/qualification_gates.json)

## Reconciled HDR evidence

The checked-in HDR manifest records 16 HistData archives and one pinned Sepaul archive, 355,076,516 bytes in total. The historical report and machine evidence record 24,154,027 scanned HistData bid/ask ticks and 749 conflicting November M1 UTC timestamp groups. Its normalized base count is 748 due to an early disorder filter. The detached SQ-R diagnostic reproduced 749 raw conflict groups. November HistData tick evidence stops at 21:59 UTC on November 13. The March 2023 M5 cross-publication comparison shares 4,524 of 6,364 keys, with Jaccard 0.71087, adjacent matched return correlation 0.84258 and largest absolute OHLC difference USD 14.432. The HistData tick-derived close reproduces its own publisher's discrepant M1-derived close. Feed independence and discrepancy attribution remain open. These are inherited findings. HDR2 verified the committed evidence checksums and did not reacquire those archives. [HDR acquisition manifest](phase_02b_hdr/acquisition_manifest.json) · [Coverage](phase_02b_hdr/monthly_coverage.json) · [Quality](phase_02b_hdr/data_quality.json) · [Cross-source](phase_02b_hdr/cross_source.json)

Next broker comparison requires one matched UTC window, documented symbol and quote side, raw hashes and independently substantiated feed origins. Investigate material disagreement against source ticks and broker session logs. The diagnostic runner can compute overlap, adjacent-return correlation and maximum price differences. QA must validate dated calendars, investigate active gaps and obtain applicable rights before any dataset acceptance. Live suitability needs separate execution evidence for the intended broker account and product.
