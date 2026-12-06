# XAUUSD integration remediation

The verified main baseline is `18f7510802f4fc8bde244564a787fe4e9377bdd9`. The audit input remains `db34963263e0fba6b97bb37e4cae55ea58af22b5`. All 14 reports in that package were read against the pinned tree. The main-based QA candidate implementation and CI definition are pinned at `97d4419270648493379612864b0c141725a80c01`. This report is published in a subsequent report-only commit on the same branch. [Consolidated handoff](https://github.com/2013tib-droid/Xauusd/blob/db34963263e0fba6b97bb37e4cae55ea58af22b5/reports/XAUUSD_CONSOLIDATED_READINESS_HANDOFF.md)

## Integration sequence

```text
main (02A execution/parity, 02B dataset guards and INT quarantine)
  └─ 03B reviewed strategy framework → 03C R1 frozen synthetic research → QA candidate
INT → INT-CAL remediation → independent F01/F08 review + required PR check → owner decision
03C → 05A v2 independent disposition → 05B UAT-R1 owner retest
                                     → combined 05B/05C QA → owner release decision
HDR2 lineage → independent R3 disposition and approved data acquisition → dataset qualification
qualified data + calendar evidence + approved loader and authorization → Phase 04
```

The 03B pin is `e30c5b858e33864d0147e0abd68bfdbbdf36a53d` and is already ancestral to the 03C evidence head `dfd230c56f276f0e1d335758caa75c49feedd6f5`, which contains the R1 engineering pin `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120`. The integration merges that lineage once and stages it for synthetic QA. Owner synthetic release sign-off remains pending. The verified baseline already carries #6, #7, #9 and the report-only #10. Phase 02B dataset HOLD remains in force. [03B verdict](PHASE_03B_IQA_REPORT.md) · [03C R1 verdict](PHASE_03C_IQA_R1_REPORT.md)

| Blocker | Before | Engineering result and gate |
|---|---|---|
| INT-CAL F01 / F02 | Exact PR head `e9b5ffb1b9b68fd96a0e67d9f8219fa092366ba9` failed required Situs & Uji (47524712298) and passed dedicated INT-CAL (47524119855) | `e601b10d99e463a6db4b1bab211d193d9c86b60a` relocates standalone provenance to a full-history dedicated gate with an explicit commit argument. All original ancestry, linearity, protected-tree and additive-path checks remain enforced there. The default shallow repository gate is unchanged. Independent disposition and refreshed required PR CI remain pending. |
| Dashboard convergence | UAT-R1 and R5.1 edited the same source after `fc9645aec861b0593cba9b635df312f817e4d5a9`. | QA-only `69b45062ebb8b615b46f200c28a078e71b4e503c` preserves both lineages. Source delta from R5.1 is the unconditional rerender of cached History on timezone changes. The combined browser test exercises diagnostics failure while History remains cached. Collector and realtime source and Python tests are byte-identical to R5.1. |
| Realtime, owner UAT and native pilot | v2 independent approval unverified, owner dashboard retest pending, R5.1 synthetic PASS WITH LIMITATIONS | Gates remain open. Dashboard QA ref carries v2 and the collector only for isolated synthetic tests. |
| Historical validation and HDR2 | No approved historical loader, qualified dataset or defensible real calendar evidence. HDR2 R3 verdict pending. | Phase 04 remains blocked. No historical execution or pilot was performed. |

## INT-CAL cause and finding disposition

The original test used `git merge-base` with an INT commit missing from a depth-one checkout and exited 128. A full checkout of an integration merge would still fail its zero-merge requirement. Test logic that describes a standalone branch belongs with that branch's provenance gate. It now examines the named candidate's committed tree rather than a worktree. A depth-one local checkout of a simulated merge with main passed the repository gate's Python and parity steps and reproduced the tracked parity fixtures. [Original hosted failure](https://github.com/2013tib-droid/Xauusd/actions/runs/47524712298) · [Original dedicated run](https://github.com/2013tib-droid/Xauusd/actions/runs/47524119855)

F08 adds direct rejection tests for a partition ending before declared coverage, a non-quarantine namespace, and a non-synthetic identity. The direct calendar test verifies rejection before dataset assembly. F11 now rejects non-object M1 rows with a classified error. F03–F05 require independently evidenced calendar timing and trust before real adoption. F06 edge omissions remain exposed in the audit and require consumer bounds. F07 requires the quarantine envelope at any future loader boundary. F09 scale, F10 schema parity and F12 weekend exposure remain follow-up scope. Neither the calendar eligibility rules nor the historical dataset guard was relaxed. [Independent findings](https://github.com/2013tib-droid/Xauusd/blob/cfa845dce06425b434a676c9c872ce401e6d7fae/reports/PHASE_02B_INT_CAL_IQA_FINDINGS.json)

No separate Claude verdict on the consolidated pin was located in the available GitHub refs or PR search. Archived component verdicts remain scoped to their original SHAs. Reconcile a later consolidated review as a dated delta against the original audit pin.
