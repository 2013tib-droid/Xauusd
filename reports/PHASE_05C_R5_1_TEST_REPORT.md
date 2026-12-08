# Phase 05C-R5.1 test report

The pinned R5 implementation is `4bd69794a792ead5ed370f341908aa7bd6c6b0c4`. The independent evidence is pinned to `8dcc632f193e0a1860423925f39240d58f3c0e3f`. The candidate is the commit tested by the branch's [Phase 05C-R5.1 workflow](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-05c-r5-1.yml?query=branch%3Acodex%2Fphase-05c-r5-1-atomic-publication). The workflow asserts checkout identity and includes the exact SHA in the evidence artifact and SHA-256 manifest, with JUnit XML for each comparison.

| Check | Expected verified comparison |
| --- | --- |
| Original independent source and manifest | 22 SHA-256 entries, plus a Git comparison against the full pinned QA directory |
| Unchanged independent probes | R5 passes all 19, including both defect characterizations. R5.1 passes the other 17. Both unchanged characterizations fail at their original cursor/seal advancement assertion. |
| New deadline probes | R5 shows six expected regression failures and passes timely publication and writer handoff. R5.1 passes all eight. |
| Identity preservation | All 887 R5 identities remain. The five R3 historical skips retain their exact identities and reasons. |
| Pinned R3 comparison | Five original characterizations pass on `0bcc8e0b2422cce642563644fcc24df8ac2c3e3c`. |
| Pinned R4 comparison | Five expected failures reproduce independently on `1e0516822102aa7d7aa4e8b513e2d4110bfe97be`. |
| Candidate checks | Protected-path and dataset guards, Python suite, API isolation, Python smoke tests, JS parity and engine regression, dashboard build and browser flows. |

The new probes use deterministic monotonic time for deadline boundaries. The lock probe acquires an actual competing SQLite write lock, holds it long enough to observe a wait and advances simulated time before releasing it. The in-flight test injects time through a COMMIT trace callback and checks quarantine before the fault is recorded and after reopening. This is a synthetic timing injection. It provides no physical filesystem latency or native Windows qualification.
