# XAUUSD low-storage — native readiness handoff (minimum remaining checks)

Independent QA, Phase 02B low-storage. Candidate `78d9498cd527903fae2960a1f0fdd8697a10701e`
(branch `codex/phase-02b-low-storage-implementation`), parent `6ae1503fb12e6b8d9a99a03fcba987b028e9df31`,
audited HDR2 R3 baseline `3eb7bd9a3f6eb6c228287c0b916f04819af2755b`, architecture `81c4550fa7ec84e815691f0a61d4e8c43c6e3f22`.
Companion reports: [independent QA](XAUUSD_LOW_STORAGE_INDEPENDENT_QA.md) ·
[safety gate matrix](XAUUSD_LOW_STORAGE_SAFETY_GATE_MATRIX.md).

**Nothing in this handoff was executed natively.** No broker connection, OAuth, Drive call, historical download,
pilot or Windows run took place in this QA cycle. Each item says what is still unproven, the smallest check that
settles it, what counts as PASS, and which evidence to retain privately. Each check needs the owner's applicable
written authorization; this document grants none.

## How to read this

- *Configured* = a number the operator types (`--staging-bytes`, `--cache-bytes`, `--hour-bytes`, 20 GB reserve,
  50 GB cloud floor). The candidate enforces configured numbers in code and this QA re-proved that.
- *Measured* = a number read from the real machine or service. On Linux/tmpfs this QA measured actual free space,
  ENOSPC and a bind-mount alias. **Nothing was measured on Windows, NTFS, JForex or Google Drive.**
- A synthetic pass never substitutes for a native pass below.

## N1 — Windows volume identity (blocks: Windows readiness)

| Item | Minimum check | PASS when | Why it is still open |
|---|---|---|---|
| N1.1 Python preflight identity | On the target PC run `python -c "from scripts.low_storage.storage import volume; print(volume(r'<path>'))"` for `%SystemRoot%`, the staging root, the JForex cache root, and one alias of each (folder mount point, `subst` letter, junction parent). | Same physical volume → same casefolded `\\?\Volume{GUID}\` string for every alias; network/`subst`/unmeasurable path → `StorageError` (refusal), never a value. | `GetVolumeNameForVolumeMountPointW` path never ran (Linux CI uses `st_dev`). |
| N1.2 Java in-run identity (LS-IQA-02) | Compile `scripts/low_storage_iqa/FileStoreProbe.java` with the same JDK the JForex client ships; compare `Files.getFileStore(a).equals(getFileStore(b))` for the alias pairs from N1.1. | Every alias pair of one volume is `equals == true`. If **any** pair is `false`, the runbook must forbid that layout (staging, cache and `%SystemRoot%` reachable through one path each). | On Linux this QA proved `FileStore.equals` is `false` for a bind-mount alias of one volume, so the Java per-hour re-check does not aggregate reserve + growth + spare cache. Windows semantics unverified. |
| N1.3 Path canonicalization | Run `prepare` on the final private NTFS paths (short names off, exact case). | No `Linked storage path` false refusal from `resolve()` case/8.3 normalization. | `prepare.tree_bytes` and `private_file` compare `resolve()` output with the input path. |
| N1.4 Durability after rename | One controlled power-cut/kill test per stage boundary is **not** required for synthetic acceptance; minimum is a documented decision. | Owner records whether NTFS rename durability without directory flush (`sync_directory` is a no-op on Windows) is accepted, or requires a write-through volume. | Directory fsync is Linux-only in the candidate. |

## N2 — JForex cache growth and enforceable limits (blocks: historical pilot sizing)

| Item | Minimum check | PASS when |
|---|---|---|
| N2.1 Cache location is controllable | With the authorized demo login, point the JForex client cache at the dedicated `cache_path` and confirm (Process Monitor or directory diff) that **all** vendor history writes land there. | No vendor writes outside `cache_path` (user profile, `%TEMP%`, install dir). |
| N2.2 Cache bound is enforceable or measured | Over one authorized bounded day, record cache bytes before/after every hourly call. | Either the vendor exposes a hard size limit that holds, or the per-call growth distribution is recorded and `cache_bytes` is set ≥ observed max day growth plus one max call (the wrapper only detects overshoot *after* a call — LS-IQA-06, reproduced: 200,000 B used vs 150,000 B budget). |
| N2.3 Delayed writes | Re-measure the cache 5 and 30 minutes after the strategy stops. | No post-stop growth, or growth recorded and covered by budget. |

## N3 — Peak memory and disk of one indivisible hourly `getTicks` (blocks: pilot sizing)

| Item | Minimum check | PASS when |
|---|---|---|
| N3.1 Densest hour | Pick the densest authorized pilot hour (e.g. a known high-volatility release hour within the approved window). Record JVM peak working set, cache delta, `.csv.part` size and wall time. | Peak memory below a written ceiling with margin; observed CSV bytes ≤ configured `hour_bytes` with margin. |
| N3.2 `hour_bytes` sizing | Derive `hour_bytes` from N3.1, not from estimates. | A dense hour above `hour_bytes` is refused deterministically and every retry archives another ≤ `hour_bytes` partial into `interrupted/` (LS-IQA-07, reproduced). The day then needs a **new run** with a new approval; the runbook must say so. |
| N3.3 Staging budget | `staging_bytes` ≥ 24 × (`hour_bytes` + 65,536) + 1 MiB is enforced by both prepare and the Java approval. Add retained prior days and `interrupted/` growth. | Budget covers all retained days; no manual deletion of custody is needed to continue. |

Synthetic Linux reference only (not native): 480,000 ticks/day → 19.3 MB raw CSV, 5.3 MB Parquet (ratio 0.276),
conversion peak RSS 186 MiB (148 MiB at 120,000 ticks), replay peak RSS 186 MiB. Harness JVM 653 MiB includes
480,000 proxy objects and is **not** a JForex measurement.

## N4 — Real Drive authentication and private access (blocks: Google Drive native readiness)

| Item | Minimum check | PASS when |
|---|---|---|
| N4.1 Consent scope | Under separate authorization create/select the project, enable Drive API v3, consent to `drive.file` only. | Token scope string equals `https://www.googleapis.com/auth/drive.file`; no broader scope granted. |
| N4.2 Permission visibility | Create the dedicated folder through the app; call `verify_private()`. | `permissions.list` on folder and on one uploaded object is visible under `drive.file` and returns exactly one `user/owner` entry. If permission listing is not visible under `drive.file`, the owner-only check fails closed and the design needs a decision. |
| N4.3 Secret custody | Store token/client config/session URLs in private Windows storage outside Git. | `git status` clean; no secret in repo, logs or reports. |
| N4.4 Pre-generated IDs | Upload one 1-byte and one empty object with `generateIds` IDs. | Drive honours the supplied ID; a second create with the same ID is refused (the candidate relies on this for duplicate safety). |

