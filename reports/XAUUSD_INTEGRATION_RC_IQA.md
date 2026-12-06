# XAUUSD QuantLab: independent QA of the synthetic integration candidate (Track A)

Targeted independent QA of the synthetic integration candidate. It reuses the consolidated readiness review (`690457a2`) and the component audits it cites, and it re-runs only what the candidate changed or claims. It does not re-audit 02A, 02B-INT, 03B or 03C as components.

Nothing here authorizes a merge, historical execution, a pilot, actionable signals, trading or deployment. No implementation file was modified. No PR was opened or updated.

> **Ringkasan (ID).** Kandidat sintetis `d8bccd57` benar secara rekayasa untuk lingkup sintetis: silsilah, jalur terlindungi, paritas JS↔Python, hash bukti, dan registry beku semuanya terbukti ulang. Namun kandidat ini **gagal di gate wajib "Situs & Uji"** (tes tidak bisa dikoleksi tanpa `jsonschema`), dan klaim "independently reviewed" untuk 03B/03C belum benar. Verdict: **PASS WITH LIMITATIONS untuk riset sintetis; merge ke `main` NO-GO.**

## 1. Audited reference

| Item | Value |
|---|---|
| Candidate branch | `codex/xauusd-integration-rc` |
| **Audited SHA** | **`d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe`** (equals the remote branch head at audit time) |
| Implementation pin | `97d4419270648493379612864b0c141725a80c01`. Three later commits (`9fcee62`, `b74a4c9`, `d8bccd5`) change only the four handoff reports (+103 lines, verified by `git diff 97d4419 d8bccd5`). |
| Main baseline | `18f7510802f4fc8bde244564a787fe4e9377bdd9` (ancestor). Current `main` is `cdc536e4`, two docs-only commits ahead (master log). The candidate does not touch that file. |
| Readiness input | `db34963263e0fba6b97bb37e4cae55ea58af22b5`, with its independent review `690457a2ffc6bbeef60e74151297312af67bfbd7` |
| Review date | 2026-12-06 UTC |
| Environment | Linux container, CPython 3.12.3, Node 22.23.5. Two clean venvs: **gate replica** (`requirements-data.txt` only, as `pages.yml` installs) and **dedicated replica** (`requirements-data.txt` + `jsonschema==4.26.0`, as `xauusd-integration-qa.yml` installs). |

## 2. Verdict

| Scope | Verdict |
|---|---|
| **Synthetic integration (engineering, synthetic research scope)** | **PASS WITH LIMITATIONS.** Lineage, protected paths, parity, dataset guard, holdout and source gates, evidence hashes and the frozen registry all reproduce. Limitations: RC-IQA-02, RC-IQA-03. |
| **Integration into `main`** | **NO-GO.** RC-IQA-01 (HIGH): the candidate fails the repository's required "Situs & Uji" job at collection. Also open: B-07 (no independent 03B/03C audit), B-15 (no branch protection), and no PR-event run exists. |
| Owner synthetic acceptance | Not given. It must be scoped to synthetic research only and must not rely on the 03B/03C "IQA" label (RC-IQA-02). |

## 3. Checks

