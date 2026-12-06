# RT-DQA-01 rollback detection

The observed v2 writer now requires an independently provisioned trusted watermark. The synthetic virtual replay path retains its existing virtual-only contract. The observed API checks the trusted state before it can expose eligibility, together with the existing audit, receipt, session and deadline checks.

The anchor binds writer mode and epoch, checkpoint, journal tail (identity, fingerprint and payload), and release receipt. The journal offset must agree with the checkpoint. Startup still verifies full ordered replay and projections. The release path independently verifies the staged checkpoint. This freshness mechanism is scoped to rollback of the protected durable state and its publication records. Arbitrary edits to old journal rows still fall under the existing replay and committed-transition checks.

Within the SQLite writer transaction the writer compares the previous anchor and durably advances it **before** SQLite commits. The diagnostic and receipt transactions are anchored separately. If an update succeeds and the SQLite commit is lost, the anchor stays ahead and reopening refuses. If a store update fails or its result is uncertain, the current observed session is fenced. Restart may proceed only when the durable states agree. Restart rotates the epoch and withdraws pre-restart receipts. A clean close rotates the epoch too, so the pre-release anchor for that checkpoint cannot be reused after closure.

| Synthetic scenario | Required result |
|---|---|
| Whole-file rollback after invalidation | API withholds plan and reference. Writer reopen refuses. |
| Restore released copy at the same checkpoint after close | API withholds publication. Pre-release anchor remains fenced. |
| Journal tail removal or checkpoint rewind | Journal and checkpoint disagree. API and writer refuse. |
| Missing or corrupt independent anchor | Publication and reopen fail closed. |
| Interrupted update before durable advance | Current session fails closed. Fresh session can reopen the matched state and withdraw the old receipt. |
| Interrupted update after durable advance | API fails closed. Fresh session refuses inconsistent durable state. |
| Crash after diagnostic commit and before receipt release | Restart keeps the entry unpublished. |

## Native trust and deployment requirements

Provision a distinct immutable stream identity and initial anchor in a separate trust domain before creating an observed journal. The provider must support authenticated, linearizable reads and durable compare-and-set updates, with bounded service time and explicit failure reporting. It must retain successful writes across failures and restorations that can roll the journal back. Protect it from local database writers, stale replicas, snapshot restoration, accidental reinitialization and cross-stream substitution. Deploy a separate authenticated reader identity for cross-process verification if the architecture expands. Silence, missing records and ambiguous writes fail closed. An observed journal predating this feature needs a separately reviewed migration. Recovery from an ahead or inconsistent anchor requires authorized reconciliation against independently verified durable evidence.

Tests use a second SQLite file as a deterministic stand-in. Native trust isolation, durable service behavior under power loss, identity provisioning, graceful and abrupt writer liveness, OS clock synchronization and end-to-end latency remain deployment qualification work. The in-process timing session requirement remains. Recovery is still capped at 50,000 events and 20 seconds. Incremental recovery requires checkpoints bound to the trusted journal prefix and bounded replay from that prefix. The collector bridge still needs a native minute-evidence producer, explicit empty-minute semantics, generation fencing and target Windows/MT5 qualification. The 150 ms collector deadline and safe session stop remain in force.
