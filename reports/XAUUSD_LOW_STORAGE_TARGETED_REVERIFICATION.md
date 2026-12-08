# XAUUSD QuantLab — Phase 02B low-storage targeted independent re-verification (LS-IQA-01–05)

Role: Independent Principal Data Infrastructure QA. Single targeted cycle against an exact candidate SHA.
Synthetic, mock and local-Linux evidence only: no broker connection, OAuth, Google Drive call, historical
acquisition, pilot, optimization, trading, implementation change, merge or deployment. The canonical master log
was not modified. The comprehensive audit and the full 42-mutant campaign were not repeated. Hosted CI evidence
for the candidate was accepted by the owner earlier in this cycle and was not re-verified.

## 1. Verdicts

| Finding | Original severity | Verdict | Basis |
|---|---|---|---|
| LS-IQA-01 Backup independence is a self-declared label | MEDIUM | **PARTIAL** | The original repro is inverted: a bare label plus a same-account restore never yields a verified backup, and accepted evidence is recorded as provenance. Independence is still attested by whoever holds a symmetric key that the publishing process also holds. A same-account copy is still accepted when the pinned account identity uses another identifier form (§3.1). |
| LS-IQA-02 Java per-hour re-check does not aggregate aliased volumes | LOW | **CLOSED** (Linux, synthetic) | Java and Python decisions agree on 4 real tmpfs layouts (bind alias, symlink alias, distinct volumes, sufficient alias). Mutants V2–V5 are killed. Windows NTFS behaviour remains native N1.2. |
| LS-IQA-03 Duplicate prevention depends on the local journal and search consistency | LOW | **CLOSED** (synthetic) | The reported path is exhaustively swept: crash-after or lost response at each of 252 object-creating requests, all local state deleted, and search never catching up. Every restart produced zero duplicates. A narrower residual is an operating rule (§3.3). Native N5.4 remains. |
| LS-IQA-04 Replay CLI unexercised, refuses under CI tzdata pin | LOW | **CLOSED** | The workflow pin equals the config (`2026.6`). The original QA CLI test passes unmodified with no xfail. The partition path imports without `fcntl` or the HistData ingest modules. |
| LS-IQA-05 No candidate coverage of the Java Bounded stage | LOW | **CLOSED** | The 5 original Java mutants J1–J5, previously 0/5 killed by the implementer suite, are now 5/5 killed by the adopted suite that runs in the hosted core jobs. |

Overall: **PASS WITH LIMITATIONS** (synthetic/Linux). LS-IQA-01 stays open as a native/owner gate (N6). No
operational authorization is implied. Historical pilot **NO-GO**. Provider qualification **BLOCKED**. Phase 04
**NOT AUTHORIZED**. Backup is **NOT ESTABLISHED** until N6 is done natively.

## 2. Pins and method

| Item | Value |
|---|---|
| Candidate | `00f5b015f7d9eee7529f46463f2db29b8bf3524a`, branch `codex/phase-02b-low-storage-remediation` (remote head at verification) |
| Previously audited candidate | `78d9498cd527903fae2960a1f0fdd8697a10701e` |
| Original IQA | `claude/xauusd-low-storage-qa-y278uh` @ `6481e18226e8ee3ce046cc108100acdcb24e28a2` |
| HDR2 protected paths vs `3eb7bd9` | byte-identical |
| Host | Linux, root (real tmpfs and bind mounts), Python 3.13, javac 21, CI dependency pins incl. `tzdata==2026.6` |

Scope was the implementation diff `78d9498..00f5b01`: `archive.py` (169 lines changed), `drive.py`, `mock_drive.py`,
`JForexHistoryExport.java`, `replay_historical_pilot.py`, the workflow, and the implementer's edits to the adopted
IQA suite. The implementer edited the original QA's Drive double and repro tests while adopting them, so those were
not taken at face value. Every conclusion here rests on:

