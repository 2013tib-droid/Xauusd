# Phase 02B HDR2 WINPREP R3 — independent closure and operational readiness QA

Independent QA of the R3 remediation (NEW-06, NEW-07, NEW-08) and of the operational readiness evidence that descends from it. Synthetic fixtures, mocked providers and existing test infrastructure only. No broker connection, credential, history request or trading operation was used. No implementation file was modified. Nothing is merged into `main`.

## 1. Executive verdict

| Item | Result |
|---|---|
| R3 implementation audited | **`3eb7bd9a3f6eb6c228287c0b916f04819af2755b`** (`codex/phase-02b-hdr2-r1-winprep-r3`) |
| Operational readiness audited | **`264b79485c37a28dde30b39a49cecabf5c950346`** (`codex/phase-02b-hdr2-operational-readiness`), a documentation and CI descendant of R3 with **no implementation change** (section 2) |
| Independent R3 verdict | **PASS WITH LIMITATIONS for the R3 remediation scope** |
| NEW-06 (LOW) | **FIXED** |
| NEW-07 (LOW) | **FIXED**. Native Windows junction refusal is now evidenced by hosted runs of both the developer suite and the independent R3 suite. Owner desktop **NOT VERIFIED** |
| NEW-08 (MEDIUM) | **FIXED**. Ledger-first registration, refusal of every unregistered published pending, plan-order and extension rules, stability rule extended to `STABLE_COVERAGE_UNKNOWN` |
| 11 unsuccessful R2-audit outcomes | **0 implementation regressions.** 4 expected behaviour (strict XPASS), 5 obsolete characterizations, 1 test compatibility issue, 1 fixture ambiguity (section 4). The readiness report's "five strict XPASS" is a miscount: there are **four** |
| Cut 44 / cut 38 | The readiness report's distinction is **supported**. The callback is reached only when the deleted file is the open intent's hard link while its registered staging bytes survive. Deleting committed evidence is refused at every cut, on R3 and R2 (section 5) |
| JForex suite integration | **Correct**. Byte-identical, runs once, no duplication. Hosted result against the real vendor JAR: 128 cases, 193 checks, 150 Python checks, 0 failures |
| Owner preflight checklist | **Ready for owner execution** with clarifications (section 8). Consistent with the pinned implementation |
| Operational authorization | **None.** Historical Probe and bounded Pilot **NO-GO / NOT AUTHORIZED**. Full acquisition, provider qualification and Phase 04 **NOT AUTHORIZED** |

The R2 audit made NEW-08 the blocker for any Pilot authorization request (R2 final report §9). This review finds NEW-06/07/08 closed. Independent QA therefore no longer blocks **preparing** that request. The request itself still requires owner desktop verification and stage-specific written owner authorization (section 12). This report grants nothing.

## 2. Exact references and prior verdicts

| Role | Reference | Verified |
|---|---|---|
| R2 implementation baseline | `65ab0920492d1e26d9021d6920da52a74124e404` | Commit exists; ancestor of R3 |
| Final R2 independent QA | `8a35bafe902ab7cce5657a471cf1f820d9592880` (`claude/affectionate-tesla-4chd7n`) | Commit exists; acceptance criteria taken from its §3.1, §3.3, §5.2 and §9 |
| R3 implementation candidate | `3eb7bd9a3f6eb6c228287c0b916f04819af2755b` | One commit on top of R2. Changes `scripts/mt5_history_export.py`, `scripts/windows/winprep.py`, adds `scripts/winprep_r3/test_lifecycle.py`, two runbook banners, owner runbook text, workflow trigger |
| Operational readiness candidate | `264b79485c37a28dde30b39a49cecabf5c950346` | Two commits on top of R3 (`7d3af4d`, `264b794`). Changes only the workflow, three reports and the two imported JForex audit files. `git diff 3eb7bd9a 264b7948` touches **no** implementation file |
| Hosted readiness CI | Run `47621273921` | `head_sha` = readiness candidate for the run and all four jobs; all `success` |
| Hosted R3 CI | Run `47602066402` | `head_sha` = R3 candidate for the run and all four jobs; all `success` |

**Prior R3 verdict.** None was published at inspection (07:35–07:55 UTC, 2026-12-06). Every remote branch was searched for R3 QA reports. One branch, `claude/phase-02b-hdr2-r3-iqa-tnf9vp`, carries an independent R3 **test suite, reproduction probes, mutation runner and workflow, but no report and no verdict**. Its head moved from `5120fbd` to `9ddb9db` during this review (pushed 07:37 UTC, apparently by a concurrent audit session), and its hosted run `47623751820` completed successfully at 07:46 UTC. This review **reuses** that suite at `9ddb9db` as evidence only after re-running it locally against R3 and R2 and reading its assertions (section 3.2). The branch was not modified. If that session publishes its own verdict, the two should be reconciled.

## 3. R3 finding closure matrix

### 3.1 Acceptance criteria from the final R2 audit

