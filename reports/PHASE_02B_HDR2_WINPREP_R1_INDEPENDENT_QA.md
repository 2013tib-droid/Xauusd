# Phase 02B HDR2 WINPREP R1 — independent remediation re-audit

## 1. Executive verdict

| Item | Result |
|---|---|
| Overall independent QA verdict | **FAIL** |
| Findings FIXED | 6 of 7 (IQA-01, IQA-02, IQA-03, IQA-05, IQA-06, IQA-07) |
| Findings PARTIALLY FIXED | 1 of 7 (IQA-04) |
| New findings | NEW-01 MEDIUM, NEW-02 LOW (accepted residual), NEW-03 LOW, NEW-04 LOW, NEW-05 LOW |

The remediation closes the authorization, settings-tampering, orphan-overwrite, interrupted-first-run and duplicate-identifier defects. Every original reproduction now fails closed with zero mocked provider history requests and no destroyed or overwritten bytes. These conclusions rest on synthetic fixtures, mocked providers and independent adversarial probes. Targeted mutation testing supports them. All 21 Python mutants and all 7 Java mutants were killed by at least one suite.

The verdict is **FAIL** because IQA-04 required complete snapshot-chain integrity across resume, inventory and replay. The candidate detects a missing, modified, reordered or substituted *earlier* snapshot and a missing *earlier* receipt. It does not detect removal of the *final* chunk's receipt, chain anchor and snapshots together, which is NEW-01. That removal is accepted silently by `verify_chain`, inventory, replay and the JForex receipt-prefix check. The window then appears **UNATTEMPTED** and the next resume re-acquires it. The code comment at `scripts/mt5_history_export.py:483` claims that the commitment detects truncated receipts. It does not detect a truncated tail. This silent-evidence-loss class is the one IQA-04 covers. Under the stated rule, an original integrity finding that is only partially resolved cannot receive PASS. The gap is narrow, but it affects acquisition integrity, so this audit does not issue PASS WITH LIMITATIONS.

This verdict is engineering-only. It grants no operational authorization. See section 10.

## 2. Verified references

| Reference | Value | Verification |
|---|---|---|
| Remediation candidate | `7ec01c10eb0942fb15b32d4912367aefd66f3ee8` | Equals `git rev-parse FETCH_HEAD` for `origin/codex/phase-02b-hdr2-r1-winprep-r1` on 2026-12-05. |
| Implementation baseline | `726a239400f540392a91b4b5b07ccae6987df2db` | `git merge-base --is-ancestor` true. The first-parent range has five commits: `8a7d557`, `5f09908`, `cc49750`, `216e6c8`, `7ec01c1`. |
| Previous independent audit | `27e7fe5988bdbcf57b51ea343002a607ca6132f1` | On `codex/phase-02b-hdr2-r1-winprep-iqa`. **Not** in candidate ancestry, as the remediation report states. Its tests were extracted by path. |
| Approved engine reference | `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b` | `xauusd/` (excluding `data_pipeline`) and `web/` are identical to the candidate. |
| Hosted CI | Run `47515086522`, *Phase 02B HDR2 Windows preparation*, push event | `head_sha` = candidate. All four jobs succeeded: regression `145658715495`, jforex-compile `145658715471`, Windows launcher 5.1 `145658715337` and Windows launcher 7 `145658715367`. |
| Working tree | Clean detached checkout of the candidate before QA files were added. | `git status` empty. |
| Changed-file scope | 26 files: 21 modified, 5 added. | Scripts, workflow, reports and QA harnesses only. No engine, web, tests, config, data, requirements or 05B/05C paths. See section 7. |

QA branch: **claude/phase-02b-hdr2-winprep-r1-iqa**. It was created from the exact candidate and adds only this report and `scripts/winprep_r1_iqa/`. The session's pre-assigned branch `claude/phase-02b-hdr2-winprep-r1-iqa-big046` already existed on the remote at an unrelated `main` commit. Placing this work on it would have required a merge or force-push, so it was not used.

## 3. Seven-finding closure matrix