1. **Original defect tests, unmodified** (from the original IQA branch), run against the candidate
   (`evidence/original_repros.txt`).
2. **New re-verification suite** `scripts/low_storage_reverify/` (44 tests plus 2 exhaustive sweeps), written for
   this cycle. It reuses only the custody fixture, the Java harness and the adopted Drive double. It adds its own
   double (`HonestListDrive`) that applies search lag to folder listings and can corrupt reservation reads, which
   the adopted double exempts.
3. **Targeted mutation** (`scripts/low_storage_reverify/mutate_targeted.py`): J1–J5 plus 21 new mutants on the
   changed code only, each run against the adopted suite (the one hosted CI runs) and the re-verification suite.
   The unmutated control passed both suites.

Local results: adopted suite 136 passed (0 skipped; tmpfs/bind cases ran), implementer suite 11 passed,
re-verification 44 passed plus 2 sweeps passed (`evidence/suite_*.txt`, `evidence/sweep_journal_loss.txt`).

## 3. Per-finding detail

### 3.1 LS-IQA-01 — PARTIAL

*Change.* `backup_verified` now requires a dict receipt with an HMAC-SHA256 tag under an owner-pinned
`BackupTrust(destination_id, account_id, failure_domain, key ≥ 32 bytes)`. The receipt must bind schema 1, the
primary `permissionId` and folder, `primary_access_disabled: true`, the pinned destination, account and failure
domain, non-blank provenance and run references, and the exact `{id: bytes, sha256}` set of every published object
plus the manifest. Anything else yields `BACKUP_NOT_ESTABLISHED`. Provenance and `receipt_sha256` are written to
the catalog. Source deletion still raises `PermissionError`.

*Original repro.* `test_backup_independence_is_only_a_label` (unmodified) no longer reaches the backup step. In
the re-verification form, all 7 labels with a restore streamed from the same Drive client give
`BACKUP_NOT_ESTABLISHED` and catalog `backup_verified: false` with no provenance.

*Adversarial.* All 14 receipt refusal cases refuse: wrong key, upper-case tag, access not disabled, truthy string,
schema 2, other source account or folder, unpinned destination, padded field, empty run id, missing or extra object,
reservation included, non-dict. Missing trust, a 31-byte key and an unavailable primary identity also refuse.
Mutants B1–B8 are all killed by at least one suite.

*Residual (why PARTIAL).*
- `test_01_residual_same_account_under_other_identifier_namespace` reproduces the residual. With
  `BackupTrust("gdrive-second-folder", "owner@example.invalid", "Google Drive", key)` and bytes read back from the
  **same** primary Drive, publication returns `BACKUP_VERIFIED`. The same-account guard compares only against the
  primary `permissionId` string. The failure-domain guard rejects only the literal `google-drive` (casefold).
- The HMAC key is passed to the `Archive`. Any process that can publish can therefore also mint a valid receipt.
  "Authenticated" means "produced by a key holder", not "produced by an independent verifier".
- Receipts have no freshness binding. A receipt for the same reserved IDs is accepted on every later publication,
  even after the backup itself is gone.

*Disposition.* Treat `BACKUP_VERIFIED` as "a pinned verifier attested matching digests". It is not proof of
independence. Native/owner gate N6 remains required: an independent destination, a different account and failure
domain, a key held only by the verifier (asymmetric signature preferred), and a recent restore. A targeted
engineering follow-up, if wanted: verifier-held signing key, account identity in one canonical namespace, a
destination allowlist instead of a single denylisted label, and an expiry on `restore_run_id`.

### 3.2 LS-IQA-02 — CLOSED (Linux, synthetic)

*Change.* `checkBounded` resolves each of staging parent, cache and system path with `toRealPath()`. It groups them
by `unix:dev` on Linux, or by NTFS `volume:vsn` on drive-letter Windows roots. It sums the claims (staging growth,
spare cache, 20 GB reserve) per group against the smallest free reading. Unknown platforms and identities refuse.