| ID | R2 acceptance criterion (final R2 report) | R3 evidence (independently re-run) | Disposition |
|---|---|---|---|
| NEW-08 | §3.1 preferred remedy: register the intent digest **before** a local `.pending` exists; treat an unregistered `.pending` as illegitimate, never commit it | `publish_attempt` writes `.pending.part`, registers the digest in SQLite, then publishes `.pending`. Recovery refuses any unregistered published `.pending` unless it equals the latest committed receipt (exact post-commit leftover). Pre-registration staging is archived and re-read. Independent probes: two fabricated empty reads, fabricated stable rows, fabricated `OBSERVED`, fabricated closure, wrong plan, out-of-order window: **refused on resume, inventory, replay and validation; state byte-identical; no ledger row; forged file preserved; zero requests** | **FIXED** |
| NEW-08 | §3.1: stability check also for `STABLE_COVERAGE_UNKNOWN` | `verify_checkpoint` now requires two matching reads for both stable statuses. Mutant V1 (restore R2 rule) killed by both suites | Met |
| NEW-08 | §3.1: `MAX_EMPTY_READS` counts only reads the ledger registered | `test_new08_empty_read_cap_counts_only_registered_reads` passes; forged empty reads cannot enter history | Met |
| NEW-08 | §3.1: out-of-order forgery must not create a non-prefix committed set | Refused before reaching the ledger (unregistered). A forged **registered** out-of-order intent is refused by the plan-order rule ("missing an earlier checkpoint"). R2-era ledgers already contaminated by NEW-08 are refused everywhere (`9ddb9db` cases) | Met |
| NEW-08 | Legitimate recovery must survive | Fault injection at **every** persistence boundary of two scenarios, plus a second crash at every boundary of recovery itself, converges on the uninterrupted reference with all consumers accepting. Genuine R2 crash states under R3: 57 registered-recovered, 35 retried, 12 leftovers removed, **18 unregistered published pending → manual review** (the documented R2 pre-registration limitation, section 11) | Met with documented limitation |
| NEW-06 | §3.1 remedy (b): a pending may not extend a FINAL receipt | `verify_extension` refuses reopening FINAL windows for intents **and** for retained history. Four forgery variants refused and preserved over three restarts with zero requests. A ledger-**registered** FINAL extension is also refused. An exact leftover is removed without a new generation or request. A leftover equal to an *older* generation is refused | **FIXED** |
| NEW-07 | §3.3: refuse `is_junction()` or `resolve() != absolute()` for `interrupted/`, `raw/`, `checkpoints/` before any move or write | `redirected()` = symlink ∨ junction ∨ resolution differs. Applied to the staging file and directory, archive, root, plan, intent, `raw`, `checkpoints` and `verify_chain`. Independent cases: 5 locations × {symlink, emulated junction, opaque reparse} + redirected parent + nested redirect + consumers through a redirected directory: **refused, staging intact, outside untouched** | **FIXED** |
| NEW-07 | §3.3: add the MT5 path to the hosted junction probe | Developer `scripts/winprep_r3/test_lifecycle.py` uses real `mklink /J` in both hosted Windows jobs (91 passed per job, no skips). Independent suite on Windows Server 2025: native junction reports `is_symlink False, is_junction True, resolve_differs True`; **81 passed** at `9ddb9db` (90 minus 9 POSIX-only emulation cases) | Met (hosted). Owner desktop NOT VERIFIED |
| §9.2 | Strict xfails turn into failures when the gaps close | NEW-06, NEW-08 (empty), NEW-07 and LIM-2 are strict XPASS. NEW-08 (fabricated rows) fails with `ValueError` instead (section 4, row 5). None of the five passes silently | Met |
| §9.2 | "M12 must stay killed" | M12 (mutant G1, local earlier-gap check) **survives alone** on R3. The R2 audit (§5.2) predicted this: "If NEW-08 is fixed with a plan-order rule … M12 becomes redundant. Keep M12." It is kept. Paired removal: section 6.2 | Met in substance (redundant layered check, retained) |
| LIM-2 | §3.4 hardening: on `-Resume`, refuse a missing window whose operation records show it finished | `winprep.xm` checks finish records before the loop. Plan-only, ledger-only, window-only, window+ledger and renamed losses: **refused with zero requests over two restarts**; no window or ledger evidence created | Hardening implemented. Residual when finish records are also lost (characterized) |
| OBS-1 / OBS-2 | Retirement banners; name the SQLite `-journal` sidecar | Both legacy runbooks carry a retirement banner. Owner runbook names the `-journal` sidecar | Done |

### 3.2 Independent R3 suite reused as evidence

`scripts/winprep_r3_iqa` at `9ddb9db29b8b7e6b46da923edb3ea31a85deaee9`, overlaid on clean detached checkouts. Source hashes in `evidence/04d_*`.