| ID | Sev. | Status | Basis (independent evidence) | Residual |
|---|---|---|---|---|
| IQA-01 Unauthorized acquisition | HIGH | **FIXED** | **Gates:** each entry point now checks the stage before any history call. The MT5 CLI `acquire` and `probe` paths check in `main()` (`mt5_history_export.py:202`). The worker binds each request to the approved plan (`:215`, `:236`). `acquire()` rechecks the stage. The JForex exporter checks `verifyApproval` before subscription and history. WinPrep uses `history_approval` (`winprep.py:148`). The legacy probes `probe_mt5_history.py:105,188` and `JForexHistoryProbe.java:36` require acknowledgement plus DEMO. **Refusal matrix:** 15 invalid stage/approval/range combinations, 7 direct CLI argument sets, 12 worker request mutations, 3 `acquire()` approval mismatches, 4 legacy-probe tokens and 5 launcher token mixes were all refused. Each produced **zero** `call_worker` or SDK import calls. **Pilot cannot authorize Full:** this holds in Python (`Full`+Pilot token) and in Java (A2, A3). Java A1–A15 all had 0 history calls. Mutants M01–M05 and J1–J2 were killed. | Approvals are fixed, publicly documented strings typed by the owner. They prove intent, not identity (owner-attested). NEW-05: legacy probes accept the Pilot acknowledgement for 8 legacy dates. |
| IQA-02 JForex settings tampering | HIGH | **FIXED** | The authoritative source is the CLI arguments plus the bound `request.json`. Desktop settings are reconstructed from them (`winprep.py:315`). Approval bytes bind stage, token, root, folder, bounds, chunk, session, build and API version (`:323`). Java compares those exact bytes with its own settings and binds their digest into `request.txt`. **Refusal matrix:** extended range (Java A1, A4, A5), settings edited after approval (A7), session change (A8), destination substitution (A9, A10, Python provenance), approval reuse across operations (Python), completed folder rerun with a new session (A18), edits of the operation record to Full (Python), approval rewritten for Full and preserved as evidence (Python), and changed window, stage, build or root on resume (Python) were all refused. Direct exporter invocation bypassing the launcher requires a byte-exact approval file and is refused otherwise (A12–A15). Mutants M06–M09 and J1, J7 were killed. | Positive-path agreement between WinPrep `root` and JForex `getFilesDir().toRealPath()` on a real Windows desktop is **NOT VERIFIED**. A mismatch fails closed. |
| IQA-03 Orphan overwrite | HIGH | **FIXED** | Java checks the whole directory under a lock before any request (`JForexHistoryExport.java:163`). The CSV is moved without replacement. Unknown CSV, unjournaled CSV, seal-only and foreign-receipt files were refused with 0 calls and all bytes preserved (cases O1–O4). A tampered sealed CSV (O6) and a seal/receipt disagreement (O7) were refused with the tampered bytes kept. Uncommitted staging is archived, not truncated. Python prepare refuses unknown sealed files, an unjournaled folder and a pre-existing folder on fresh runs. The baseline JF-ORPHAN reproduction now fails. Mutants M10 and J3–J6 were killed. | NEW-03: a symlinked `interrupted/` directory moves staging bytes out of the private folder before the refusal. |
| IQA-04 Missing earlier snapshot | HIGH | **PARTIALLY FIXED** | **Fixed:** a missing, modified, substituted (same name, new bytes), reordered or swapped earlier snapshot is refused by resume, inventory and replay. So are a missing middle receipt, a missing or extra chain anchor, an orphan raw file and duplicate checkpoint keys. A forged pending receipt that rewrites history is refused. On the JForex side, a missing earlier hour is refused (C2). Mutants M11–M15 and J5 were killed. **Not fixed:** removing the final chunk's receipt, anchor and snapshots together passes undetected in MT5 and JForex (NEW-01). Removing an earlier attempt plus recomputing the unkeyed anchor also passes (NEW-02). The developer documents NEW-02 as an accepted limitation. | NEW-01 MEDIUM is open. |
| IQA-05 Interrupted first run | MEDIUM | **FIXED** | An independent fault sweep interrupted the run at **every** durable filesystem operation (`os.replace`, `os.link`, `os.fsync`, `Path.unlink`). Initialization intent, preflight, plan, staging, pending receipt, receipt, anchor and pending removal were all covered, 28 cut points in total. Every cut resumed deterministically. No raw byte sequence was lost, journaled and committed attempt histories survived as prefixes, and inventory passed. A torn raw write was archived to `raw/interrupted` and not published. The baseline instead destroyed it with `unlink`. Initialization with a different plan was refused. Mutants M16–M18 were killed. | The sweep used in-process interruption only. Power loss, NTFS ordering, directory fsync and real Ctrl+C timing are **NOT VERIFIED**. |
| IQA-06 Duplicate evidence IDs | MEDIUM | **FIXED** | `unique_object` rejects duplicate keys at any depth (`hdr2_evidence.py:28`) for evidence, checkpoints, plans and operation records. Basenames are unique case-insensitively, and only regular non-linked files are accepted. Duplicate keys at top level, in `identity` and in `clock` were refused. So were traversal names, symlinks, directories, one file mapped twice and uppercase digests. Mutants M19–M21 were killed. | Windows-specific names such as ADS `name:stream` and reserved device names were not tested (**NOT VERIFIED**). |
| IQA-07 Ambiguous Windows instructions | MEDIUM | **FIXED** | The runbook clones the branch and then requires `git switch --detach` to a full SHA, verified with `rev-parse` and a clean status. Each preflight has its own `$LASTEXITCODE` check. **-Evidence** is stated as `02_xm_acquire.ps1` only, which matches the parameter blocks. Each stage has its own argument table. Discovery's exit 2 / SELECT_EXPLICIT_SYMBOL is documented. Stop conditions and the exit table are present. | NEW-04: execution policy, ACL/time expected outputs and the `py` launcher prerequisite are unspecified. Owner desktop is **NOT VERIFIED**. |

