# Phase 03C — Final Independent QA (QuantLab research framework)

> **Ringkasan (ID).** Kerangka riset 03C pada `dfd230c5` (identik byte dengan komponen di kandidat integrasi `d8bccd57`) diaudit secara independen. Konstruksi fold, partisi train/test, embargo, isolasi state antar fold/kandidat/run, gate holdout dan registry kandidat, metrik, statistik, serta batas risiko portofolio terbukti benar dengan oracle sendiri, tes perturbasi, dan 30 mutan. Klaim perbaikan R1/R2 bertahan. Namun ada empat celah yang **memblokir Phase 04**: (1) satu posisi terbuka di batas jendela membatalkan seluruh skor kandidat sehingga pemilihan pemenang bisa berubah (bias seleksi; fold 8 malah berhenti total), (2) karantina dataset hanya berupa label string, (3) berita di walk-forward di-hard-code CLEAR sehingga blackout §7 tidak bisa dimodelkan, (4) enumerasi kandidat tak dibatasi dan perangkat statistik multiple-testing tidak tersambung ke runner. Verdict: **PASS WITH LIMITATIONS untuk riset sintetis; Phase 04 NO-GO.**

| Item | Value |
|---|---|
| Audited 03C implementation | `dfd230c56f276f0e1d335758caa75c49feedd6f5` (`codex/phase-03c-iqa`). Engineering content final at `4d0b52b1`. `dfd230c` adds evidence only. |
| Intermediate pins (not re-audited) | `a7c1fc92` original, `529cbda3` revision ("R1" in the master log, research evaluation FAIL), `274c7a6d` evidence, `17b2bf76`/`4d0b52b1` walk-forward integration ("R2", PASS) |
| Integration pin | `d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe`. `xauusd/research` tree `f4ff7db5…` is identical at `dfd230c` and `d8bccd5`. |
| Config digests | 03C config `812fa749088716fe3fed6876b9e410c68342ba2a7465327e727f7e3ed4690566`. Strategy config hash `6779bd7d…ad2`. |
| Frozen registry | `walk_forward_registry --source-sha 4d0b52b1…` regenerated at `d8bccd5`: SHA-256 `6baa1d4c625f772cb4781e7c55be385f46e6dd38e34712a2e2fdd2b210b2ce8d`, byte-identical. 03C experiment registry regenerated: `969d244c…`, identical. 10/10 archived checksums OK. |
| Auditor / scope | Separate Claude QA session. Synthetic and in-memory only. Holdout never loaded. |

## 1. Results by assessment area

| Area | Independent evidence (`test_iqa_03c_research.py`, 54 tests) | Result |
|---|---|---|
| Multi-resolution alignment | Tick and M1 streams generated from the same minute path as the strategy candles. Entry-wait boundary 59.999999 / 60 / 60.000001 s. Tick gap > 60 s → `DATA_GAP`. M1 bar touching both levels → `STOP`, `ambiguous`, `TICK_ORDER_UNAVAILABLE`, loss = planned risk. | PASS. **M1 path shares IQA-03BC-01.** |
| Portfolio and exposure limits | Trade cap exact boundary (25.000001 > 25 rejected). Second order `POSITION_LIMIT`. Duplicate order ID rejected after release. Exposure union known answer. | PASS |
| Risk aggregation and sizing | Uses the 03B `RiskGate` (verified in the 03B report). Every account starts at 10,000 with trade ID 1 and plan equity 10,000. | PASS |
| Drawdown controls | Daily lock at exactly −1.00% (9,900.00) locks, −0.9999% does not. Intraday recovery does not unlock. The next UTC day unlocks. Weekly lock after three losing days. Invalid or out-of-order marks rejected without mutation. | PASS (INFO-03BC-08: not applied inside walk-forward) |
| Strategy registry restrictions | Tampered config JSON, `S06`, a strategy swap, timeframe 1, path-like ID, foreign source SHA, wrong execution hash, duplicate IDs, mixed initial equity, unfrozen dict, post-freeze `object.__setattr__`, unregistered `resolve`, non-hex source SHA all rejected. | PASS |
| Candidate enumeration | Any number of arbitrary parameter variants is accepted (IQA-03BC-05). | **FAIL → MEDIUM (Phase 04)** |
| Walk-forward folds | 8 folds equal an independently computed quarterly calendar. Contiguous test slices. The last fold ends at `HOLDOUT_START`. Five config tamperings rejected. Shifted, embargo-free, wider-warmup and tuple "folds" → `UNAPPROVED_FOLD`. | PASS |
| Train/validation/test separation | Partition equals the oracle on 4,000 random observations. Disjoint sets. max(train outcome) < cut ≤ min(test availability). | PASS |
| State isolation | Each candidate trained alone equals its row in the joint run. Fold B is identical whether run alone or after other folds and manifests. Manifest order is canonicalised. | PASS |
| Leakage | Shifting every input at or after `test_start − embargo` by +40 USD leaves training records and the winner identical, while the test trace changes. Shifting old training inputs by −25 USD changes training but leaves the test record byte-identical when the winner is unchanged. | PASS |
| Parameter selection boundaries | Known answer: max finite score, ascending-ID tie-break, NaN/±inf/None excluded, empty → `None`. | PASS. **Censoring defect: IQA-03BC-02.** |
| Reproducibility / seeds | Fold output digest identical under `PYTHONHASHSEED` 1, 2, 4242 in separate processes. `block_ci` reproducible per seed and different across seeds. | PASS |
| Result integrity | `trade_metrics` rejects unreconciled costs, positive MAE, zero risk, NaN, inverted times and duplicates. Sharpe, Sortino, drawdown and exposure known answers. | PASS |
| Dataset qualification gate | `historical`, `Synthetic`, trailing space, `None`, bytes → `Blocked`. Holdout flag and holdout rows → `FINAL_HOLDOUT_LOCKED`. | PASS for labels. **IQA-03BC-03: provenance absent.** |
| Synthetic quarantine | Outputs carry `SYNTHETIC_SOFTWARE_CORRECTNESS`, `historical_validation: BLOCKED`, `NO QUALIFIED STRATEGY`. | PASS WITH LIMITATIONS |