| Run | Result |
|---|---|
| Local, R3 `3eb7bd9a` (Python 3.12.3, pinned `requirements-data.txt`, `IQA_R2_EXPORTER` set) | **90 passed** |
| Local, R2 `65ab0920` (same suite) | **54 failed, 34 passed, 2 skipped**. The suite discriminates |
| Reproduction probes, R2 then R3 | R2 reproduces all six original defects (FINAL re-requested twice; forged empty reads suppress requests; fabricated rows reach replay; out-of-order ledger; staging moved through emulated junction ×2). R3 refuses each, adds no ledger generation and leaves staging in place |
| Hosted `47623751820` (head `9ddb9db`, candidate pin asserted in the job) | Linux 90 passed; Windows Server 2025 81 passed |
| Hosted `47621949844` (earlier head `5120fbd`) | Linux 77 passed; Windows 70 passed |

The suite's assertions were read, not only run. Refusal cases assert refusal on **every** consumer (resume with a provider that fails the test if called, inventory, replay, dataset validation), byte-identical files and ledger rows before and after, preservation of the suspect file, and no validator output. Recovery cases assert convergence to the uninterrupted reference.

## 4. Classification of the 11 unsuccessful R2-audit outcomes

The unchanged suites `test_independent_r2.py` and `test_continuation_r2.py` (SHA-256 in `evidence/02c_*`, identical to `8a35baf`) were run on a disposable R3 checkout.

| Environment | Passed | Unsuccessful | Strict XPASS |
|---|---|---|---|
| Readiness report (engineer) | 33 | 11 | "5" (claimed) |
| This review (`evidence/02a_*`, `02b_*` JUnit) | 34 | 10 | **4** |

The difference is row 11: an environment-dependent fixture outcome, reproduced on demand in section 5.3. JUnit marks exactly four strict XPASS. `test_fabricated_rows_…` carries `xfail(strict=True, raises=AssertionError)`. Its fixture's resume now raises `ValueError`, which pytest reports as an ordinary failure, not XPASS.

XPASS alone was not accepted as proof. Each row's R3 expectation is asserted independently in `scripts/winprep_r3_closure_iqa/test_r2_audit_expectations_on_r3.py`, which imports the original fixtures and never edits the originals. **R3: 11 passed. R2: 10 failed, 1 passed** (A11, which is expected to pass on R2: see row 11).

| # | Original case (suite) | Observed on R3 | Classification | Rationale and supporting evidence | R3 expectation |
|---|---|---|---|---|---|
| 1 | `test_forged_pending_cannot_reopen_a_final_committed_window` (independent) | Strict XPASS | **Expected behaviour following remediation** | NEW-06 closed. The original swallows any `ValueError`. A01 requires the specific "Unregistered snapshot publication" refusal, zero requests, unchanged FINAL receipt and ledger, forged file preserved, every surface refusing | A01 |
| 2 | `test_new06_impact_bound_final_evidence_survives_and_forgery_is_recorded` (independent) | `ValueError` | **Obsolete characterization expectation** | Asserted R2's vulnerable acceptance (TIMEOUT generation recorded). R3 records nothing. A02 also shows that after manual removal of the reviewed artifact, resume accepts with **zero** requests and an unchanged ledger | A02 |
| 3 | `test_forged_empty_reads_for_uncommitted_window_do_not_suppress_the_request` (continuation) | Strict XPASS | **Expected behaviour following remediation** | NEW-08 closed. The original `return`s on any `ValueError`. A03 requires zero requests for all windows, no forged generation and the artifact preserved | A03 |
| 4 | `test_new08_empty_forgery_impact_bound` (continuation) | `ValueError` | **Obsolete characterization expectation** | Asserted that R2 committed the forgery. A04: refused, no forged generation; after review the window is requested normally | A04 |
| 5 | `test_fabricated_rows_for_uncommitted_window_never_reach_replay` (continuation) | Ordinary failure (`ValueError` in fixture, not XPASS) | **Test compatibility issue** | The fixture `fabricate_stable_window` ends with a resume that R2 accepted and R3 refuses. The marker's `raises=AssertionError` does not admit `ValueError`. The behaviour under test is correct (A05: resume refuses, replay refuses, nothing yielded). Not an implementation regression | A05 |
| 6 | `test_new08_fabrication_impact_bound` (continuation) | `ValueError` | **Obsolete characterization expectation** | Asserted that every surface accepted the forgery. A06: every surface refuses, ledger clean, zero requests | A06 |
| 7 | `test_out_of_order_forged_pending_is_refused_by_the_local_gap_check` (continuation) | Regex mismatch | **Obsolete characterization expectation** | Expected the forgery to be **committed**, then caught by M12 ("missing an earlier checkpoint"). R3 refuses it earlier ("Unregistered…") and no non-prefix ledger arises. A07 also shows that a forged *registered* out-of-order intent is refused with "missing an earlier checkpoint" | A07 |
| 8 | `test_junction_like_mt5_interruption_archive_is_refused` (continuation) | Strict XPASS | **Expected behaviour following remediation** | NEW-07 closed. A08 requires the specific "Linked interruption archive" refusal, zero requests, staging intact, outside empty. Native evidence: section 3.1 | A08 |
| 9 | `test_new07_emulated_impact` (continuation) | `ValueError` | **Obsolete characterization expectation** | Asserted that R2 moved the bytes and later surfaces accepted. A09 refuses before any move even with `is_junction()` also hidden (resolution check alone) | A09 |
| 10 | `test_launcher_resume_after_wildcard_deletion_of_window_and_ledger` (continuation) | Strict XPASS | **Expected behaviour following remediation** (LIM-2 hardening) | The original returns on any `ValueError`. A10 requires the launcher's "Manual review required" refusal and zero requests. LIM-2 is reduced, not removed | A10 |
| 11 | `test_every_durable_boundary_recovers_and_refuses_lost_evidence` (independent), loss half | Failed in the engineer's environment; **passed here** | **Fixture ambiguity** | The victim is `next(glob(first + ".*.csv"))`, i.e. directory order. Forcing the order with a scratch plugin (`probes/glob_order.py`, no source edit) makes the **unchanged** test fail on both R3 and R2 in one order and pass in the other (`evidence/03e_*`). Identical on R2 at cut 38: pre-existing, not an R3 change. Section 5 | A11 (deterministic victims) |

