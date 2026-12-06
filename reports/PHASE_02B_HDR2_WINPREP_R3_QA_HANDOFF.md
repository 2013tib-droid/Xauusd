# Phase 02B HDR2 WINPREP R3 independent QA handoff

| Reference | Pin |
| --- | --- |
| Implementation baseline | `65ab0920492d1e26d9021d6920da52a74124e404` |
| Final R2 independent QA | `8a35bafe902ab7cce5657a471cf1f820d9592880` |
| R3 candidate | Use the exact published SHA in the delivery summary and confirm that the hosted run has that head SHA. |
| Candidate branch | `codex/phase-02b-hdr2-r1-winprep-r3` |

Run with synthetic fixtures and mocked providers only. [Remediation report](PHASE_02B_HDR2_WINPREP_R3_REMEDIATION.md)

~~~sh
python -m pip install -r requirements-data.txt
python -m pytest -q tests scripts
bash scripts/test_phase_02b_sq.sh
~~~

1. Review the MT5 staging, retained registration, receipt and anchor publication, ledger transaction and cleanup boundaries. Interrupt before and after registration, including while publishing a retry and after the ledger commit. Confirm that only valid registered attempts survive and pre-registration staging can be retried.
2. Repeat the final R2 QA probes against the R3 pin. A forged unregistered pending now causes refusal and preserves files, including the first-window and out-of-order cases. The original R2 suite contains expected-failure and impact-bound assertions written for the vulnerable behavior. Update those expectations in the independent workspace. Also exercise a valid legacy R2 pending with a retained intent.
3. Delete a finished launcher window and its sibling ledger while preserving operation results. Confirm manual review and zero history requests. Repeat with one store missing and with a legitimate first interruption.
4. Inspect both hosted Windows jobs for the native MT5 archive and parent-directory junction cases. Verify staging and outside files are unchanged upon refusal. Review the existing JForex vendor-JAR and Windows launcher checks.
5. Record the independent dispositions for NEW-06, NEW-07 and NEW-08. Owner desktop verification and separate owner authorization are required before historical Pilot activity. The historical Pilot remains **NO-GO** and Phase 04 remains **NOT AUTHORIZED**.
