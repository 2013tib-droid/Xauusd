# Remediation handoff

Resolve on a separate implementation branch. Re-review shared-core changes with the HDR2 R1 owner.

| Finding | Closure evidence |
|---|---|
| IQA-01 | Enforce a persisted stage authorization and date bounds before the first history request through both exporter entry points. Cover both fresh and resumed captures and explicit live/demo constraints for the owner path. Test the exact full target with absent and wrong authorization. |
| IQA-02 | Bind each desktop window and session ID to the canonical operation request. Validate the association on prepare, resume and provenance projection. Edited wide, swapped or mismatched windows must fail before settings are emitted. |
| IQA-03 | Use a no-clobber, recoverable publication protocol. At the interruption between CSV publication and final receipt, keep prior bytes, verify and reconcile safely or refuse. Exercise Java restart directly, including existing staging and orphan CSV paths. |
| IQA-04 | Reconcile each persisted snapshot digest with inventory and surface unreferenced files explicitly. A missing earlier file must fail checks even when the latest receipt is valid. Test a crash between snapshot publication and receipt publication. |
| IQA-05 | Make initialization recoverable across every publication boundary or emit a precise, preserve-first recovery message. Test the operation record as well as target initialization. |
| IQA-06 | Reject duplicate JSON keys in evidence and receipt loading where safety decisions depend on unique keys. Test duplicate digest keys and conflicting references. |
| IQA-07 | Document pinned detached checkout, exit codes directly after each invocation, per-stage options and failure recovery in Indonesian. Validate on a fresh Windows setup. |

The audit pytest and Java tests currently reproduce observable candidate behavior, including known failures. A remediation change should invert the defect expectations in a separate implementation review and preserve regression coverage. Reassess owner GO only after the fixes and desktop prerequisites are independently verified.