**Totals:** expected behaviour 4 · obsolete characterization 5 · test compatibility 1 · fixture ambiguity 1 · **actual implementation regression 0** · not verified 0. All 34 other cases pass on R3, including NEW-01, NEW-02 reconciliation, NEW-05 retirement and the M12/M14-relevant controls.

## 5. Interrupted-publication boundary: R3 cut 44 and R2 cut 38

### 5.1 What the cut is

The focused replay (`probes/cut44_focus.py`, `evidence/03a_*`) labels the interrupted event as `unlink`. At that point `commit_attempt` has run `os.link(stage, snapshot)` but not `stage.unlink()`. Both files exist with the **same inode**. Staging bytes match the registered entry's SHA-256. The intent belongs to the first committed window, a **second** attempt (`CLOCK_UNVERIFIED`), whose snapshot name differs from the committed receipt's. R2 has the identical boundary at cut 38: six more durable events precede it in R3 (139 vs 121 events in the whole reference capture).

### 5.2 Every victim, not the first one `glob` returns

`probes/cut_ambiguity_probe.py` rebuilds each interrupted state from scratch for **each** candidate CSV of the first committed window. Rebuilding matters: the ledger scope binds the destination path, so a copied folder would be refused for that reason alone. The probe then deletes exactly that CSV and resumes with a provider that records and refuses requests (`evidence/03b_*`, full rows in `03c_*`/`03d_*`).

| Victim class | R3 (139 events, 205 loss cases) | R2 (121 events, 178 loss cases) |
|---|---|---|
| Latest committed snapshot | 109 refused, state unchanged, 0 requests | 94 refused, state unchanged, 0 requests |
| Older committed generation's snapshot | 88 refused, state unchanged, 0 requests | 76 refused, state unchanged, 0 requests |
| Open intent's published link, staging gone (later cuts) | 7 refused ("Interrupted snapshot fingerprint mismatch"), state unchanged | 7 refused, state unchanged |
| **Open intent's published link, registered staging intact** | **1 (cut 44): link restored from staging, attempt committed, window continued (request issued)** | **1 (cut 38): identical** |

With a healthy mocked provider after the cut-44 deletion, recovery restores the link with the registered digest, commits the attempt into the ledger, and finishes. `verify_chain` and inventory accept.

### 5.3 Assessment

The readiness report's distinction is **supported**:

- **Recoverable pending publication.** The deleted file was never committed evidence. Its bytes were registered in the ledger (digest) and still present in staging, so restoring them loses nothing. The following request is the legitimate continuation of an unfinished window, not a re-request of committed data.
- **Missing committed evidence.** Deletion of any committed snapshot, at any cut including 44 and 38, is refused before any request, with surviving evidence unchanged.

The original test conflates the two because it chooses its victim by directory order. That order varies by filesystem: ext4 hash order differs per volume, and other filesystems use name or creation order. At cut 44 the intent's link (`…0e81ae1…`) sorts before the committed snapshot (`…3c3af07…`). Name-ordered enumeration therefore selects the link and fails. That is expected, but not verified, on NTFS. Whether the test fails is a property of the machine. Recommendation: adopt A11's deterministic rule (committed-referenced CSVs must refuse; an intent-only CSV with intact staging must recover). Keep the original byte-for-byte as archived audit record.

## 6. Deferred Python audit suites

### 6.1 Assessment

The readiness engineer was right to stop integration. The unchanged R2 Python suites cannot be CI gates on R3:

- 10 outcomes fail deterministically **because R3 fixed what they characterize** (rows 1–10).
- 1 outcome depends on the runner's filesystem (row 11), so the gate would be flaky.

Their **sources must stay unchanged**. They are the record of what the R2 audit found. Editing their markers or assertions to go green would erase that record.

