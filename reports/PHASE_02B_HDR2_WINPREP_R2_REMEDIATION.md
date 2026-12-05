# Phase 02B HDR2 WINPREP R2 remediation

## Storage and trust model selected before implementation

Keep a sibling commitment store outside each raw acquisition directory. Bind it to the destination and approved plan or desktop request, including its session and approval digest where applicable. Treat the commitment as authoritative even when the raw directory presents a valid shorter prefix. A reader must reconcile the expected windows and receipt digests before reporting coverage. The retained receipts' digests bind the snapshot digests indirectly.

The store is on the same private local filesystem. Its independence is from artifact-folder deletion, backup and restore, and receipt rewriting. Retain and back it up separately from raw delivery and review copies. A user with write access to both stores can rewrite or roll back both. SHA-256 supplies integrity comparison against the retained store. Authenticating a history against an administrator or resisting complete rollback would require separately controlled, monotonic external custody. Private ACLs and separate, versioned backup custody reduce exposure.

Recovery must distinguish a registered intent from committed state. Write the intent before publishing the affected receipt, verify the published artifacts, and advance the commitment last. A recovery can complete that exact intent only after checking the unaffected committed evidence. Missing committed evidence is a refusal, including on resume. Initialization cannot infer a new commitment from existing receipts.

## Pinned references and scope

| Reference | Verified value |
|---|---|
| Implementation baseline and R1 branch tip | `7ec01c10eb0942fb15b32d4912367aefd66f3ee8` on `codex/phase-02b-hdr2-r1-winprep-r1` |
| Independent QA branch tip | `93d3c7ae56feb10cc61c013bfb568a3549fb2530` on `claude/phase-02b-hdr2-winprep-r1-iqa` |
| R2 implementation candidate | `65ab0920492d1e26d9021d6920da52a74124e404` on `codex/phase-02b-hdr2-r1-winprep-r2` |
| Approved execution engine | `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b` |

