# XAUUSD low-storage independent QA handoff

Review `codex/phase-02b-low-storage-implementation` at the exact published implementation commit. The parent is HDR2 R3 `3eb7bd9a3f6eb6c228287c0b916f04819af2755b`. The exact-head hosted workflow is **Phase 02B low-storage synthetic verification**. The existing operational gates and independent QA candidate refs stay in force. The Linux job includes the inherited HDR2 replay-prefix test. Windows excludes that one test because the unchanged legacy validator emits native path separators in its reference fingerprints and then looks up POSIX keys. The initial Windows run passed the other 134 tests and exposed that baseline mismatch.

## Minimum independent delta scope

1. Reproduce 50/75/100 GB admission, cross-volume aliasing, inability to read capacity, falling free space, partial custody overhead and safe restart. Compare the new Java path against the existing Probe, Pilot and Full approval and receipt contract. Verify a new day cannot oversubscribe retained old windows or vendor cache.
2. Challenge exact custody and conversion with altered seals/receipts, interrupted commit, missing hours, linked paths, midnight ownership, duplicates, anomalous quotes and insufficient space. Compare Parquet and raw row values and order, and M1/M5/M15 bars and gap states against an independent monolithic fixture.
3. Exercise protected session state, offset/range changes, response loss after final upload, altered metadata and readback, duplicate IDs, authorization, hard quota and backoff. Race journal restarts at archive manifest publication. Verify independent restore refusal and lack of source-deletion authority.
4. Assess whether cancellation, journal corruption and power loss can expose a false verified catalog. Review the assumed exclusive primary archive writer and real filesystem/Drive semantics independently. Treat mock integrity results and native evidence as distinct gates.

## Deferred owner checklist

- Reconcile earlier Jalur C evidence against the candidate. Confirm the supported Windows/JForex build, private NTFS paths, volume identities, ACLs and vendor cache location and enforced limit.
- Create or select the approved Google Cloud project, enable Drive API v3 and approve least-privilege `drive.file` consent only under separate authorization. Keep tokens, session URLs and client configuration in private Windows storage outside Git. Use a dedicated owner-only My Drive folder and confirm its permissions are visible to the scoped app.
- Confirm dated provider rights for automated retrieval, private cloud storage and backup, internal research, and retention. Confirm the private primary and separate backup failure domains and test an exact restore. The availability of an external SSD is open.
- Obtain separate sizing, probe, pilot and full-stage releases as applicable. Measure peak local cache and staging, including delayed writes, active partials and retained windows. Measure cloud byte and readback costs, verify both reserves and review the achievable run horizon given disabled automatic eviction.
- Verify exact-feed access, historical paired-tick depth, UTC and dated quote calendar, independent coverage and licensed comparison. Phase 04 also requires reviewed integration/research handoff and approval. The candidate supplies synthetic engineering evidence only.