*Original repro.* `test_java_bounded_does_not_aggregate_bind_alias` (unmodified) now fails, with
`calls 0, BOUNDED_STORAGE_REFUSED` where it previously admitted all 24 hours.

*Adversarial* (`test_02_java_matches_python_per_volume_decision`, real tmpfs, 3 MiB staging + 2 MiB cache claim):

| Layout | Python `Admission` | Java Bounded |
|---|---|---|
| 4 MiB volume, cache on bind alias | refuse | refuse (0 calls) |
| 4 MiB volume, cache via symlink alias | refuse | refuse (0 calls) |
| two distinct 4 MiB volumes | admit | admit (24 calls) |
| 16 MiB volume, cache on bind alias | admit | admit (24 calls) |

The unknown-identity platform is refused. Mutants: V2 (no sum), V3 (reserve dropped), V4 (per-path identity) and
V5 (unknown identity accepted) are killed. V1 (largest instead of smallest alias free reading) and V6 (no
`toRealPath`) survive both suites. They are **equivalent on Linux**: aliases of one device report identical free
space, and `unix:dev` follows links. They become observable only for Windows NTFS serial collisions or junction
targets, which belong to native N1.2. Note also that Linux identity by `st_dev` separates btrfs subvolumes of one
pool. That assumption is shared with the Python probe and is not a regression.

### 3.3 LS-IQA-03 — CLOSED (synthetic)

*Change.* Each window is provisioned once with `Archive.reserve` into a fresh, owner-only folder. The reservation
is a small immutable object under a Drive-generated ID. It fixes every object ID and the publication manifest ID,
and its pin (ID, key, bytes, SHA-256, version) is held outside the journal. `publish` refuses without a valid pin.
It reads the plan back, checks the digest, scope, distinctness and role set, uploads only to the reserved IDs, and
treats an existing reserved ID as already uploaded (subject to metadata and full readback). A catalog without its
remote manifest stops with `RECONCILIATION_REQUIRED`.

*Original repro.* `test_journal_loss_with_search_lag_creates_duplicate` (unmodified) cannot reach the duplicate.
Without a pin it stops with `RECONCILIATION_REQUIRED` before any write.

*Adversarial.*
- `test_03_original_repro_journal_loss_with_search_lag_sweep` uses the real `reserve()` path. For `crash-after` and
  `lose`, it injects the fault at **each** of 252 object-creating requests (every POST and every final upload
  chunk). It then deletes all local state (journal, local manifest, catalog), sets search lag to 10⁶, and restarts.
  Every restart published with exactly one object per key, digests matching, and no DELETE.
- A reservation whose read is corrupted, or altered into a different but valid plan with the server checksum
  withheld, refuses with GET-only traffic. Plans that are out of scope or ambiguous (folder ID, pin ID, repeated ID,
  scope digest, missing role) refuse before any write. A manifest removed remotely while the catalog exists stops
  without re-upload. A pre-indexed competitor under a role's key refuses before that role's reserved ID is written.
- Mutants R2, R3 and R6 are killed by the re-verification suite and R7 by the adopted suite. R1 (reservation digest
  ignored), R4 (catalog/manifest loss ignored) and R5 (early search conflict ignored) survived the first pass because
  later checks masked them. Three tests were added, and the targeted re-run kills all three
  (`evidence/mutation_targeted_rerun.json`).

*Residual (operating rule, not a re-opening).* `test_03_residual_lost_pin_reprovision_under_search_lag_duplicates`
covers a lost pin when the operator re-provisions into the **same** folder while listing lags. `verify_empty`
cannot see the existing objects, and a second publication writes a second copy of each key. The next run with
current listing fails closed. The candidate documents that provisioning needs an independently confirmed unused
folder and that a lost pin is recovered by direct-ID reconciliation. The rule is now "never lose the pin; never
re-provision a used folder" instead of "never lose the journal". Native search and ID-reuse behaviour remain N5.4.