| # | Check | Method | Result |
|---|---|---|---|
| A1 | Ancestry | `git merge-base --is-ancestor`, `git log --first-parent` | **PASS.** One merge (`8cefe91` = `18f7510` + `dfd230c`). It brings exactly 8 commits: `cc58fcf`, `e30c5b8` (03B), `a7c1fc9`, `529cbda`, `274c7a6`, `17b2bf7`, `4d0b52b`, `dfd230c` (03C). Then `97d4419` adds the dedicated workflow. |
| A2 | Excluded tips absent | Ancestry of 11 branch tips | **PASS.** None of 05A (`683fff5`, `16fe479`), 05B (`6c37159`, `ecbbb8d`), 05C (`5acf8ec`), INT-CAL (`e9b5ffb`, `e601b10`), dashboard QA (`69b4506`), HDR2 (`3eb7bd9`, `264b794`) or readiness (`db34963`) is an ancestor. `3cc6137` (INT) is present only because it is already in `main`. |
| A3 | Protected paths | `git diff --name-status 18f7510 d8bccd5`, tree-hash comparison | **PASS.** All 72 changed paths are **additions** (0 M/D/R). Tree hashes are identical to `main` for `xauusd/engine.py`, `indicators.py`, `metrics.py`, `data.py`, `xauusd/data_pipeline`, `web`, `tools`, `scripts`. `pages.yml` is unchanged. |
| A4 | Research freeze / registry | Regenerated `walk_forward_registry --source-sha 4d0b52b…`; `sha256sum -c` | **PASS.** Byte-identical to the archive, SHA-256 `6baa1d4c625f772cb4781e7c55be385f46e6dd38e34712a2e2fdd2b210b2ce8d`. 10/10 archived checksums OK (`phase_03c_iqa` 5, `phase_03c_iqa_r1` 5). Config: holdout `2025-01-01`→`2026-12-01`, 8 folds `2023-01-01`→`2025-01-01`. |
| A5 | Python suite (dedicated replica) | `pytest tests/ scripts/test_phase_02b_alt2.py -rsxX` | **PASS.** 589 passed, 3 xfailed, 0 skipped. This matches the claim and hosted run 47627047468. |
| A6 | Python suite (**gate replica**) | `pytest tests/ -q` with `requirements-data.txt` only | **FAIL (exit 2).** `tests/test_phase_03c_walk_forward.py:9 from jsonschema import validate` → `ModuleNotFoundError`. That aborts collection. If the file is ignored: 516 passed, 11 skipped (all `jsonschema`), 3 xfailed. Main `18f7510` in the same venv: 335 passed, 9 skipped, 3 xfailed, exit 0. **See RC-IQA-01.** |
| A7 | JS/Python parity | `parity.mjs`, `engine_regression.mjs`, `make_fixture.py` + `git diff --exit-code web/tests/` | **PASS.** 9 cases, 420 trades, 30,000 bars. 68 JS cases (48 + 14 + 2 + 4). The fixture is unchanged after regeneration. `web/build.sh` builds. |
| A8 | Dataset guard | `check_dataset_commit.py`, plus 4 adversarial commits in a disposable clone | **PASS.** Clean tree accepted. `data/XAUUSD_M15.csv`, `data/raw/x.parquet`, `reports/sneaky.csv` and `data/x.bi5` were all rejected. |
| A9 | Holdout and source gates | `probes/probe_a_research_gates.py` (12 checks) | **PASS.** `historical`, `Synthetic`, `None` and a `str` subclass whose `__eq__` always returns True are all rejected `HISTORICAL_QUALIFICATION_UNAVAILABLE`. `holdout=True`, a moved holdout start, and a walk-forward input crossing `2025-01-01` are rejected `FINAL_HOLDOUT_LOCKED`. A fold shifted by one day is rejected `UNAPPROVED_FOLD`. The last approved fold ends at `HOLDOUT_START`. |
| A10 | Generated-only input | Same probe | **PASS WITH LIMITATION.** Enforcement is by `source == "synthetic"` label and date bounds, not by provenance (RC-IQA-03). |
| A11 | Historical execution / actionable paths | Import graph and `grep` of the 72 added files | **PASS.** `xauusd/research` imports only the standard library and `xauusd.engine.CONTRACT_SIZE`. It does no file I/O except reading `configs/phase_03c.v1.json`. It has no network, `subprocess`, `MetaTrader5`, `order_send`, `data_pipeline` or `realtime` import. `actionable` in `replay.py` is the synthetic simulator's fill predicate, not a signal path. The added workflow is push-only with `contents: read` and no deploy job. |
| A12 | Expected failures | `-rxX`, marker inspection, report cross-check | **PASS.** The three failures are all `strict=True` and inherited byte-for-byte from `main` (§4). |
| A13 | Hosted CI evidence | `gh api …/actions/runs?head_sha=`, job logs | **CONFIRMED.** 47627047468 (`d8bccd5`, push, success, `589 passed, 3 xfailed`). 47626720159 (`b74a4c9`, success). No `pull_request` run exists for any RC SHA, because no PR exists. |

## 4. Expected failures and dispositions

All three are strict xfails inherited unchanged from `main`. They come from the Phase 02B-INT independent audit (`51c5fae1`, `reports/PHASE_02B_INT_INDEPENDENT_QA.md` §3). They are **not** the INT-CAL findings of the same number (see RC-IQA-04).

| Test | INT finding | Severity | Disposition | Effect on this candidate |
|---|---|---|---|---|
| `test_iqa_reconcile_schema.py::test_reconcile_published_jsonl` | INT IQA-F01: `reconcile()` raises `TypeError` on published JSONL decimals | MEDIUM | Open. Locked by strict xfail. Cross-provider reconciliation only works on in-memory bars. | None. Reconciliation is outside the synthetic research path. It blocks any historical qualification that relies on reconciling published outputs (B-06). |
| `test_iqa_adapters.py::test_bi5_empty_partition_is_handled` | INT IQA-F03: an empty BI5 partition raises `EOFError` | MEDIUM | Open. Strict xfail. Fail-closed. | None for synthetic scope. Required before Dukascopy-style acquisition (B-05/B-06). |
| `test_iqa_adapters.py::test_xm_zero_real_volume_placeholder_consistent` | INT IQA-F02: `"0"` maps to null while `"0.0"` maps to 0.0 | LOW | Open. Strict xfail. | None. Volume is not used by the engine CSV. |