## 2. Findings

### IQA-03BC-01 — MEDIUM — 03C M1 replay ignores an observed stop breach (shared with 03B)

Affected `dfd230c5`/`d8bccd57`, `phase03c/execution.py` `feed_minute`/`_quote`. Reproduction: `test_03bc_01_m1_observed_stop_breach_is_not_ignored`, probe `probe_03c_late_quote_stop.py`. Long, planned loss USD 24.00. After a late minute-opening quote, the next M1 bar has bid low 1990.00 below SL 1997.20 and is logged `MINUTE_IGNORED / M1_COVERAGE_UNVERIFIED`. The next quote exits `DATA_GAP` at 2003.00 for **+USD 22.40**. The `fallback: EXECUTION_COVERAGE_MISSING` flag is recorded, but the P&L enters expectancy and selection unchanged. Remediation: as in the 03B report. In tick mode no bar evidence is consulted, so `DATA_GAP` at market is a disclosed assumption; a worst-of-market-and-SL rule is the conservative alternative.

### IQA-03BC-02 — MEDIUM — Open position at a window edge voids the candidate and can change selection (supersedes F-08)

| | |
|---|---|
| Affected SHA | `4d0b52b1` → `dfd230c5` → `d8bccd57`. `walk_forward._attempt` (`INCOMPLETE_POSITION` → `score=None`), `_inputs` (holdout raise). |
| Reproduction | `test_03bc_02_open_trade_at_cut_does_not_change_selection`, `test_03bc_02_fold8_outcome_crossing_holdout_is_censored_not_fatal`. Sweep `probe_03c_censor_sweep.py`, output `reports/phase_03bc_iqa/censor_flip.txt`. |
| Expected | Censoring one trade at a window edge should be explicit and applied equally to all candidates. It should not decide which candidate is selected, and it should not abort a fold. |
| Observed | Any position open at the training cut makes the whole attempt `UNSUCCESSFUL`, so earlier closed trades are discarded and the candidate leaves the selection pool. In a 7×7 sweep of training compositions, **18 of 49 change the fold winner** when only the final position is left open: 16 to *no selection*, 2 to a *different* candidate (`S05-M15` → `S03-M15`). In fold 8, any input whose outcome reaches 2025-01-01 raises `FINAL_HOLDOUT_LOCKED` for the entire fold. |
| Impact | Selection survivorship. On real data, with 120-minute holds, positions open at month-boundary cuts are routine. The selected candidate would depend on whether it happened to be flat at the cut. The frozen synthetic registry is unaffected because its fixtures always close their positions. |
| Classification | Framework defect (walk-forward runner). The censoring rule is also a Phase 04 protocol gap (F-08). |
| Minimum remediation | Pre-register one rule: close at the last in-window executable quote with a `WINDOW_CUT` reason, or score closed trades only and record the censored trade. Apply it identically to every candidate. For fold 8, truncate inputs at `HOLDOUT_START` and censor instead of raising. Keep the raise for any input whose *availability* is in the holdout. Add both reproductions as regression tests. |

### IQA-03BC-03 — LOW (Phase 04 blocking) — Quarantine and source identity are labels, not provenance

Affected `dfd230c5`/`d8bccd57`. `qualification_gate` accepts any rows passed with `source="synthetic"`. Reproduction: `test_03bc_03_unprovenanced_rows_are_refused` (arbitrary non-generated prices accepted). `source_sha` is a caller argument checked only for format. The frozen registry reproduces byte-identically at `d8bccd5` while labelled `4d0b52b1`, so the registry proves *content* equivalence, not *checkout* identity. This carries RC-IQA-03 forward. Remediation before Phase 04: bind each run to a qualified dataset manifest (content hash, Phase 02B qualification record and quarantine status) and derive `source_sha` from the checkout.

