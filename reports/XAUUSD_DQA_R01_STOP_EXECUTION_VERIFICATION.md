# DQA-R-01 stop execution verification

The independent cases at QA head `b8dac936830c005d0804c2db41643f8bb2b672de` reproduced on research baseline `7888e6d5b6339fe160e355217fcebaa0bbe29cef`. The unmodified suite gave five strict xfails. With `--runxfail`, all five failed the planned-loss assertion: each recorded +USD 22.40 against a USD 24.00 planned stop loss.

| Original case | Corrected path |
|---|---|
| 03B missing open | Complete-bar bid stop observed at publication |
| 03B mismatched late open | Complete-bar bid stop observed at publication |
| 03C M1 missing open | Complete-bar bid stop observed at publication |
| 03C M1 mismatched late open | Complete-bar bid stop observed at publication |
| 03C late tick followed by recovery | Late bid breach modeled when received |

All five pass with the original assertions and ordinary pytest handling. Previously accepted late-open and timely cases, gap fills, ambiguous stop/target cases and target-only withholding are included in the promoted tests. Four additional short cases exercise missing and mismatched opens with a gap and ambiguous range in both bar implementations. They produce −USD 41.60, using the ask opening price.

## Execution policy

- A complete, valid and calendar-admissible bar can establish a stop breach for a position carried into its interval. The bar must pass the existing availability and position-coverage guards. Use the bid low for longs and ask high for shorts. Model the price at the stop or the worse opening side price if the bar opened through it, with existing slippage. If both barriers are touched and quote ordering is indeterminate, the stop wins. Record the result at bar availability.
- A matching timely quote remains necessary for crediting a bar target or advancing ordinary coverage. 03B keeps conflicting-open bars out of feature and signal processing. A stop-only model uses the complete bar before that signal-side quarantine.
- In tick mode, a valid late quote that belongs to a still-open position can establish an adverse breach. Use the reported historical side price with slippage and label the result `LATE_TICK_STOP_MODEL`. This price is a simulation assumption. An executable price at receipt is unknown. The close is recorded at observation time, and delayed favorable prices stay ineligible for targets or entry. Previously finalized exits stay chronological.
- If the stream never yields admissible breach evidence while the position is open, the existing coverage-gap or censored outcome applies. Historic arrival, fill and slippage calibration remains a Phase 04 prerequisite.

Research candidate `829528b5afb49cf329c2c74c704bdc330cfb5ad0` (simulator source revision `61447138434387b8977d4cb8f6cbe6d704ccb6ae`). The archived report and tests remain at the independent QA pins. Only their live copies had the three strict markers, covering five cases, removed.