### 6.2 Mutation analysis (`evidence/04e_*`, `04f_*`, `04g_*`)

The `9ddb9db` runner was used against disposable copies of R3, with two suites: the candidate's own tests (CAND) and the independent R3 suite (IQA3). 37 single mutants were run. The null control survives both suites (no false kills). IQA3 kills 26 of 36 real mutants; CAND alone kills 14. Twelve are killed **only** by the independent suite: X1 (FINAL reopen), X3, X4, L2–L4 (ledger identity, plan, extension), I2/I4 (digests), R3, V3, A9 and W3. Like the R2 audit's OBS-4, this argues for integrating `scripts/winprep_r3_iqa` into CI.

Single survivors of both suites and their dispositions:

| Mutant | Why it survives alone | Paired result | Disposition |
|---|---|---|---|
| G1 = R2 audit **M12** (local gap check) | The plan-order rules (I1 for intents, L1 for ledger history) keep non-prefix state out | L1+G1 **KILLED** (IQA3: R2-era contaminated ledger). I1+L1+G1 **KILLED** by both suites | Redundant layered detector, as the R2 audit predicted; kept. Non-prefix state is still detected while either layer holds |
| L1 (ledger plan-order rule) | G1 refuses the resulting gap | (with G1, above) | Two-layer redundancy for rewritten ledgers |
| A2 (`is_junction()` dropped) | `resolve() != absolute()` also catches junctions (native: `resolve_differs True`) | A1+A2 not applicable (same source line). A3, symlink-only (R2 semantics), **KILLED** by both suites | Redundant by design |
| A4 (staging dir/file check in `archive_partial`) and A6 (`raw`/`checkpoints` symlink-only in `acquire`) | Each catches what the other misses | A4+A6 and A4+A6+A7 survive. A4+A5+A6 **KILLED** (both suites); A4+A6+A9 **KILLED** (IQA3) | Layered at least three deep: the archive's own resolution check (A5) and `verify_chain` (A9) each still refuse |
| A7 (root/plan redirection check) | Downstream `redirected(raw)`/`verify_chain` refuse a redirected root | A4+A5+A6+A7+A9 **KILLED** (both suites) | Defence in depth |
| A8 (create before check) | Only matters when the root check is also gone | — | Ordering hardening; equivalent while A7 holds |
| R4 (multiple-pending refusal) | Each extra pending is refused individually (unregistered or conflicting with the intent) | R4+R3 **KILLED** (IQA3) | Redundant |
| C1 (`commit_attempt` without intent) | Unreachable: both callers register or require an intent first | — | Equivalent in the current call graph; defence in depth |
| W2 (launcher checks plan only) | Missing ledger is refused by `acquire`'s commitment check | W2+W3 not applicable (same source line). W1, the whole finish-record check, **KILLED** by both suites | Redundant |

### 6.3 Recommendation

1. Do **not** add the two R2 Python suites unchanged to CI. Keep them byte-for-byte as archived audit sources (`scripts/winprep_r2_iqa/` from `8a35baf`).
2. Integrate `scripts/winprep_r3_iqa` (independent, at a pinned QA SHA) into the Linux regression job **and both Windows jobs**. It is the only suite that kills 12 of the R3 safeguard mutants, and it exercises MT5 junctions natively.
3. Integrate `scripts/winprep_r3_closure_iqa/test_r2_audit_expectations_on_r3.py` in the Linux job, overlaid with the unchanged R2 suites, as the documented R3 expectation for each R2 outcome.
4. If the original R2 suites are run at all, run them in a non-gating characterization job that asserts the exact outcome set (4 strict XPASS + 6 failures + the environment-dependent sweep). Never use them as a green/red gate.
5. Adopt A11's deterministic victim selection for any future durable-boundary sweep.

These are recommendations for the engineering owner. This review changed no workflow on any candidate branch.

## 7. JForex regression integration

| Check | Result |
|---|---|
| Files imported | `scripts/winprep_r2_iqa/IndependentR2Probe.java` and `run_r2_probes.py` are **byte-identical** to `8a35baf` (SHA-256 `48543433…` and `3b00ebfd…`) |
| Invocations | Exactly **one** call, in `jforex-compile`, reusing the hash-checked vendor JAR. No other workflow references it. `pytest scripts` does not collect it (no `test_` prefix) |
| `tests/` duplication removed | The explicit `pytest tests scripts` became `pytest scripts`. `scripts/test_phase_02b_sq.sh` runs `python -m pytest -q tests/` in full, so coverage is unchanged and the duplicate pass is gone |
| Timeout | 5 → 10 min. The job took 31 s in the hosted run |
| Hosted result (run `47621273921`, job `145992673187`) | `jforex-api.jar: OK`. `INDEPENDENT-JF`, three `IQA-R2-JF` blocks and `IQA-R2 PYTHON CROSS-CHECK`: all expectations met. Counted from the log: **128 CASE, 193 CHECK, 150 PY, 0 FAIL** (`evidence/05d_*`). Matches the R2 audit's figures, now against the real JAR |
| Local | Vendor host refused by this environment's proxy (HTTP 403 at CONNECT), as in the R2 audit. Java evidence is hosted only |

