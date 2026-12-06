# XAUUSD QuantLab release gate matrix (independent)

Audited readiness SHA **`db34963263e0fba6b97bb37e4cae55ea58af22b5`**, reviewed 2026-12-06 UTC. Companion to the [independent readiness review](XAUUSD_CONSOLIDATED_READINESS_IQA.md). Finding IDs (F-xx) refer to that review. Blocker IDs (B-xx) refer to the [blocker register](XAUUSD_FINAL_BLOCKER_REGISTER.md).

A gate is **GO** only when every listed evidence item exists for the exact SHA, and the owner has authorized it where required. Passing CI is never treated as approval.

## 1. Top-level gates

| Gate | Decision | Evidence that exists | Missing (blocker IDs) |
|---|---|---|---|
| G1 Consolidated documentation | **CONDITIONAL PASS.** GO for an owner-reviewed docs-only PR after corrections. NO-GO as the authoritative gate record as it stands. | Pins, links and 19 runs verified. Authorization boundaries correct. | F-03 R3 status, F-04 QA labelling, F-06 protocol, F-01 CI gap (B-01, B-03, B-14) |
| G2 Integration into `main` | **NO-GO** | All seven candidates merge cleanly in order. Parity and fixtures hold on the integrated tree. | Required gate red from step 2 and step 4 (B-01, B-02). No branch protection (B-15). Implementer-only QA for 03B/03C/05A (B-07, B-08). Owner UAT retest (B-09). |
| G3 Windows/MT5 diagnostic pilot | **NO-GO (BLOCKED)** | R5.1 independent PASS WITH LIMITATIONS (Linux synthetic). Plan arithmetic and code guards verified. | R5.1 §8 items 1–8 (B-10, B-11, B-12). R51-IQA-01/02/03 disposition (B-13). Doc fixes F-09/10/11 (B-14). Owner authorizations A and B (B-16, B-17). |
| G4 Historical research (Phase 04) | **NO-GO (BLOCKED, NOT AUTHORIZED)** | 03C freeze reproducible. Fold plan verified. Holdout and historical code locks verified. | Data, calendar, loader, independent QA, protocol fixes, authorization (B-02, B-04 – B-08, B-18 – B-22) |
| G5 Actionable signals | **NO-GO** | Diagnostic-only architecture confirmed | G4 outcome, feed contract, risk approval, 05A v2 independent QA, owner release (B-08, B-23) |
| G6 Production trading | **NO-GO** | None | G4, G5 and rulebook §8 staging (backtest → demo → live 0.25% → full) (B-24) |

## 2. Release sequence (package steps), re-assessed

| Step | Source → target | Package status | Independent decision | Change versus package |
|---|---|---|---|---|
| 1 | Readiness docs → `main` | Pending owner PR approval | **GO after corrections** (F-03, F-04, F-06), then owner approval | Corrections required |
| 2 | INT-CAL #11 → `main` | F01 plus failing check | **NO-GO.** IQA-F01 HIGH reproduced at full depth. Merging turns every later `main` run red. | Raising checkout depth is not a fix. Move the provenance assertion out of `tests/`. |
| 3 | HDR2 readiness `264b7948` → `main` | Awaiting independent R3/readiness and cut-44 disposition | **Independent QA complete** (`3f87c03`, `8cb2a05`: PASS WITH LIMITATIONS). Merge **NO-GO** until F-01 is fixed and owner approval is given. Operational stages **NO-GO** until the owner desktop gate is passed. | Blocker moves from Independent QA to Owner/Native |
| 4 | 03B then 03C → `main` | Owner synthetic sign-off | **NO-GO.** The gate fails on `jsonschema` (F-01). QA is implementer-authored (F-04). | Add CI fix and independent QA |
| 5 | 05A v2 then 05B UAT-R1 → `main` | v2 QA plus owner retest | **NO-GO.** The gate fails on `fastapi` (F-01). No independent v2 disposition. Owner UAT retest pending. | Add CI fix |
| 6 | 05C R5.1 via reviewed integration | Divergence plus pilot gates | **NO-GO for merge** (depends on 5). The dashboard overlap merges cleanly (F-12), so only a combined browser retest is needed. | Downgrade "divergence" to a retest |
| 7 | Future historical sources | Absent | **NO-GO** | Unchanged |