## 4. Baseline-versus-candidate reproduction

| Probe | Baseline `726a239` | Candidate `7ec01c1` |
|---|---|---|
| Original 23 audit probes (`27e7fe5:scripts/winprep_iqa/test_adversarial.py`) | 23 passed. All defects reproduced. | 16 passed and 7 failed. Every defect-asserting probe now fails closed with: `SystemExit 2`, “requires explicit stage approval” (3), “Snapshot fingerprint mismatch”, `KeyError 'client_build'` (new mandatory build binding) or “Duplicate evidence identifier”. |
| Original Java `DesktopProbe` (27e7fe5) | JF-FULL and JF-ORPHAN reproduced. JF-REJECT passed. | `AssertionError: ungated-full AUTHORIZATION_REQUIRED`: zero calls where the defect expected one. |
| Developer revised probes | n/a | `DesktopProbe` and `JForexHistoryProbe` passed. |
| Independent Python suite (this audit) | 21 passed, 58 failed, 3 xfailed. Behavioural failures included: orphan raw snapshot reached the provider, a foreign file in an uninitialized folder reached the provider, interrupted initialization was refused (“Resume requires an existing plan”), torn staging was destroyed, duplicate JSON keys and symlink/duplicate artifact mappings were accepted, and a fresh prepare over an existing folder was accepted. The other failures are absent APIs (`authorize_history`, `verify_chain`, `client_build`). | 79 passed, 4 xfailed (strict). |
| Independent Java probe | n/a (new API fields) | 33 expectations met and 2 observations (O8, C3). |

## 5. Independent test evidence

Environment: Linux, Python 3.12.3 with `requirements-data.txt` pinned, OpenJDK 21.0.13 and Node 22.23.5. Only synthetic fixtures and mocked providers were used. No broker, network acquisition, credential or market data was involved.

Added test sources (QA branch):

- `scripts/winprep_r1_iqa/test_independent_r1.py`: 79 cases plus 4 strict xfails. Strict xfail records a confirmed gap and turns into a failure once the gap is closed.
- `scripts/winprep_r1_iqa/IndependentDesktopProbe.java`: 33 Java expectations (cases and byte-preservation checks) and 2 recorded observations.
- `scripts/winprep_r1_iqa/run_java_probes.sh`: builds the probes against the official JAR, or against a generated interface stub if none is given.
- `scripts/winprep_r1_iqa/mutation_python.py` and `mutation_java.py`: targeted mutation runners.

Reproduction:

~~~bash
cand=7ec01c10eb0942fb15b32d4912367aefd66f3ee8; base=726a239400f540392a91b4b5b07ccae6987df2db
git switch --detach "$cand"          # then check out the QA files from the QA branch
python -m pytest -q scripts/winprep_r1_iqa/test_independent_r1.py      # 79 passed, 4 xfailed
python -m pytest -q -rx scripts/winprep_r1_iqa/test_independent_r1.py  # lists NEW-01 (x2), NEW-02, NEW-05
scratch=$(mktemp -d); git worktree add --detach "$scratch/base" "$base"
git archive 27e7fe5 scripts/winprep_iqa | tar -x -C "$scratch/base"
(cd "$scratch/base" && python -m pytest -q scripts/winprep_iqa/test_adversarial.py)   # 23 passed (defects)
cp scripts/winprep_r1_iqa/test_independent_r1.py "$scratch/base/scripts/" && \
  (cd "$scratch/base" && python -m pytest -q scripts/test_independent_r1.py)            # 58 failed on baseline
