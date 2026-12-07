# XAUUSD QuantLab — Outstanding blocker matrix (log v1.17, B1 updated at v1.21, 7 December 2026)

This matrix lists release blockers only. Optional improvements are listed separately at the end. Columns HR, LC and
LT show whether a blocker stops **H**istorical **R**esearch (Phase 04 and the small-capital research),
**L**ive **C**ollection (the 05C diagnostic pilot) or **L**ive **T**rading.

| # | Blocker | Owner of action | Status | Evidence | HR | LC | LT |
|---|---|---|---|---|---|---|---|
| B1 | **DQA-AC-01** (supersedes CR-IQA-01 and DQA-CL-01 scope): stop evidence does not cross a known scheduled closure; with a late/missing reopen quote both 03B and M1 skip the first post-reopen stop breach (+USD 62.40 vs required P&amp;L ≤ −USD 24.00); with a timely quote 03B only. CR-IQA-01 itself CLOSED at `ed4bcbe`/`c9d2540` (log v1.21). | Codex, then Claude targeted re-verify | OPEN — one targeted remediation cycle required | [DQA-R-01 final acceptance](XAUUSD_DQA_R01_FINAL_ACCEPTANCE.md) and [closure IQA](XAUUSD_DQA_R01_CLOSURE_IQA.md) | ✔ | — | ✔ |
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
| CR-IQA-01 | CLOSED (synthetic) at `ed4bcbe`/`c9d2540`, log v1.21; residual closure-boundary path tracked as B1 (DQA-AC-01) |
| RT-DQA-01 | CLOSED (synthetic); native items moved to B13 |
| LS-IQA-02/03/04/05 | CLOSED (accepted `f24063c`, reproduced) |
| Drive OAuth engineering | PASS WITH LIMITATIONS; no further engineering cycle required |
| PR #11 engineering topology | OPEN, OWNER DECISION PENDING (clean local trial merge on fetched main, refreshed hosted verification pending) |

## Optional improvements (not blockers)

| ID | Improvement |
|---|---|
| OA-IQA-01 | Adopted into the OAuth workflow with a union threshold of 22/24. See the exact-commit CI register. |
| OA-IQA-02 | Give transient token-endpoint failures their own exit message, so the owner is not prompted to reauthorize needlessly. |
| OA-IQA-03 | Document a manual reset procedure for a first-install crash between marker write and state write. |
| GOV-IQA-02 | Close draft PR #13 as superseded by `b1d5288`; close PR #14 after the bootstrap merges. |
| LS reverify O2 | Adopted with separate journal-loss/search-lag sweep jobs. |
| 03BC-06 | Sizing consolidation (LOW, deferred by owner decision). |

## Release disposition

Historical acquisition and live diagnostic collection remain **NO-GO**. Historical qualification is **BLOCKED**. Phase 04 and small-capital execution are **NOT AUTHORIZED**. Independent backup is **NOT ESTABLISHED** and source deletion remains disabled. Paper and live trading are **NO-GO**. Merge and dashboard deployment remain owner decisions.
