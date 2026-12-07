# Phase 04 USD 100 small-capital research preregistration

**Status on 7 December 2026** — Protocol registered in source for owner and independent review. Execution is NO-GO. This adds the account experiment to the frozen Phase 04 selection and walk-forward protocol. The candidate family, material 10-member DSR/PBO requirement, fold cutoffs, chronological out-of-sample (OOS) evaluation, holdout access controls, and strategy acceptance criteria still apply. Use only qualified historical tick bid/ask and point-in-time calendar data following explicit authorization. The 5% and 7% arms are research scenarios only.

## Design and sizing

Start each of 12 paired accounts with USD 100 and the same frozen signal stream and execution model. Use base rates 0.5%, 1%, 2%, 3%, 5%, and 7%. Fixed fractional allocates base rate × pre-entry liquidation equity. Adaptive allocates base rate × pre-entry liquidation equity × drawdown multiplier. Use multiplier 1.00 below 10% drawdown, 0.75 from 10% inclusive to below 20%, and 0.50 at 20% or deeper. Compute drawdown from an equity high-water mark initialized at USD 100 using observations known by the sizing time. Reapply the same rule on every entry, continuity fold, and resampled path. There are no deposits, withdrawals, threshold searches, or risk increases above the assigned base rate. Preserve chronological compounding and carry equity through OOS fold boundaries. Treat any isolated holdout confirmation as a distinct report under the frozen access and reset rules.

Freeze effective-dated broker account and instrument specifications before execution. Include lot step, minimum lot, contract size, leverage tiers, margin formula, stop-out and liquidation order, commission, financing and rollover. Floor size to the lot step after pricing the planned stop with executable side prices and costs. Set `undersized_policy = "skip"` in every arm. Record minimum-lot, margin, blackout, exposure-cap and missing-evidence skips separately in the frozen evaluation order. Include all eligible signal opportunities in the denominator and de-duplicate simultaneous events under the frozen protocol. Never count a skip as a zero-P&L trade or enlarge the risk to reach the minimum. Report the qualified signal stop-distance distribution before interpreting feasibility. Smaller contracts or cent accounts require broker evidence and a separately labeled preregistered sensitivity.

| Base risk | Initial USD budget | Illustrative maximum stop at 0.01 lots |
|---|---|---|
| 0.5% | 0.50 | 0.20 USD/oz |
| 1% | 1.00 | 0.70 USD/oz |
| 2% | 2.00 | 1.70 USD/oz |
| 3% | 3.00 | 2.70 USD/oz |
| 5% | 5.00 | 4.70 USD/oz |
| 7% | 7.00 | 6.70 USD/oz |

The illustration uses 100 oz per lot and 0.30 USD/oz in round-trip costs. Qualify and use the actual account terms. Calculate margin and stop-out on executable bid/ask marks, including close costs, at every qualified valuation event. Use the broker's documented priority and observed executable or admissible conservative model prices. Report censored windows and fills whose execution price cannot be established. Block further evaluation where required margin or pricing inputs are unqualified.

## Metrics and inference

Publish signal counts, executions and closed trades, skip counts by reason and rates, deployed lots, median and maximum planned risk as a percentage of pre-entry equity, median and maximum realized loss percentage, mark-to-market maximum drawdown, longest run of negative net closed trades (a flat trade breaks the run), stop-outs, terminal equity, and expectancy after costs. Preserve the >60% win-rate target and positive expectancy alongside all existing acceptance thresholds. Apply the frozen floor of 30 closed trades to each applicable evaluation sample and any stricter applicable gate. Label an under-floor arm **NOT EVALUABLE**, publish its denominator and skip diagnostics, and suppress its inferential metrics.

For eligible OOS arms define 50% capital loss as first observed liquidation equity ≤ USD 50, and ruin as first equity ≤ USD 0 or forced broker stop-out. Report both independently and report the probability of ending above USD 100. Record intra-trade crossings and stop-out where broker rules and qualified marks resolve the event order. Report censored paths and probability bounds that count their unresolved endpoints as both hit and missed.

After historical qualification and authorized validation, run 10,000 circular moving-block bootstrap paths per eligible arm and stress scenario using NumPy PCG64 seed 20261207. Use contiguous blocks of five executed OOS trades, trim each path to the observed OOS closed-trade count, retain each trade's executable unit path (including excursions, cost, margin and timing observations), and keep blocks within a continuous OOS segment. Reapply sizing, rounding, skips, costs and stop-out to the drawn opportunities. Preserve simultaneous exposures as chronological groups when sampling. Report conditional sequence risk, since opportunities excluded from the original executed sequence cannot be reconstructed by this bootstrap. Report empirical probabilities, Monte Carlo Wilson intervals and the 5th, 50th and 95th percentiles of terminal equity, drawdown and streaks. Use common random draws for comparable stress paths within each arm.

Stress the qualified chronological streams and the same sampled blocks with 1.5× spread, 2× slippage, 1.5× commission and a 50% cut in permitted leverage individually and jointly. Advance finance and execution clocks consistently. Use observed adverse gaps with valid price evidence and report unresolved stress cases as censored. Report growth versus drawdown, skips and loss probabilities across all arms without ranking solely by terminal profit. Any methodology amendment requires an explicit dated record and review before qualifying data or holdout results influence the design.
