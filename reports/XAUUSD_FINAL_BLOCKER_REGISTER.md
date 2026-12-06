# XAUUSD QuantLab final blocker register (independent)

Audited readiness SHA **`db34963263e0fba6b97bb37e4cae55ea58af22b5`**, reviewed 2026-12-06 UTC. This register replaces `XAUUSD_REMAINING_BLOCKERS.md` as the independent view. It differs from that file in two ways: the HDR2 independent QA blocker is now closed (B-03), and new blockers B-01, B-07, B-08, B-14, B-15 and B-20 have been added.

Classes: **ENG** engineering remediation · **IQA** independent QA · **INT** integration verification · **DATA** external data dependency · **NATIVE** native environment verification · **OWNER** owner authorization.

## 1. Register

| ID | Blocker | Class | Evidence required to close | Blocks | Minimal remediation scope |
|---|---|---|---|---|---|
| B-01 | The required repository gate (`pages.yml`) cannot run the integrated `tests/`: it is missing `jsonschema` and `fastapi`, and the `web/quantlab` build step. Dedicated workflows never run on `main` (F-01). | ENG → INT | A green "Situs & Uji" run on a PR and on `main` for the integrated SHA, with no unexpected skips | Steps 2–6, G2 | One reviewed CI change. Install the realtime and test pins, and build `web/quantlab` before pytest; or add a `main`/PR integration workflow. No product code change. A local trial shows the integrated code then passes except for INT-CAL F01. |
| B-02 | INT-CAL IQA-F01 HIGH: `test_protected_baseline` fails on every merge into `main` | ENG → IQA → INT | A refreshed INT-CAL SHA. Both the dedicated and repository workflows green on the PR merge ref. Independent F01 verification. | Step 2 and later `main` CI; Phase 04 calendar | Move the provenance assertion from `tests/` to the dedicated workflow or a script given explicit SHAs |
| B-03 | ~~HDR2 R3/readiness independent disposition~~ | IQA | **CLOSED.** `3f87c03a` and `8cb2a05f`, both PASS WITH LIMITATIONS and concordant. Cut 44 corroborated by this review. | No longer blocking | Archive both reports on `main` with a docs-only PR. Update the package (F-03). |
| B-04 | HDR2 owner desktop verification (preflight, ACL, `w32tm`, Python; XM discovery without `-Symbol`/`-Run`; JForex UI without a strategy). IQA-R3C-03/04 clarifications. | NATIVE + OWNER | Private signed preflight record on pin `3eb7bd9a`/`264b7948` | Any historical Probe or Pilot request | Owner run of the existing checklist. Two doc clarifications. |
| B-05 | Historical Probe, bounded Pilot and Full acquisition | OWNER → IQA | Stage-specific written authorization per provider, then independent review of the Pilot evidence | Real historical data | None in code |
| B-06 | Provider and dataset qualification: rights, UTC, coverage, gaps, bid/ask, and **tick-level execution data from 2020** under the frozen config | DATA + OWNER | Accepted immutable fingerprints and a signed qualification verdict | Phase 04 | External. If only bars qualify, re-version the config before outcomes are viewed (F-08). |
| B-07 | 03B/03C QA is implementer-authored. The leakage, fold-isolation and metrics logic has no separately authored audit (F-04). | IQA | Targeted independent QA of causal features, `partition`/`run_fold` isolation, freeze/manifest, metrics and statistics | Phase 04 authorization; step 4 | Audit only (reuse existing tests). No re-implementation. |
| B-08 | 05A v2 has no independent disposition (F-04) | IQA | Independent v2 delta QA (publication timing, quote eligibility, version mismatch, expired state) | Step 5; any signal path | Audit only |
| B-09 | 05B owner retest of UAT-01 on Windows | OWNER + NATIVE | Owner UAT record on `ecbbb8d2` | Dashboard release | Owner run |
| B-10 | 05C native Windows drills: worker timeout, TerminateProcess, Job Object descendants, supervisor crash, failed `close()`; abrupt kill, ack-window quarantine, replay on NTFS (R5.1 §8.1, §8.5) | NATIVE → IQA | Private logs and timings, then targeted independent review | 05C pilot | Owner run on the target host. No broker connection. |
| B-11 | 05C UTC qualification: the HTTPS Date host `www.google.com`, TLS roots or proxy, RTT, W32Time slew against the +2 s/−250 ms envelope (R5.1 §8.3; F-10) | NATIVE | Pre/during/post measurements on the target host | 05C pilot | Owner run |
| B-12 | 05C demo terminal identity, `tradeapi_disabled`, worker replacement, **real tick density and bytes per poll** (R5.1 §8.2, §8.4) | OWNER (A) + NATIVE | Separately authorized read-only demo session record. Re-sized envelope. | 05C pilot | Owner run under authorization A |
| B-13 | R51-IQA-01 (ack failure / single writer), -02 (older tooling), -03 (recovery deadline) open | ENG or OWNER | Either the small engineering fixes plus independent delta QA, or a written owner disposition with procedural controls | 05C pilot | The owner may accept with controls (one pinned checkout, single writer, no older tools) |
| B-14 | 05C documentation gaps: the clone/branch step and the `LIVE` sampled-path prohibition (F-09); the clock host (F-10); a window that avoids rollover and thin liquidity, and the M15 sample size (F-11). Package corrections (F-03, F-04, F-06). | ENG (docs) | Revised checklist and plan | 05C pilot; G1 | Docs only |
| B-15 | `main` has no branch protection or required review (F-02) | OWNER | Protection rule with required checks (after B-01) and review | Safe execution of steps 1–7 | Repository setting |
| B-16 | Owner authorization A: read-only demo verification | OWNER | Written, scoped approval | B-12 | Decision |
| B-17 | Owner authorization B: two-hour pilot window, operator and stop authority | OWNER | Written approval after B-10 – B-14 and B-16 | 05C pilot | Decision |
| B-18 | Verified broker calendar. INT-CAL F03 (closure plausibility) and F05 (retrospective availability). Quarantine propagation (F07). | ENG + DATA + IQA | Calendar evidence bound to a pinned source, independently verified | Phase 04 | Per the INT-CAL IQA |
| B-19 | Approved historical loader (dataset → calendar → 02A → 03B → 03C) with identity, quarantine and censoring at fold and holdout boundaries (F-08) | ENG → IQA | Reviewed adapter and an end-to-end synthetic-to-historical handoff test | Phase 04 | New adapter only |
| B-20 | Phase 04 pre-registration corrections: Sharpe annualization (F-06), seed and bootstrap implementation, holdout exposure attestation and prospective forward OOS (F-07) | ENG (docs/config) + OWNER | Re-versioned config with a new hash, signed protocol | Phase 04 | Docs and config |
| B-21 | Explicit Phase 04 execution authorization | OWNER | Written approval bound to the manifest hash | Phase 04 | Decision |
| B-22 | Single-use final holdout release | OWNER + IQA | Countersigned release after freeze | Final evaluation | Decision |
| B-23 | Realtime feed contract, risk and eligibility approval, signal input contract | ENG + IQA + OWNER | Reviewed contracts and approvals | Actionable signals | Future phase |
| B-24 | Rulebook staging: demo before live 0.25%, then full risk (`docs/TRADING_PLAN.md` §8) | OWNER | Staged results | Production trading | Not skippable |

