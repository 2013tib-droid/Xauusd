# XAUUSD QuantLab — LS-IQA-01 final independent acceptance

Role: Independent QA. One focused acceptance cycle against an exact candidate SHA. Synthetic fixtures, in-process
Drive and S3 doubles, and local Linux only. There were no calls to brokers, Google Drive, OAuth or AWS. There was
no acquisition, pilot, trading, implementation change, merge or settings change. The comprehensive audit was not
repeated. LS-IQA-02 to LS-IQA-05 were not re-audited. Their closure at `f24063c` is preserved, and this cycle only
confirms that their regression coverage still runs.

## 1. Verdict

| Item | Verdict |
|---|---|
| **LS-IQA-01 engineering scope** | **CLOSED** (synthetic; hosted Linux and hosted Windows CI; native NOT VERIFIED) |
| LS-IQA-02–05 | Closure preserved. Tests and sweeps run unchanged in hosted CI at the candidate SHA. |
| Another engineering remediation cycle | **Not required** for LS-IQA-01. FA-01 is a merge-time log re-pin, and FA-03 is a text refresh. Neither needs a QA cycle. |
| Independent backup (operational) | **NOT ESTABLISHED.** No backup exists, and the software cannot establish one by itself. |
| Historical pilot / Provider / Phase 04 | **NO-GO** / **BLOCKED** / **NOT AUTHORIZED** (unchanged) |

Software readiness and operational readiness are separate. The publisher now refuses every form of incomplete,
stale, unbound or self-issued evidence that this cycle tried. That makes the software **ready to record** a backup.
It does not mean a backup exists. No independent copy has been made, no verifier host exists, and N6 has not been
run on native hardware.

## 2. Pins and CI evidence

