# XAUUSD QuantLab: integration release gate matrix (independent, Track D)

This matrix reconciles the three integration candidates audited on 2026-12-06 with the latest published independent verdicts. It **updates** [the consolidated matrix](https://github.com/2013tib-droid/Xauusd/blob/690457a2ffc6bbeef60e74151297312af67bfbd7/reports/XAUUSD_RELEASE_GATE_MATRIX.md) (`690457a2`, audited pin `db34963`). It does not replace that matrix's history. Blocker IDs `B-xx` refer to [its blocker register](https://github.com/2013tib-droid/Xauusd/blob/690457a2ffc6bbeef60e74151297312af67bfbd7/reports/XAUUSD_FINAL_BLOCKER_REGISTER.md).

Three things are kept apart throughout:
- **Engineering status**: does the code at the exact SHA do what it claims, in the tested environment?
- **Operational readiness**: has it been verified where it will actually run (native Windows/MT5, real data, real calendar)?
- **Owner authorization**: has the owner given a written decision?

Passing CI is never approval. An engineering PASS never implies the other two.

> **Ringkasan (ID).** Tiga kandidat lolos secara rekayasa dalam lingkup sintetis/Linux. Tidak satu pun boleh di-merge sekarang: gate wajib "Situs & Uji" belum bisa hijau untuk RC, cek PR resmi INT-CAL belum dijalankan, dan `main` tidak punya branch protection. Semua gate operasional (Windows/MT5, pilot, data historis, Phase 04, sinyal, trading) tetap **NO-GO**.

## 1. Inputs reconciled (exact SHAs)

| Source | SHA | Verdict used | Scope limit |
|---|---|---|---|
| Main baseline | `18f7510802f4fc8bde244564a787fe4e9377bdd9` | Situs & Uji green in the gate replica (335 passed, 9 skipped, 3 xfailed) | `main` is now `cdc536e4` (master log only) |
| Consolidated readiness IQA | `690457a2ffc6bbeef60e74151297312af67bfbd7` (on `db34963`) | Docs CONDITIONAL PASS; integration NO-GO; F-01…F-14; B-01…B-24 | Documentation-level review |
| HDR2 R3 IQA | `3f87c03a215c0fb8a3a45325b54e74b67a545b0b` (on `3eb7bd9a`) | PASS WITH LIMITATIONS; no HIGH or MEDIUM finding; INFO IQA-R3-01/02 | Linux plus hosted Windows 81/81; owner desktop not verified |
| HDR2 R3/readiness IQA | `8cb2a05f` (on `264b7948`) | Concordant PASS WITH LIMITATIONS | Same |
| 05C R5.1 IQA | `3239619552f46b4cafcc2a5932fd6403c01cf011` (on `5acf8ec6`) | PASS WITH LIMITATIONS; R51-IQA-01/02 LOW, -03 INFO open | Linux synthetic |
| 05B UAT-R1 IQA | `edb95580` (on `ecbbb8d2`) | UAT-01 fix independently verified | Owner Windows retest pending |
| INT-CAL IQA | `cfa845dc` (on `e9b5ffb1`) | Conditional (synthetic); F01 HIGH | Superseded in part by this review |
| **This review, Track A** | candidate **`d8bccd57`** | [XAUUSD_INTEGRATION_RC_IQA.md](XAUUSD_INTEGRATION_RC_IQA.md) | Synthetic |
| **This review, Track B** | candidate **`e601b10d`** | [XAUUSD_INT_CAL_REMEDIATION_IQA.md](XAUUSD_INT_CAL_REMEDIATION_IQA.md) | Synthetic; hosted PR check pending |
| **This review, Track C** | candidate **`69b45062`** | [XAUUSD_DASHBOARD_COLLECTOR_INTEGRATION_IQA.md](XAUUSD_DASHBOARD_COLLECTOR_INTEGRATION_IQA.md) | Linux synthetic, Chromium 158 |

No independent verdict exists for 03B, 03C (B-07) or 05A v2 (B-08). None was located among the remote refs (`git ls-remote`: no `claude/*` branch targets them), and none was produced here.

## 2. Release gate matrix

| # | Gate | Engineering status (exact SHA) | Operational readiness | Owner authorization | **Decision** | Open blockers |
|---|---|---|---|---|---|---|
| 1 | **Synthetic integration** (03B + 03C on `main`) | **PASS WITH LIMITATIONS** @ `d8bccd57` (synthetic). It fails the required gate replica at collection (RC-IQA-01 HIGH). | n/a (synthetic only) | Synthetic acceptance not given | **Merge NO-GO** | RC-IQA-01/B-01, RC-IQA-02/B-07, B-15, hosted PR run |
| 2 | **Calendar integration** (INT-CAL #11) | **PASS WITH LIMITATIONS** @ `e601b10d`. F01 fixed in code; F08/F11 closed. | Real calendar: none (F03/F05) | PR refresh **not authorized** | **Merge NO-GO; F01 closure PENDING** the hosted PR check | B-02 (now: hosted run only), CAL-IQA-R-01, B-15, B-18 |
| 3 | **Dashboard integration** (05B UAT-R1 + 05C overlay) | **PASS WITH LIMITATIONS** @ `69b45062` (QA-only ref, not based on `main`) | Owner Windows UAT retest pending | Release not given | **Release NO-GO** | B-01 (fastapi plus dashboard build), B-08, B-09, DC-IQA-02 |
| 4 | **Collector engineering** (05C R5.1) | **PASS WITH LIMITATIONS** @ `5acf8ec6`. Byte-identical in `69b45062`. New availability finding DC-IQA-01 (inherited SDK_TIMEOUT). | Linux synthetic only | n/a | **Engineering accepted with limitations; not operationally ready** | R51-IQA-01/02/03 (B-13), DC-IQA-01 |
| 5 | **Realtime v2** (05A latency v2) | Regression and smoke green on `69b45062`. **No independent disposition.** | n/a | n/a | **HOLD** | B-08 |
| 6 | **Native Windows/MT5 verification** | Hosted Windows CI exists for HDR2 R3 only (81/81) | **UNVERIFIED.** Owner reports partial Jalur C (Windows, MT5, XM demo, UAT 12/12), but no raw evidence was reviewed independently. | Authorization A (read-only demo) not recorded | **NO-GO** | B-04, B-09, B-10, B-11, B-12, B-16 |
| 7 | **Diagnostic pilot** (05C, two hours, demo) | R5.1 PASS WITH LIMITATIONS | Not verified on the target host | Authorization B not given | **NO-GO (BLOCKED)** | B-10…B-17, DC-IQA-01 (stop-rate expectation) |
| 8 | **Historical dataset qualification** | INT quarantine accepted. INT-IQA-F01/F03 (MEDIUM) open as strict xfails. | No provider qualified; dataset HOLD | Probe, Pilot and Full not authorized | **BLOCKED** | B-04, B-05, B-06, B-18 |
| 9 | **Phase 04 execution** | Freeze reproducible (`6baa1d4c…`). Holdout lock verified. | No data, calendar or loader | Not authorized | **NOT AUTHORIZED / BLOCKED** | B-06, B-07, B-18, B-19, B-20, B-21, B-22 |
| 10 | **Actionable signals** | Diagnostic-only architecture. Read-only API (GET only). No order controls (probe P4). | None | None | **NO-GO** | Gate 9 outcome, B-08, B-23 |
| 11 | **Production trading** | None | None | None | **NO-GO** | Gates 1–10; `docs/TRADING_PLAN.md` §8 staging (B-24) |

## 3. Changes versus the consolidated matrix (`690457a2`)

| Item | Before (`690457a2`) | Now | Reason |
|---|---|---|---|
| B-01 (gate lacks `jsonschema`, `fastapi`, dashboard build) | Open | **Open, now concrete for the RC.** The RC aborts collection in the gate replica. | RC-IQA-01 |
| B-02 (INT-CAL F01) | Open, HIGH | **Engineering fix verified. Only the hosted PR evidence remains.** | Track B §3 |
| INT-CAL F02, F08, F11 | Open | **Closed** (F11 with an INFO residual) | Track B §5 |
| B-07 (03B/03C independent QA) | Open | Open. The RC mislabels it as "independently reviewed". | RC-IQA-02 |
| B-13 (R51-IQA-01/02/03) | Open | Open. The collector is unchanged, so the findings are unchanged. | Track C |
| Inherited SDK_TIMEOUT failure | Not registered | **New: DC-IQA-01** (availability, inherited from R5) | Track C §5 |
| Step 6 "combined 05B/05C browser retest" | Required | **Done for synthetic Linux.** The owner Windows retest is still required. | Track C §3 |
| Governance (B-15) | Open | Open, and it widens the INT-CAL enforcement gap | CAL-IQA-R-01 |

**Findings closed by this review:** INT-CAL IQA-F02, IQA-F08, IQA-F11 (documented case).
**Findings partially closed:** INT-CAL IQA-F01 (engineering verified, hosted PR check pending).

**New findings:**

| ID | Severity | Track |
|---|---|---|
| RC-IQA-01 | HIGH | A |
| RC-IQA-02 | MEDIUM | A |
| RC-IQA-03 | LOW | A |
| RC-IQA-04 | INFO | A |
| CAL-IQA-R-01 | MEDIUM | B |
| CAL-IQA-R-02 | LOW | B |
| CAL-IQA-R-03 | INFO | B |
| DC-IQA-01 | MEDIUM | C |
| DC-IQA-02 | LOW | C |
| DC-IQA-03 | INFO | C |
| DC-IQA-04 | INFO | C |

## 4. Shortest evidence-supported path to close the remaining engineering gates

Each step names the evidence that closes it. Steps 1–3 are small and can run in parallel. None of them needs historical data or the broker.

1. **One CI change to `pages.yml`** (B-01, RC-IQA-01). Install `jsonschema==4.26.0`. Before any 05A/05B/05C integration, also install `requirements-realtime.txt` and `httpx==0.28.1`, and run `npm ci && npm run build --prefix web/quantlab` before pytest. Do not skip modules. *Closing evidence:* a hosted `pull_request` Situs & Uji run with 0 collection errors and no new skips. Owner approves the CI change.
2. **Refresh PR #11** with owner authorization (B-02). Fast-forward `codex/phase-02b-int-cal` to `e601b10d`. *Closing evidence:* for `head_sha = e601b10d`, Situs & Uji `pull_request` passes (370 passed, 9 skipped, 3 xfailed locally simulated), "Phase 02B INT-CAL" `push` passes, and an independent confirmation of both run IDs is recorded. If step 1 lands first, the 9 skips should drop to 0.
3. **Branch protection on `main`** (B-15, CAL-IQA-R-01). Require Situs & Uji, require the dedicated INT-CAL regression for PRs from `codex/phase-02b-int-cal` (or add a `pull_request` trigger to that workflow), and require review. *Closing evidence:* the protection or ruleset JSON from `gh api`.
4. **Two targeted independent audits, audit only** (B-07 for 03B/03C causal features, isolation, metrics and statistics; B-08 for 05A v2). They reuse the existing tests. *Closing evidence:* two separately authored verdicts pinned to `d8bccd57` (or its successor) and `16fe479b`.
5. **Collector availability disposition** (DC-IQA-01 with B-13). Replace the timing-sensitive assertion with (a) a deterministic test that induces a deadline miss and asserts the fail-closed outcome (FAULT recorded, journal replays, `RECOVERY_SESSION_LOST`), and (b) a separately reported timing benchmark. Do **not** skip or loosen it to green. Then record an engineering or owner decision on whether one recovery timeout should end a session, and add the measured stop rate to the pilot plan's expectations. Disposition R51-IQA-01/02/03 at the same time, by fix or by written owner acceptance with controls. *Closing evidence:* delta independent QA, or a signed owner disposition.
6. **Then merge in order** (each as its own reviewed PR with a green required check): readiness docs → INT-CAL → RC (03B/03C) → 05A v2 → 05B/05C combined. Re-run the combined browser checks on the integrated `main` SHA.

After the engineering gates, the **operational path** is the one the consolidated register already set out. Its order is: owner desktop and native drills (B-04, B-10, B-11), then independent review, then authorization A (B-16) and the demo record (B-12), then authorization B (B-17) and the diagnostic pilot, then independent disposition. In parallel, the historical path runs: provider stages (B-05), then qualification (B-06, B-18), then the loader (B-19), then protocol corrections (B-20), then Phase 04 authorization (B-21). Actionable signals and production trading stay NO-GO until both paths and rulebook §8 staging are complete.
