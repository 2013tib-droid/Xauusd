# Phase 02B HDR2 WINPREP R2 remediation

## Storage and trust model selected before implementation

Keep a sibling commitment store outside each raw acquisition directory. Bind it to the destination and approved plan or desktop request, including its session and approval digest where applicable. Treat the commitment as authoritative even when the raw directory presents a valid shorter prefix. A reader must reconcile the expected windows and receipt digests before reporting coverage. The retained receipts' digests bind the snapshot digests indirectly.

The store is on the same private local filesystem. Its independence is from artifact-folder deletion, backup and restore, and receipt rewriting. Retain and back it up separately from raw delivery and review copies. A user with write access to both stores can rewrite or roll back both. SHA-256 supplies integrity comparison against the retained store. Authenticating a history against an administrator or resisting complete rollback would require separately controlled, monotonic external custody. Private ACLs and separate, versioned backup custody reduce exposure.

Recovery must distinguish a registered intent from committed state. Write the intent before publishing the affected receipt, verify the published artifacts, and advance the commitment last. A recovery can complete that exact intent only after checking the unaffected committed evidence. Missing committed evidence is a refusal, including on resume. Initialization cannot infer a new commitment from existing receipts.
