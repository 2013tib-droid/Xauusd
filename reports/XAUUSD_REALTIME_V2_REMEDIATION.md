# Realtime v2 synthetic remediation

Baseline `16fe479b3c2d280f906d64a4cee2e32996ab92f6`. Independent audit `0f7d2cc548ce4ecc4fd751f5523ee3504c303f70` with evidence `d4fbf911dd5fbe2d237b2c96b7c50f295c08eedd`.

| Finding | Before | Candidate disposition |
|---|---|---|
| RT2-IQA-01 | Adapter timestamps alone governed writer eligibility | Synthetic staged-commit contract tests queue, processing and commit overruns with exclusive expiry. Integration of the timing fence into the v2 append/publication path remains open. |
| RT2-IQA-02 | Price drift was conflated with clock integrity | Controlled clock-confidence contract checks uncertainty, offset, age, monotonic regression and wall-clock adjustments. Virtual replay preserves deterministic event time. Native evidence source, wiring and qualification remain open. |
| RT2-IQA-03 | Tampered checkpoint could expose a previously invalidated entry | Latest API checks pending and eligible entries against a matching committed audit transition joined to fingerprint-checked market-event evidence. The original independent assertion failed at baseline with HTTP 200 ELIGIBLE. |
| RT2-IQA-04 | Full-journal recovery can outlast expiry | Bounded recovery design below. Resume remains gated. |
| RT2-IQA-05 | No collector minute completeness boundary | Separate synthetic collector receipt contract exercises ordered/complete input, duplicates, timeout, ACK and generation fencing. Native bridge remains blocked. |
| RT2-IQA-07 | Independent cases outside normal CI | Imported independent suite with recorded provenance. Original suite remains available for exact baseline reproduction. |

The API check covers checkpoint-only tampering with committed evidence available. Coordinated rewriting or replacement of the database requires a separately anchored high-watermark and authenticated evidence. The audit lookup has no certified native latency bound. All v2 entries in this work are diagnostic.

## Bounded recovery and publication contract

Keep a versioned, configuration-bound state snapshot at an authenticated journal prefix. Record generation, predecessor digest, committed event offset and trusted clock epoch in the snapshot and preserve the preceding trusted watermark outside the mutable journal. Start in diagnostic quarantine. Impose hard elapsed and event-count limits on prefix validation and suffix replay. After a restart, discard old eligibility, pending submissions and receipts. A missing prefix, rollback, stalled replay or stale synchronization keeps the generation unavailable. Rebuild only from fully verified minute evidence and a new warmup.

Sample a trusted processing clock before validation, after validation and after committing to a diagnostic staging store. Map the UTC expiry to a monotonic deadline using fresh synchronization evidence and a conservative uncertainty bound. A receipt can be made available only after a timely staged commit and a current eligibility check. Expire it at equality and serialize generation changes with release. Recovery timeouts and ACK failures must stop capture and invalidate the downstream generation. A minute heartbeat requires contiguous ordered sequences and positive completeness evidence. Independently verify cross-process receipt visibility, duplicate handling, rollback and late-commit fencing before activation. Current v2 offline replay retains its virtual-time contract, and the staged deadline fence and collector receipt prototype have no native adapter.

On the integrated code, the archived independent test body passes. The in-tree copy promotes that strict failure to a passing regression. The original marker and the original reproduction remain in independent history. Local integration ran 292 independent and nine staged timing cases, all passing with the original assertion active. The unchanged event-time matrix reproduced 76/162 plus all 18 deadline-diagonal cells. Staged processing tests use separate observation times and are outside that denominator.

Published standalone candidate `8da0f181543daebaf5b15eb06cdb6322d6db2704`, including exact-SHA [hosted CI](https://github.com/2013tib-droid/Xauusd/actions/runs/47657539225) and a regression for rolling a checkpoint entry back to pending after validation is already committed. The half-open event-time envelope still reproduces the original matrix exactly. The timed prototype and diagnostic API changes preserve the native-source refusal.
