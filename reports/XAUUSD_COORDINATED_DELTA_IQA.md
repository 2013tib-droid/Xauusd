# XAUUSD QuantLab — coordinated independent delta QA

> **Ringkasan (ID).** Audit independen atas kandidat remediasi terkoordinasi, dijalankan pada SHA persis. Ke-13 kegagalan arsip 03BC diterima: semuanya perubahan kontrak yang sah atau fixture usang, dan invariannya dibuktikan ulang dengan bukti eksekusi baru, termasuk fixture padat dengan pemenang berskor berbeda. Kasus stop +USD22,40 kini −USD24,00. Writer SQLite dan API realtime yang sebenarnya lolos 36 kasus adversarial. R51-IQA-01/02/03 tertutup. Kandidat terintegrasi setara byte demi byte dengan komponennya, dan CI hosted hijau di SHA persisnya. Masih terbuka: **DQA-R-01 (MEDIUM)**, yaitu jalur stop optimistis saudara 03BC-01 saat quote pembuka hilang atau tidak cocok. Ini memblokir Phase 04, tetapi tidak berpengaruh pada data sintetis. Lalu **RT-DQA-01 (LOW)** rollback seluruh file, **DC-IQA-01** ketersediaan kolektor di host target, dan tata kelola: main tidak diproteksi, dan PR #11 belum diverifikasi pada basis terkini. Persetujuan engineering **bukan** otorisasi operasional. Tidak ada sinyal, demo, pilot, data historis, atau trading.

## 0. Scope and pins

| Role | SHA |
|---|---|
| Canonical master log v1.8 | `cde6a1bc785d5fabb6607f8dabf58505774ed855` (read, not modified) |
| Prior IQA, integration | `7428e8467bc20074aa76d17fb9c7afaa684e6bdf` |
| Prior IQA, 03B/03C | `120ffc4718617df520a74644a36e7c0c97fda498` |
| Prior IQA, realtime v2 | `0f7d2cc548ce4ecc4fd751f5523ee3504c303f70` |
| Remediation reports | `f699000df06e16721bd7377c78e9f94cdc6aa0db` |
| **Research candidate** | `7888e6d5b6339fe160e355217fcebaa0bbe29cef` |
| **Realtime candidate** | `625e4f02e018acdd02ac3a5a0973a6f9ac590e8b` |
| **Collector contract candidate** | `a417d0cb0945ba11b04ba76b96ef78ad89a9e318` |
| **Integrated candidate** | `98950e3d194cbbfce5953ae4b4951ae242cf2d30` |
| Previous collector remediation | `6e2608d3606c370e38e149f414faf08a1bebf0f1` (collector code byte-identical in `a417d0c`) |
| R5.1 baseline (DC-IQA-01 arm B) | `69b45062ebb8b615b46f200c28a078e71b4e503c` |
| QA branch | `claude/xauusd-coordinated-delta-qa-rci7sq` |

Environment: Linux container, 4 vCPU, Python 3.13.18, pinned `requirements-data.txt` plus the candidates' extras, Node 22, Chromium (Playwright 1.65.3). Every candidate ran in its own detached worktree.

**Audit-only.** No implementation file, PR, workflow, branch setting or the canonical master log was modified. No historical execution, optimization, holdout access, broker connection, demo, pilot, signal or trade took place. Everything added on the QA branch lives under `scripts/coordinated_delta_iqa/` and `reports/`.

Detailed reports:
- [XAUUSD_03BC_DELTA_IQA.md](XAUUSD_03BC_DELTA_IQA.md), Tracks A and B
- [XAUUSD_REALTIME_WRITER_DELTA_IQA.md](XAUUSD_REALTIME_WRITER_DELTA_IQA.md), Track C
- [XAUUSD_COLLECTOR_RESIDUAL_IQA.md](XAUUSD_COLLECTOR_RESIDUAL_IQA.md), Track D
- [XAUUSD_ENGINEERING_RELEASE_GATE_MATRIX.md](XAUUSD_ENGINEERING_RELEASE_GATE_MATRIX.md), Track E
- Evidence: [xauusd_coordinated_delta_iqa/evidence/](xauusd_coordinated_delta_iqa/evidence/)

## 1. Executive verdict

