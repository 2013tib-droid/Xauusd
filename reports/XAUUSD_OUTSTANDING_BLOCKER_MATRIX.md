# XAUUSD QuantLab — Outstanding blocker matrix (log v1.38, 10 December 2026)

> **v1.38 delta (Q3).** [Review C5](XAUUSD_Q3_INDEPENDENT_REVIEW.md) selesai dengan **FAIL**. Bridge dan forward (Q3-F1..F3), pembulatan dan carry (Q3-F4..F5) perlu diperbaiki serta diuji ulang sebelum validasi. Penerimaan perbaikan B16 sebelumnya dicatat di bawah. Bukti broker B17, persetujuan peta skip D-B16-2 dan otorisasi B5 tetap terbuka. Phase 04 BLOCKED, realtime pilot NO-GO, data historis NOT QUALIFIED, profitabilitas UNKNOWN.

> **v1.35 delta (Q9 independent review).** B18: C6 (PR #63, `a5a0c91`, merged 10 Dec 10:54 UTC with 0 reviews) is **ACCEPTED WITH FINDINGS** by a separate session on synthetic data ([report](XAUUSD_Q9_C6_INDEPENDENT_REVIEW.md)). The wrong Athens/NY+7 partner is STOP in normal cases. Q9-F1 MEDIUM: because the coarse peak check outranks the missed-week count, the wrong partner still passes (and `diagnostik` runs) when the right zone's busiest hour sits just outside 08–10 NY. Q9-F2 LOW: ambiguity text. Both locked as strict xfail in `tests/test_cekdata_q9_review.py` and assigned to C7, with review Q10. No gate changed: D-TZ and L5 still block the diagnostic backtest.

> **v1.34 delta (C6).** B18: findings Q1-F1/F2/F3 are fixed in `xauusd/cekdata.py` (same session as the Q1 review, so a separate independent review Q9 is required). Explicit `--source-tz`, which `xauusd.diagnostik` uses, is now compared with every candidate. A zone beaten by another candidate is **STOP**, so the wrong Athens/NY+7 partner no longer passes. Ties are reported as ambiguous (auto mode exit 1). No-gap data still runs the peak check. The former strict xfails pass. PR #62 (v1.33) merged 10 Dec 09:45 UTC as `71f1865` with 0 reviews. No gate changed: D-TZ and L5 still block the diagnostic backtest.

> **v1.33 delta (Q1/Q4 independent review).** B18: the post-merge independent review of PR #52 is **done** ([report](XAUUSD_Q1_Q4_INDEPENDENT_REVIEW.md), separate Claude session, synthetic only): **ACCEPTED WITH FINDINGS**. Shifts of +1 h, −1 h and +7 h are rejected in auto and explicit mode for `NY+7` and `Europe/Athens` servers, because the zone decision rests on the unchanged daily-break check; the new peak-hour check alone does not separate ±1 h (Q1-F4). Open findings, all locked as strict xfail in `tests/test_cekdata_q1_kontrol_negatif.py`: Q1-F1 MEDIUM (no-gap data skips the peak check in explicit mode; +7 h passes BOLEH LANJUT, pre-existing), Q1-F2 MEDIUM (explicit `--source-tz`, the `xauusd.diagnostik` path, never compares candidates; the wrong Athens/NY+7 partner gets only CATATAN with a misleading "Wajar untuk Europe/Athens" note), Q1-F3 LOW (no-gap ties resolved by candidate order). Q4: IQA-1209-01 CONFIRMED (documentary; volumes need owner evidence), -02 CONFIRMED for the code defect (native attribution needs owner evidence; owner report leaves 15, not 20, unclassified), -03 CONFIRMED, -04 CONFIRMED, -05 NEEDS OWNER EVIDENCE. D-TZ (L2) stays an owner decision; evidence favours `Europe/Athens` but is owner-reported. No gate changed: Phase 04 BLOCKED / NOT AUTHORIZED, diagnostic backtest BLOCKED (D-TZ, L5), historical data NOT QUALIFIED, realtime pilot NO-GO, profitability UNKNOWN.

> **v1.32 delta.** B13 (native realtime): C4 adds an offline rebuild of a quarantined journal from its eligible prefix (source stays quarantined, marker never cleared) and a read-only retention inventory ([report](PHASE_05C_C4_REBUILD_RETENSI.md)). Same-author, synthetic; independent QA (log §2a Q8) pending. IQA-R3-07 unchanged (no rotation). No gate changed.

> **v1.31 delta.** B13 (native realtime): the R51-IQA-01/02/03 fixes from `codex/coordinated-collector` are integrated over R5.2 (C1, [report](PHASE_05C_R51_IQA_INTEGRATION.md)): classified `CAPTURE_ACK_FAILED` stop, schema gate against pre-R5.1 replay, recovery commits bound to the capture deadline. Same-author tests only; independent QA (log §2a Q7) pending. Not a native or timing result: B8 (DC-IQA-01) and B20 unchanged. The pilot runbook's single-writer and pinned-checkout rules stay mandatory. No gate changed.

> **v1.30 delta (catch-up from v1.27).** This matrix was not updated by v1.28, W-NAT's merge or v1.29. B18: the owner's `cekdata` revision **is published** (PR #52, `5b27e83`, merged 9 Dec 16:43 UTC with 0 reviews); the post-merge independent review (log §2a Q1, proposed finding IQA-1209-04) is open, and the diagnostic backtest relies on it. B20: the W-NAT fix **is on `main`** (PR #55, `b6fdd5c`, merged 10 Dec 00:16 UTC with 0 reviews); independent QA (Q6) and the owner native re-run (L8) are pending. v1.28's proposed findings IQA-1209-01..05 are not rows here until their evidence is verified (log §2a Q4). No gate changed: Phase 04 BLOCKED / NOT AUTHORIZED, realtime pilot NO-GO, historical data NOT QUALIFIED, backup NOT ESTABLISHED, profitability UNKNOWN.

> **v1.27 delta.** B1: **CLOSED WITH LIMITATIONS, owner-accepted via D1**. The original CR-IQA-01 fix was verified at `933cce5`; F0 (HIGH) was fixed in PR #41 and accepted by the independent re-review in PR #46 ([report](XAUUSD_B1_F0_B16_REREVIEW.md)). F1/F2 are accepted limitations (DATA_GAP P&L may be optimistic). See the [B1 review report](XAUUSD_B1_REVIEW.md). Closing B1 does not authorize Phase 04.

> **W-NAT delta (9 Dec, Windows native 05C).** The owner's native run of `tests/realtime` at `0c36cda` failed (244 passed, 33 failed, 6 errors): owner task 8 is **FAIL / ENGINEERING REMEDIATION REQUIRED**. Root causes and fixes are in [the W-NAT report](XAUUSD_WINDOWS_NATIVE_05C_REMEDIATION.md) and on PR #55 (same-author; not merged when written, merged 10 Dec 00:16 UTC as `b6fdd5c`, see v1.30 delta). New rows B20–B22. Owner task 9 (diagnostic backtest readiness) is **BLOCKED** on D-TZ, B19, confirmation of which `cekdata` revision was used (B18: PR #52 merged 16:43 UTC), and written L5 authorization; diagnostics apply no news blackout (TRADING_PLAN §7) and must say so. Gates unchanged: historical validation NO-GO, realtime pilot NO-GO, profitability NOT VERIFIED, paper/live NO-GO.

> **v1.25 delta.** B16: the fixes for MED-A, MED-B, LOW-A/B/C, LOW-1b and LOW-2, plus the MED-4 text, are on [PR #42](https://github.com/2013tib-droid/Xauusd/pull/42) (`02d3dc6`). Status is **FIX IMPLEMENTED, RE-REVIEW PENDING**. Reviewer probes pass 124/124 unchanged; this is not independent QA. Owner decisions D-B16-1..3 are open ([completion report](XAUUSD_B16_FIX_COMPLETION.md)). B1: the F0 fix candidate is PR #41, written by the B1 reviewer, so it needs another reviewer and a re-freeze delta. F1/F2 need owner decisions. B12: corrected to **CLOSED** (PR #18 merged 7 Dec; `int-cal-provenance` green on every PR). New B18: the owner's revised `cekdata` is not published, so the data verdict cannot be reproduced. New B19: the 29 Jan 2026 17:15 candle (range ≈ USD 282) is unverified. See the [v1.25 report](XAUUSD_CONSOLIDATED_REMEDIATION_V125.md) and the [historical readiness matrix](XAUUSD_HISTORICAL_VALIDATION_READINESS.md).

> **v1.24 delta.** B17: preliminary broker research (C1–C3) is recorded in [XAUUSD_BROKER_EVIDENCE_PRELIM_C1_C3.md](XAUUSD_BROKER_EVIDENCE_PRELIM_C1_C3.md). XM and Dukascopy primary pages returned HTTP 403 to the cloud container. Only unverified search leads exist (XM Micro: 1 lot GOLD = 1 oz; min 0.01 lot). C2 is UNANSWERED, C1 and C3 are NOT FOUND. B17 stays NOT STARTED and still needs the owner's demo exports (B4, B4b) and written XM answers.

> **v1.23 delta.** B15: the 03B/03C research stack, including the CR-IQA-01 fix, **is now on `main`**. It arrived through PR #31 (merge `6a54fdf`), which carried integration commit `9eb3ec4`. The two execution-file blobs on `main` are identical to candidate `ed4bcbe`. The integration was prepared "pending D5", so the owner still needs to confirm that the merge was the intended D5 decision. B1 and B16 now share one [review handoff](XAUUSD_INDEPENDENT_REVIEW_HANDOFF_B1_B16.md) pinned to `main` `933cce5`. Neither is closed. CI: `uji` checks were being cancelled by the workflow-level concurrency group, which blocked PR #33. This was fixed in PR #34.

> **v1.22 delta.** B16: author tests now kill 23/23 recorded mutants, but this is same-author work and B16 stays HANDOFF READY, pending an independent reviewer. OA-IQA-02 implemented and OA-IQA-03 documented, both pending independent QA.

> **v1.21 delta.** B6 (RQ-01): the owner decided on a cent/micro account at USD 100, with a capital-ladder fallback ([amendment 01](XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md)). Its status is DECIDED, PENDING BROKER EVIDENCE AND THRESHOLD CONFIRMATION (D6). B17 now needs both the standard and the cent/micro spec exports (B4, B4b).

> **v1.20 delta (Claude takeover).** B1: candidate `ed4bcbe` cross-agent reproduced and fuzzed. It is not independent, so closure is pending. B10: **CLOSED** (ruleset *Protect main* active, `uji` required). B11/B12: the v1.19 documentation is merged via #17, and the bootstrap now runs as PR #18. Hosted checks at `7b29014` are green on the pre-#17 base and a refreshed run is pending. New: B15 research stack not on `main`; B16 simulator independent QA; B17 broker spec qualification. Everything below the delta table is the v1.17 snapshot, retained for history.

| # | Blocker | Owner of action | Status (v1.20) | Evidence | HR | LC | LT |
|---|---|---|---|---|---|---|---|
| B1 | CR-IQA-01 | Independent reviewer or owner decision (D1) | **CLOSED WITH LIMITATIONS** (v1.27): owner-accepted via D1; F0 fixed in PR #41, independently accepted in PR #46; F1/F2 accepted limitations | [Cross-agent verification](XAUUSD_CR_IQA_01_CROSS_AGENT_VERIFICATION.md); v1.23 [review handoff](XAUUSD_INDEPENDENT_REVIEW_HANDOFF_B1_B16.md) at `933cce5` | ✔ | — | ✔ |
| B10 | Main branch protection | — | **CLOSED** | Ruleset 28935160 active: PR + `uji` required, force-push/deletion blocked | — | — | — |
| B12 | Bootstrap provenance on a real PR | — | **CLOSED (v1.25 correction)**: PR #18 merged 7 Dec; `int-cal-provenance.yml` green on PRs #41/#42 | GitHub API, log v1.25 | — | — | — |
| B15 | 03B/03C research stack (incl. CR-IQA-01 fix) is not on `main` | Owner confirms D5 | **ON MAIN (v1.23)**: merged via PR #31 (`6a54fdf`, carrying `9eb3ec4`); owner confirmation of D5 pending | Blobs `46cbba1`/`8541e82` on `933cce5` match `ed4bcbe`; DQA-R-01 workflow run 47975376266 green | ✔ | — | ✔ |
| B16 | USD 100 simulator independent QA | Owner (D-B16-1..3) | FIX ACCEPTED ON INDEPENDENT RE-REVIEW ([PR #46](XAUUSD_B1_F0_B16_REREVIEW.md), merged `c8e80f3`); owner decisions D-B16-1..3 pending | [Review handoff](XAUUSD_INDEPENDENT_REVIEW_HANDOFF_B1_B16.md) at `933cce5` (supersedes `88ab68a`) | ✔ (research) | — | — |
| B17 | Qualified broker spec (contract, min lot, margin, stop-out, commission, swap) | Owner (B4, C1–C2), then IQA | NOT STARTED; read-only exporter ready; pre-evidence C1–C3 recorded (v1.24, nothing verified) | `tools/owner/export_mt5_symbol_spec.py`; [prelim C1–C3](XAUUSD_BROKER_EVIDENCE_PRELIM_C1_C3.md) | ✔ (research) | — | ✔ |
| B18 | Owner's revised `cekdata` (NY-peak heuristic) not published | Engineering (Q1-F1..F3 fixes), owner (D-TZ) | **PUBLISHED (v1.30); POST-MERGE REVIEW DONE (v1.33): ACCEPTED WITH FINDINGS; findings FIXED (v1.34, C6); C6 ACCEPTED WITH FINDINGS (v1.35, Q9): Q9-F1 MEDIUM, Q9-F2 LOW open → C7/Q10.** ±1 h/+7 h negative controls rejected; post-hoc risk to zone selection low (decision rests on the unchanged gap check), BOLEH LANJUT is still not qualification. Open: Q9-F1 MEDIUM (wrong partner passes when the right zone's peak sits just outside 08–10 NY), Q9-F2 LOW | GitHub API; [Q1/Q4 report](XAUUSD_Q1_Q4_INDEPENDENT_REVIEW.md); `tests/test_cekdata_q1_kontrol_negatif.py`; [Q9 report](XAUUSD_Q9_C6_INDEPENDENT_REVIEW.md), `tests/test_cekdata_q9_review.py` 8 passed / 5 strict xfail | ✔ | — | ✔ |
| B19 | Candle 29 Jan 2026 17:15 server time, range ≈ USD 282, unverified | Owner (cross-check with a second source) | OPEN; do not delete or correct without evidence | Owner report; steps in the [readiness matrix](XAUUSD_HISTORICAL_VALIDATION_READINESS.md) | ✔ | — | ✔ |
| B20 | **W-NAT** realtime suite fails on native Windows (owner task 8: 33 failed, 6 errors at `0c36cda`) | Independent reviewer (PR #55), then owner native re-run (`tools/owner/uji_native_05c.ps1`) | **FIX ON `main` (PR #55, `b6fdd5c`, merged 10 Dec with 0 reviews), QA AND NATIVE RE-RUN PENDING**: W-NAT-01/02 production, W-NAT-03/04 harness, W-NAT-05 dependency fixed with regression tests; W-NAT-08 (33rd failure) not reproduced on hosted, artifacts requested | Hosted baseline run 48349502653 (Windows 32 F / 6 E); [W-NAT report](XAUUSD_WINDOWS_NATIVE_05C_REMEDIATION.md) | — | ✔ | ✔ |
| B21 | **W-NAT-06/07** read-only fsync in `xauusd/data_pipeline/storage.py` and module-level `fcntl` in `ingest.py` (frozen by the low-storage gate) | Owner decision (unfreeze for a Windows port, or declare the acquisition pipeline Linux-only), then audit | OPEN, NOT CHANGED; W-NAT-06 locked by strict xfail | W-NAT report §3 | ✔ (only if acquisition runs on Windows) | — | — |
| B22 | Owner Windows clock not synchronised (+0.93 s vs `time.windows.com`, source Local CMOS Clock) | Owner | OPEN | Owner report PR #56 §9 | — | ✔ | ✔ |

## v1.17 snapshot (retained)


This matrix lists release blockers only. Optional improvements are listed separately at the end. Columns HR, LC and
LT show whether a blocker stops **H**istorical **R**esearch (Phase 04 and the small-capital research),
**L**ive **C**ollection (the 05C diagnostic pilot) or **L**ive **T**rading.

| # | Blocker | Owner of action | Status | Evidence | HR | LC | LT |
|---|---|---|---|---|---|---|---|
| B1 | **CR-IQA-01** stop breach skipped after two consecutive non-timely opens (+USD 22.40 vs required P&amp;L ≤ −USD 24.00) | Codex, then Claude targeted re-verify | Engineering candidate available, independent closure pending | [Regression evidence](XAUUSD_CR_IQA_01_REGRESSION_EVIDENCE.md) and [hosted CI](XAUUSD_RELEASE_HOSTED_CI.md) | ✔ | — | ✔ |
| B2 | Qualified historical tick bid/ask data, Jan 2020–Nov 2026 | Owner (native), then IQA | BLOCKED | No acquisition; provider rights/access unverified | ✔ | — | ✔ |
| B3 | Verified economic calendar / news blackout source (03BC-04 real calendar deferred) | Codex + owner | PROPOSED, UNQUALIFIED | [Calendar evaluation](XAUUSD_HISTORICAL_NEWS_CALENDAR_RECOMMENDATION.md). Owner source approval, licensing and coverage validation pending. | ✔ | — | ✔ |
| B4 | Native Google OAuth configuration and synthetic Drive transfer (archive for tick data) | Owner | READY TO START | Engineering PASS WITH LIMITATIONS at `81fde6f`. Hosted follow-up `9764fb8` is green. Native NOT_EXECUTED | ✔ | — | — |
| B5 | Written authorization for historical pilot, full acquisition and Phase 04 | Owner | NOT GIVEN | Log §5 | ✔ | — | ✔ |
| B6 | **RQ-01** preregistered handling of min-lot infeasibility at USD 100 | Codex (protocol) + owner (O-R1) | PREREGISTERED, OWNER REVIEW PENDING | [USD 100 protocol](XAUUSD_SMALL_CAPITAL_PREREGISTRATION.md) and broker terms pending | ✔ (research) | — | ✔ |
| B7 | Independent backup (LS-IQA-01 PARTIAL, N6) | Owner (+ optional Codex C6) | NOT ESTABLISHED | `f24063c` residual reproduced. Hosted follow-up `6d2d79f` is green. Targeted acceptance and native N6 pending. | — (blocks only deletion of source data) | — | — |
| B8 | DC-IQA-01 target-host Windows/MT5 recovery timing | Owner (native), then IQA | BLOCKED | No new evidence | — | ✔ | ✔ |
| B9 | Written authorization for the 2-hour diagnostic pilot | Owner | NOT GIVEN | Log §5 item 4 | — | ✔ | ✔ |
| B10 | Main branch protection and required checks | Owner (GitHub admin) | OPEN | API: `protected:false`, rulesets `[]` | merge only | merge only | ✔ |
| B11 | **GOV-IQA-01** divergent master log on `00f5b01`/`81fde6f` | Codex + owner | IMPLEMENTED ON CANDIDATES, MAIN ENFORCEMENT PENDING | [Governance implementation](XAUUSD_RELEASE_REMEDIATION_IMPLEMENTATION.md) | merge only | — | — |
| B12 | Bootstrap `b1d5288` hosted run on a real PR | Owner opens PR (Codex prepared) | NOT VERIFIED hosted | Local simulation passes | merge only | — | — |
| B13 | Native realtime: trusted watermark provider, liveness, incremental recovery, collector bridge, clock | Codex + owner | OPEN | RT-DQA-01 closed synthetic only | — | — (diagnostic pilot does not publish signals) | ✔ |
| B14 | TRADING_PLAN §8 sequence: demo ≥ 1 month / 30 trades, then live 0.25% for 30 trades | Owner | NOT STARTED | — | — | — | ✔ |

## Closed this cycle

| Item | Disposition |
|---|---|
| RT-DQA-01 | CLOSED (synthetic); native items moved to B13 |
| LS-IQA-02/03/04/05 | CLOSED (accepted `f24063c`, reproduced) |
| Drive OAuth engineering | PASS WITH LIMITATIONS; no further engineering cycle required |
| PR #11 engineering topology | OPEN, OWNER DECISION PENDING (clean local trial merge on fetched main, refreshed hosted verification pending) |

## Optional improvements (not blockers)

| ID | Improvement |
|---|---|
| OA-IQA-01 | Adopted into the OAuth workflow with a union threshold of 22/24. See the exact-commit CI register. |
| OA-IQA-02 | **IMPLEMENTED, pending independent QA.** Token-endpoint timeout, connection loss and HTTP 408/429/5xx now print `TOKEN_ENDPOINT_UNAVAILABLE_RETRY` with exit code 4 and leave the saved state unchanged. `invalid_grant` and other refusals still print `AUTHORIZATION_REQUIRED_OR_REFUSED` (exit 2). Synthetic tests are in `scripts/low_storage/test_drive_diagnostic.py`. The owner runbook §5 documents this. |
| OA-IQA-03 | **DOCUMENTED, pending independent QA.** The code does not recover this case automatically. It deliberately refuses with `CREDENTIAL_PROTECTION_REFUSED`. Owner runbook §6 gives the preconditions, the files to inspect and delete (`installation.locked`, leftover `.part`), and the verification steps. The procedure has not been exercised on native Windows. |
| GOV-IQA-02 | Close draft PR #13 as superseded by `b1d5288`; close PR #14 after the bootstrap merges. |
| LS reverify O2 | Adopted with separate journal-loss/search-lag sweep jobs. |
| 03BC-06 | Sizing consolidation (LOW, deferred by owner decision). |

## Release disposition

Historical acquisition and live diagnostic collection remain **NO-GO**. Historical qualification is **BLOCKED**. Phase 04 and small-capital execution are **NOT AUTHORIZED**. Independent backup is **NOT ESTABLISHED** and source deletion remains disabled. Paper and live trading are **NO-GO**. Merge and dashboard deployment remain owner decisions.