Observation: the Windows jobs run `ArchivePathProbe` (native junction, Java) but not `IndependentR2Probe`. This matches the R2 audit's arrangement and is acceptable because the JForex code is unchanged in R3. The final R2 audit recorded the JForex wildcard-deletion exposure (LIM-2) by inspection only. R3 changes no JForex launcher code, so that exposure is unchanged (section 11).

**Recommendation:** accept the JForex integration as is.

## 8. Owner preflight readiness

`reports/PHASE_02B_HDR2_OWNER_PREFLIGHT_CHECKLIST.md` was compared line by line with `scripts/windows/00_preflight.ps1`, `common.ps1` and `winprep.py` at R3.

**Consistent with the pinned implementation:**

- The pin is the R3 implementation `3eb7bd9a`. That is correct even though readiness is `264b794`: the delta has no implementation change, so the preflight output's `repository_sha` will read `3eb7bd9a`.
- The clone uses the R3 branch and verifies HEAD equals the pin and the tree is clean.
- Every expected output field exists in code:
  - common: `status=PREPARATION_OK`, `repository_sha`, `python_executable`, `powershell`, `writable_root`, `free_bytes`, `utc_now`;
  - XM: `terminal`;
  - JForex: `api_version`, `api_sha256`, `desktop_connectivity=NOT VERIFIED`.
- The 1 GiB reserve equals `storage()`'s minimum.
- The vendor JAR SHA-256 matches `API_HASH`.
- The `MetaTrader5==5.0.6231` and `numpy==2.5.5` pins equal `xm_dependencies()`.
- Preflight issues **no** history request and never initializes the terminal (`xm_dependencies` only imports the package; `environment()` is `platform` data). The network is touched only with `-CheckNetwork`, which the checklist omits.
- `winprep` imports only the standard library: confirmed in a bare Python 3.12 venv.
- Refusals exit 2 (hosted smoke: 8 refusals per PowerShell runtime).

**Clarifications recommended before the owner runs it** (none blocks; each fails closed):

| ID | Severity | Item |
|---|---|---|
| IQA-R3C-03 | LOW | The three sections share `$python`, `$root`, the process execution policy and the repository working directory. The checklist does not say to stay in **one** PowerShell session at the repository root. In a new session the variables are empty, and if `.\scripts\windows\00_preflight.ps1` is not found, `$LASTEXITCODE` still holds the previous native command's 0, so the `throw` guard does not fire. The owner's required check of the JSON output (`PREPARATION_OK`, all fields) still stops them. Add "stay in this session" and `$ErrorActionPreference = 'Stop'` at the top |
| IQA-R3C-04 | LOW | The **R3 owner runbook** clone example (`--single-branch --branch …-winprep-r2`, then `git switch --detach $approvedSha`) **cannot check out R3**: a single-branch R2 clone does not contain the R3 commit, so the switch fails ("Pinned checkout failed"). The checklist acknowledges this and supplies its own clone. Fix the runbook before it is used for any later approved stage |
| IQA-R3C-05 | INFO | "Offline" means no broker or provider connection. Installing clients, Python packages and the vendor JAR needs internet access. Say so explicitly |
| IQA-R3C-06 | INFO | The private root is `Hdr2 R3 Private` in the checklist and `Hdr2 Private` in the runbook. The JForex strategy directory must equal the root used in later stages. Record which root is canonical |
| IQA-R3C-07 | INFO | A root inside a Git repository is refused by `mt5.private_root`, whose message is printed only when raised from `scripts/windows/`. The owner sees the generic "Operation failed…" text. The checklist's root is outside Git, so the impact is limited to diagnosis |
| IQA-R3C-08 | INFO | `git switch` needs Git ≥ 2.23. `w32tm /query` may need elevation on some managed builds; the checklist correctly says to stop and record it as pending |

**Disposition:** ready for owner execution of the offline preflight on `3eb7bd9a`, preferably after IQA-R3C-03 is clarified. Owner desktop results remain **NOT VERIFIED** until the owner's private record is reviewed.

## 9. Standard regression, hosted CI and protected boundaries

