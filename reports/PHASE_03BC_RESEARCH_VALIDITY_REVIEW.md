# Phase 03B/03C — Statistical and Research Validity Review

> **Ringkasan (ID).** Ulasan ini memisahkan *cacat kerangka* (kode yang harus diperbaiki) dari *cacat protokol Phase 04* (dokumen yang harus dibekukan ulang). Tidak ada look-ahead maupun kebocoran data yang ditemukan; tes perturbasi masa depan dan perturbasi periode test lulus. Masalah utamanya ada di tempat lain: censoring di batas jendela yang membiaskan seleksi, kandidat yang tak dibatasi tanpa kontrol multiple-testing, berita yang di-hard-code, dan holdout yang **tidak dapat disebut murni**. Isu Sharpe √252 vs 365 dan seed 20261206 vs 0 adalah cacat dokumen protokol Phase 04, bukan cacat kode. Semua bukti di sini sintetis.

Pins: 03B `e30c5b85`, 03C `dfd230c5`, integration `d8bccd57`. Phase 04 proposal documents were read at `db349632` (`reports/PHASE_04_*.md`). Consolidated findings F-06/F-07/F-08 were taken from `690457a2`.

## 1. Bias and leakage assessment

| Topic | Evidence | Disposition |
|---|---|---|
| Look-ahead | Future-perturbation on 6 configurations: every signal and execution event up to the cut is byte-identical. The open quote cannot reach the same bar's decision. H1 uses only completed hours (oracle). Donchian, contraction and previous-bar context use strictly earlier bars. Mutants M01, M02, M03 and M12 killed. | **No defect.** |
| Data leakage (train/test) | Partition oracle on 4,000 observations. Shifting every post-cut input leaves training and selection unchanged. Old-training perturbation leaves test byte-identical. Mutants M11 and M13 killed. | **No defect.** |
| Warmup | Test warmup feeds candles from the 7 days before `test_start + embargo` (overlapping late training) into features only. Accounts start flat at 10,000. This is causal reuse of inputs, not of outcomes. | No defect; disclose |
| Selection bias | Highest mean USD per closed trade, ascending-ID ties. No minimum trade count; 1–4 training trades decide every frozen fold. Candidates with an open position at the cut are dropped (IQA-03BC-02). | **Framework defect (02) + protocol gap (05)** |
| Survivorship | Single instrument, so no universe survivorship. *Candidate* survivorship exists through censoring: 18/49 sweep compositions change the winner. | Framework defect (02) |
| Overlapping trades / fold boundaries | `max_positions = 1` per account, so no intra-account overlap. Test slices are contiguous and disjoint. Rolling training windows overlap earlier test slices, which the protocol permits; no fold selects on its own test. | No defect |
| Outcome censoring | `Input.outcome_end` for market events is their own availability, so outcome-based purging is a no-op. Trade-level purge happens only by voiding the attempt. Fold 8 aborts at the holdout boundary. | Framework defect (02); F-08 **upgraded LOW → MEDIUM** on selection evidence |
| Multiple testing / overfitting | DSR, PBO and block bootstrap are correct as library functions (independent DSR reference to 1e-9; PBO 0.0 / >0.5 known answers; bootstrap coverage sane). None is wired into a runner. The manifest accepts unbounded parameter grids. | Framework gap + protocol defect (05) |
| Transaction costs | Known-answer cost reconciliation at three slippage/commission levels. Sizing includes slippage and commission. Cost stress is fixed-fill (labelled). Cost sensitivity at the *selection* stage is not run. | No defect; Phase 04 must re-simulate as its protocol says |
| News / blackout | Constant CLEAR inside walk-forward (IQA-03BC-04). Rulebook §7 cannot be represented. | Framework gap, Phase 04 blocking |
| Conservative fill assumption | SL wins on ambiguous bars (03B legacy and 03C M1, mutants M06/M22 killed). **But an observed SL breach is ignored after a late quote** (IQA-03BC-01). | Framework defect (01) |

## 2. Reconciliation of previously identified issues