## N5 — Transfer recovery and quota (blocks: Google Drive native readiness)

| Item | Minimum check | PASS when |
|---|---|---|
| N5.1 Resumable session | Upload a ≥ 3-chunk (> 24 MiB) synthetic object; kill the process mid-transfer; rerun. | Rerun queries `bytes */N`, resumes at the server-confirmed offset, one object results, full readback hash matches. |
| N5.2 Lost final response | Kill immediately after the last chunk is sent. | Restart adopts the existing object by pinned ID; no duplicate. |
| N5.3 Expired session | Resume after the session URL has expired (> 1 week, or revoke). | Expired session is dropped and a fresh session reuses the same file ID; no duplicate. |
| N5.4 Search consistency (LS-IQA-03) | Immediately after creating an object, call `files.list` with the `appProperties` query in a loop; record time to visibility. | Visibility lag recorded. Operating rule: never delete or edit the local journal; if lost, wait longer than the measured lag before restart. |
| N5.5 Quota reporting | Read `about.storageQuota` on the real (pooled) account. | `limit` present and the 50 GB floor computes; if `limit` is absent (unlimited plans) the candidate raises `KeyError` and refuses (fail-closed, LS-IQA-09) — owner decides. |
| N5.6 Throttling | Observe `429/403 rateLimitExceeded` handling under a deliberately small burst. | Three bounded attempts with 1 s/2 s backoff, then refusal; no partial publication. |

## N6 — Independent backup and restore (blocks: backup claim; any future eviction)

| Item | Minimum check | PASS when |
|---|---|---|
| N6.1 Failure-domain evidence (LS-IQA-01) | Pin an `aws-s3` trust record for a commercial-partition bucket ARN, its 12-digit STS account and a valid Ed25519 public key. Keep the signing key on an independently administered verifier host with primary Drive access disabled. Record the owner's isolation and administration evidence in `provenance_ref`. | Verifier binds each restore to the expected bucket owner. The signed receipt matches provider-derived Google Drive identity, pinned trust and exact object inventory plus manifest (byte counts and SHA-256), with `primary_access_disabled: true` and `restored_at ≤ now < expires_at` (maximum lifetime 900 s). Actual separation and loss of primary access require owner evidence (FA-04). |
| N6.2 Restore with primary unavailable | Revoke/disable primary credentials; restore one full day (custody + Parquet + manifest) from the backup alone to a clean cache. | Every object's full SHA-256 and byte count match the archive manifest; replay of the restored partition reproduces the original diagnostic bar counts. |
| N6.3 Copies in one account | — | Two folders or two copies inside the same Google account are **not** an independent backup. |

The [final acceptance report](XAUUSD_LS_IQA_FINAL_ACCEPTANCE.md) records the synthetic verification. Offline media may be kept separately as an owner practice. Offline media and additional Drive copies leave the catalog at `BACKUP_NOT_ESTABLISHED`. The proposed S3 deferral leaves native N6 open, with the pilot exit criteria below still in force.

Source deletion remains disabled in the candidate (`delete_source` always raises; no `DELETE` request exists).
Any future eviction needs a separate design, independent N6 PASS and owner authorization.

## N7 — Provider rights and historical data qualification (blocks: provider qualification, historical pilot)

These are unchanged by the candidate and were **not** exercised:

- Dated written confirmation of rights for automated retrieval, private cloud storage, backup copies, internal
  research use and retention.
- Exact feed identity (Dukascopy/JForex demo XAU/USD), historical paired bid/ask tick depth back to 2020-01,
  UTC basis of `getTicks` timestamps, dated quote calendar (closures, maintenance, DST), completeness and licensed
  independent comparison.
- Disposition policy for vendor anomalies the replay refuses wholesale (crossed quotes, unordered ticks —
  LS-IQA-08): one such tick blocks an entire replay window.

## Exit criteria

| Gate | Minimum to move from NO-GO |
|---|---|
| Windows readiness | N1.1–N1.3 PASS, N1.2 layout rule recorded, N1.4 decision recorded |
| Google Drive native readiness | N4 + N5 PASS on synthetic objects only |
| Independent backup | N6.1 attestation + N6.2 PASS |
| Historical pilot readiness | All of the above + N2 + N3 + N7 rights + separate written pilot authorization |
| Provider qualification | N7 complete + pilot disposition reviewed independently |