| Scope | Result |
|---|---|
| `bash scripts/test_phase_02b_sq.sh` on readiness (local, Python 3.12.3, Node 22) | Exit 0. `tests/` **161 passed**. Parity: 9 cases, 420 trades, 487 fills, 30,000 bars; 48 manual, 14 invalid-config, 2 annualization, 4 precision-boundary. Fixture regeneration byte-identical; static build passed; focused SQ reruns 12/6/14 passed |
| `pytest scripts` on readiness (local) | **263 passed**. Total **424**, matching the report and the hosted regression job |
| R3 independent suite (local) | 90 passed (section 3.2) |
| R2 audit suites on R3 (local) | 34 passed / 10 failed (section 4) |
| Adapted R3 expectations (local) | R3 11/11; R2 1/11 |
| Guards on readiness (local) | `git diff --check` clean. No change vs `726a239` for `xauusd web tests configs data requirements*`; engine/web identical to `355673b9`; runtime parity baseline `6410c61` unchanged; no 05B/05C glob changes; credential signature guard clean. Archived SHA256SUMS OK for alt2q, ev_r2, hdr, hdr2. HDR2 R1 archive manifest OK at `726a239`. Dataset commit guard passed |
| Hosted readiness `47621273921` | All four jobs at the exact SHA, success. Regression: 161 + 263; parity 9/420/487/30,000; guards passed. JForex as section 7. Windows 5.1 (`5.1.26100.33822`) and 7 (`7.6.10`): **91 passed** each, Java native junction `ArchivePathProbe` PASS, 8 launcher refusals with exit 2 each |
| Hosted R3 `47602066402` | All four jobs at the exact R3 SHA, success |
| Scope | Readiness changes no file under `xauusd/`, `web/`, `tests/`, `configs/`, `data/` or Phase 03B/05B/05C paths. Neither candidate is merged into `main` |

Separate Phase 03B, 05B and 05C pins cited by the readiness report were **not re-run** here. Their protected paths are unchanged in R3 and readiness, as verified above.

## 10. Findings from this review

| ID | Severity | Kind | Summary | Status |
|---|---|---|---|---|
| IQA-R3C-01 | LOW | Documentation accuracy | The readiness report counts five strict XPASS among the 11 outcomes. There are four. `test_fabricated_rows_…` is an ordinary failure (`xfail` `raises` mismatch) | Correct the report |
| IQA-R3C-02 | LOW | Test fixture | The original durable-boundary sweep's loss victim depends on directory order; reproducible failure on R2 and R3 under forced order | Adopt A11 rule; keep original archived |
| IQA-R3C-03 … 08 | LOW/INFO | Owner documentation | Section 8 | Clarify before owner run (03), before later stages (04) |
| IQA-R3-01 | INFO | Behaviour (from the reused suite, confirmed) | A `.pending` containing JSON `null` for an uncommitted window compares equal to "no committed receipt" and is deleted without review. No evidence is lost or fabricated, and the window is then requested normally | Optional hardening: require a JSON object |

No implementation defect was found in R3.

## 11. Residual limitations

1. **R2-era interrupted operations.** An R2 crash before registration leaves a published unregistered `.pending`, which R3 sends to manual review (18 of 122 genuine R2 crash states in the fault sweep). No R2 historical stage was ever authorized, so none should exist on the owner desktop. If one does, preserve it.
2. **Both stores and all witnesses removed.** With finish records also gone, the launcher cannot tell a loss from a first run and re-requests within the approved plan (characterized). Coordinated rollback or rewrite of both stores remains undetectable (LIM-1).
3. **JForex wildcard deletion (LIM-2, JForex side).** Unchanged in R3; the R2 audit recorded it by inspection.
4. **LIM-3.** No handle-relative moves: a concurrent privileged swap after a path check is not prevented (characterized by the reused suite).
5. **Power loss and NTFS ordering.** NOT VERIFIED; in-process interruption only.
6. **Evidence environment.** Java evidence is hosted only (vendor host blocked locally). Windows evidence is hosted runners, not the owner desktop.
7. **Owner desktop, broker connectivity, historical UTC, real coverage.** All NOT VERIFIED.

## 12. Final verdict and remaining operational gates

**Verdict.** R3 `3eb7bd9a3f6eb6c228287c0b916f04819af2755b`: **PASS WITH LIMITATIONS for the R3 remediation scope. NEW-06, NEW-07 and NEW-08 are FIXED.** Operational readiness `264b79485c37a28dde30b39a49cecabf5c950346`: **accepted as a documentation and CI descendant.** The JForex integration is correct. Deferring the R2 Python suites was correct; section 6.3 gives the integration path. The owner checklist is ready for the offline preflight with the section 8 clarifications. **Not ready for any historical stage.**

| Gate | Status |
|---|---|
| Independent QA, R3 remediation | **PASS WITH LIMITATIONS** (this report) |
| Regression integration | JForex integrated, accepted. Independent R3 suite and adapted expectations **recommended**, not yet integrated |
| Hosted Windows verification | PASS (hosted scope, MT5 native junctions included) |
| Owner offline preflight on `3eb7bd9a` | **Pending**; checklist ready |
| Owner desktop verification | **NOT VERIFIED** |
| Broker connectivity (XM, Dukascopy) | **NOT VERIFIED**; needs a separately authorized connectivity exercise |
| Historical UTC / real coverage | **NOT VERIFIED** |
| Historical Probe and bounded Pilot | **NO-GO / NOT AUTHORIZED** |
| Full acquisition | **NOT AUTHORIZED** |
| Provider qualification | **NOT QUALIFIED** |
| Phase 04 | **NOT AUTHORIZED** |