### Sharpe annualization (F-06, part 1)

* **Code** (`phase03c/metrics.py:93,108`) annualizes *consecutive calendar-day* UTC marks by √`periods_per_year`. The config sets 365. Calendar continuity is enforced: gapped marks raise (independent test).
* **Phase 04 proposal** (`PHASE_04_STRATEGY_ACCEPTANCE_CRITERIA.md` at `db349632`) says "daily … times sqrt(252) … include eligible zero-return days".
* An independent numeric check on one synthetic return stream: trading-day Sharpe × √252 = **0.994**; the code's convention (calendar series incl. weekend zeros × √365) = **1.010**; mixing a calendar series with √252 = **0.840**. That last one understates by √(252/365) = 1/1.2035 against the ≥ 1.0 threshold.
* **Disposition:** the framework is internally consistent (calendar/365). The defect is in the Phase 04 protocol, which pairs √252 with a calendar that includes zero-return days. **Phase 04 protocol defect, not a framework defect.** Fix by freezing one pair, calendar/365 or trading-day/252, and re-versioning the config hash before pre-registration. Mutant M19 (hard-coded √252) is killed by the independent suite.

### Bootstrap seed (F-06, part 2)

* `block_ci(seed=0)` default. Config `statistics.seed = 0`. The Phase 04 proposal says 20261206.
* **New fact:** the `statistics` block is never read by any runner, and `block_ci` is never called (IQA-03BC-05). Seed 0 is therefore a coincidence of defaults, not a frozen setting. The proposal's day-clustered paired bootstrap is unimplemented, as the proposal itself acknowledges.
* **Disposition:** Phase 04 protocol defect (inconsistent value) **plus** framework gap (no wired consumer). Freeze one seed in a re-versioned config and make the reviewed runner read it. Mutant M20 (seed ignored) is killed.

### Fold-8 censoring (F-08)

Reproduced and extended: the fold-8 abort is one instance of IQA-03BC-02. Severity is raised from LOW to MEDIUM because the same mechanism changes winner selection in every fold, not only fold 8. Classification: framework defect (runner) plus protocol gap (unstated rule).

### Holdout purity (F-07)

* The code lock holds for the integrated runner: holdout rows, holdout flag and moved holdout start are refused (mutant M16 killed).
* The configured holdout is 2025-01-01 → 2026-12-01. Repository evidence shows this period was **already handled**: `docs/DATA_PIPELINE_RUNBOOK.md` on `codex/phase-02b-historical-data` (`f8198a93`) processes a 2026-03 partition (2026-03-08 → 2026-03-15) with a pinned SHA-256. The S01–S05 rules and `phase_03b.v1.json` were first committed in `cc58fcf5` on **2026-12-03**, after the holdout window ended. Designers could therefore have seen holdout-period market behaviour before specifying the rules.
* **Disposition: the intended historical holdout is NOT pristine and must not be described as such.** No repository evidence can attest designer or operator non-exposure. Treat the 2025–2026 holdout as confirmatory only. Per rulebook §8, a prospective post-freeze demo/forward period must be the decisive out-of-sample gate. Phase 04 protocol defect.

### Registry freeze and candidate provenance

The frozen registry `6baa1d4c…` reproduces byte-for-byte at `d8bccd5`, and the manifest hash binds candidate configs, scoring, news fixture and `source_sha`. However, `source_sha` is an argument: the same bytes reproduce at `d8bccd5` labelled `4d0b52b1`. This proves content equivalence of the research tree (verified separately by tree hash `f4ff7db5`), not checkout identity. It is part of IQA-03BC-03.

## 3. Framework defects vs Phase 04 protocol defects