**Ordering note.** The 05C pilot runs from the audited pin (`5acf8ec6`) on an isolated host. It does not depend on steps 1–7. Neither does the HDR2 owner desktop gate, which runs from `3eb7bd9a`/`264b7948`. Integration work and operational validation can proceed in parallel.

## 3. Integration verification record (trial merge, not pushed)

| Check | Tree | Result |
|---|---|---|
| Textual merge, 7 candidates in order | `18f7510` + INT-CAL + HDR2 + 03B + 03C + 05A + 05B + 05C | Clean (0 conflicts) |
| Path overlap with `main` | Each candidate against `main` since merge base | 0 shared paths (package claim confirmed) |
| 05B and 05C shared path | `web/quantlab/src/dashboard.ts` | Disjoint hunks, clean |
| JS↔Python parity, engine regression | Integrated | PASS (9 cases, 420 trades, 30,000 bars) |
| Fixture currency | Integrated | PASS (0-line diff) |
| Dataset guard | Integrated | PASS |
| Required gate replica (`requirements-data.txt` only) | Integrated | **FAIL: 6 collection errors** (`jsonschema` ×1, `fastapi` ×5) |
| INT-CAL `test_protected_baseline`, full depth | `18f7510` + INT-CAL | **FAIL** (`rev-list --merges` non-empty) |
| Full-dependency suite `pytest tests/ scripts/test_phase_02b_alt2.py` (realtime pins, `jsonschema`, `httpx`) | Integrated | **1,100 passed, 5 failed, 5 skipped, 3 xfailed** (603 s). Failures: INT-CAL F01 ×1, and 4 that need `web/quantlab/dist`. After `npm ci && npm run build`, the 4 pass. The 5 skips are the known R3 characterization skips. **No new cross-component regression.** [Log](xauusd_consolidated_readiness_iqa/integration_full_dependency_pytest.txt) |
| `npm test --prefix web/quantlab` (13 cases, includes `tsc`) | Integrated (merged `dashboard.ts`) | PASS 13/13 |

**Reading.** With the right dependencies and the dashboard build step, the integrated code passes. The only real defect is INT-CAL F01. Everything else that fails comes from the required gate's environment (F-01): missing pins and the missing `npm` build step that the dedicated 05C workflow performs before pytest. The fix for F-01 must therefore also build the dashboard.

## 4. Assurance evidence reuse

| Component | Independent QA reused | Separately authored | Still valid after integration? |
|---|---|---|---|
| 02A engine | #6 delta | Yes | Yes. Parity holds on the integrated tree. |
| 02B INT | #9 (`51c5fae1`) | Yes | Yes, as quarantine evidence |
| 02B INT-CAL | `cfa845dc` | Yes | Conditional (synthetic). F01 must be fixed first. |
| 02B HDR2 R3 and readiness | `3f87c03a`, `8cb2a05f` | Yes (two, concordant) | Yes. No implementation change between R3 and readiness. |
| 03B | `e30c5b85` "IQA" | **No** (implementer) | Not independent assurance |
| 03C | `274c7a6`, `dfd230c5` "IQA" | **No** (implementer) | Reproducibility confirmed independently. Causal and leakage logic is not independently audited. |
| 05A v1/v2 | `ab2088d1` "IQA" | **No** (implementer) | Not independent assurance |
| 05B UAT-R1 | `edb95580` | Yes | Yes. The UAT-01 hunk is unaffected by the 05C merge. A combined retest is still required. |
| 05C R5.1 | `3239619552`, `9027966d` | Yes | Yes, for the Linux synthetic scope |
