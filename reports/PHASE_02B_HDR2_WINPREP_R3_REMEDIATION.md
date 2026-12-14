# Phase 02B HDR2 WINPREP R3 remediation

R3 starts from `65ab0920492d1e26d9021d6920da52a74124e404` and addresses the findings in the [final R2 independent QA report](https://github.com/2013tib-droid/Xauusd/blob/8a35bafe902ab7cce5657a471cf1f820d9592880/reports/PHASE_02B_HDR2_WINPREP_R2_INDEPENDENT_QA_FINAL.md). The historical Pilot remains **NO-GO** pending independent QA and owner desktop verification. Phase 04 remains **NOT AUTHORIZED**.

| Finding | Engineering disposition | Verification |
| --- | --- | --- |
| NEW-06 | Remediated. A pending attempt cannot reopen a final window. An exact leftover from a completed ledger transaction can be removed without generating a new receipt. | Final-window forgery regression and transaction interruption sweep. |
| NEW-07 | Remediated. Archive moves reject junctions, symlinks and path redirection at the staging directory and archive. Acquisition also checks its raw and checkpoint directories before use. | Linux emulation and native NTFS junction cases in both hosted Windows jobs. |
| NEW-08 | Remediated. MT5 stages the receipt privately, registers its digest in SQLite, then publishes the pending receipt. Recovery requires the matching registration, plan identity, plan-order prefix and a single appended attempt. Both stable statuses require two matching reads. | Forged empty, row-bearing and out-of-order pending cases, registered inconsistency cases, inventory, replay and publication-interruption coverage. |

The retained ledger now verifies window identity and attempt lineage across generations. Retries may revisit earlier unfinished windows. First publication of a window must extend the plan-order prefix. Inventory and diagnostic replay continue to verify the full acquisition chain before supplying evidence. Genuine diagnostic-only observations retain their existing replay behavior and quality flags.

MT5 launcher resume checks the operation's finish records before entering the acquisition loop. A missing plan or ledger for a finished window requires manual review, including deletion of both the window folder and its sibling store. The legacy collection runbooks now identify the retired procedures and point to the current owner runbook.

## Remaining limitations

- R2 pending receipts with a matching retained intent remain recoverable. An R2 crash before registration can leave an ambiguous published `.pending`. Preserve it for manual review. R3 staging before registration can be archived and retried.
- Coordinated rollback or modification of both evidence stores remains outside the integrity guarantee. If all evidence and operation witnesses are removed, their absence cannot establish what happened.
- Power-loss ordering, concurrent privileged directory substitution and owner desktop behavior remain unverified. Broker connectivity, real historical coverage and historical UTC remain unverified.