## 2. Counts by class (open blockers)

| Class | Open blockers |
|---|---|
| Engineering remediation | B-01, B-02, B-13 (or owner), B-14, B-18, B-19, B-20, B-23 |
| Independent QA | B-02, B-05, B-07, B-08, B-10, B-18, B-19, B-22, B-23 |
| Integration verification | B-01, B-02 |
| External data dependency | B-06, B-18 |
| Native environment verification | B-04, B-09, B-10, B-11, B-12 |
| Owner authorization | B-04, B-05, B-06, B-09, B-13 (alternative), B-15, B-16, B-17, B-20, B-21, B-22, B-23, B-24 |

Some blockers belong to more than one class.

**Outstanding independent audits.** HDR2 R3 and readiness are closed (B-03). Still outstanding: 03B/03C (B-07), 05A v2 (B-08), the INT-CAL F01 re-verification (B-02), the 05C native evidence review (B-10) and the historical loader (B-19). None of them may be inferred from passing CI.

## 3. Critical paths

**Operational validation (05C pilot).** B-14 and B-13 (docs or disposition) → B-10 and B-11 (native, offline) → independent review → B-16 → B-12 → B-17 → pilot → independent review and owner disposition. This path is independent of `main` integration.

**Historical research (Phase 04).** B-04 → B-05 (per provider, with independent Pilot review) → B-06 and B-18 → B-02 → B-07 and B-19 → B-20 → B-21 → B-22. The external data dependency (B-06) dominates the timeline.

**Integration.** B-01 → B-02 → B-15 → steps 1, 3, 4 (with B-07), 5 (with B-08 and B-09), 6 (combined retest).
