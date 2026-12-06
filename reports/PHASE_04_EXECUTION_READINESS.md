# Phase 04 execution readiness and manifest

**Execution blocked.** The manifest below is a preparation record. The target period is 2020-01-01 UTC through 2026-12-01 UTC exclusive, subject to qualified coverage. Every pending gate requires evidence tied to the precise experiment inputs.

## Existing capabilities

| Needed capability | Reused implementation and scope |
|---|---|
| Registry, signals and multi-timeframe evaluation | Phase 03A specifies S01–S05. Phase 03B v1 binds named strategies and M5/M15 configurations. Its causal features use closed bars and higher-timeframe context subject to availability. Preserve strategy IDs, definitions and config semantics. |
| Simulated execution and portfolio risk | Approved Phase 02A Python/JS execution semantics and parity. Phase 03B synthetic replay and risk controls. 03C standalone fold accounts exclude portfolio risk lockout. A later portfolio evaluation needs a separate approved integration and cannot be inferred from standalone results. |
| Walk-forward and OOS | Phase 03C `xauusd.research.phase03c.walk_forward.run_fold` implements eight fixed folds, fresh accounts per attempt, causal test warmup, training-only selection and selected-candidate OOS replay. Historical inputs and final holdout access remain blocked. |
| Experiment comparison and reproduction | Frozen v1 manifest ties strategy, timeframe, execution settings, source SHA and canonical hashes to sorted unique IDs. Registry records attempts, selection, input and execution trace hashes. Reuse the shared-panel cost/sensitivity and bootstrap, DSR and PBO procedures, subject to input support. |
| Dataset and calendar handoff | Phase 02B INT binds lineage in quarantine and its existing bridge rejects gaps. INT-CAL proves a separate synthetic scheduled-closure adapter. A historical loader with end-to-end qualification and calendar handling needs separate review. |

[Phase 03B strategy spec](https://github.com/2013tib-droid/Xauusd/blob/e30c5b858e33864d0147e0abd68bfdbbdf36a53d/docs/PHASE_03B_STRATEGY_SPEC.md) · [Phase 03C validation protocol](https://github.com/2013tib-droid/Xauusd/blob/4d0b52b1ef15fcc23638f6d2339f77d75a3d2120/docs/PHASE_03C_VALIDATION_PROTOCOL.md)

## Execution manifest

| Key | Current value or required evidence |
|---|---|
| Manifest state and identifier | BLOCKED. Proposed experiment ID pattern `phase04-xauusd-<dataset-digest-prefix>-<config-digest-prefix>-<revision>`. Store full digests with the unique ID. Assign fold, candidate, scenario and holdout-run IDs. |
| Required dataset identity | Pending. Provider legal entity, feed/server, instrument identity and contract/lot/tick specifications, schema/version, data types and bid/ask convention, UTC range and source availability. Need M5/M15 features from qualified, causal base data and an execution feed sufficient for fills and costs. |
| Qualification | Pending. Source approved for acquisition and terms for storage/analysis, immutable raw lineage, record reconciliation, UTC/DST and timestamp audit, ordering and duplicates, missing/outlier adjudication, bid/ask and cost suitability, independently reviewed calendar and acceptance verdict. Stop or re-register coverage for a materially shorter sample before outcomes are viewed. |
| Dataset fingerprints | Pending. Record SHA-256 per raw object, normalized partition, derived series and manifest, trusted pin/signature and identity of verifier. Record transform/config SHAs, counts per month/timeframe, rejects and gap disposition. Bind both file-byte and ordered input/availability hashes. |
| Calendar | Pending. Exact broker/server/instrument session schedule with UTC and dated DST offsets, holiday/closure source and evidence availability, digest and version. Only fully supported closures exempt gaps. Verify no look-ahead, partial closed-minute handling and replay continuity through valid closures. Resolve INT-CAL F03/F05 and quarantine propagation before adoption. |
| Approved engine | `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b`. Record effective engine tree and parity against this reference at the eventual integration SHA. |
| Strategy registry | `e30c5b858e33864d0147e0abd68bfdbbdf36a53d` source baseline. Record effective registry tree, `configs/phase_03b.v1.json` hash and immutable candidate identity. |
| Research | `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120` engineering, evidence `dfd230c56f276f0e1d335758caa75c49feedd6f5`. Start from `configs/phase_03c.v1.json` and v1 walk-forward schema. Final settings, seeds, fold/holdout boundaries, cost model, trade rules and candidate family are pending approved pre-registration. |
| Outputs | Dataset/closure/eligibility audit, frozen manifest, full attempts including failures, per-fold OOS predictions and fills, equity/drawdown and period returns, cost and stability summaries, code/env hashes, independent review and locked holdout report. |
| Reproducibility | Clean commit, dependency versions and OS, commands with private inputs referenced by hash, deterministic seeds, session/time/calendar policies, explicit bid/ask/fill assumptions, input and output SHA-256 manifests. Re-run development evidence from the manifest. Preserve original holdout run with reviewer attestation. |
| Authorization | Explicit owner decisions for acquisition scope, dataset/provider acceptance, verified calendar and historical handoff, Phase 04 experiment execution and separate single-use holdout release. No clearance is implied by an IQA result or merge. |

Use the synthetic verification in the [handoff](XAUUSD_CONSOLIDATED_READINESS_HANDOFF.md) and the [proposed protocol](PHASE_04_RESEARCH_PROTOCOL.md). Historical replay depends on a separately reviewed adapter that checks the manifest and eligibility before consuming inputs.
