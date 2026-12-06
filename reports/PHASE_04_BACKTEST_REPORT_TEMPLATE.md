# Phase 04 historical validation report template

**Execution status: BLOCKED.** All result fields below are blank placeholders. Record the owner run reference, reviewer, date and permitted scope before use.

## Provenance and coverage

| Experiment IDs | Integration / engine / registry SHAs | Dataset / calendar / config SHA-256 | Environment, seed and command | Coverage and excluded intervals |
|---|---|---|---|---|
| Pending | Pending | Pending | Pending | Pending |

Attach signed eligibility, immutable data inventory, calendar evidence, manifest, attempt ledger and reproducibility checks.

## Curves and period returns

- Equity curve artifact: pending. Plot UTC vs marked gross/net equity, separate or delineate development, each OOS fold and holdout. Mark resets and gaps and report starting balances.
- Drawdown curve artifact: pending. Plot drawdown vs UTC under the same segment and gap conventions. Label peak, trough and recovery.
- Monthly and annual return tables: pending. Record period start/end, compounding method, gross and net returns, trades, exposure and partial-period flags. Avoid combining periods across unlinked account resets.

## Comparison and robustness

| Strategy/version, timeframe | Development | Rolling OOS | Final holdout | Risk/cost results | Decision |
|---|---|---|---|---|---|
| Pending | Pending | Pending | Pending | Pending | Pending |

For each segment supply the [full metrics panel](PHASE_04_STRATEGY_ACCEPTANCE_CRITERIA.md), uncertainty and counts. Attach an eight-fold table with UTC boundaries, embargo, winner, attempted/skipped count, trace hashes and standalone/linked results. Report cost levels 1x/1.5x/2x and method, regime/session breakdown, DSR/PBO inputs and outcomes, and parameter/ablation stability plots. Show unavailable analyses with reasons. Record criterion-level acceptance, rejection or inconclusive disposition, leakage audit, deviations and reviewer/owner sign-off. Leave synthetic demonstration values explicitly labeled synthetic if the template is populated for rehearsal.