| Verdict | Result |
|---|---|
| Research engineering | **PASS WITH LIMITATIONS** |
| Synthetic research eligibility | **ELIGIBLE WITH LIMITATIONS** |
| Realtime writer safety | **PASS WITH LIMITATIONS** |
| Synthetic integration eligibility | **ELIGIBLE WITH LIMITATIONS** |
| Collector safety | **PASS WITH LIMITATIONS** |
| Collector availability | **OPEN** (DC-IQA-01) |
| Engineering merge readiness | **NO-GO** on governance. The code is ready for *reviewed* integration. |
| Phase 04 historical readiness | **NO-GO** |
| Native operational readiness | **NO-GO** |
| Actionable signal readiness | **BLOCKED** |

All previously reported MEDIUM research and realtime findings are closed for their reported vectors. One new MEDIUM finding (DQA-R-01) is a pre-existing sibling of 03BC-01. It does not affect synthetic results, because the generator produces no late or missing opening quotes: 0 of 160,326. It must be fixed before any historical or market replay. No regression was found.

**Recommendation.** Proceed to *reviewed* integration of `98950e3` once the governance blockers in §6 are cleared. Fix DQA-R-01 in parallel, since it gates Phase 04, not synthetic integration. After that, start separately authorized data qualification. No further whole-scope audit cycle is warranted. Only targeted verification of the DQA-R-01 fix and of DC-IQA-01 target-host evidence remains.

## 2. The 13 archived 03BC failures

The untouched archive from `120ffc4` ran against `7888e6d`, `98950e3` and the previous integration `12db284`. With `--runxfail`, each gave **128 passed, 13 failed**. Under strict markers, each gave 122 passed, 1 xfailed and 18 failed, of which 6 are strict XPASSes: the 03BC-01 ×2, 03, 04 and 05 ×2 reproductions no longer reproduce. All 13 failures stop at the new provenance gate (`SYNTHETIC_RECIPE_REQUIRED`) before reaching their invariant assertion. Each invariant was therefore re-proved independently on the new interface.

| # | Archived node | Claim | Independent evidence | Disposition |
|---|---|---|---|---|
| 1 | holdout flag and holdout rows blocked | contract change | `FINAL_HOLDOUT_LOCKED` for the flag, a candle published 1 s late, a quote at the cut and a holdout row in fold 7 | **Accepted** |
| 2 | duplicate event identity rejected | obsolete fixture | `duplicate event identity` raised by `_inputs`. Duplicate rows passed to `run_fold` are refused by the content gate. | **Accepted** |
| 3 | outcome before availability rejected | obsolete fixture | Replacement re-run. Rejected redundantly by `_inputs` and `partition`. | **Accepted** |
| 4 | fixture is material | obsolete fixture | Own dense fixture: S01 30, S05 50 and S02 20 closed trades. Winner chosen on a distinct score (0.96 vs 0.472). The test replay trades. | **Accepted** |
| 5 | test perturbation cannot change training or selection | obsolete fixture | Test scenario flipped bullish→bearish: training records byte-identical, winner unchanged, test trace changed | **Accepted** |
| 6 | old training perturbation cannot change test | obsolete fixture | First training week changed: S01 training trace changed, same winner, test record identical | **Accepted** |
| 7 | warmup features only, flat start | obsolete fixture | 953 warmup candles. Starts flat at USD 10,000. First trade id 1 at or after scoring start. | **Accepted** |
| 8 | order independence and repeatability | obsolete fixture | Reversed inputs and manifest give an identical fold. Registry identical under three hash seeds. | **Accepted** |
| 9 | candidate attempts isolated | obsolete fixture | Permuted 3-candidate manifest gives identical attempts | **Accepted** |
| 10 | output digest independent of hash seed | obsolete fixture | `5dadd602…6b3173` under `PYTHONHASHSEED` 0, 4242 and 99, matching `SHA256SUMS` | **Accepted** |
| 11 | known answer and tie-break | contract change (30-trade floor) | Floor 29/30/31 → S05 (0.462) / S01 (0.96) / S01. Ties go to ascending ID. NaN and ±inf excluded. | **Accepted** |
| 12 | open trade at cut does not change selection | contract change | Two competing eligible candidates. Censor counts `[1,0,1]`. Scores, statuses, winner and test record identical. | **Accepted** |
| 13 | fold-8 crossing censored, not fatal | corrected defect | 1-min and 5-min candles closing exactly at the cut are discarded and the result is unchanged. Late publication or post-cut observation is still `FINAL_HOLDOUT_LOCKED`. | **Accepted** |

**13/13 accepted, no genuine regression.** Full table with node-level evidence: 03BC report §2.