| ID | Severity | Framework (code) | Phase 04 protocol (documents) | Blocks synthetic? | Blocks Phase 04? |
|---|---|---|---|---|---|
| IQA-03BC-01 Observed SL breach ignored after a late quote | MEDIUM | Yes (03B replay, 03C M1) | Adapter must state quote availability | No (fixtures unaffected) | **Yes** |
| IQA-03BC-02 Window-edge censoring changes selection / fold 8 abort | MEDIUM | Yes (walk-forward) | Yes (censoring rule, F-08) | No (disclosed) | **Yes** |
| IQA-03BC-03 Label-only quarantine and source identity | LOW | Yes | Dataset manifest binding (B-19) | No | **Yes** |
| IQA-03BC-04 News hard-coded CLEAR | MEDIUM | Yes | §7 blackout modelling | No (declared) | **Yes** |
| IQA-03BC-05 Unbounded family; statistics unwired; no trade floor | MEDIUM | Yes | Trial family, DSR N, selection floor | No | **Yes** |
| IQA-03BC-06 Duplicate sizing implementation | LOW | Yes (governance) | — | No | No (decision needed) |
| IQA-03BC-07 Sharpe 252/365 and seed mismatch (F-06) | MEDIUM | No (code consistent) | **Yes** | No | **Yes** |
| IQA-03BC-08 Portfolio lockouts not applied in walk-forward | INFO | Design | State whether results are standalone | No | Disclose |
| IQA-03BC-09 Entry requires exact close availability | INFO | Design | Adapter availability convention | No | Disclose |
| IQA-03BC-10 Holdout not pristine (F-07) | MEDIUM | No | **Yes** | No | **Yes** |

## 4. Independent executable evidence

| Suite | Pin | Result |
|---|---|---|
| Independent (`scripts/phase03bc_iqa`, 141 tests) | `e30c5b85` (03B only) | 79 passed (03B module) · 1 strict xfail (IQA-03BC-01) · 7 skipped (03C-only reproductions) |
| Independent | `dfd230c5` | 133 passed · 8 strict xfail |
| Independent | `d8bccd57` | 133 passed · 8 strict xfail |
| Implementer 03B/03C suites (baseline only) | `d8bccd57` | 198 passed |
| Frozen walk-forward registry | `d8bccd57` | `6baa1d4c…` byte-identical; 03C experiment registry `969d244c…` identical; 10/10 archived checksums |
| JS ↔ Python parity | `d8bccd57` | 9 cases, 420 trades, 30,000 bars. No JS port of `xauusd/research` exists, and the engine/`web` trees are unchanged from `main` `18f7510`. |
| Hash-seed independence | `d8bccd57` | identical fold digest under `PYTHONHASHSEED` 1/2/4242 |

Each xfail was confirmed with `--runxfail` to fail for exactly its stated reason, and each is pinned with `raises=`.

## 5. Focused mutation testing

30 single-point mutants were planted at `d8bccd57`. Each was planted in a fresh `git archive` export; the candidate checkout was never modified. Harness: `scripts/phase03bc_iqa/mutate.py`. Raw results: `reports/phase_03bc_iqa/mutation_initial.json` and `mutation_final.json`.

| Suite | Killed |
|---|---|
| Independent, initial pass | **26/30** |
| Independent, final pass (after strengthening tests in response to the initial survivors) | **30/30** |
| Implementer 03B/03C suites (198 tests) | **29/30** |