| Item | Value |
|---|---|
| Candidate | `6d2d79fb4a06bd77da1d8de41f11189b0b20108b`. This equals the remote head of `codex/ls-iqa-final-targeted-remediation` at review time. |
| Candidate commits under review | `bbad90b` (identity, Ed25519 receipts, TTL, anchor, CI) and `6d2d79f` (public-point validation) |
| Canonical ancestor | `0515bd5` (main, log v1.15) is an ancestor of the candidate. The CI guard checks this. |
| Previous independent QA | `f24063c` on `claude/ls-iqa-01-05-implementation-rd6hq5` |
| Hosted run | [47789049424](https://github.com/2013tib-droid/Xauusd/actions/runs/47789049424). Verified via REST: `head_sha` equals the candidate, event `push`, attempt 1, conclusion `success`. Every job log shows `git checkout --force 6d2d79f…`. |

Hosted jobs (from `evidence/hosted_ci_47789049424.txt`):

| Job | Result |
|---|---|
| ubuntu core | 135 passed; Drive diagnostic 22 passed, 5 skipped (Windows-only DPAPI); Java exporter check; adopted IQA 136 passed under `sudo` with real mounts; targeted QA 57 passed with `LSIQA_REQUIRE_MOUNTS=1` (a missing mount fails the job instead of skipping) |
| windows core | 134 passed, 1 deselected (an existing POSIX-separator test); Drive diagnostic 27 passed, 0 skipped; adopted IQA 132 passed, 4 skipped (tmpfs); targeted QA 52 passed, 5 skipped (JDK + Linux harness) |
| 5 fault sweeps | crash-before, crash-after, lost-response, timeout, local-durable-writes: all passed |
| 2 targeted sweeps | journal loss + search lag under `crash-after` and `lose`: both passed |

**Hosted Windows is not native Windows.** The `windows-latest` job runs on a GitHub-managed VM with a fresh
profile. It has no JForex, no owner NTFS layout, no real Drive account and no owner DPAPI keys. It proves that the
code paths run on Windows. It does not replace the owner-operated N1–N7 checks in
`XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md`.

## 3. Review scope results

### 3.1 Primary identity from provider metadata — PASS
`Drive.owner_identity` reads `GET about?fields=user(permissionId)`. It requires `user` to be a dict whose only
key is `permissionId`, and the value must be a Drive identifier. The receipt must carry that exact string. Probes
P1 tried case changes, a trailing space, an email alias, a list-wrapped user, extra metadata, an empty document,
`null` and an HTTP 500. All of them ended in `BACKUP_NOT_ESTABLISHED`. None aborted the publication (`RemoteError`
is an `OSError` and is caught).

### 3.2 Independence classification — PASS (within what software can verify)
Qualification requires all of the following:
- an owner-pinned `BackupTrust` with a bucket ARN in the commercial `arn:aws:s3:::` partition;
- an exact 12-digit account ID;
- the provider string `aws-s3`;
- a 32-byte Ed25519 public key that is a valid curve point (libsodium `crypto_core_ed25519_is_valid_point`).

The receipt must match that trust exactly, name `google-drive` as the source, and carry `primary_access_disabled`
as `True` itself (truthy values such as `"true"` or `1` are refused). It must also restore the exact
`{id: bytes, sha256}` set of every object plus the publication manifest. The signing key lives only on the
verifier, and the publisher holds only the public key. The verifier binds every S3 GET to the STS account with
`ExpectedBucketOwner`.

Probes P2 confirmed refusal of:
- GovCloud and China ARNs, an ARN with a prefix, uppercase bucket names, and 11- or 13-digit accounts;
- `AWS-S3`, `gcs` and `usb-ssd` as the provider, an all-zero key, a hex-string key, and a tuple in place of `BackupTrust`;
- `schema: True` or `2.0`, and `primary_access_disabled: 1`;
- string timestamps, extra or missing envelope fields, and a key held by the publisher.

The candidate's own residual test re-runs the original same-Drive readback under seven alias and provider pairs.
All seven are refused.

What software **cannot** verify: that the AWS account is administered separately in practice, and that the
verifier really lost primary access. Both rest on owner attestation (`provenance_ref`) and N6 (FA-04). That is
the reason operational status stays NOT ESTABLISHED.

### 3.3 Validity period and revalidation — PASS
A receipt is accepted only when `restored_at ≤ now < expires_at` and `0 < expires_at − restored_at ≤ 900 s`.
Boundary probes P3 used a frozen clock:

| Restore age | Result |
|---|---|
| 0 s | accepted |
| 899 s | accepted |
| 900 s | refused |
| 901 s | refused |

A TTL of 901 s, 0 s or a negative value is refused, and so is a restore time 5 s in the future.

Every publication re-runs the check and rewrites the catalog. A receipt reused within its window stays verified.
After expiry the next publication writes `BACKUP_NOT_ESTABLISHED` and removes `backup_provenance`. A receipt
cannot be moved to a publication with a changed digest. Clock skew fails closed: a verifier clock running ahead
gives "future" and a refusal.

### 3.4 Incomplete evidence → BACKUP_NOT_ESTABLISHED — PASS
Probes P4 covered `None`, `{}`, an empty receipt, a bare string, `0`, a `None` receipt and a missing
`nacl.bindings` module. All produced `BACKUP_NOT_ESTABLISHED` with `local_eviction_enabled: false`. The verifier
also refuses each of the following (P5):
- an oversized or truncated body;
- an STS account mismatch;
- an empty inventory;
- an invalid bucket name;
- an object ID with path traversal;
- a byte count given as a string;
- an uppercase digest.

### 3.5 QA suite integration and hosted CI — PASS
The workflow adds a "Targeted independent QA" step to both core jobs and two `reverify-*` sweep jobs. On Linux it
requires real mounts.

Targeted mutation ran `scripts/low_storage_reverify/mutate_targeted.py` from the candidate on mutants B1–B10, R1
and R8, with a control run that passed. The results:
- The targeted suite (the one hosted CI runs) killed **12/12** mutants.
- The broader adopted suite alone killed only 4/12 (B1, B5, B6, B8).

The targeted step is therefore load-bearing and must not be dropped from the workflow (see
`evidence/mutation_targeted_ls_iqa_01.txt`).

### 3.6 Regression coverage and reservation pins — PASS
- `tests/` is byte-identical to `0515bd5`, and the CI guard enforces this. The HDR2 and Windows protected paths
  are byte-identical to `3eb7bd9`, also enforced by CI.
- The implementer edited the independent re-verification suite (`f24063c → 6d2d79f`). Each change was reviewed:
  - The HMAC fixtures were replaced by Ed25519 fixtures.
  - Two residual tests that pinned the old defective behaviour were inverted to assert refusal. This is the
    expected change after remediation.
  - `test_03_reprovision_refused_when_folder_listing_is_current` now targets the emptiness guard specifically.
    The original scenario (a new reservation on a used folder) is still refused by the creation-time anchor and
    is covered by `test_03_lost_pin_reprovision_under_search_lag_refused`.
  - New tests were added. No assertion was weakened without replacement.
- The original `f24063c` suite cannot be collected unmodified, because `BackupTrust.key` was removed. This is
  recorded in `evidence/original_suite_unmodified.txt`. Its residual scenario was independently re-proved as
  refused (§3.2).
- The reservation pin requirements are retained:
  - the pinned key, size, SHA-256 and numeric version;
  - the `archiveReservationId` creation-time anchor;
  - `fresh_folder=True` with no prior pin;
  - refusal of an existing reservation ID or a populated folder;
  - plan scope and ID distinctness checks.

  Mutants R1 and R8 were killed.

### 3.7 Master log and dashboard — reconciled here (FA-01)
Two different logs both call themselves v1.16:
- the consolidated release-readiness QA (`claude/xauusd-qa-release-readiness-3emfij` @ `1f04100`);
- the candidate branch (blob `e23c43d`).

Neither is on main (v1.15). This branch publishes **v1.17**. It starts from the consolidated v1.16, adds the
candidate's v1.16 content as a separate dated entry, and adds this acceptance. No verified history from either
branch was dropped. `web/progres.html` is updated to v1.17.

The candidate's own dashboard footer still says "versi 1.4". That is superseded by this branch.

### 3.8 Software readiness vs operational backup readiness
| Layer | State |
|---|---|
| Publisher evidence verification | Ready. Fail-closed, tested, mutation-covered. |
| Verifier tool (`backup_attest`) | Core logic tested with fakes. The CLI entry point and real boto3 have not been exercised, and boto3 is unpinned (FA-02). |
| Drive → S3 copy and inventory generation | **No tooling.** This is a manual owner step (FA-02). |
| Independent AWS account, bucket, verifier host, key | Do not exist |
| N6 native restore with primary access disabled | Not run |
| Effect of `BACKUP_VERIFIED` in software | **None.** `local_eviction_enabled` is hard-coded `False`, and `delete_source` always raises. |

### 3.9 AWS S3: prerequisites, cost and complexity
The candidate qualifies **only** AWS S3. A Drive copy, a second Google account or offline media will always read
`BACKUP_NOT_ESTABLISHED` in software. N6.1 in the native handoff still lists offline media as acceptable (FA-03).

New owner prerequisites if S3 is pursued:
- a separately administered AWS account (card billing, root MFA);
- an IAM principal for the copy step and a read-only principal for the verifier;
- a private bucket;
- a verifier host that has no Drive access;
- Ed25519 key generation and custody on that host;
- a manual Drive → S3 copy under the exact `<folder-id>/<object-id>` key layout;
- a hand-built inventory JSON;
- a verifier run that finishes within 15 minutes before each publication you want marked verified.

Recurring cost is likely small. For an archive estimated at 10–30 GB, S3 Standard storage is on the order of
USD 1 per month or less, and restore egress for single-day publications is minor. Confirm current prices on the
AWS pricing page; this cycle made no pricing call. A dedicated cloud verifier host would add a monthly VM cost.

The real cost is operational complexity. A second cloud account, a second credential set and a key-custody
process add more failure and leak surface than they remove, as long as the status they produce unlocks nothing.

**Recommendation:**
- Defer S3.
- Keep source data and keep deletion and eviction disabled. This is already enforced in code.
- Treat N6 as required only if source eviction is proposed later. That proposal would need its own design,
  independent QA and owner authorization anyway.

If the owner wants an independent copy for safety in the meantime, an offline copy kept separately is a
reasonable operational practice. It will not be recorded as `BACKUP_VERIFIED`, and it does not need to be.

## 4. Outstanding findings

| ID | Severity | Finding | Remediation | Owner |
|---|---|---|---|---|
| FA-01 | MEDIUM (governance) | Two divergent v1.16 master logs. The candidate workflow pins `approved_log=e23c43d`, so after v1.17 merges, the candidate's log is stale and merging it would overwrite canonical history. | Merge this QA branch first, after owner approval. Then, in one reviewed change on the candidate, replace its log and `web/progres.html` with the merged canonical versions, set `approved_log` to `git hash-object XAUUSD_MASTER_PROJECT_LOG.md`, and re-run CI at the new SHA. | Owner (merge order), Codex (re-pin) |
| FA-02 | LOW (operational tooling) | There is no Drive→S3 copy tool and no inventory generator. `boto3` is unpinned in `requirements-low-storage-backup.txt`. The `backup_attest.main()` path (real boto3 clients, `ignore_configured_endpoint_urls`) is not exercised in CI. | Only if the owner chooses S3: pin boto3, add a CLI smoke test with stubbed clients, and add an inventory export from the publication manifest. This is not needed for closure. | Codex, on owner request |
| FA-03 | LOW (documentation) | `XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md` N6.1 still says any label is accepted and allows offline media. `XAUUSD_LOW_STORAGE_SAFETY_GATE_MATRIX.md` C11 still says "NOT ENFORCED". | Refresh N6.1 and C11 to the S3-only protocol, and state that offline media is an owner practice that software does not record. | Codex (text only) |
| FA-04 | INFO | Separate ownership and primary-access isolation are owner attestations (`provenance_ref`, the verifier's `primary_access_disabled`). Software verifies signer separation, provider and account binding, freshness and full byte restore. | None. This is inherent, and it is why operational status depends on N6. | — |

There are no HIGH findings and no engineering defects in LS-IQA-01.

## 5. Owner prerequisites (step by step)

**A. Stay safe now (no action required)**
1. Do not delete or move archived source data. The software already refuses to.
2. Treat every `BACKUP_VERIFIED` or `BACKUP_NOT_ESTABLISHED` value in a catalog as a 15-minute snapshot, not a
   standing status.

**B. Governance (FA-01), in this order**
1. Review this branch's diff against `main`: the log, `web/progres.html`, the report, the evidence and the probes.
2. If approved, merge it into `main` yourself. QA does not merge.
3. Then ask Codex to re-pin the candidate (FA-01 remediation) and refresh the N6.1 and C11 text (FA-03).
   Wait for a green hosted run at the new SHA.
4. Apply the main ruleset recommended in v1.16: require a PR, the required checks and code-owner review for the
   paths in `.github/CODEOWNERS`, and block force pushes. Verify in Settings → Rules.

**C. Backup decision (LS-IQA-01 operational)**
1. Decide whether to defer S3 (recommended) or pursue it. Record the decision in the next log update.
2. Only if you pursue it, and only under a separate written authorization:
   1. Create a new AWS account that is not linked to your Google login. Enable root MFA and do not use root for
      daily work.
   2. Create a private bucket in a commercial region with Block Public Access on. Create one IAM role for copying
      and one read-only role for the verifier.
   3. Prepare a verifier machine that has never held Drive credentials. Generate the Ed25519 key there. Give only
      the 32-byte public key to the publisher configuration, and keep that configuration outside the journal.
   4. Copy each published object to `s3://<bucket>/<drive-folder-id>/<drive-object-id>` and build the inventory
      JSON from the publication manifest.
   5. Disable primary (Drive) access on the verifier and write down how you did it. Then run
      `python -m scripts.low_storage.backup_attest --inventory … --bucket … --account … --region …
      --key … --primary-access-disabled-evidence <ref>`.
   6. Within 15 minutes, publish with the receipt. Then run N6.2: restore one full day from S3 alone to a clean
      cache and compare the replay diagnostics.
   7. Submit the redacted outputs for independent review. Do not post keys, tokens or account credentials.

**D. Native Windows (unchanged)**
Follow N1–N7 in `XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md` and the OAuth owner runbook. Provider or archive operations
each need separate authorization.

## 6. Evidence and reproduction
- `evidence/hosted_ci_47789049424.txt`: per-job checkout SHA, image and test counts from the job logs.
- `evidence/local_reverify_suite.txt`: candidate targeted suite, 57 passed (Linux, root, real mounts,
  `LSIQA_REQUIRE_MOUNTS=1`).
- `evidence/independent_probes.txt`: 58/58 probes from `scripts/ls_iqa_final_acceptance/`.
- `evidence/mutation_targeted_ls_iqa_01.{txt,json}`: 12 mutants with the control run.
- `evidence/original_suite_unmodified.txt`: the `f24063c` suite cannot be collected against the new trust API.

Reproduce from a clean checkout of `6d2d79f`:
`LSIQA_CANDIDATE=$PWD python -m pytest -q -p no:cacheprovider <qa-branch>/scripts/ls_iqa_final_acceptance`
This needs `cryptography==50.0.0` and `PyNaCl==1.6.2` plus the CI pins. No network, AWS or Google access is
needed.

Restrictions maintained: historical pilot **NO-GO**; provider **BLOCKED**; Phase 04 **NOT AUTHORIZED**; independent
backup **NOT ESTABLISHED** pending native operational verification. Nothing here is merge or operational approval.