### IQA-03BC-04 — MEDIUM (Phase 04 blocking) — Walk-forward cannot apply the news blackout

`walk_forward._attempt` hard-codes `news=clear_synthetic_news`. The manifest seals `CONSTANT_CLEAR_V1`, and `run_fold` has no news parameter (`test_03bc_04_…`). This is correct and disclosed for synthetic work. But rulebook §7 (flat 15 minutes around high-impact releases, FOMC 30/60) cannot be represented in any walk-forward result, so any historical result would include trades the rulebook forbids. Remediation: inject a point-in-time news filter bound into the manifest hash. Keep `UNKNOWN` → no trade.

### IQA-03BC-05 — MEDIUM (Phase 04 blocking) — Unbounded candidate family; multiple-testing controls not wired

* `CandidateManifest` accepts any valid `Config` per candidate. A 200-variant `stop_atr` grid freezes without complaint (`test_03bc_05_manifest_rejects_unregistered_parameter_grid`). Nothing binds candidates to `phase_03b.v1.json` or records the trial family.
* Selection maximises mean net USD per closed trade with no minimum trade count, so one lucky trade can win a fold. The frozen registry selects `S04-M15` in 8/8 folds on 1–4 training trades.
* `block_ci`, `deflated_sharpe`, `pbo` and `paired_deltas` are called by no runner. The `statistics` block (`seed`, `bootstrap_block`, `bootstrap_draws`, `pbo_blocks`) is never read (`test_03bc_05_statistics_configuration_is_consumed`). `registry.evaluate({}, …)` reports every criterion `NOT COMPUTABLE`.

The library functions themselves are correct (DSR matches an independent Bailey–López de Prado reference to 1e-9; PBO and bootstrap known answers). Remediation: an allowlisted candidate family with a cap, recorded as the DSR trial count; a minimum-trade selection floor; and a reviewed runner that computes the acceptance panel from the `statistics` block. All of these must be frozen before any outcome is viewed.

### INFO-03BC-08 — Portfolio controls are outside the standalone walk-forward

Daily 1% and weekly 3% lockouts and the aggregate cap are correct in `Portfolio` but are not applied to walk-forward accounts (`risk_lockout: NOT_APPLICABLE_STANDALONE`). With `positions = 1`, any open reservation rejects the next one, so the aggregate path is effectively single-position. State is in memory and lost on restart, as documented by the implementer. Standalone results therefore overstate what a rulebook-compliant account could trade on losing days.

## 3. R1/R2/R3 claims at the final pin

| Master-log label | Claim | Independent check at `dfd230c`/`d8bccd5` | Status |
|---|---|---|---|
| R1 (`529cbda`, 03C-IQA) | Callback walk-forward reused state and admitted the unregistered ID `external` (FAIL) | The callback utility remains as `protocol.run_fold` ("non-authoritative legacy"). The integrated `walk_forward.run_fold` takes no callbacks or accounts. | Superseded; the legacy utility must not be used for evidence |
| R2 (`4d0b52b`, IQA-R1) | Account isolation, registry integrity, walk-forward PASS; freeze READY | Isolation, order independence, registry tampering, leakage perturbation and the frozen digest all pass independently. Mutants M11–M18, M25, M28 and M30 are killed. | **Holds**, plus IQA-03BC-02/05 |
| R3 ("synthetic scope") | No separate R3 artefact exists in the repository. The master log reconstructs it from conversation reports. | Treated as the RC IQA `7428e84` synthetic-scope verdict (A4/A9/A10), reproduced here | Holds for the synthetic scope only |
| Implementer IQA-01…09 (`529cbda`) | Qualification closed, numeric domains, fold binding, M1 ordering, rational portfolio, trade validation, DSR basis, cost stress, drawdown scope | Each re-tested with independent fixtures (§1). DSR basis: verified. Cost stress: known answer. | Verified |

## 4. Verdict

| Decision | Verdict |
|---|---|
| **Phase 03C engineering** (`dfd230c5`, equivalent at `d8bccd57`) | **PASS WITH LIMITATIONS** for the synthetic contract. IQA-03BC-01 and IQA-03BC-02 (MEDIUM) are engineering defects to fix before any non-synthetic run. IQA-03BC-03/04/05 are Phase 04 gating gaps. |
| Strategy qualification | NO QUALIFIED STRATEGY |
| Profitability | NOT VERIFIED |

Companion reports: [03B](PHASE_03B_FINAL_INDEPENDENT_QA.md) · [Research validity](PHASE_03BC_RESEARCH_VALIDITY_REVIEW.md) · [Handoff](PHASE_03BC_INDEPENDENT_QA_HANDOFF.md)
