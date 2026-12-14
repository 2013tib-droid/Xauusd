# Q9 independent review record and commit provenance

Q9 was already performed by a separate Claude Code session. Its [primary report and test evidence](https://github.com/2013tib-droid/Xauusd/blob/20ff1db12721d0c3a7b17087395ed4e7d5ea2d33/reports/XAUUSD_Q9_C6_INDEPENDENT_REVIEW.md) are in [PR #64](https://github.com/2013tib-droid/Xauusd/pull/64). This record adds the requested Git provenance and maps the existing findings to individual requirements. Q9 was awaiting publication to `main` at preflight.

## Provenance and independence

| Role | Exact identity |
|---|---|
| Pre-C6 baseline, PR #62 merge | `71f186556632a08d52cbe3b7c0b2b502266622a4` |
| C6 implementation, PR #63 head | `c57eca8fe90ce4d4ab43f489b92a81792a7cde7b` |
| Reviewed `main`, PR #63 merge | `a5a0c91f80eac362cc51965d0712c4d27c323177` |
| Independent review delivery, PR #64 head | `20ff1db12721d0c3a7b17087395ed4e7d5ea2d33` |

The two parents of the PR #63 merge are the pre-C6 baseline and the C6 head above. The only path commit for `xauusd/cekdata.py` in that range is `c57eca8`. The old ref resolves to blob `060c6a819ae0d25a81e3595a873a6b788a4e56cf`. Both the C6 head and reviewed merge resolve to blob `8f74c5e36a870219caca513f18660f918bd44358`. Local Git history and GitHub's file metadata agree. The two inspections were of different revisions, and v1.34 records the change on the C6 branch.

The primary reviewer identifies a separate session from the C6/Q1 author. Codex was independent of both sessions and verified commit provenance. The primary reviewer ran the functional tests. Codex reused that evidence per the duplicate-work restriction.

## Verdicts and evidence

| Requirement | Verdict | Evidence from the primary review |
|---|---|---|
| Q1-F1 | **PASS** for the documented no-gap requirement | The peak check runs without gaps and rejects the +7 h control. A ±1 h shift remains unresolvable without distinguishing gaps and is reported as a limitation. |
| Q1-F2 | **FAIL** for general fail-closed candidate comparison | Both wrong explicit partners stop in nominal Athens and NY+7 fixtures. Q9-F1 (MEDIUM) shows peak ranking can outweigh six missed weeks and let an incorrect NY+7 interpretation pass `diagnostik`. |
| Q1-F3 | **PASS WITH LIMITATIONS** | Automatic ties stop and explicit ties are flagged. Q9-F2 (LOW) shows the automatic explanation can wrongly say gaps are absent when the date range lacks a distinguishing DST week. |
| Overall Q9 | **FAIL** against full fail-closed acceptance | The primary report's published verdict remains **ACCEPTED WITH FINDINGS**. The stricter acceptance label here reflects its demonstrated unsafe candidate-selection result. |

The primary review reports **8 passed, 5 strict xfailed** on independent synthetic probes and **55 passed** across `test_cekdata.py`, `test_cekdata_q1_kontrol_negatif.py`, and `test_diagnostik.py`. Fixtures covered the 2021–2022 DST mismatch weeks, summer-only ties, explicit overrides, out-of-list equivalent zones, and `diagnostik` integration. The recorded full run had **1821 passed, 4 failed, 5 skipped, 4 xfailed**, with the four dashboard failures attributed to the unbuilt dashboard in the primary report. See that report for its separate CI evidence and limitations.

C7 must correct the ranking and ambiguity text, and Q10 must independently verify the controls. D-TZ and L5 remain owner gates. Phase 04 is **BLOCKED**, the realtime pilot is **NO-GO**, and profitability is **UNKNOWN**.