## 3. Finding closure matrix

| Previous finding | Remediation evidence | Independent verification | Status | Residual severity | Minimum next action |
|---|---|---|---|---|---|
| 03BC-01 late stop credited +22.40 (HIGH) | `late_open` quote gating in 03B `on_candle` and 03C `feed_minute` | +22.40 → −24.00 for long and short, ambiguous bars and both resolutions. Gap fills at the executable open (−41.60). Late TP-only is not credited. Bid/ask sides correct. No new optimistic path in the remediated branch. | **PARTIAL** | MEDIUM (DQA-R-01) | Treat a breach in a complete bar as a stop when the opening quote is missing or mismatched, and on the tick path. Promote the 5 strict xfails to regressions. |
| 03BC-02 censoring and selection | Exclusive-end closed-trade censoring, 30-trade floor, fold-8 discard | Dense fixtures (floor, tail, order, training, warmup), exact boundaries, multiple eligible candidates, OOS replay, tie-break | **CLOSED** (synthetic) | INFO (DQA-R-03/04 reporting) | Report the fold-8 discard count and censored-tail exposure in Phase 04 outputs |
| 03BC-03 dataset provenance | Recipe-bound `run_fold`, content equality, registered recipes | Resealed, partial, unregistered and reordered inputs refused. Quarantine check passes. | **CLOSED** (synthetic) | — | Qualified data loader before Phase 04 |
| 03BC-04 point-in-time news | `NewsFixture.for_fold`, untrusted fixture refused | Custom fixture via `_evaluate_fold`: future-published events ignored, blackout respected | **CLOSED** (synthetic policy) | DEFERRED (real calendar) | Historical calendar qualification |
| 03BC-05 family and statistics | Family cap 10 and allowlist, config-driven bootstrap, CSCV PBO, DSR gate | Cap, allowlist and config attacks refused. Seed consumed (mutant evidence). PBO on 40/41/364/365/366 days. DSR only on a complete 10-member family. | **CLOSED** (code, synthetic) | OPEN (market-replay validation) | Material 10-member run under the approved protocol |
| 03BC-06 sizing duplication | Exact rational `RiskGate` | Knife edge exact. Engine `size_position` epsilon 3×10⁻¹⁰ over budget. | **PARTIAL / DEFERRED** | LOW | Owner decision on consolidation (protected engine) |
| 03BC-07 protocol consistency | `phase_03c.v2.json` and protocol text | √365, seed 0, 2,000 draws, block 5, 8 PBO blocks agree. Thresholds unchanged. | **CLOSED** | — | — |
| 03BC-08/09 design limitations | Documented in protocol | Present | **CLOSED** (documented) | DEFERRED | Portfolio replay before qualification |
| 03BC-10 holdout disclosure | Confirmatory-only holdout, prospective 12-month protocol frozen | Text and hashes verified. No holdout access. | **CLOSED** | — | Owner approval of the prospective protocol |
| Owner USD 100 directive | Protocol §small capital | All scenario elements present. No simulation run. | **PRESERVED** | INFO (§3.2 min-lot reachability) | Report unreachable setups at low risk in Phase 04 |
| RT2-IQA-01 processing/commit deadlines (MEDIUM) | Deadline in prepare, persist, commit and release, and at read | Overrun at each stage, lock contention, backlog, readers inside transactions: never ELIGIBLE after expiry | **CLOSED** (synthetic) | — | Native timing measurement |
| RT2-IQA-02 clock confidence (MEDIUM) | `Deadline.check` trust, offset, uncertainty, max_age, monotonic and wall checks | Forward and backward wall steps, monotonic regression, untrusted, stale sync, uncertainty and offset, at write and at read | **CLOSED** (synthetic) | OPEN (native clock) | OS/NTP and cross-process trusted-clock qualification |
| RT2-IQA-03 checkpoint tampering (MEDIUM) | Journal-bound checkpoint, receipts and audit binding | Archived reproduction is an XPASS. Single and coordinated checkpoint+receipt tampering refused. | **CLOSED** (reported vector) | LOW (RT-DQA-01 whole-file rollback) | External high-watermark and writer liveness |
| RT2-IQA-04 bounded recovery (LOW) | 50,000 events / 20 s cap, fail-closed | Cap verified. Receipts withdrawn before replay. | **PARTIAL** | INFO (RT-DQA-03) | Incremental observed recovery |
| RT2-IQA-05 native prerequisites (LOW) | Synthetic completeness bridge | Faults invalidate and stop. No native producer exists. | **PARTIAL** | OPEN (native bridge) | Native collector→writer bridge, including quiet-minute semantics |
| RT2-IQA-07 regression coverage (LOW) | Archive in CI (292) | 292 rerun on both pins. In-tree copy identical bar the marker. | **CLOSED** | — | Adopt this delta suite into CI |
| DC-IQA-01 collector recovery availability | Recovery commit under capture deadline | Controlled same-host paired comparison: no conclusive difference. Loaded: 3/40 sessions fail-closed. Idle: 0/40. (§5) | **OPEN** | availability (fail-closed) | Target-host measurement in an authorized session |
| R51-IQA-01 ack failure unclassified (LOW) | `CaptureAckFailed`, session stop | Characterization fails for the fix reason. Mutant C2 killed. | **CLOSED** | INFO (cause logged only under persistent lock) | — |
| R51-IQA-02 legacy export of quarantined journal (LOW) | `publication_unconfirmed` staged atomically | R5 replay aborts. Mutant C3 killed. | **CLOSED** | INFO (pre-fix quarantines; incidental TypeError) | Deployment control for legacy clients |
| R51-IQA-03 recovery lacks deadline (INFO) | `deadline_ns=capture_deadline()` | Characterization fails. Mutant C1 killed. | **CLOSED** | — | — |
| CAL-IQA-R-01 / RC-IQA-01 provenance and CI on main | Drafts #13/#14, PR #11 head only | Not on main. No required checks. | **OPEN** | governance | Owner adoption and protection |
| INT IQA-F01/F02/F03 (strict xfails) | Carried by PR #11/INT | Unchanged 3 strict xfails | **CARRIED** (not regressed) | LOW | Resolve in the INT track |