| ID | Planted defect | File | Independent (initial) | Independent (final) | Implementer |
|---|---|---|---|---|---|
| M01 | lookahead: Donchian includes current bar | `features.py` | killed | killed | killed |
| M02 | H1 built from a partial hour | `features.py` | **survived** | killed | killed |
| M03 | previous-bar context replaced by current bar | `features.py` | killed | killed | killed |
| M04 | stale candle accepted | `features.py` | killed | killed | killed |
| M05 | entry on a delayed close | `signals.py` | **survived** | killed | killed |
| M06 | optimistic TP-before-SL on ambiguous bar | `replay.py` | killed | killed | killed |
| M07 | lot rounded up over budget | `risk.py` | killed | killed | killed |
| M08 | slippage omitted from sizing | `risk.py` | killed | killed | killed |
| M09 | news gate fails open on UNKNOWN | `risk.py` | killed | killed | killed |
| M10 | config accepts fast >= slow EMA | `config.py` | killed | killed | killed |
| M11 | training embargo removed | `phase03c/protocol.py` | killed | killed | killed |
| M12 | test-period candles leak into warmup | `phase03c/walk_forward.py` | killed | killed | killed |
| M13 | training sees full input (test leakage) | `phase03c/walk_forward.py` | killed | killed | killed |
| M14 | tie-break reversed | `phase03c/protocol.py` | killed | killed | killed |
| M15 | quarantine label check weakened | `phase03c/protocol.py` | killed | killed | killed |
| M16 | holdout rows admitted | `phase03c/walk_forward.py` | killed | killed | killed |
| M17 | candidate config hash not verified | `phase03c/manifest.py` | **survived** | killed | killed |
| M18 | duplicate candidate IDs admitted | `phase03c/manifest.py` | killed | killed | killed |
| M19 | Sharpe annualization hard-coded | `phase03c/metrics.py` | killed | killed | killed |
| M20 | bootstrap ignores seed | `phase03c/statistics.py` | killed | killed | killed |
| M21 | loss lockout boundary off by one | `phase03c/portfolio.py` | killed | killed | killed |
| M22 | M1 ambiguity resolved to target | `phase03c/execution.py` | killed | killed | killed |
| M23 | entry wait boundary inclusive | `phase03c/execution.py` | killed | killed | killed |
| M24 | tick coverage gap ignored | `phase03c/execution.py` | killed | killed | killed |
| M25 | closed trades shared across accounts (state reuse) | `phase03c/execution.py` | killed | killed | killed |
| M26 | late quote forwarded (03B outer guard) | `replay.py` | **survived** | killed | killed |
| M27 | mutable signal snapshot | `signals.py` | killed | killed | killed |
| M28 | unapproved folds admitted | `phase03c/protocol.py` | killed | killed | killed |
| M29 | missing candle not detected | `features.py` | killed | killed | killed |
| M30 | duplicate event identity admitted | `phase03c/walk_forward.py` | killed | killed | **survived** |

**Survivors and what they mean.** A mutation score is not an approval. The survivors are reported here because they show where each suite was blind.

* **M02 (partial-hour H1) and M05 (entry on a delayed close)** survived the initial independent suite. On gap-free, hour-aligned fixtures with on-time closes, these mutants are observationally equivalent. The final suite adds a mid-hour start with a mid-stream gap, and a close published 30 s late. Both are specification properties, not tests tailored to the mutant's text.
* **M17 (per-candidate config hash not verified)** survived initially because the outer manifest seal catches a naive tamper: a redundant safeguard. It is killed once the adversary also recomputes the manifest seal (`test_resealed_manifest_with_tampered_config_rejected`). The two hashes are independent defences, and both are now exercised.
* **M26 (03B replay forwards late quotes)** looked redundant, because `Execution.on_quote` re-checks lateness. It is not equivalent: forwarding clears a newer pending entry when an older quote is published late at the signal instant. The final suite tests this.
* **M30 (duplicate event identity admitted) survives the implementer suites.** No implementer test feeds a duplicated tick/candle into the integrated runner. That guard is the only defence against double-counted inputs, so this is a real gap in the implementer evidence, closed by the independent `test_duplicate_event_identity_rejected`.
* Because the final 30/30 was reached after reacting to the survivors, it overstates blind detection power. The honest blind figure is the initial 26/30. The mutant set covers the highest-risk boundaries named in the audit brief (look-ahead, leakage, censoring gates, registry, sizing, cost and fill conservatism, lockouts, reproducibility). It is not exhaustive.

## 6. What this review does not establish

No historical data was read and no strategy was optimised. Nothing here indicates edge or profitability: synthetic P&L figures are software-correctness artefacts. Native Windows execution of the suite was not performed (Linux, Python 3.13). The calendar-aware 03B path (opt-in `MarketCalendar`) was not independently re-derived beyond the missing-candle and partial-hour tests; it rests on implementer evidence that was not contradicted.
