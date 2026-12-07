# Hosted CI evidence for exact release-candidate SHAs

Verified against GitHub's REST `head_sha` at 2026-12-07 11:49 UTC. Engineering evidence is synthetic. A skipped job does not count as a pass.

| Candidate | Exact commit SHA | Hosted workflow | Conclusion | Jobs |
|---|---|---|---|---|
| Research | `ed4bcbe36c27e6f7d57ff1c0f466ed41afa8289f` | [DQA-R-01 stop coverage](https://github.com/2013tib-droid/Xauusd/actions/runs/47810538655) | success | 3 success |
| Integration | `c9d25401f1b85ea4282645b421615fd8bd1583bd` | [DQA-R-01 stop coverage](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535831) | success | 3 success |
| Integration | `c9d25401f1b85ea4282645b421615fd8bd1583bd` | [Coordinated synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535838) | success | 2 success, 1 skipped |
| Integration | `c9d25401f1b85ea4282645b421615fd8bd1583bd` | [Synthetic realtime v2 delta](https://github.com/2013tib-droid/Xauusd/actions/runs/47810536018) | success | 1 success, 1 skipped |
| Low-storage | `ed106a6894c9fb7cc957398bc9e22e644e03e82c` | [Phase 02B low-storage synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47808289277) | success | 9 success |
| Drive OAuth | `ae3790121505b0145058cde668469467e99c4b08` | [Phase 02B Drive OAuth synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47809065465) | success | 7 success |
| Backup follow-up | `19c77e5631cc1c2745b71047b6742f574dfd4533` | [Phase 02B low-storage synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47808954840) | success | 9 success |
| Draft PR #15 guard | `d2a56368830cb63f847a0f71d350224a19adbaa2` | [Canonical project history](https://github.com/2013tib-droid/Xauusd/actions/runs/47811309693) | success | 1 success |
| Draft PR #15 Pages tests | `d2a56368830cb63f847a0f71d350224a19adbaa2` | [Situs & Uji](https://github.com/2013tib-droid/Xauusd/actions/runs/47811309800) | success | 1 success, 2 skipped |

## Job evidence

- The final research SHA `ed4bcbe` passed 550 full regressions with three inherited xfails, 278 stop-coverage tests, 46 independent research tests including the five dense cases, and both stop-coverage mutants. [Research workflow](https://github.com/2013tib-droid/Xauusd/actions/runs/47810538655)
- The final integration SHA `c9d2540` passed 1,187 full regressions with three inherited xfails, 278 stop-coverage tests and 46 independent research tests including the five dense cases. The coordinated integration workflow also passed the registry, JavaScript parity and dashboard checks. [Stop workflow](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535831) · [Coordinated verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535838)
- The preceding research SHA `aa05624f2e30cc26f1f1c8fdc2a87c6b5739bb03` passed 550 inherited regressions with 3 inherited xfails, 324 independent tests including dense cases, and killed both stop-coverage mutants. [Research job](https://github.com/2013tib-droid/Xauusd/actions/runs/47808859523/job/146593762716)
- The preceding integration SHA `2a87d558e487759022778e315fea8e7e7a086b10` passed 1,187 regressions with 3 inherited xfails, dataset and registry checks with three hash seeds, and JavaScript parity. The dashboard job also passed. [Integrated synthetic run](https://github.com/2013tib-droid/Xauusd/actions/runs/47808855968)
- Both current candidate heads passed the hosted S19/S20 mutation jobs. [Research mutations](https://github.com/2013tib-droid/Xauusd/actions/runs/47810538655/job/146599480628) · [Integration mutations](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535831/job/146599469481)
- The OAuth Ubuntu core at `ae37901` passed the 25 independent probes. The 24-mutant run met the 22/24 union threshold with both unmutated controls passing. [OAuth Ubuntu job](https://github.com/2013tib-droid/Xauusd/actions/runs/47809065465/job/146594476608)
- The low-storage Ubuntu core at `ed106a6` passed 44 targeted tests, with the two journal-loss/search-lag sweeps deselected from core and run in their own successful jobs. [Core job](https://github.com/2013tib-droid/Xauusd/actions/runs/47808289277/job/146591792583) · [Crash-after sweep](https://github.com/2013tib-droid/Xauusd/actions/runs/47808289277/job/146591792405) · [Lost-response sweep](https://github.com/2013tib-droid/Xauusd/actions/runs/47808289277/job/146591792535)
- The final integration SHA `c9d2540` passed hosted realtime with 324 core, 292 archived, 49 writer/API and 3 independent provider tests. [Realtime job](https://github.com/2013tib-droid/Xauusd/actions/runs/47810536018/job/146599469828)
- The stop workflow on the final heads distributes full regression, independent/dense probes, and S19/S20 mutations across three jobs. Relative to the preceding candidate heads `aa05624f2e30cc26f1f1c8fdc2a87c6b5739bb03` and `2a87d558e487759022778e315fea8e7e7a086b10`, only this workflow file changed. The integration workflow also checks blob equality for research code and registry against the pinned research candidate.
- The first integration run at `c6451e6253b7b72f6e7d29927121e4ab0f62a79e` failed the registry comparison after the source tree changed. The first OAuth run at `f2b2393a7feb071d5831b0f5f7d11d7ff9c1c181` refused an added synthetic upload URL. The current candidate has the provenance-updated registry and the short dummy fixture. [Registry diagnostic](https://github.com/2013tib-droid/Xauusd/actions/runs/47808029676) · [OAuth diagnostic](https://github.com/2013tib-droid/Xauusd/actions/runs/47808865391)

Bootstrap `b1d528806defba6d01c563186b74647042a35cad` returned zero hosted push or pull-request runs. The checks on draft PR #15 tested the guard and site at the documented earlier PR head. Owner authorization, adoption of the repository ruleset, and qualified native evidence remain mandatory.