New findings from this audit:

| ID | Severity | Summary | Blocks |
|---|---|---|---|
| DQA-R-01 | MEDIUM | Missing or mismatched late opening quote (03B and 03C M1) and the tick late breach still ignore a stop breached in a complete bar (+22.40). Pre-existing, not introduced. | Phase 04, market replay |
| DQA-R-02 | LOW | Mutation gaps: implementer suites miss S03, S05 (late TP credited), S09 (fold-8 widened) and S16 (seed unused). All are killed by the independent suite. | Adopt the independent suite into CI |
| DQA-R-03 / 04 | INFO | Silent fold-8 discard. Closed-only censoring ignores open-tail loss. | Phase 04 reporting |
| RT-DQA-01 | LOW | A coherent whole-file DB rollback inside the session and window re-exposes ELIGIBLE | Native operation |
| RT-DQA-02 / 03 | INFO | In-process trusted session only. Lifetime event cap. | Native architecture |
| DQA-C-01 / 02 | INFO | No end-to-end collector→writer path. A quiet minute is not representable. | Native bridge |

## 4. Test and mutation evidence

| Suite | Pins | Result |
|---|---|---|
| Implementer full `tests/` | research `7888e6d` | 550 passed, 3 xfailed (local = hosted 47659647402) |
| Implementer full `tests/` | realtime `625e4f0` | 996 passed (hosted 47659881966: 324 + 292) |
| Implementer full `tests/` | integrated `98950e3` | 1,187 passed, 3 xfailed (local = hosted 47660089303) |
| Archived 03BC (`--runxfail`) | `7888e6d`, `98950e3`, `12db284` | 128 passed, 13 failed (all dispositioned) |
| Archived realtime v2 (`--runxfail`) | `625e4f0`, `98950e3` | **292 passed**, incl. 162 matrix cells (76/162 eligible) and 18 boundary cells. Strict: 1 = XPASS(strict) of RT2-IQA-03. |
| Archived R5.1 collector | `6e2608d` / `a417d0c` | 66 / 67 passed, 3 failed = the three R51 characterizations, now failing for the fix reasons |
| Independent research delta | `7888e6d`, `98950e3` | 32 passed, 5 strict xfailed. `--dense`: 4 passed. |
| Independent realtime writer | `625e4f0`, `98950e3` | **36 passed** (actual SQLite writer and API) |
| Independent handoff contract | `a417d0c`, `98950e3` | 20 passed |
| Collector regression (`test_phase_05c_*` + handoff) | `a417d0c` | 184 passed, 5 skipped |
| Parity / registry / quarantine / dashboard | `98950e3` | 9 cases, 420 trades. Registry identical across 3 seeds. Quarantine pass. 13/13 frontend + Chromium. |