bash scripts/winprep_r1_iqa/run_java_probes.sh "$PWD" /path/JForex-API-2.13.99.jar "$scratch/base"
git worktree add --detach "$scratch/mut" "$cand"; cp -r scripts/winprep_r1_iqa "$scratch/mut/scripts/"
python scripts/winprep_r1_iqa/mutation_python.py "$scratch/mut" "$(command -v python)"
python scripts/winprep_r1_iqa/mutation_java.py /path/JForex-API-2.13.99.jar "$scratch" "$PWD"
~~~

### Mutation results

| Mutant | Finding | Protection removed | Developer suites | Independent suite |
|---|---|---|---|---|
| M01 | IQA-01 | Worker `capture_authorized` call | killed | killed |
| M02 | IQA-01 | Full range equality | **survived** | killed |
| M03 | IQA-01 | Token comparison | killed | killed |
| M04 | IQA-01 | CLI `authorize_history` | killed | killed |
| M05 | IQA-01 | WinPrep `history_approval` token check | killed | killed |
| M06 | IQA-02 | desktop-plan equality on prepare | killed | survived |
| M07 | IQA-02 | Approval-file byte equality | **survived** | killed |
| M08 | IQA-02 | desktop-plan equality in provenance | killed | survived |
| M09 | IQA-02 | `approval_sha256` provenance check | **survived** | killed |
| M10 | IQA-03 | Unjournaled orphan folder check | **survived** | killed |
| M11 | IQA-04 | Verify every attempt snapshot | killed | killed |
| M12 | IQA-04 | Earlier-checkpoint gap check | **survived** | killed |
| M13 | IQA-04 | Orphan raw check | killed | killed |
| M14 | IQA-04 | Anchor commitment | killed | killed |
| M15 | IQA-04 | Replay `verify_chain` | killed | killed |
| M16 | IQA-05 | `recover_attempts` | killed | killed |
| M17 | IQA-05 | Archive becomes unlink | killed | killed |
| M18 | IQA-05 | Initialization intent | killed | killed |
| M19 | IQA-06 | Duplicate-key hook (evidence) | killed | killed |
| M20 | IQA-06 | Link, regular-file and case-fold checks | **survived** | killed |
| M21 | IQA-06 | Duplicate-key hook (checkpoints) | **survived** | killed |
| J1 | IQA-01/02 | Java approval verification | killed | killed |
| J2 | IQA-01 | Java Full range/month rule | killed | killed |
| J3 | IQA-03 | Unknown-artifact directory scan | killed | killed |
| J4 | IQA-03 | Unsealed CSV collision | killed | survived (caught by J3 scan) |
| J5 | IQA-04 | Java receipt-prefix check | killed | killed |
| J6 | IQA-03 | Staging verification under seal | killed | survived |
| J7 | IQA-02 | `request.txt` equality | killed | survived (session check) |

Seven Python protections survive the developer suites alone, so the developer tests are weaker than the remediation report implies for M02, M07, M09, M10, M12, M20 and M21. The combined suites kill every mutant.

## 6. New findings

