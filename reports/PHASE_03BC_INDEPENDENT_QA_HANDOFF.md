# Phase 03B/03C — Independent QA Handoff

> **Ringkasan (ID).** Celah independensi RC-IQA-02 / F-04 / B-07 untuk 03B dan 03C **ditutup** oleh audit ini. Hasilnya: rekayasa 03B dan 03C **PASS WITH LIMITATIONS**, riset sintetis **boleh** di dalam karantina, kandidat integrasi sintetis **kompatibel** (komponen identik byte), dan riset historis Phase 04 **NO-GO**. Dua cacat MEDIUM harus diperbaiki sebelum data nyata dipakai, karena keduanya membuat hasil terlihat lebih baik dari kenyataan: SL yang terlihat tertembus bisa diabaikan, dan posisi terbuka di batas jendela bisa mengubah strategi pemenang. Tidak ada strategi yang lolos; profitabilitas tidak terverifikasi. Tidak ada otorisasi eksekusi historis, optimasi, pilot, sinyal, trading, atau merge.

## 1. Exact audited pins

| Role | SHA | Branch (tip equal at audit time) |
|---|---|---|
| 03B final implementation | `e30c5b858e33864d0147e0abd68bfdbbdf36a53d` | `codex/phase-03b-iqa` |
| 03C final implementation (evidence commit; engineering `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120`) | `dfd230c56f276f0e1d335758caa75c49feedd6f5` | `codex/phase-03c-iqa` |
| Synthetic integration candidate | `d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe` | `codex/xauusd-integration-rc` |
| Reference: master log v1.2 / v1.3 | `a3d19acd…` / `db4e6ba5…` | `main` (log read, not modified) |
| Reference: integration IQA / consolidated readiness | `7428e846…` / `db349632…` | — |
| Read-only equivalence note | `0875b37609a9d770d619d1d0e9b838f47834e63d` (draft #14, CI fix) | descends from `d8bccd5`, changes only `.github/workflows/pages.yml`, research tree `f4ff7db5` identical. The verdicts carry to it. Not audited as a moving tip. |

Ancestry: `cc58fcf → e30c5b8 → a7c1fc9 → 529cbda → 274c7a6 → 17b2bf7 → 4d0b52b → dfd230c`; merge `8cefe91` = `18f7510` + `dfd230c`; then `97d4419 … d8bccd5`. Neither `dfd230c` nor `d8bccd5` is on `main`. Full log: `reports/phase_03bc_iqa/reproduction_and_integration.txt`.

## 2. Verdicts

| Decision | Verdict | Basis |
|---|---|---|
| **Phase 03B engineering** | **PASS WITH LIMITATIONS** | Independent oracles and perturbation pass. Open: IQA-03BC-01 (MEDIUM), IQA-03BC-06 (LOW). |
| **Phase 03C engineering** | **PASS WITH LIMITATIONS** | Folds, partition, isolation, registry, gates, metrics and statistics pass. Open: IQA-03BC-01 (M1), IQA-03BC-02 (MEDIUM). |
| **Synthetic research eligibility** | **ELIGIBLE WITH LIMITATIONS**, inside research quarantine | Synthetic outputs are software-correctness artefacts only. Quarantine is label-based (IQA-03BC-03). Any new synthetic study must disclose 01/02/04/05. |
| **Synthetic integration compatibility** (`d8bccd5`) | **COMPATIBLE** | 72 added paths, 0 modified/deleted. Audited components blob-identical. Protected engine/`web`/tools trees unchanged. Frozen registry `6baa1d4c…` byte-identical. Parity 9/420/30,000. Merge to `main` remains governed by the separate CI/protection gates (not re-audited). |
| **Phase 04 historical research readiness** | **NO-GO — BLOCKED / NOT AUTHORIZED** | Framework gaps 01–05, protocol defects 07 and 10, and external gates (qualified data, calendar, news archive, explicit authorization) |

Independence: authored by a separate Claude QA session. Oracles, fixtures and adversarial tests were written independently. Implementer suites were used only as a baseline (198 passed at `d8bccd5`) and as a mutation comparator. This closes **RC-IQA-02 / F-04 / B-07 for 03B and 03C**; 05A v2 is out of scope and remains open.

## 3. Findings

| ID | Sev. | Affected SHA | Summary | Class | Blocks |
|---|---|---|---|---|---|
| IQA-03BC-01 | MEDIUM | `e30c5b8`, `dfd230c`/`d8bccd5` | After a late/missing open quote, a bar that shows the SL was crossed is ignored. The `DATA_GAP` exit at market books +22.40 instead of −24.00. | Framework | Non-synthetic use |
| IQA-03BC-02 | MEDIUM | `4d0b52b`→`d8bccd5` | An open position at the window cut voids the whole candidate. 18/49 compositions change the winner (2 to a different candidate). Fold 8 aborts at the holdout boundary (supersedes F-08 LOW). | Framework + protocol | Phase 04 |
| IQA-03BC-03 | LOW | `dfd230c`/`d8bccd5` | Quarantine is `source == "synthetic"`; `source_sha` is a caller label (carries RC-IQA-03) | Framework + protocol | Phase 04 |
| IQA-03BC-04 | MEDIUM | `dfd230c`/`d8bccd5` | Walk-forward hard-codes CLEAR news; rulebook §7 cannot be represented | Framework | Phase 04 |
| IQA-03BC-05 | MEDIUM | `dfd230c`/`d8bccd5` | Unbounded candidate grid accepted; no minimum trades for selection; DSR/PBO/bootstrap and the `statistics` config are never consumed | Framework + protocol | Phase 04 |
| IQA-03BC-06 | LOW | `e30c5b8` | Research sizing duplicates `engine.size_position` (`CLAUDE.md` single source). Research is stricter; the engine can exceed budget at a knife-edge. | Governance | Decision |
| IQA-03BC-07 | MEDIUM | `db34963` docs | F-06 reconciled: code consistently uses calendar/365 with seed default 0; the Phase 04 proposal says √252 and seed 20261206 | Protocol | Phase 04 |
| IQA-03BC-08 | INFO | `dfd230c` | Portfolio daily/weekly lockouts are not applied inside walk-forward; positions > 1 is a dead path | Design | Disclose |
| IQA-03BC-09 | INFO | `e30c5b8` | Entry requires `available_at == closes_at` exactly | Design | Adapter must state its convention |
| IQA-03BC-10 | MEDIUM | `db34963` docs | F-07 confirmed: the holdout is **not pristine**. The 2026-03 partition was processed before the rules were committed on 2026-12-03. | Protocol | Phase 04 |

Each finding's reproduction, expected and observed behaviour, impact and minimum remediation are in the [03B report](PHASE_03B_FINAL_INDEPENDENT_QA.md) §3, the [03C report](PHASE_03C_FINAL_INDEPENDENT_QA.md) §2 and the [validity review](PHASE_03BC_RESEARCH_VALIDITY_REVIEW.md) §2–3.

## 4. Independent test and mutation evidence

| Item | Result |
|---|---|
| Independent suite | 141 tests (79 for 03B, 54 for 03C, 8 strict-xfail finding reproductions) |
| `e30c5b8` | 79 passed, 1 xfailed (IQA-03BC-01), 7 skipped (03C-only) |
| `dfd230c` / `d8bccd5` | 133 passed, 8 xfailed each |
| Mutation (30 planted defects at `d8bccd5`) | independent 26/30 initial, 30/30 final after strengthening; implementer suites 29/30 (miss M30) |
| Registries | `6baa1d4c…` and `969d244c…` regenerated byte-identically; 10/10 archived checksums |
| Parity | 9 cases / 420 trades / 30,000 bars; no JS port of the research layer |

Reproduce everything from pinned SHAs: `bash scripts/phase03bc_iqa/run_iqa.sh <workdir>`. To run one pin: `IQA_CANDIDATE_ROOT=<checkout> python3 -m pytest -q scripts/phase03bc_iqa`. The suite lives outside `tests/` on purpose: `main` lacks `xauusd/research`, and the `pages.yml` gate collects `tests/`.

## 5. Minimum remediation scope (engineering, before any non-synthetic run)

1. **IQA-03BC-01:** worst-of exit using available bar evidence in `research/replay.py` and `phase03c/execution.py`, plus a regression test. No change to engine or JS.
2. **IQA-03BC-02:** an explicit, uniform window-cut censoring rule in `walk_forward._attempt`; truncate-and-censor at `HOLDOUT_START` for fold 8; record censored trades.
3. **IQA-03BC-04:** a point-in-time news filter injected through the manifest (hashed), keeping `UNKNOWN` → no trade.
4. **IQA-03BC-05:** an allowlisted, capped candidate family recorded as the DSR trial count; a minimum-trade selection floor; a reviewed acceptance runner that reads the `statistics` block.
5. **IQA-03BC-03:** dataset-manifest binding (content hash, Phase 02B qualification, quarantine flag) and checkout-derived `source_sha`.
6. **IQA-03BC-06:** an owner decision: a documented exception, or unify on rational floor sizing in `engine.size_position` (with fixture regeneration and parity).

Each change requires re-freezing the registry under a new config version and a separately authored delta IQA. The strict xfails in `test_iqa_findings.py` will turn into XPASS failures when fixed, which forces this register to be updated.

## 6. Remaining research gates (Phase 04 stays blocked)

1. Engineering remediation 01–05 with delta IQA.
2. Protocol re-freeze: one Sharpe calendar/annualization pair and one seed (07); the censoring rule (02); the trial family and selection floor (05); news archive chronology (04); the adapter availability convention (09); and a standalone vs portfolio statement (08).
3. Holdout: treat it as confirmatory only and record designer/operator exposure attestations (10). Under rulebook §8, a prospective post-freeze demo/forward period is the decisive OOS gate.
4. External gates unchanged: qualified provider and tick bid/ask dataset (02B), verified broker calendar, news archive, reviewed historical loader with quarantine binding, and explicit written owner authorization for each of acquisition, dataset, execution and single-use holdout.
5. Validation order per rulebook §8 (backtest → demo → live 0.25% → full risk) cannot be shortened.

## 7. Scope statement

No historical data, broker, network market access, optimisation, holdout, pilot, signal or trading. No implementation code was modified, and no branch other than this QA branch was written. Linux and Python 3.13 only; native Windows was not run.

## 8. MASTER LOG UPDATE (proposed delta for v1.4 — the canonical file was not edited)

```
### 6 December 2026 — Independent 03B/03C final QA
Source: Claude independent QA (separate session from implementer); branch claude/xauusd-03bc-independent-qa-hfzv8m, commit = the commit that adds this handoff (head of that branch at publication).
Pins: 03B e30c5b858e33864d0147e0abd68bfdbbdf36a53d; 03C dfd230c56f276f0e1d335758caa75c49feedd6f5 (engineering 4d0b52b1); synthetic RC d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe (components byte-identical; also carries to CI-only descendant 0875b376).
- Verdicts: 03B engineering PASS WITH LIMITATIONS; 03C engineering PASS WITH LIMITATIONS; synthetic research ELIGIBLE WITH LIMITATIONS (quarantine); synthetic integration COMPATIBLE; Phase 04 NO-GO.
- Closes RC-IQA-02 / F-04 / B-07 for 03B and 03C (05A v2 still open).
- Evidence: 141 independent tests (03B pin 79 pass + 1 xfail; 03C/RC 133 pass + 8 strict xfail); independent 26/30 initial, 30/30 final after strengthening; implementer suites 29/30 (miss M30); registry 6baa1d4c and 969d244c reproduced; parity 9/420/30,000.
- MEDIUM: IQA-03BC-01 observed SL breach ignored after late quote (+22.40 vs -24.00); IQA-03BC-02 window-cut censoring changes selection (18/49; supersedes F-08 LOW); IQA-03BC-04 news hard-coded CLEAR; IQA-03BC-05 unbounded candidates, statistics unwired; IQA-03BC-07 Sharpe/seed is a protocol defect, code consistent (F-06); IQA-03BC-10 holdout not pristine (F-07).
- LOW: IQA-03BC-03 label-only quarantine (RC-IQA-03); IQA-03BC-06 duplicate sizing vs engine.size_position. INFO: 08 portfolio not in walk-forward; 09 exact-close entry.
- No implementation change, historical execution, optimisation, holdout access, pilot, signals, trading or merge.
Phase register: 03B "Independent QA PASS WITH LIMITATIONS (IQA-03BC-01/06 open)"; 03C "Independent QA PASS WITH LIMITATIONS (IQA-03BC-01..05 open)"; 04 add "03BC framework remediation 01-05 + protocol re-freeze 02/05/07/10".
Next actions: Codex remediation 01-05 on a new 03BC branch, then separately authored delta IQA; owner decision on IQA-03BC-06; protocol re-freeze before any Phase 04 authorization.
Change log: | 1.4 | 2026-12-06 | Independent 03B/03C QA; independence gap closed; Phase 04 framework/protocol blockers added. |
```

Reports: [03B](PHASE_03B_FINAL_INDEPENDENT_QA.md) · [03C](PHASE_03C_FINAL_INDEPENDENT_QA.md) · [Validity](PHASE_03BC_RESEARCH_VALIDITY_REVIEW.md) · evidence [`phase_03bc_iqa/`](phase_03bc_iqa/) · suite [`scripts/phase03bc_iqa/`](../scripts/phase03bc_iqa/)
