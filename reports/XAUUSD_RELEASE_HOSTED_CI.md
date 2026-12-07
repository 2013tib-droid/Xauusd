# Hosted CI evidence for exact release-candidate SHAs

Status checkpoint on 7 December 2026. Results refer to push event runs retrieved from GitHub Actions by the full commit SHA. Engineering evidence here is synthetic.

| Candidate | Exact commit SHA | Hosted workflow | Observed status |
|---|---|---|---|
| Research | `aa05624f2e30cc26f1f1c8fdc2a87c6b5739bb03` | [DQA-R-01 stop coverage](https://github.com/2013tib-droid/Xauusd/actions/runs/47808859523) | in_progress |
| Integration | `2a87d558e487759022778e315fea8e7e7a086b10` | [Synthetic realtime v2 delta](https://github.com/2013tib-droid/Xauusd/actions/runs/47808855957) | in_progress |
| Integration | `2a87d558e487759022778e315fea8e7e7a086b10` | [DQA-R-01 stop coverage](https://github.com/2013tib-droid/Xauusd/actions/runs/47808856051) | in_progress |
| Integration | `2a87d558e487759022778e315fea8e7e7a086b10` | [Coordinated synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47808855968) | in_progress |
| Low-storage | `ed106a6894c9fb7cc957398bc9e22e644e03e82c` | [Phase 02B low-storage synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47808289277) | in_progress |
| Drive OAuth | `ae3790121505b0145058cde668469467e99c4b08` | [Phase 02B Drive OAuth synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47809065465) | queued |
| Backup follow-up | `19c77e5631cc1c2745b71047b6742f574dfd4533` | [Phase 02B low-storage synthetic verification](https://github.com/2013tib-droid/Xauusd/actions/runs/47808954840) | in_progress |

Earlier candidates are superseded. The first integration run [47808029676](https://github.com/2013tib-droid/Xauusd/actions/runs/47808029676) at `c6451e6253b7b72f6e7d29927121e4ab0f62a79e` failed the registry comparison because the source tree changed. The first OAuth guard run [47808865391](https://github.com/2013tib-droid/Xauusd/actions/runs/47808865391) at `f2b2393a7feb071d5831b0f5f7d11d7ff9c1c181` refused an added synthetic upload URL. Both results are retained as diagnostic evidence. The updated registry and short dummy fixture are in the current SHAs above.

Bootstrap `b1d528806defba6d01c563186b74647042a35cad` returned no hosted push or pull-request actions. Owner authorization and separately qualified native evidence remain mandatory.
