# Hosted CI evidence for exact release-candidate SHAs

Verified against GitHub's REST `head_sha` at 2026-12-07 11:33 UTC. Engineering evidence is synthetic. A skipped job does not count as a pass.

| Candidate | Exact commit SHA | Hosted workflow | Conclusion | Jobs |
|---|---|---|---|---|
| Research | `ed4bcbe36c27e6f7d57ff1c0f466ed41afa8289f` | [DQA-R-01 stop coverage](https://github.com/2013tib-droid/Xauusd/actions/runs/47810538655) | in progress | 2 success, 1 in progress |
| Integration | `c9d25401f1b85ea4282645b421615fd8bd1583bd` | [DQA-R-01 stop coverage](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535831) | in progress | 1 success, 2 in progress |
| Integration | `c9d25401f1b85ea4282645b421615fd8bd1583bd` | [Coordinated synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47810535838) | in progress | 1 success, 1 skipped, 1 in progress |
| Integration | `c9d25401f1b85ea4282645b421615fd8bd1583bd` | [Synthetic realtime v2 delta](https://github.com/2013tib-droid/Xauusd/actions/runs/47810536018) | in progress | 1 skipped, 1 in progress |
| Low-storage | `ed106a6894c9fb7cc957398bc9e22e644e03e82c` | [Phase 02B low-storage synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47808289277) | success | 9 success |
| Drive OAuth | `ae3790121505b0145058cde668469467e99c4b08` | [Phase 02B Drive OAuth synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47809065465) | in progress | 6 success, 1 in progress |
| Backup follow-up | `19c77e5631cc1c2745b71047b6742f574dfd4533` | [Phase 02B low-storage synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47808954840) | in progress | 8 success, 1 in progress |
| Draft PR #15 guard | `001123205e962f516e794f337bebc5869a79ffa4` | [Canonical project history](https://github.com/2013tib-droid/Xauusd/actions/runs/47809357079) | success | 1 success |
| Draft PR #15 Pages tests | `001123205e962f516e794f337bebc5869a79ffa4` | [Situs & Uji](https://github.com/2013tib-droid/Xauusd/actions/runs/47809356940) | success | 1 success, 2 skipped |

## Job evidence

- The OAuth Ubuntu core at `ae37901` passed the 25 independent probes. The 24-mutant run met the 22/24 union threshold with both unmutated controls passing. [OAuth Ubuntu job](https://github.com/2013tib-droid/Xauusd/actions/runs/47809065465/job/146594476608)
- The low-storage Ubuntu core at `ed106a6` passed 44 targeted tests, with the two journal-loss/search-lag sweeps deselected from core and run in their own successful jobs. [Core job](https://github.com/2013tib-droid/Xauusd/actions/runs/47808289277/job/146591792583) · [Crash-after sweep](https://github.com/2013tib-droid/Xauusd/actions/runs/47808289277/job/146591792405) · [Lost-response sweep](https://github.com/2013tib-droid/Xauusd/actions/runs/47808289277/job/146591792535)
- The preceding integration SHA `2a87d558e487759022778e315fea8e7e7a086b10` passed the hosted realtime workflow with 324 core, 292 archived, 49 writer/API and 3 independent provider tests. The same execution and test blobs are in the latest integration head. [Realtime job](https://github.com/2013tib-droid/Xauusd/actions/runs/47808855957/job/146593749939)
- The stop workflow on the final heads distributes full regression, independent/dense probes, and S19/S20 mutations across three jobs. Relative to the preceding candidate heads `aa05624f2e30cc26f1f1c8fdc2a87c6b5739bb03` and `2a87d558e487759022778e315fea8e7e7a086b10`, only this workflow file changed. The integration workflow also checks blob equality for research code and registry against the pinned research candidate.
- The first integration run at `c6451e6253b7b72f6e7d29927121e4ab0f62a79e` failed the registry comparison after the source tree changed. The first OAuth run at `f2b2393a7feb071d5831b0f5f7d11d7ff9c1c181` refused an added synthetic upload URL. The current candidate has the provenance-updated registry and the short dummy fixture. [Registry diagnostic](https://github.com/2013tib-droid/Xauusd/actions/runs/47808029676) · [OAuth diagnostic](https://github.com/2013tib-droid/Xauusd/actions/runs/47808865391)

Bootstrap `b1d528806defba6d01c563186b74647042a35cad` returned zero hosted push or pull-request runs. The checks on draft PR #15 tested the guard and site at the documented earlier PR head. Owner authorization, adoption of the repository ruleset, and qualified native evidence remain mandatory.
