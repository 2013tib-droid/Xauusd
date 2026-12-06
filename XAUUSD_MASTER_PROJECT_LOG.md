# XAUUSD QuantLab — Master Project Log

Version: 1.0 | Baseline: 6 December 2026 | Repository: 2013tib-droid/Xauusd

## 1. Purpose and evidence policy
Build a reproducible XAUUSD M5/M15 research and realtime decision-support system, targeting historical coverage January 2020–November 2026. Profitability, actionable signals and live trading are not approved. This log reconstructs available conversation reports, not an independent repository inspection. Dates and abbreviated SHAs are retained only where known. Missing early history is not invented.

## 2. Current executive status
Engineering has advanced substantially; real data qualification and operational verification are the critical path. HDR2 R3 independent engineering QA is PASS WITH LIMITATIONS; no R4 required on reported evidence. Historical Pilot NO-GO; provider qualification BLOCKED; Phase 04 NOT AUTHORIZED; no qualified strategy; profitability NOT VERIFIED. No merge or operational approval is implied by QA.

## 3. Phase register
| Phase | Scope | Current reported status | Remaining gate |
|---|---|---|---|
| 02A | Backtesting engine | PASS WITH LIMITATIONS | Preserve approved baseline |
| 02B | Historical data and acquisition | HDR2 R3 engineering PASS WITH LIMITATIONS | Owner desktop, pilot, provider qualification; integration/calendar closure |
| 03A | Signal design | Design reported | No historical optimization until authorized |
| 03B | Strategy framework | PASS | Preserve regression evidence |
| 03C | Quant research framework | Synthetic PASS | Historical validation blocked |
| 04 | Historical strategy validation | BLOCKED / NOT AUTHORIZED | Qualified data, calendar, reviewed handoff, explicit authorization |
| 05A | Realtime infrastructure | Engineering PASS | Real feed and actionable signal gates |
| 05B | Dashboard | QA PASS; UAT-01 fixed | Owner acceptance and release |
| 05C | Live market data | R5.1 engineering PASS WITH LIMITATIONS | Native Windows/MT5 verification, separate pilot authorization |

## 4. Chronological engineering and audit history
### 02A — Engine
Approved engine 355673b9…; 123 Python and 68 JS tests; parity 9 cases, 420 trades, 487 fills. ALT baseline 133ed6b…; ALT2 620f63a…; candidate 2868bc0… failed; revised IQA 41931c4… passed. Engine approval does not establish profitability.

### 02B — Historical data
Sepaul: 2,032,041 M1 candles; 1,608 gaps, 1,499 at least five minutes; all UNKNOWN. Calendar and licensing unverified. EV Trading Labs 2023: 352,887 candles, no structural errors, 11 carry-forward candidates. Cross-source M5 overlap 70,501; Jaccard 99.76%; log-return correlation 0.99723; largest bid-open discrepancy USD 22.737. No qualified provider. EV pilot and full qualification not verified. Post-patch 161 regression and 47 ALT2 tests passed.

### 03A–03C — Strategy research
03A design: no historical optimization. 03B initial cc58fcf5… failed on warmup/event/late quote/pending/spread/lot issues; revision passed 331 tests. 03C a7c1fc9… passed 346 tests and 9 JS/Python parity cases; multi-resolution, portfolio risk, evaluation. IQA R1 failed state reuse and registry boundaries; R2 passed isolation/registry/walk-forward; R3 passed synthetic scope. No qualified strategy.

### 05A — Realtime infrastructure
683fff5… passed 434 tests; MT5 stub; actionable signals blocked. Latency v1 failed (24 delays rejected); v2 16fe479… passed, 76/162 eligible, close+5s deadline and fail-closed drift handling.

### 05B — Dashboard
6c37159… passed 719 Python regressions, 8 frontend unit tests and Chromium E2E. Asia/Jakarta default. Owner UAT candidate fc9645aec861b0593cba9b635df312f817e4d5. UAT-01 time display defect independently reproduced and fixed at ecbbb8d…; owner acceptance and release remain separate. Owner deferred UAT.

### 05C — Live market data
Initial d6931bd… passed 728 tests, diagnostic M1/M5/M15 collector. R 7464812… failed clock/recovery; R2 657f78d… fixed ordering but recovery unresolved; R3 0bcc8e0… failed timeout, restart limits, attestation, clock and storage issues despite 809 tests. R4 1e05168… passed 868, 5 historical skips; fairness/attestation improved. R5 4bd6979… fixed capture isolation and recovery capacity; QA withheld for commit overrun. R5.1 5acf8ec… atomic publication and commit-overrun marker; independent PASS WITH LIMITATIONS (890 regression, 69 independent, 12/12 mutation detection; no new HIGH/MEDIUM). Residual storage ~1.1 GiB/day in tested conditions, Linux child containment and asymmetric clock drift. Native owner Windows/MT5 and bounded pilot remain unverified/blocked. Actionable signals blocked.

### 5–6 December 2026 — Historical integration and HDR2
Initial HDR2 audit blocked at 726a239… with seven findings open (prior audit 27e7fe5…). INT candidate 3cc61372… audit details incomplete in available history. INT-CAL e9b5ffb1b9b68fd96a0e67d9f8219fa092366ba9: independent conditional approval for synthetic quarantine only; IQA-F01 blocks main merge; QA cfa845dce06425b434a676c9c872ce401e6d7fae, 234 independent tests, 21/21 mutants killed. Closure not established in this log.