| ID | Severity | Location | Description and reproduction |
|---|---|---|---|
| NEW-01 | **MEDIUM** | `scripts/mt5_history_export.py:416-445` (`verify_chain` checks gaps only *before* a present receipt), `:483` (comment overclaims), `scripts/windows/inventory.py:186-238`, `scripts/JForexHistoryExport.java:163-212` | **Silent tail truncation.** Delete the final chunk's `checkpoints/<key>.json`, `<key>.chain` and `raw/<key>.*.csv`. For JForex, delete `<key>.receipt/.sealed/.csv` of the last captured hour. Resume, inventory, `validate` and `package` then accept the folder, the window becomes UNATTEMPTED, and the next resume requests it again (Java C3: 1 call). For a single-chunk Pilot, this deletes the whole receipt set without detection. The operation event log records only the outcome, not the receipt count. Tests: `test_new01_tail_truncation_is_detected` and `test_new01_jforex_tail_truncation_is_detected` (strict xfail). Remedy: keep an append-only commitment of committed receipt keys and counts outside the acquisition folder. The operation folder already has a lock and event records. Inventory and package should reconcile against it. |
| NEW-02 | LOW (accepted residual) | `scripts/mt5_history_export.py:439-443` | The chain anchor is `sha256(receipt)` stored beside the receipt. Rewriting a receipt, recomputing its anchor and deleting a snapshot passes. The developer acknowledges this. External custody is required for tamper-evidence against a deliberate actor. Test: `test_new02_coordinated_rewrite_is_detected` (strict xfail). |
| NEW-03 | LOW | `scripts/JForexHistoryExport.java:346` versus `:301` | `capture()` moves `.csv.part` into `interrupted/` **before** `publish()` checks whether that directory is a symlink. If `interrupted/` is a link, staging bytes leave the private folder, and only then does the run stop with OUTPUT_COLLISION (Java O8). Bytes are relocated, not destroyed. The Python side checks the link first (`mt5_history_export.py:452`). |
| NEW-04 | LOW | `reports/PHASE_02B_HDR2_OWNER_RUNBOOK.md:7-27, 41` | No execution-policy instruction. Windows PowerShell 5.1 on a client machine defaults to Restricted, so `.\scripts\windows\*.ps1` will not run. Hosted runners do not show this. The `icacls` and `w32tm` outputs have no stated acceptance criteria. `py -3.12` assumes the python.org launcher. All of these fail closed or confuse the owner. None weakens a gate. |
| NEW-05 | LOW | `scripts/probe_mt5_history.py:13-16,188`, `scripts/JForexHistoryProbe.java:18-36` | The legacy probes accept `ACQUIRE-BOUNDED-PILOT` for up to 8 one-hour windows on legacy dates, four of which are outside the five WINPREP pilot dates. That is broader than the runbook's Pilot of one hour on one selected date. It is bounded and cannot reach Full. Test: `test_new05_legacy_probe_limited_to_winprep_pilot_dates` (strict xfail). |

## 7. Regression and protected-baseline results

| Check | Result |
|---|---|
| `pytest tests scripts` (candidate only) | **314 passed** locally. Hosted regression also passed 314. |
| `pytest tests scripts` (with QA files) | 393 passed and 4 xfailed: 314 + 79 new + 4 xfail. |
| Unique versus overlapping counts | **Unique:** 314 candidate tests (161 `tests/` + 153 `scripts/`) plus 83 new Python QA cases. **Overlapping:** the SQ script executes 161 + 12 + 6 + 14 = 193 (the 12, 6 and 14 are subsets of `scripts/`). The developer WINPREP set is 97 (14 + 19 + 15 + 49) ⊂ 153. Each hosted Windows job runs 64 (15 + 49) ⊂ 153. |
| `bash scripts/test_phase_02b_sq.sh` | Passed (161, 12, 6, 14). |
| `node web/tests/parity.mjs` | Passed: JS ↔ Python match on 9 cases, 420 trades, 30,000 bars. 48 manual-execution, 14 invalid-config and 2 annualization cases. |
| Engine and strategy baseline | `git diff --exit-code 355673b9… 7ec01c1 -- xauusd ':(exclude)xauusd/data_pipeline' web` is empty. `git diff 726a239 7ec01c1 -- xauusd web tests configs data requirements*.txt` is empty. |
| Phase 05B dashboard and 05C infrastructure | `git diff 726a239 7ec01c1 -- '**/*05[bBcC]*'` is empty, and no changed path references 05B/05C. |
| Archived evidence | `reports/phase_02b_{alt2q,ev_r2,hdr,hdr2}/SHA256SUMS` OK. `reports/phase_02b_hdr2_r1/` is unchanged, and its root-relative sums verify at the baseline. At the candidate root, 8 listed sources differ, as expected for remediated files. The archive is a baseline commitment. |
| Dataset guard | `scripts/check_dataset_commit.py` exited 0. The patch contains no binary, CSV, JAR, ZIP or executable. |
| Credential signatures | The patch scan found only a synthetic `password=REDACTME` redaction fixture. The hosted credential guard passed. |
| Read-only broker API | `-k read_only_broker_calls` passed. MT5 SDK calls in the exporters are limited to `initialize`, `terminal_info`, `account_info`, `symbol_info(_tick)`, `symbols_get`, `version`, `last_error`, `copy_rates_range`, `copy_ticks_range` and `shutdown`. JForex makes no `getEngine`, `submitOrder` or `IClient` calls. Capture refuses non-demo accounts. |
| `git diff --check 726a239 7ec01c1` | Clean. |
| Java compile and synthetic harnesses | Hosted (vendor JAR): `jforex-api.jar: OK`. JForexHistoryProbe and DesktopProbe passed on ubuntu-26.04 with Java 21.0.13. Local runs used a generated interface stub; see section 8. |
| Hosted Windows | Windows Server 2025, image `windows-2025-vs2026` 20261129.326.1. PowerShell 5.1.26100 and 7 both ran. 64 pytest cases passed. The smoke test parsed every launcher, and all 8 refusal cases exited 2 under a Unicode/space root with no artifacts and the working directory restored. |