**Remaining gates, in order:**

1. The engineering owner corrects IQA-R3C-01, -03 and -04. Optionally, integrate the suites per section 6.3.
2. The owner runs the offline preflight on the R3 pin and keeps a private record.
3. Independent review of that record.
4. A separately authorized connectivity-only exercise.
5. Stage-specific written owner authorization for one bounded Pilot per provider.
6. Independent review of the Pilot evidence.
7. Separate Full authorization, then provider qualification, then the Phase 04 decision.

Owner desktop verification stays separate from hosted CI verification at every step.

**Sign-off.** This independent QA of R3 `3eb7bd9a3f6eb6c228287c0b916f04819af2755b` and readiness `264b79485c37a28dde30b39a49cecabf5c950346` is signed off with the verdict above. It rests on synthetic fixtures, mocked providers, local runs on clean detached checkouts, and hosted CI logs for the exact SHAs. No broker, demo or live session was opened. No credential was used, no history was requested, and no approval or authorization was issued. No implementation, workflow or original test source was modified. Nothing was merged into `main`, and no existing branch was overwritten.

## 13. Reproduction

~~~bash
r2=65ab0920492d1e26d9021d6920da52a74124e404; r3=3eb7bd9a3f6eb6c228287c0b916f04819af2755b
ready=264b79485c37a28dde30b39a49cecabf5c950346; r2qa=8a35bafe902ab7cce5657a471cf1f820d9592880
r3qa=9ddb9db29b8b7e6b46da923edb3ea31a85deaee9; this=claude/epic-planck-rhtoiv
s=$(mktemp -d); for c in r2 r3; do git worktree add --detach "$s/$c" "${!c}"
  git archive "$r2qa" scripts/winprep_r2_iqa | tar -x -C "$s/$c"
  git archive "$r3qa" scripts/winprep_r3_iqa | tar -x -C "$s/$c"
  git archive "$this" scripts/winprep_r3_closure_iqa | tar -x -C "$s/$c"; done
# Python 3.12 with requirements-data.txt installed
(cd "$s/r3" && python -m pytest -q -rA scripts/winprep_r2_iqa/test_independent_r2.py scripts/winprep_r2_iqa/test_continuation_r2.py)  # 34 passed / 10 failed here (33/11 is environment-dependent, section 5)
(cd "$s/r3" && python -m pytest -q scripts/winprep_r3_closure_iqa)             # 11 passed
(cd "$s/r2" && python -m pytest -q scripts/winprep_r3_closure_iqa)             # 10 failed, 1 passed (A11)
(cd "$s/r3" && IQA_R2_EXPORTER="$s/r2/scripts/mt5_history_export.py" python -m pytest -q scripts/winprep_r3_iqa)  # 90 passed
(cd "$s/r2" && python -m pytest -q scripts/winprep_r3_iqa)                     # 54 failed, 34 passed, 2 skipped
for c in r2 r3; do (cd "$s/$c" && python -m scripts.winprep_r3_iqa.reproduce); done
# Cut 44 / 38
P=$s/r3/scripts/winprep_r3_closure_iqa/probes
python -I $P/cut44_focus.py "$s/r3" 44 "$s"; python -I $P/cut44_focus.py "$s/r2" 38 "$s"
python -I $P/cut_ambiguity_probe.py "$s/r3" "$s/cut-r3"; python -I $P/cut_ambiguity_probe.py "$s/r2" "$s/cut-r2"
for o in sorted reversed; do (cd "$s/r3" && PYTHONPATH=$P IQA_GLOB_ORDER=$o python -m pytest -q -p glob_order \
  "scripts/winprep_r2_iqa/test_independent_r2.py::test_every_durable_boundary_recovers_and_refuses_lost_evidence"); done
# Mutation (disposable copies; candidate checkout untouched)
python -I "$s/r3/scripts/winprep_r3_iqa/mutation_r3.py" "$s/r3" "$s/mut" --jobs 4
python -I "$s/r3/scripts/winprep_r3_iqa/mutation_r3.py" "$s/r3" "$s/mut2" --jobs 4 --only "L1+G1,I1+L1+G1,A4+A6,A4+A6+A7,A1+A2,R4+R3,W2+W3"
python -I "$s/r3/scripts/winprep_r3_iqa/mutation_r3.py" "$s/r3" "$s/mut3" --jobs 3 --only "A4+A5+A6,A4+A6+A9,A4+A5+A6+A7+A9"
# Readiness regression and guards
git worktree add --detach "$s/ready" "$ready"; (cd "$s/ready" && bash scripts/test_phase_02b_sq.sh && python -m pytest -q scripts)
~~~

Evidence index: `reports/phase_02b_hdr2_winprep_r3_closure_iqa/evidence/` (`SHA256SUMS` alongside). Hosted job logs for runs `47621273921` and `47623751820`, and run/job metadata for all four runs cited, are under `evidence/ci/`.