HDR2 R2 candidate 65ab0920492d1e26d9021d6920da52a74124e404: 410 tests, 4 hosted jobs passed; final independent verdict PASS WITH LIMITATIONS for audited scope, NEW-06/07/08 required R3 closure. R3 candidate 3eb7bd9a3f6eb6c228287c0b916f04819af2755b on codex/phase-02b-hdr2-r1-winprep-r3: 424 regression, 14 focused, 4/4 hosted CI (47602066402), parity 9 cases/420 trades/30,000 bars. No merge or real acquisition.

### 6 December 2026 — HDR2 R3 independent QA closure
QA branch claude/phase-02b-hdr2-r3-iqa-tnf9vp; QA SHA 3f87c03a215c0fb8a3a45325b54e74b67a545b0b. Report: reports/PHASE_02B_HDR2_WINPREP_R3_INDEPENDENT_QA.md. Evidence: reports/phase_02b_hdr2_winprep_r3_iqa/; tests: scripts/winprep_r3_iqa/.
- 514 total passed (424 + 90 independent); independent native Windows 81/81 and Linux 90/90, run 47623751820.
- 35 genuine R2 reproductions; 8 fail-closed differently; 8 harness-only. R3 closes all three findings.
- NEW-06 PASS; NEW-07 and NEW-08 PASS WITH LIMITATIONS. Fault sweeps 127 and 148 boundaries plus second recovery crash; 122 R2 crash states: 104 recovered/retried, 18 manual review.
- 36 single mutants and 4 pairs; IQA kills 26 singles, candidate suites 14; 10 IQA survivors explained by redundant safeguards or unreachable caller. M12 requires paired removal to expose failure.
- No HIGH/MEDIUM/LOW findings. INFO IQA-R3-01: literal null pending file deleted for uncommitted window; no evidence loss. INFO IQA-R3-02: keep independent suite in CI.
- Accepted limitations: path check/move race, coordinated tampering of both stores, legacy pending receipt manual review. Power loss, owner desktop, broker connectivity and historical UTC not verified. Vendor JAR evidence hosted only; mutations Linux only.
- Decision: recommend engineering closure; no R4 solely for INFO. Owner desktop gate ready to start, not verified. Pilot NO-GO; provider qualification and Phase 04 blocked.

### Operational readiness and consolidated handoff
HDR2 readiness branch codex/phase-02b-hdr2-operational-readiness at 264b79485c37a28dde30b39a49cecabf5c950346; 4 hosted jobs passed (47621273921). Prepared before published R3 independent verdict; reconcile closure evidence.
Consolidated readiness branch codex/xauusd-consolidated-system-readiness at db34963263e0fba6b97bb37e4cae55ea58af22b5: 14 reports, five documentation-only commits from verified main baseline. Prepared proposed two-hour diagnostic 05C pilot procedures and Phase 04 manifest/protocol/acceptance/report template; synthetic registry reproduced byte-for-byte. Native verification and authorization still required. Full integration details not available in the conversation excerpt; review handoff before integration.

## 5. Next actions — ordered gates
1. Codex: reconcile R3 independent closure into existing readiness documentation; retain IQA tests in CI, verify integration/calendar status and exact candidate pins. Do not reopen R3 without material new evidence.
2. Owner: execute pinned desktop verification using reviewed Windows runbook (MT5/JForex, broker connectivity, storage, UTC evidence). No real acquisition without authorization.
3. Owner: written authorization for one bounded historical pilot per provider; independently review evidence.
4. Separate Full acquisition authorization, then provider qualification and verified calendar/historical handoff.
5. Explicit Phase 04 authorization; execute predeclared historical research, walk-forward, out-of-sample and risk evaluation. No profit guarantee.
6. In parallel where safe: dashboard owner acceptance; 05C native verification and separately authorized diagnostic pilot. No actionable live signals until relevant strategy and operational gates pass.
7. Future target (not approved): paper/forward validation, risk review, controlled release and ongoing monitoring.

## 6. Update protocol for GPT / Claude / Codex
Use this file as the canonical project log. On each new audit or engineering report: read latest version first; identify phase, exact candidate/QA SHA, branch, evidence, scope, test counts, findings and residual limitations; append dated event; update phase register, decisions, blockers and next actions; retain historical entries; distinguish reported evidence from independently checked evidence. Never infer merge, owner acceptance, pilot authorization, qualified data or profitability from engineering PASS. If contradictory, mark unresolved and request evidence. Avoid redundant audits for accepted INFO/LOW issues unless material risk changes. Increment version and record update date. Return updated file and concise delta. Do not claim file updated unless write succeeds. If file is unavailable, request latest copy or access canonical repository file. No automatic background monitoring is configured.

## 7. Change log
| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-06 | Initial reconstruction; HDR2 R3 QA closure; consolidated readiness checkpoint; operational gates remain open. |

## 8. Reference links
- https://github.com/2013tib-droid/Xauusd
- https://github.com/2013tib-droid/Xauusd/blob/3f87c03a215c0fb8a3a45325b54e74b67a545b0b/reports/PHASE_02B_HDR2_WINPREP_R3_INDEPENDENT_QA.md
- https://github.com/2013tib-droid/Xauusd/actions/runs/47623751820
- https://github.com/2013tib-droid/Xauusd/blob/db34963263e0fba6b97bb37e4cae55ea58af22b5/reports/XAUUSD_CONSOLIDATED_READINESS_HANDOFF.md
