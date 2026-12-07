# XAUUSD QuantLab — Outstanding blocker matrix (log v1.16, 7 December 2026)

This matrix lists release blockers only. Optional improvements are listed separately at the end. Columns HR, LC and
LT show whether a blocker stops **H**istorical **R**esearch (Phase 04 and the small-capital research),
**L**ive **C**ollection (the 05C diagnostic pilot) or **L**ive **T**rading.

| # | Blocker | Owner of action | Status | Evidence | HR | LC | LT |
|---|---|---|---|---|---|---|---|
| B1 | **CR-IQA-01** stop breach skipped after two consecutive non-timely opens (+22.40 vs ≥ −24.00) | Codex, then Claude targeted re-verify | FAIL | `evidence/dqa_r01_consecutive.txt` (6/6 fail on `829528b`, `1c50ef6`) | ✔ | — | ✔ |
| B2 | Qualified historical tick bid/ask data, Jan 2020–Nov 2026 | Owner (native), then IQA | BLOCKED | No acquisition; provider rights/access unverified | ✔ | — | ✔ |
| B3 | Verified economic calendar / news blackout source (03BC-04 real calendar deferred) | Codex + owner | OPEN | News hard-coded CLEAR in synthetic research | ✔ | — | ✔ |
| B4 | Native Google OAuth configuration and synthetic Drive transfer (archive for tick data) | Owner | READY TO START | Engineering PASS WITH LIMITATIONS `81fde6f`; native NOT_EXECUTED | ✔ | — | — |
| B5 | Written authorization for historical pilot, full acquisition and Phase 04 | Owner | NOT GIVEN | Log §5 | ✔ | — | ✔ |
| B6 | **RQ-01** preregistered handling of min-lot infeasibility at USD 100 | Codex (protocol) + owner (O-R1) | OPEN | `evidence/min_lot_feasibility.txt` | ✔ (research) | — | ✔ |
| B7 | Independent backup (LS-IQA-01 PARTIAL, N6) | Owner (+ optional Codex C6) | NOT ESTABLISHED | `f24063c` residual reproduced | — (blocks only deletion of source data) | — | — |
| B8 | DC-IQA-01 target-host Windows/MT5 recovery timing | Owner (native), then IQA | BLOCKED | No new evidence | — | ✔ | ✔ |
| B9 | Written authorization for the 2-hour diagnostic pilot | Owner | NOT GIVEN | Log §5 item 4 | — | ✔ | ✔ |
| B10 | Main branch protection and required checks | Owner (GitHub admin) | OPEN | API: `protected:false`, rulesets `[]` | merge only | merge only | ✔ |
| B11 | **GOV-IQA-01** divergent master log on `00f5b01`/`81fde6f` | Codex | OPEN | `git diff --shortstat main 81fde6f -- log`: 6+/18− | merge only | — | — |
| B12 | Bootstrap `b1d5288` hosted run on a real PR | Owner opens PR (Codex prepared) | NOT VERIFIED hosted | Local simulation passes | merge only | — | — |
| B13 | Native realtime: trusted watermark provider, liveness, incremental recovery, collector bridge, clock | Codex + owner | OPEN | RT-DQA-01 closed synthetic only | — | — (diagnostic pilot does not publish signals) | ✔ |
| B14 | TRADING_PLAN §8 sequence: demo ≥ 1 month / 30 trades, then live 0.25% for 30 trades | Owner | NOT STARTED | — | — | — | ✔ |

## Closed this cycle

| Item | Disposition |
|---|---|
| RT-DQA-01 | CLOSED (synthetic); native items moved to B13 |
| LS-IQA-02/03/04/05 | CLOSED (accepted `f24063c`, reproduced) |
| Drive OAuth engineering | PASS WITH LIMITATIONS; no further engineering cycle required |
| PR #11 engineering topology | READY FOR OWNER DECISION (clean trial merge; provenance verified against current base) |

## Optional improvements (not blockers)

| ID | Improvement |
|---|---|
| OA-IQA-01 | Adopt `scripts/consolidated_release_iqa/test_oauth_iqa.py` into the OAuth workflow. This raises guard-mutant kills from 12 to 22 of 24. |
| OA-IQA-02 | Give transient token-endpoint failures their own exit message, so the owner is not prompted to reauthorize needlessly. |
| OA-IQA-03 | Document a manual reset procedure for a first-install crash between marker write and state write. |
| GOV-IQA-02 | Close draft PR #13 as superseded by `b1d5288`; close PR #14 after the bootstrap merges. |
| LS reverify O2 | Adopt `scripts/low_storage_reverify` into the low-storage workflow. |
| 03BC-06 | Sizing consolidation (LOW, deferred by owner decision). |
