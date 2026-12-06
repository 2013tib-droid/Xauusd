# XAUUSD final targeted engineering remediation

The work uses canonical main v1.2 at `a3d19acd97440e4d4879b64c177ec9139bbb2785` and independent audit `7428e8467bc20074aa76d17fb9c7afaa684e6bdf`, branch `claude/xauusd-quantlab-iqa-kur7ni`. The four targeted integration reports, associated logs and probes, and original R5.1 IQA `3239619552f46b4cafcc2a5932fd6403c01cf011` informed the changes.

| Finding | Before | Result |
|---|---|---|
| RC-IQA-01 HIGH | Missing schema dependency aborts test collection | Reproduced and corrected on CI-only branches. Actual hosted PR runs passed. Main adoption is pending. |
| INT-CAL F01 HIGH | PR #11 failed under shallow topology | Final PR head passed both hosted PR checks and standalone push regression. |
| CAL-IQA-R-01 MEDIUM | Standalone validation was push-only | Full-history provenance runs on PR #11 against the exact reviewed head. Repository-wide activation and required status enforcement remain pending. |
| B-15 | Main protection and review rule absent | Admin permission and reviewed workflow bootstrap pending. |
| DC-IQA-01 MEDIUM | Independent Linux observed 3 missed deadlines in 80 sessions | Persistent per-generation IPC and deterministic safety coverage implemented. Cloud Linux measured 58 misses in 2,606 calls across 80 trials, with 15/15 idle sessions passing. Linux timing remains open under contention. |
| R51-IQA-01 LOW | Acknowledgment lock failure escaped unclassified | Classified as CAPTURE_ACK_FAILED, quarantined, best-effort durable FAULT and safe stop. Independent delta QA pending. |
| R51-IQA-02 LOW | A pre-R5.1 reader could replay a quarantined source | Legacy replay rejects newly quarantined sources and pre-existing quarantines upgraded on reopen. Offline untouched legacy copies and authorized raw readers remain outside this guarantee. Independent delta QA pending. |
| R51-IQA-03 INFO | Recovery commits did not inherit publication deadline | Success commits use the capture deadline and shared marker. SDK timeout failure evidence and RECOVERY_SESSION_LOST remain fail closed. Independent delta QA pending. |

| Branch or PR | Exact SHA and scope |
|---|---|
| Synthetic baseline `codex/xauusd-integration-rc` | `d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe` |
| Calendar baseline `codex/xauusd-int-cal-remediation` | `e601b10d99e463a6db4b1bab211d193d9c86b60a` |
| Collector baseline `codex/xauusd-dashboard-integration-qa` | `69b45062ebb8b615b46f200c28a078e71b4e503c` |
| Readiness baseline `codex/xauusd-consolidated-system-readiness` | `db34963263e0fba6b97bb37e4cae55ea58af22b5` |
| CI candidate `codex/xauusd-final-ci` (draft #13) | `a71b92ebccaa113f9d3803b261a40968d49881da` |
| CI verification `codex/xauusd-final-ci-rc-verification` (draft #14) | `0875b37609a9d770d619d1d0e9b838f47834e63d` |
| Calendar `codex/phase-02b-int-cal` (open #11) | `55aff7269b8895f12ce781e0f8b614556e4d9c2f` |
| Collector `codex/xauusd-final-collector` | `6e2608d3606c370e38e149f414faf08a1bebf0f1` |

Synthetic registry output reproduced byte-for-byte at SHA-256 `6baa1d4c625f772cb4781e7c55be385f46e6dd38e34712a2e2fdd2b210b2ce8d`. Ten research and 26 archived R5.1 evidence checksums verified. Parity fixture regeneration, Python/JS parity across 9 cases, 420 trades and 30,000 bars, 68 additional JavaScript regression cases, and the dataset guard passed. Independent QA still owns the pinned parallel 03B/03C and realtime v2 dispositions.

Hosted collector run **47642727213** passed on the final branch SHA, with 895 Python passes, 5 skips, 0 xfails, 13 frontend unit passes, legacy parity and four Chromium flows. The inherited skips are unchanged R3-era characterization selections. The earlier collector SHA checks failed on a synthetic fixture that entered the non-operational branch and an existing fault injector that depended on the worker module's queue export. These were corrected in source and test follow-ups. No timing trial outcome was discarded.

## MASTER LOG UPDATE

Append a targeted engineering event to the canonical log. Record the exact candidate table above, both hosted PR checks and push regression for #11, the hosted CI repair PRs, and the collector safety delta and measured Linux contention results. Record final collector hosted run 47642727213 and preserve the 58/80 session-stop result and the two-CPU Cloud limitation. Leave main adoption, branch protection, repository-wide provenance, collector timing acceptance, independent collector IQA, Windows/MT5, Phase 04, actionable signals and all operational release gates pending. The canonical log and progress dashboard were left at their existing revisions.

[CI and branch protection](XAUUSD_CI_AND_BRANCH_PROTECTION_VERIFICATION.md) · [INT-CAL PR #11](XAUUSD_INT_CAL_PR11_VERIFICATION.md) · [Collector timing](XAUUSD_COLLECTOR_TIMING_REMEDIATION.md) · [Independent QA handoff](XAUUSD_FINAL_REMEDIATION_IQA_HANDOFF.md)