Strict mode means a silent fix turns the suite red (XPASS). That is the correct lock.

## 5. Findings

| ID | Severity | Status | Finding |
|---|---|---|---|
| RC-IQA-01 | **HIGH** | OPEN | The candidate cannot pass the required repository gate. `pages.yml` installs only `requirements-data.txt`, and `tests/test_phase_03c_walk_forward.py` imports `jsonschema` at module level, so collection aborts (exit 2). The parity and fixture steps of that job would then be skipped. The dedicated workflow installs `jsonschema==4.26.0`, which hides the failure. `XAUUSD_INTEGRATED_CANDIDATE_VERIFICATION.md` calls Situs & Uji "an independent release gate" but does not say that it fails at this SHA. This is consolidated F-01/B-01 made concrete. It is a new **hard failure** relative to `main`, and the jsonschema-dependent skips grow from 9 to 11. |
| RC-IQA-02 | MEDIUM | OPEN (carries F-04/B-07) | The merge commit `8cefe91` is titled "Stage independently reviewed synthetic research stack", and the remediation report links the 03B/03C "IQA" reports as verdicts. Those audit commits (`e30c5b8`, `274c7a6`, `dfd230c`) share the implementer's authorship. The consolidated review already ruled them not independent (F-04). This audit re-verified reproducibility and the gate boundaries (A4, A9). It did **not** audit causal features, metrics, statistics or fold isolation in depth, so B-07 remains open. |
| RC-IQA-03 | LOW | OPEN (inherited, relates to F-07/B-19) | "Generated-only input" is a label check. `qualification_gate` accepts any data passed with `source="synthetic"` whose timestamps fall before `2025-01-01`. That is correct for this phase, because no loader exists. But a future historical loader (B-19) must bind dataset identity and quarantine status, not a string. |
| RC-IQA-04 | INFO | OPEN | Two different findings both carry the ID "IQA-F01": the INT reconcile defect (MEDIUM, strict xfail here) and the INT-CAL shallow-checkout defect (HIGH). Handoffs and the master log should qualify them as INT-IQA-F01 and INT-CAL-IQA-F01. |

The parity, registry and guard claims in the candidate's verification report were reproduced exactly. No discrepancy was found in the reported counts (589/3/0, 68 JS cases, 9/420/30,000, `6baa1d4c…`).

## 6. Remaining blockers and minimum remediation

| Blocker | Minimum remediation | Owner of action |
|---|---|---|
| RC-IQA-01 / B-01 | One reviewed CI change to `pages.yml`. Install `jsonschema==4.26.0`, either inline or by adding it to `requirements-data.txt`. Then obtain a hosted **pull_request** run of Situs & Uji on the RC (or its refreshed head) with 589 passed and 0 unexpected skips. If 05A/05B are integrated later, the same change must add the realtime pins and the `web/quantlab` build (as consolidated F-01 states). Do not skip or `importorskip` the module to get green. | Engineering, then owner approval of the CI change |
| B-07 | Targeted independent audit of 03B/03C causal features, `partition`/`run_fold` isolation, metrics and statistics. Reuse the existing tests. | Independent QA |
| B-15 | Branch protection on `main`, with Situs & Uji required and review required | Owner (repository setting) |
| Owner | Synthetic-only acceptance, recorded against `d8bccd57`, after the three items above | Owner |

## 7. Evidence

The raw outputs are in [`xauusd_integration_iqa/evidence/`](xauusd_integration_iqa/evidence/), and the probe sources are in [`xauusd_integration_iqa/probes/`](xauusd_integration_iqa/probes/):

- `rc_int_pytest.txt`: the dedicated replica, 589/3.
- `rc_situs_pytest.txt`: the gate replica, collection error.
- `rc_situs_pytest_ignorewf.txt`: the gate replica without the walk-forward file, 516/11/3.
- `base_situs_pytest.txt`: `main` in the gate replica, 335/9/3.
- `rc_parity_evidence.txt`, `rc_guard.txt`, `rc_guard_probe.txt`, `probe_a.txt`.
- Hosted run 47627047468 (job 146010772021).

[Calendar QA](XAUUSD_INT_CAL_REMEDIATION_IQA.md) · [Dashboard and collector QA](XAUUSD_DASHBOARD_COLLECTOR_INTEGRATION_IQA.md) · [Release gate matrix](XAUUSD_INTEGRATION_RELEASE_GATE_MATRIX.md)