The baseline was an ancestor of the independent QA commit. The target ref was available before work began. R2 was created from the pinned baseline with a clean working tree. The five independent test and runner files under `scripts/winprep_r1_iqa/` came from the QA commit by path. The independent QA commit was left outside R2 ancestry. The original report is preserved on the [pinned QA commit](https://github.com/2013tib-droid/Xauusd/blob/93d3c7ae56feb10cc61c013bfb568a3549fb2530/reports/PHASE_02B_HDR2_WINPREP_R1_INDEPENDENT_QA.md).

The imported mutation and Java driver scripts are unchanged. The Python test fixtures now emit independent JForex commitment records as the exporter would. The Full characterization uses `window=None` and mocks the reserve check so it reaches truncation. The four strict xfails became ordinary assertions after reproducing the four intended failures on R1. The Java controls assert refusal and byte preservation for observations O8 and C3. The existing developer Java interruption fixture removes the final retained record to simulate a cut before it was written. The existing MT5 marker-rewrite test now expects the retained fingerprint check to refuse before the later count/extent validation.

## Findings and evidence

| Finding | R1 baseline reproduction | R2 implementation and verification |
|---|---|---|
| NEW-01, medium | Both tail-truncation Python assertions fail. Java C3 reissued one mocked request after receipt, seal and CSV deletion. | **Addressed in implementation.** Resume, inventory and replay reconcile against the retained commitment. Candidate Java C3 issued zero history requests. R2 cases cover single and multiple tail loss, completed Pilots, missing store, stale SQLite state, and an interrupted update with earlier committed evidence missing. |
| NEW-02, low | MT5 accepted a rewritten receipt and recomputed local chain record after a snapshot was removed. | **Addressed for artifact-only rewriting.** Retained receipts and chain heads bind the local receipt and its snapshot digests. Independent artifact-only rewriting and candidate substituted-head tests refuse. Coordinated modification of both trusted stores remains outside the model. |
| NEW-03, low | Java O8 moved the original staging bytes through the symlink before refusal. | **Addressed within private-tree deployment.** Plain-path checks precede archival writes. Linux descriptor-relative archive opening and moves use no-follow path traversal. Candidate O8, collision, ancestor symlink, traversal, and hosted Windows junction cases verify zero history calls and staging preservation. See the race limitations below. |
| NEW-04, low | Source inspection found undefined policy handling, ACL and time acceptance, and an implicit `py` prerequisite. | **Addressed for supported launchers and documentation.** The runbook specifies standard-user, process-scoped policy handling and Group Policy stop conditions, ACL and clock criteria, Python selection and preflight outputs. Windows smoke includes local positive JForex preflight and approval preparation, with a synthetic executable and the pinned API JAR. Owner desktop remains unverified. |
| NEW-05, low | MT5 legacy Pilot token passed authorization for an older date. Two Java legacy invocations with the Pilot token, one blank date and one older date, issued 9 mocked requests in total. | **Addressed by retirement.** Direct MT5 command and imported probe refuse without loading the SDK. Direct Java legacy invocation issued zero mocked requests. The authorized exporters retain their explicit scope gates and the XM launcher still offers metadata-only discovery. |

**IQA-04 implementation assessment.** The remaining complete-tail deletion and artifact-only rewriting defects are addressed under the stated retention model. IQA-01, IQA-02, IQA-03, IQA-05, IQA-06 and IQA-07 retain their applicable independent regression coverage. Independent disposition is pending.

## Commitment format and recovery

- **MT5.** The adjacent `<folder>.mt5-commitment.sqlite` file binds absolute destination and canonical plan digests. An append-only transaction sequence stores a generation, window identity, complete receipt, and SHA-256 head over the previous head and current generation and receipt. A window's most recent committed generation determines its expected receipt. The committed window count and completion assessment derive from these committed identities and statuses against the approved plan. The plan, summary, raw snapshots and local `.chain` files cannot initialize or shorten this ledger. SQLite uses `synchronous=EXTRA`.
- **JForex.** The adjacent `<folder>.jforex-commitment/` holds a scope record with exact request bytes and canonical destination, binding the session and approved request digest. Each final window has a retained `.prepared` receipt and an ordinal `.committed` record containing the window identity, previous record digest and exact receipt digest. The ordinal of the last verified record gives the committed count. A month or Pilot is structurally complete when the committed prefix reaches the request end. Final empty or excluded-row states still require coverage review. `IN_PROGRESS` and `HISTORY_API_ERROR` are retryable states outside the finalized-window count.

| Transition | MT5 | JForex |
|---|---|---|
| Initialize | Publish initialization intent and preflight. Initialize the empty, scope-bound ledger before publishing the plan. | After scope and archive path checks, publish the retained scope before the session manifest and request. |
| Stage | Write and flush the candidate snapshot and pending receipt. Register its digest as the only active publication intent. | Write and flush the staged CSV. Publish the exact final receipt in the retained store as the intent. |
| Publish artifacts | Link the snapshot, publish its receipt and local chain record, and verify against the plan and snapshots. | Publish the seal, move staged bytes into the CSV without replacing previous output, and publish the final receipt. |
| Commit | Append the next generation and delete the registered intent in one SQLite transaction. Remove the local pending receipt last. | Append the next scoped commitment record after the CSV and final receipt. Retain the prepared receipt. |
| Resume after interruption | Validate prior committed receipts, anchors and snapshots, then complete only the matching pending intent. A stale local pending receipt identical to the committed version can be cleared. | Validate all committed records before capture. An exact prepared receipt permits completing publication from verified staging or an existing sealed CSV. Missing bytes for a committed window refuse recovery. |
| Read or replay | Reject missing or new receipts, invalid hashes, unexpected pending state, stale ledger state and absent stores. | Reject incomplete certified publication in normal review, absent retained records, receipt drift, and substituted chain heads. Launcher resume recognizes a valid interruption for the desktop writer to complete. |

The POSIX paths flush publication directories. The Windows implementations flush file payloads and use SQLite transactions or Java publication moves, as applicable. Directory metadata ordering under unexpected loss of power on NTFS has no hardware-level verification. A cut may leave uncertain bytes and cause a fail-closed refusal. Fault injection was process-level. Windows lacks Java's `SecureDirectoryStream`. It checks canonical paths and no-follow attributes, including junctions, before using ordinary moves. A privileged or otherwise authorized concurrent writer who can swap a directory between validation and an ordinary move is outside the private ACL assumption. On POSIX the archive is opened relative to a held descriptor and symlinks encountered during traversal are refused. Destination names use UUIDs with collision refusal. This does not provide a path-space lock against privileged concurrent rewriting.

Accidental damage or deletion of one store can be detected while the other store retains evidence of the expected state. A stale checkpoint with current artifact bytes, or stale artifacts with the current checkpoint, fail comparison. A coordinated writer can recompute checksums in both locations. Restoring both locations to a consistent older state also removes the information needed to detect that rollback. Use private ACLs and separately versioned custody of commitment records. Independent timestamped or immutable external custody is required to make authenticity or full rollback claims. Pre-R2 acquisitions lacking these records require preservation and separate archived-tool review. R2 has no automatic migration from those artifacts.

## Verification

- Pinned R1 with imported QA sources returned 393 passes and four strict xfails. With the Full fixture corrected and xfail disabled, all four intended assertions failed. The real vendor-JAR Java baseline reproduced O8 and C3.
- Candidate local suite returned 410 passes, comprising 314 existing cases, 79 passing independent cases, four former strict xfails and 13 R2 cases. The independent process interruption sweep exercises filesystem cut points. Six additional R2 cases inject before and after each SQLite transaction class. Java fault injection exercised 14 cuts around seven publication points and verified idempotent restart after each.
- Java developer and independent adversarial probes used the official JForex API 2.13.99 JAR, with the pinned SHA-256 verified locally and in hosted CI. Mocked history exercised the public interfaces. Generated stubs, when selected by the harness, establish only unit behavior. These results do not establish live desktop sandbox compatibility.
- All 21 Python and seven Java mutations were exercised. Seven Java and 19 Python mutants were killed by the combined suites. M12 (local earlier-gap check) and M14 (local chain-anchor check) survived individually because the retained commitment separately refuses both defects. Paired removal of the corresponding local check and retained verifier made each independent regression fail.
- Execution parity matched across nine cases, 420 trades and 30,000 bars. The 48 manual execution, 14 invalid config, two annualization and four precision boundary cases passed. Dataset, credential-signature and read-only broker guards passed. Protected engine, strategy, dashboard, realtime, unrelated data integration, configuration and archived evidence paths were unchanged. The four directory-relative archive manifests verified in place. The R1 root-relative manifest verified in its original `726a239400f540392a91b4b5b07ccae6987df2db` tree.
- No live or demo broker session, provider request, broker credential, trade, or operational approval was used. The target branch was published with a creation and fast-forward ref updates. Main was left untouched.

## Exact-candidate hosted CI

All four jobs succeeded on `65ab0920492d1e26d9021d6920da52a74124e404`. The earlier archive-test run failed on Windows because its synthetic session was written with CRLF while the fixture hashed LF. The final fixture writes the exact UTF-8 bytes it hashes. [Candidate run 47528159500](https://github.com/2013tib-droid/Xauusd/actions/runs/47528159500) · [Earlier run 47527918193](https://github.com/2013tib-droid/Xauusd/actions/runs/47527918193)

| Job | Result |
|---|---|
| Linux regression | 410 Python cases and protection gates passed. [Job](https://github.com/2013tib-droid/Xauusd/actions/runs/47528159500/job/145699218651) |
| JForex compile | Official API 2.13.99 fingerprint, Java 8 target compile, developer and independent probes, legacy direct refusal, archive probes and publication cuts passed. [Job](https://github.com/2013tib-droid/Xauusd/actions/runs/47528159500/job/145699218423) |
| Windows PowerShell 5.1.26100.33822 | 77 Python cases, native junction refusal, and launcher smoke including positive preparation passed. [Job](https://github.com/2013tib-droid/Xauusd/actions/runs/47528159500/job/145699218684) |
| PowerShell 7.6.10 | 77 Python cases, native junction refusal, and launcher smoke including positive preparation passed. [Job](https://github.com/2013tib-droid/Xauusd/actions/runs/47528159500/job/145699218642) |

See the [independent QA handoff and authorization matrix](PHASE_02B_HDR2_WINPREP_R2_QA_HANDOFF.md).
