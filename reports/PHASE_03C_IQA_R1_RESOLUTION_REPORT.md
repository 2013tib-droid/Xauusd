# Phase 03C-IQA-R1 — Resolution

## A. Fold state isolation — PASS

`walk_forward.run_fold` gates the source, fold and manifest before consuming market inputs. Training and testing have separate phase runners. Both instantiate their own replay, feature engine, market calendar and risk gate. The only news function is the built-in constant synthetic fixture. The entry point has no caller-supplied account, account factory, strategy callback or score callback.

Initialization evidence captures equity, balance, positions, orders, recorded events, closed trades, next trade ID, execution clock, valuation and opening quote. Each replay has zero realized PnL at initialization. Tests confirm trade ID 1 and initial sizing equity on the first entry, even after a preceding candidate loses money or leaves an open position. Portfolio lockout is outside standalone replay, as recorded in the initialization evidence.

Warmup accepts strategy candles strictly before the test scoring boundary and updates only the newly created feature engine. A control replay proves the very same warmup fixture can trade when executed normally. The integrated warmup produces zero entries, zero closed trades and no open position.

## B. Candidate registry integrity — PASS

The immutable v1 manifest contains canonical configuration snapshots and SHA-256 digests. Its own SHA-256 binds the ordered entries, scoring rule, news fixture and source SHA. Runtime validation checks the candidate kind, config hashes, duplicate IDs, registry seal and consistent starting equity. Winner lookup resolves against the frozen manifest before dispatching test.

Every registered candidate produces a training attempt record with SCORED, UNDEFINED_SCORE or UNSUCCESSFUL status. The winning finite score maximizes net USD expectancy over closed trades. Stable ID ordering determines ties. A scored test cannot revise the training choice. The trial count is the observed number of attempts per fold. The registry records the selected candidate's test separately.

## Remaining limitations

- The source SHA is supplied to the runner. The GitHub Actions job binds it to the verified checkout. In-memory synthetic provenance and declared outcome availability rely on fixture construction. The runner provides no historical lineage verifier or holdout unlock.
- Training initializes features at the start of its training window. Test feature warmup is bounded by the existing seven-day protocol. Feature readiness still depends on the supplied causal coverage. An open position at the window cutoff makes that attempt unsuccessful.
- Evaluation covers one standalone strategy account at a time, with the existing tick or M1 replay semantics. Portfolio arbitration, persistent lockouts and restart recovery remain as documented in the earlier IQA limitations.
- The legacy callback utility retains its original return shape and remains outside the integrated evidence path.
- Attempt counts provide the audit denominator. Effective independent trial count, aligned PBO observations and formal acceptance require separate evidence. Existing cost, drawdown and coverage limitations continue to apply.

[Previous IQA limitations](PHASE_03C_IQA_LIMITATIONS.md) · [Updated protocol](../docs/PHASE_03C_VALIDATION_PROTOCOL.md)
