# Phase 03C research validation protocol

## Chronological evaluation

| Use | UTC range, inclusive start and exclusive end |
|---|---|
| Development | 2020-01-01 through 2023-01-01 |
| Rolling validation | 2023-01-01 through 2025-01-01 |
| Locked final holdout | 2025-01-01 through 2026-12-01 |

The default plan uses 12 calendar months of training and three calendar months of test, shifted by three months for eight folds. Train labels and trades must be fully known before the train boundary minus embargo. Test scoring begins at the test boundary plus embargo. Test outcomes must finish strictly before fold end. Default embargo is one calendar day on either side of the boundary. Use the final label/fill availability as outcome end. Warmup receives raw features available strictly before the first scored instant, bounded by seven days by default. Initialize a fresh test account and do not score warmup observations. A caller must carry enough causal lookback for each feature or allow v1 readiness gates to withhold signals.

The integrated entry point is `xauusd.research.phase03c.walk_forward.run_fold`.
Freeze the candidate manifest before passing in market events. The v1 JSON
schema is `schemas/phase_03c_walk_forward_manifest.v1.schema.json`. The runtime
verifies all canonical SHA-256 hashes, ordered unique IDs, shared initial
equity, and each candidate's source SHA against the manifest SHA field. The
manifest binds each ID to a built-in S01–S05 strategy, M5 or M15, and canonical
strategy and execution configurations. A changed configuration requires a newly
frozen manifest. The evidence command supplies the checked-out Git SHA.

Each training candidate gets a new standalone replay account. Training uses
only its scored window and starts with empty feature history. Testing
instantiates a separate account for the training winner. Its warmup updates only
features using strategy candles available strictly before test scoring. It
does not feed quotes or minute execution candles, run strategy decisions, or
submit orders. Each account uses the same explicitly declared starting equity.
Risk lockout is a portfolio feature outside this standalone execution path.

Score by net USD expectancy over closed trades. A remaining open position
makes the attempt unsuccessful. Zero closed trades leave the score undefined.
Select the greatest finite training score and use ascending candidate ID for
ties. Every frozen candidate produces one training attempt record. When no
training score is finite, the test is skipped. The registry records the score
status, input and execution trace hashes, fold boundaries, initial account
state, and selection reason. Only the winning candidate is replayed in test.
Attempt counts support multiple-testing audit. They do not estimate the
effective independent trial count used by DSR.

Input is a per-timeframe stream of typed candles and quotes with UTC
availability, explicit outcome end, and quote sequence when needed. Use the
latest information required by any supplied label as its outcome end. Warmup
uses raw candles, never label values. Closed trade outcomes use in-window
execution events. An account is finished within the exclusive cutoff and
cannot consume subsequent events to close a position. Input hashes cover the
ordered warmup and scored events actually used by each replay.

Only generated sources pass the qualification gate. Historical runs and
explicit final holdout requests are blocked before iterating inputs. The
runner rejects supplied events with availability or outcome end at or after
the locked holdout boundary. There is no historical loader. Future activation
requires lineage, license, provenance and verified hashes tied to an approved
Phase 02B inventory. The former `protocol.run_fold` remains a
non-authoritative callback utility. It cannot produce integrated evidence.

## Statistical methods

- Use circular moving-block resampling with replacement for a two-sided 95% percentile interval for mean expectancy. Preserve observations within each block, truncate each draw to the input length, and use a fixed seed. The default is five observations per block and 2,000 draws. At least ten observations and three blocks of support are required. Select the evaluation unit and block length before examining results. The minimum is an engineering floor for computing the estimate.
- For sensitivity and ablation, use predeclared paired variants on identical ordered evaluation units. Compute the mean paired difference from baseline. Sensitivity varies a single declared parameter and ablation disables one component. No search or refit was performed in Phase 03C.
- Static cost stress scales known spread, modeled slippage and round-trip commission at 1x, 1.5x and 2x with fixed fills and sizes. It returns NOT COMPUTABLE if a required cost component cannot be recovered. A future scenario replay would be needed to study fill and size changes caused by costs.
- DSR uses the daily unannualized Sharpe with sample standard deviation and the probabilistic Sharpe adjustment for population skew and ordinary kurtosis. The benchmark uses sample dispersion of trial Sharpes times the Euler-weighted normal quantiles at `1-1/N` and `1-1/(e*N)`, with predeclared effective independent trial count `N`. The probability is the standard normal CDF of the Sharpe excess times `sqrt(T-1)` divided by the square root of `1-skew*SR+(kurtosis-1)*SR²/4`. Require 30 returns, five trial Sharpes, at least two effective trials, and nondegenerate inputs. Effective trial count is external. Serial dependence and estimated trial correlation require research review.
- PBO uses combinatorially symmetric cross-validation on contiguous, equal-length blocks of a common trial panel. For every half-block combination, select the greatest in-sample mean return with stable ID ties. Rank the winner's complementary performance from worst to best, average ties, divide the rank by trial count plus one, and take its logit. PBO is the proportion of logits at or below zero. Require five trials and five aligned observations per block. Eight blocks are the default. Highly dependent or nearly identical variants limit interpretation.

References

- Politis and Romano, *A Circular Block-Resampling Procedure for Stationary Data*, 1992.
- Bailey and López de Prado, *The Deflated Sharpe Ratio*, 2014. [DOI](https://doi.org/10.3905/jpm.2014.40.5.094)
- Bailey, Borwein, López de Prado and Zhu, *The Probability of Backtest Overfitting*, 2017. [DOI](https://doi.org/10.21314/JCF.2016.322)

## Provisional acceptance

Require strictly positive net OOS USD expectancy, profit factor at least 1.30, at least 300 closed OOS trades, daily annualized Sharpe at least 1.0, drawdown at most 15%, DSR confidence at least 95%, strictly positive lower 95% expectancy bound, strictly positive 1.5x stressed expectancy, and zero audited leakage incidents. Missing or non-computable evidence prevents qualification. An all-win profit factor may be represented as positive infinity at evaluation time. These are project proposals, configured in `configs/phase_03c.v1.json`. No historical statistics were computed. **NO QUALIFIED STRATEGY** is a valid research outcome.

The numerical comparator returns `THRESHOLDS MET` or `THRESHOLDS NOT MET`.
Formal qualification is a separate closed decision. Any future qualification
must verify dataset lineage, commit SHA, configuration digest, registered
experiment identity and genuinely out-of-sample evidence through a trusted
verification path. A source label or metadata assertion conveys no authority.
The integrated runner accepts only the eight approved default fold definitions.
DSR requires the trial Sharpe annualization basis. Use 1 for per-observation
trial Sharpe and 365 for annualized daily Sharpe on the default calendar grid.
The caller remains responsible for matching observation intervals and sample
alignment. The registry labels static cost results `FIXED_FILL_SENSITIVITY`.
