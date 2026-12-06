# 03B and 03C synthetic research remediation

Baseline `0875b37609a9d770d619d1d0e9b838f47834e63d` directly descends from synthetic RC `d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe` with only the Pages CI dependency fix. Implementation `136a66fb5dce9039e60f55f74d87115590dfccd6`. Research candidate `529f2818ba34b7d01500fe2d60ab442a5abaa90d`. Independent audit `120ffc4718617df520a74644a36e7c0c97fda498`. All examples use generated prices.

| Finding | Before | Candidate disposition |
|---|---|---|
| 03BC-01 | A delayed opening quote could turn a crossed stop into a profitable gap exit | A matching late open can corroborate a stop in a valid contiguous bar. Late data cannot establish favorable targets, entry, or continuing coverage. |
| 03BC-02 | Open tail voided scores, fold 8 could abort | Closed-only scoring with explicit censor counts. The fold 8 straddling candle is excluded at the exclusive boundary. Genuine holdout observations and any holdout execution request are blocked. |
| 03BC-03 | Caller label claimed provenance | An allowlisted generator recipe must reproduce the normalized typed rows byte for byte at the content level. Run manifests bind inputs, source code content and news. The declared source SHA is descriptive, with research equivalence established by the content hash. Qualified historical acquisition and loader remain blocked. |
| 03BC-04 | Constant CLEAR within walk-forward | Versioned point-in-time synthetic coverage, known-at timestamps and blackout intervals. Missing or modified required fixture evidence blocks the run. |
| 03BC-05 | Unbounded variants, one-trade winners, unused statistics | Ten allowlisted identities and pinned strategy and execution config. Selection floor of 30 closed training trades. Reviewed DSR, CSCV PBO and moving-block interval code consumed as synthetic diagnostics, explicitly non-computable for sparse evidence. |
| 03BC-06 | Duplicate sizing and shared engine rounding tolerance | Retain rational lot flooring in research. Propose extracting one pure budget/lot primitive after review of the shared engine and JS mirror. |
| 03BC-08 | Walk-forward omits portfolio lockouts | Standalone research only. Portfolio acceptance requires separate replay using the existing lockouts. |
| 03BC-09 | Exact-close publication requirement | Documented causal convention retained. Transfer to timed v2 requires separate clock and execution evidence. |

## Stop model

Use long bid and short ask. If the opening side is already through the stop, use the adverse opening side with modeled slippage. Otherwise use the stop level with adverse slippage and resolve an ambiguous stop/target bar against the position. A late corroborating quote cannot give an unseen fill timestamp. The modeled fill is booked at bar observation and the output identifies the OHLC model or the absence of tick ordering. A next executable quote after unverified coverage is a gap fallback with uncertain preceding execution. The independent tick-only late breach probe remains an open limitation outside the requested M1 change.

Both original long fixtures moved from +USD 22.40 to modeled −USD 24.00. The 8-case regression covers long and short, 03B and 03C M1, and openings on either side of the stop. Two sizing knife-edge tests exercise exactly one lot step and adjacent representable equities. A shared primitive could change trade admission, lot sizes, P&L, margin and bilingual engine parity. Require owner approval and exact parity/equivalence evidence before changing engine, JavaScript mirror or parity fixtures.

## Evidence

The baseline independent sweep reproduced 18 changed winners across 49 compositions, including the two S05-M15 to S03-M15 flips. The coordinated replay records winners, closed-trade support and scores retained despite censoring. A floor-induced non-selection is an intended change from the baseline. The untouched independent 03BC suite was run using `--runxfail`. Both the research and integrated reruns gave 128 passed and 13 failures, primarily callers that supply arbitrary rows without generator/news evidence or assume old winner semantics. Those independent cases remain pinned and require adapted fixture plumbing and a fresh independent verdict. The original independent mutation results remain historical evidence. No updated campaign score is claimed here.

The completed candidate sweep reports 0/49 selected-winner flips, with at most two closed trades per candidate and 120 censored attempts retaining a finite closed-trade score. Each composition was exercised with its terminal quote present and absent. Four scoped mutations were killed across research and timing: ignore the late M1 open, bypass regenerated input verification, admit one-trade rankings and allow expiry equality. [Probe and raw evidence](coordinated_remediation/).

A separate non-sparse arithmetic smoke test with ten synthetic return series and 80 aligned days produced ten numeric DSR values, ten bootstrap intervals and all 70 eight-block CSCV combinations. This is a plumbing check. The actual registered engineering fixture remains far below eligibility and returns insufficient evidence. [Exact research hosted CI](https://github.com/2013tib-droid/Xauusd/actions/runs/47657101699).

A public runner probe supplied the frozen recipe and news fixture for fold 8, then appended the original boundary candle shape with a post-cut outcome. The run digest was unchanged. The handoff still requires independent retesting of the migrated interface and the newly specified selection semantics.

### Archived strict findings

The two 03BC-01 assertions pass with strict markers bypassed for engineering verification. They have direct bid/ask and opening-gap replacements in the candidate regression suite. The 03BC-03 raw-label refusal, 03BC-04 interface check and two 03BC-05 assertions also pass in that mode. The two 03BC-02 tests invoke the old walk-forward interface and still fail before reaching fold evaluation. The public fold 8 probe and the separate 49-composition evidence exercise the intended post-fix behavior. The independent tests and their original strict markers remain untouched at the audit pin.