### 3.4 LS-IQA-04 — CLOSED

The workflow installs `tzdata==2026.6`, equal to `configs/historical_data.yaml`, and `tzdata==2025.2` is gone. The
original QA test `test_cli_partition_diagnostic_end_to_end` passes **unmodified**: the bar counts equal the oracle,
and a wrong catalog digest and mixed-mode invocation are refused. With `fcntl` made unimportable, the replay module
imports and does not load `xauusd.data_pipeline.ingest` or `.cli`. The legacy HistData path keeps its imports
(lazy, after the partition branch returns). `xauusd/` and `configs/` are byte-identical to the HDR2 baseline.

### 3.5 LS-IQA-05 — CLOSED

The workflow `core` job runs `scripts/low_storage_iqa` (including `BoundedHarness`) on ubuntu-latest and
windows-latest. Locally, J1–J5 are killed by that adopted suite with these first failures: J1
`existing_staging_counts`, J2 `dense_hour_refused_and_retained`, J3 `aggregates_bind_alias`, J4
`system_path_must_match_systemroot`, J5 `cache_inside_staging_refused`. The hosted Windows Bounded run uses
synthetic ticks and capacity readings and confers no native JForex qualification.

## 4. Observations (no new finding severity)

- **O1 — the adopted double hides two fault classes.** The implementer's `IQADrive` exempts the reservation from
  `corrupt_store`, `corrupt_reads` and `range_lie`, and returns folder listings without search lag. The
  re-verification double covers both. Without it, R1 and R6 and the §3.3 residual would be invisible.
- **O2 — gaps in adopted coverage.** The adopted (CI) suite does not kill R1–R6, B2–B4 or B7. Only this cycle's
  suite does. Recommendation: adopt `scripts/low_storage_reverify` into the candidate workflow on the next
  engineering touch. Its tmpfs cases need the Linux root step already used.
- **O3 — master log divergence.** Commit `c079d51` adds its own `XAUUSD_MASTER_PROJECT_LOG.md` "v1.15" to the
  candidate and removes the log from the workflow's protected-path check. This differs from the canonical v1.15
  (`0515bd5`). Reconcile before any merge. This QA did not modify the log.

## 5. Restrictions retained

The native handoff N1–N7 is unchanged. N1.2 covers Windows volume identity and `FileStore`/NTFS serial semantics.
N2/N3 cover JForex cache placement and the indivisible `getTicks` overshoot (LS-IQA-06/07). N5.4 covers real Drive
search lag and reserved-ID 409 behaviour. N6 covers independent backup, key custody and restore. LS-IQA-06–11
dispositions are unchanged and were not re-audited. No merge, OAuth, Drive call, acquisition, pilot or Phase 04
authorization is implied.

## 6. Reproduction

```bash
git worktree add ../cand 00f5b015f7d9eee7529f46463f2db29b8bf3524a && cd ../cand
pip install "numpy==2.3.5" "pandas==2.2.3" "pytest==8.4.2" "pyarrow==21.0.0" "duckdb==1.4.3" "PyYAML==6.0.3" "tzdata==2026.6"
# run as root on Linux for the tmpfs/bind cases
LSIQA_CANDIDATE=$PWD python -m pytest -q -p no:cacheprovider <qa>/scripts/low_storage_reverify -k "not sweep"
LSIQA_CANDIDATE=$PWD python -m pytest -q -p no:cacheprovider <qa>/scripts/low_storage_reverify -k sweep   # ~8 min
python <qa>/scripts/low_storage_reverify/mutate_targeted.py $PWD out.json --jobs 4
```

Evidence: `reports/xauusd_low_storage_reverify/evidence/` (pins, suite outputs, unmodified original repros,
sweep, targeted mutation JSON and re-run).