## 8. Residual risks and limitations

- **Vendor JAR not used locally.** `www.dukascopy.com` was refused by this environment's egress proxy (HTTP 403). Local Java results came from an independently written interface stub covering only the signatures the exporter uses. Vendor API compatibility rests solely on the hosted `jforex-compile` job, whose log shows the pinned SHA-256 check passing. The independent Java probe has not been run against the vendor JAR.
- **Windows.** Hosted runs cover parsing and refusal paths only. A successful prepare, approval-file write, JForex root equality, real NTFS ACL denial, Ctrl+C/exit 130, low-disk and execution-policy behaviour are **NOT VERIFIED**.
- **Interruption realism.** Fault injection was in-process. Crash-consistency on power loss is **NOT VERIFIED**: directory fsync is absent after `os.replace`/`os.link`, and NTFS ordering may differ.
- **Authorization strength.** The approval strings are fixed and publicly documented. They show deliberate intent but cannot show who approved. Written owner authorization remains a separate, out-of-band control.
- **Trust store.** All integrity checks treat the private operation folder as trusted (NEW-01, NEW-02).

## 9. Owner desktop readiness assessment

**Not ready for historical stages.** The candidate is engineering-ready for owner **local preflight and connectivity-only checks** (XM discovery without `-Symbol`/`-Run`, and JForex UI checks without starting a strategy), with these preconditions:

1. Use the reviewed implementation SHA `7ec01c10eb0942fb15b32d4912367aefd66f3ee8`. The runbook's single-branch clone does not contain this QA commit, so it cannot be pinned by mistake.
2. Run under PowerShell 7, or set the execution policy for the process explicitly in 5.1 (NEW-04).
3. Treat any refusal as a stop condition and preserve the folder.

The bounded historical pilot should wait for NEW-01, or for an explicit written owner acceptance of it with a manual receipt-count check. It also needs a JForex positive-path check on the owner machine (root equality, approval-file access with Full access disabled).

## 10. Final status matrix and remaining authorization gates

| Area | Status |
|---|---|
| Engineering remediation | **PARTIAL**: 6 FIXED, 1 PARTIALLY FIXED (IQA-04 / NEW-01) |
| Independent QA | **FAIL** |
| Hosted Windows verification | **PASS (smoke scope only)**: run 47515086522, PowerShell 5.1 and 7, refusal paths |
| Owner Windows desktop integration | **NOT VERIFIED** |
| Broker connectivity (XM, Dukascopy) | **NOT VERIFIED** |
| Historical UTC verification | **NOT VERIFIED** |
| Real historical coverage | **NOT VERIFIED** |
| Bounded historical pilot authorization | **NO-GO / NOT AUTHORIZED** |
| Full acquisition authorization | **NOT AUTHORIZED** |
| Provider qualification | **NOT QUALIFIED** |
| Phase 04 authorization | **NOT AUTHORIZED** |

Remaining gates, in order:

1. Remediate NEW-01 and re-audit the delta. NEW-03 to NEW-05 are recommended in the same change.
2. Run the owner desktop preflight and connectivity checks on the pinned SHA.
3. Obtain written owner authorization for one bounded pilot per provider (stage, feed, window, products).
4. Have independent review of the pilot evidence, including UTC mapping and coverage evidence.
5. Obtain a separate Full acquisition authorization.
6. Complete provider qualification.
7. Obtain a Phase 04 decision.

An engineering PASS at any later point would not grant any of these.

No broker, demo or live session was opened. No real historical data was requested, no trading operation was performed, no credential was used, and no approval was issued. The candidate implementation was not modified, nothing was merged, and no provider was qualified.