Mutation (private copies of `98950e3`; each mutant runs the implementer's focused suites and the independent suite):

| Group | Mutants | Implementer focused | Independent | Union | Notes |
|---|---|---|---|---|---|
| Research (03B/03C stop, selection, provenance, news, family, statistics) | 18 | 14 | 15 fast + 3 dense = **18** | **18/18** | Implementer misses S03, S05 (late TP credited), S09 (fold-8 widened) and S16 (seed unused). S07, S08 and S15 need the dense fixtures. |
| Realtime (clock rules, deadlines, receipts, API binding, epoch, mode) | 21 | 10 | 19 first pass → **21** after 2 targeted tests | **21/21** | R05 and R09 survived the first pass. The added tests encode checks the implementation already declares. |

The independent suite was strengthened after the first research pass (11/18 → 15/18 fast), and the realtime tests after the first realtime pass (19/21 → 21/21). Both passes are retained in evidence (`mutation_research_initial.json`, `mutation_realtime.json`). No mutant was judged equivalent. Tables: 03BC report §5, writer report §5.

## 5. Collector timing disposition (DC-IQA-01)

Protocol predeclared and hashed before the first trial. Arms: B = `69b4506` (R5.1), C = `a417d0c`. 20 randomized pairs under load (L, concurrent with the mutation harness) and 20 idle (I). Same host, venv, workload and 150 ms deadline. Nothing excluded or re-run.

| | L, B | L, C | I, B | I, C |
|---|---|---|---|---|
| Failed sessions / 20 | 1 | 2 | 0 | 0 |
| Misses / recovery calls | 1 / 1,875 | 2 / 1,883 | 0 / 1,957 | 0 / 1,957 |
| p50 / p99 / max ms | 130.90 / 134.60 / 139.68 | 130.48 / 135.13 / 141.53 | 131.01 / 132.36 / 146.85 | 130.83 / 132.27 / 135.91 |

**Disposition: NO CONCLUSIVE DIFFERENCE** under the predeclared rule (Fisher p = 1.0 for L misses). Every miss ended in the fail-closed `RECOVERY_SESSION_LOST` stop. **DC-IQA-01 remains OPEN** pending target-host (Windows/MT5) recovery-latency evidence. The 150 ms deadline and the stop are unchanged, and no relaxation is recommended.

## 6. Blockers

1. **Governance (merge):** `main` is unprotected, with no rulesets and no required checks. The provenance workflow and the RC-IQA-01 CI fix are not on main. PR #11 is green only on its head: its API base is 14 commits behind, its hosted merge parent is 7 behind, and the merge commit has 0 checks. Owner action.
2. **Research (Phase 04):** DQA-R-01 and the tick late-breach path. Qualified data loader, historical calendar and news, material 10-member DSR/PBO, protocol approval, explicit authorization.
3. **Realtime (native):** RT-DQA-01 external high-watermark, OS/NTP clock qualification, cross-process trusted clock, incremental recovery.
4. **Collector (native):** DC-IQA-01 target-host evidence, native collector→writer bridge with quiet-minute semantics, Windows/MT5 timing.
5. **Operational:** demo, pilot, signals and trading each require separate written authorization. Engineering approval is not operational authorization.

## 7. Minimum next actions

1. Owner: protect `main` with required checks. Bootstrap the provenance workflow on an unrelated PR. Adopt the RC-IQA-01 fix.
2. Refresh PR #11 on the current main and obtain hosted checks on the current-base merge commit. Then make a reviewed merge decision for PR #11 and for `98950e3`.
3. Codex: fix DQA-R-01 and the tick path. Promote `scripts/coordinated_delta_iqa/research` (5 strict xfails become regressions) and `test_dqa_realtime_writer.py` into CI. Targeted independent verification of that fix only.
4. Codex: external high-watermark and writer liveness (RT-DQA-01). Design incremental observed recovery and the native bridge.
5. Owner, under separate authorization: target-host recovery latency (DC-IQA-01), then data qualification, then Phase 04 protocol approval.

## 8. MASTER LOG UPDATE (proposed append, v1.9; canonical file not modified)

```markdown
### 6 December 2026 — Coordinated independent delta QA
Source: Claude independent delta QA; tests rerun on exact pins. QA branch claude/xauusd-coordinated-delta-qa-rci7sq, commit fe2625a5594961993d64a9492b071ec2c047335a (reports and evidence).
- Pins: research 7888e6d5b6339fe160e355217fcebaa0bbe29cef, realtime 625e4f02e018acdd02ac3a5a0973a6f9ac590e8b, collector a417d0cb0945ba11b04ba76b96ef78ad89a9e318 (collector code = 6e2608d), integrated 98950e3d194cbbfce5953ae4b4951ae242cf2d30. Hosted 47659647402/47659881966/47657538542/47660089303 verified against exact head_sha; local 550+3x / 996 / 1187+3x reproduced.
- Research: all 13 archived failures accepted with independent evidence (dense fixture, distinct-score winners, floor 29/30/31, censored tail [1,0,1], order/training/warmup probes, registry 5dadd602 across 3 hash seeds). +22.40 → −24.00 confirmed long/short/gap/ambiguous, M15 and M1. New MEDIUM DQA-R-01: missing/mismatched opening quote and tick late breach still ignore a stop breached in a complete bar (+22.40); pre-existing, no synthetic impact (0/160,326 late quotes), blocks Phase 04. 03BC-06 sizing epsilon LOW deferred. Family cap, seed, DSR/PBO, provenance and holdout confirmatory-only verified; full-family market replay not claimed. USD100 directive preserved; not simulated.
- Realtime: actual SQLite writer/API, 36 adversarial cases pass on 625e4f0 and 98950e3; archived 292 pass (76/162 + 18), RT2-IQA-03 strict XPASS. RT2-IQA-01/02/03/07 CLOSED (synthetic), 04/05 PARTIAL. New LOW RT-DQA-01 whole-file rollback; INFO RT-DQA-02 in-process session, RT-DQA-03 lifetime event cap.
- Collector: R51-IQA-01/02/03 CLOSED (characterizations fail for fix reasons; mutants C1–C3 killed). Handoff contract 20 independent probes pass; standalone only, not integrated. DC-IQA-01 same-host paired comparison (20 loaded + 20 idle pairs, B 69b4506 vs C a417d0c): NO CONCLUSIVE DIFFERENCE (loaded misses 1/1875 vs 2/1883; idle 0 vs 0); OPEN pending target-host evidence; 150 ms and fail-closed stop unchanged.
- Integration: 98950e3 tree-equivalent to components; engine unchanged (355673b9); parity 9/420; quarantine; dashboard fail-closed; 3 inherited INT strict xfails carried. PR #11 head green, base 14 behind, merge parent 7 behind, 0 checks on merge commit; main unprotected, no rulesets.
- Mutation: research 18/18 union (implementer 14, independent 18 incl. dense); realtime 21/21 union (implementer 10, independent 21 after 2 targeted tests). Implementer gaps S03/S05/S09/S16 and 11 realtime clock/receipt mutants: adopt independent suites into CI (DQA-R-02, RT2-IQA-07).
- Verdicts: research engineering PASS WITH LIMITATIONS; synthetic research ELIGIBLE WITH LIMITATIONS; realtime writer safety PASS WITH LIMITATIONS; synthetic integration ELIGIBLE WITH LIMITATIONS; collector safety PASS WITH LIMITATIONS; collector availability OPEN; engineering merge NO-GO (governance); Phase 04 NO-GO; native operational NO-GO; actionable signals BLOCKED.
- Next: owner protection/required checks and PR #11 current-base checks → reviewed integration; Codex fixes DQA-R-01 + tick path with targeted re-verification; RT-DQA-01 high-watermark; target-host DC-IQA-01 evidence; then separately authorized data qualification. No further whole-scope audit cycle.
- Reports: XAUUSD_COORDINATED_DELTA_IQA.md, XAUUSD_03BC_DELTA_IQA.md, XAUUSD_REALTIME_WRITER_DELTA_IQA.md, XAUUSD_COLLECTOR_RESIDUAL_IQA.md, XAUUSD_ENGINEERING_RELEASE_GATE_MATRIX.md under reports/ at QA commit; evidence reports/xauusd_coordinated_delta_iqa/.
- No implementation change, merge, PR or settings change, holdout access, historical execution, demo, pilot, signals or trading.
```

Change-log row: `| 1.9 | 2026-12-06 | Coordinated independent delta QA; 13/13 dispositions accepted; DQA-R-01 MEDIUM blocks Phase 04; merge NO-GO on governance only. |`
