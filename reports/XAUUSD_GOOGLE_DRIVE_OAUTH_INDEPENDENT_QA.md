# XAUUSD QuantLab — Google Drive OAuth targeted independent QA

Role: Independent Principal Security Engineer and Cloud Integration QA Auditor. One targeted cycle against an
exact candidate SHA. Evidence is synthetic: mocked OAuth/Drive endpoints, local Linux, and hosted GitHub Windows
and Ubuntu runners. No Google Cloud project, OAuth consent, real credential, Drive request, broker connection,
historical acquisition, paid infrastructure, source deletion, merge or deployment occurred. The engineering
candidate and the canonical master log were not modified. The historical data, low-storage and QuantLab audits
were not repeated; their published evidence is reused where the code path is unchanged.

## 1. Verdict

**Engineering: OAUTH_ENGINEERING_ACCEPTED** (with 2 LOW operational notes, 1 LOW hardening item, 1 INFO item;
none blocks owner configuration and none requires another remediation cycle).

| Gate | Decision | Still needs separate owner consent |
|---|---|---|
| OAUTH_ENGINEERING | **ACCEPTED** | — |
| WINDOWS_OFFLINE_PREFLIGHT | **GO** | Owner runs it on their own machine (no network, no Google). Use a normal, non-elevated PowerShell (IQA-OAUTH-02). |
| OWNER_GOOGLE_CONFIGURATION | **GO** | Yes: creating the Google Cloud project, Desktop client, `drive.file` data access and Personal/Testing mode is an owner decision. |
| REAL_OAUTH_AUTHORIZATION | **GO** | Yes: `authorize` opens the system browser and binds account, client and permission ID. Separate approval after the preflight and Google setup are done. |
| NATIVE_READ_ONLY_DIAGNOSTIC | **GO** | Yes: `inspect`, `refresh` and `reconcile` after authorization. Proven to issue no Drive mutation. |
| SYNTHETIC_TRANSFER | **GO** (engineering) | Yes, twice: `provision --approve CREATE_PRIVATE_ROOT`, then one of `upload --approve WRITE_SYNTHETIC` or `interrupt`/`resume`. Only after native read-only proof succeeds. |

A GO is an engineering recommendation, not execution authorization. Each step stays owner-initiated.

Preserved, unchanged: **NATIVE_VERIFICATION_NOT_EXECUTED**, **BACKUP_NOT_ESTABLISHED**, **HISTORICAL_PILOT_NO_GO**.
Engineering acceptance is not native Google Drive qualification (see §6).

## 2. Provenance

Full output: [`oauth_iqa_evidence/provenance.txt`](oauth_iqa_evidence/provenance.txt).

| Item | Result |
|---|---|
| Candidate `9764fb857adeb21c1c323bf265278d3fae4729ab` | Exists; `codex/phase-02b-google-drive-oauth` head is `383f819`, its child. |
| Baseline `00f5b015f7d9eee7529f46463f2db29b8bf3524a` | Ancestor of candidate. |
| Implementation diff | 12 files, +1497/−4: `oauth_windows.py` (new), `drive_diagnostic.py` (new), `scan_drive_secrets.py` (new), tests, workflow, `.gitignore`, requirements, four reports, and a 17-line hook refactor of `archive.py`. |
| Protected paths vs baseline | Unchanged (master log, `scripts/windows`, `mt5_history_export.py`, HDR2 evidence, `xauusd/`, `tests/`, `configs/`, `data/`). |
| Report head `383f81976d186579d4ab5791500ef9f68e09ef9e` | **Docs-only**: 4 files under `reports/`, 0 non-report paths. The runbook's ACL block (executed by the Windows tests) is byte-identical. No CI run exists for it (`[skip ci]`), which is acceptable because nothing executable changed. |
| Readiness docs `b2ed86ee857ec06d75381639fb314e9387e14037` | On `docs/xauusd-google-drive-oauth-readiness`; four reports, docs only. |
| Hosted run `47787394217` | `push`, `head_sha` = candidate, conclusion success, **7/7 jobs success** (Ubuntu core, Windows core, crash-before, crash-after, lost-response, timeout, local-durable-writes). Each job's pin step printed `SECRET_SCAN_OK`. |
| Windows DPAPI tests | Windows core job runs `pytest -q -rs scripts/low_storage/test_drive_diagnostic.py`: **28 passed**, zero `SKIPPED` lines. Ubuntu runs the same file: 23 passed, 5 skipped, each skip naming `Windows current-user DPAPI and NTFS required` at lines 390/412/420/436/449. 28 = 23 + 5, so the five native tests **executed** on Windows. |
| Dependency versions | Local IQA venv resolves the same OAuth stack as hosted: `google-auth-oauthlib 1.2.2`, `google-auth 2.63.3`, `oauthlib 4.0.1`, `requests-oauthlib 2.0.0`, `requests 2.34.2`. |

## 3. Independent tests

`scripts/oauth_iqa/` on this branch. It uses its own OAuth/Drive endpoint (`IQAEndpoint`), its own state store
with crash injection, and only the previously audited `MockDrive` protocol core. It does not reuse the engineering
`Endpoint` or `MemoryStore`. Run from a checkout of the candidate:

```bash
OAUTH_IQA_CANDIDATE=<checkout of 9764fb8> python -m pytest -q -rs <QA checkout>/scripts/oauth_iqa
```

| Module | Covers |
|---|---|
| `test_oauth_protocol.py` | Authorization URL (S256 challenge = SHA-256(verifier), verifier/secret absent from URL, exact scope, `include_granted_scopes=false`, `prompt=consent select_account`), fresh state/verifier per attempt, wrong/near-miss state, foreign `error` callback, replay after success, DNS-rebinding Host variants, malformed targets, loopback-only bind, trickle flood vs absolute deadline, cancellation, code-exchange payload, client-config tampering, transport redirect refusal on a live socket, Drive host pinning, resumable-session URL pinning, exact scope on grant and refresh, token type, revoked refresh, concurrent refresh (48 callers, 1 exchange, 1 persist), persist-before-expose, transient failures, no browser on any non-interactive command, TTY gate. |
| `test_binding_and_boundaries.py` | Wrong email / permission ID on every bound command, changed client on every command before any network call, 10 folder-identity faults × 9 permission faults × 6 commands, post-publish sharing/ownership change, shared pending folder, no rebinding, full-byte coverage on reauthorization, grant retention on integrity failure, read-only mutation matrix across 4 lifecycle phases, every grant/command mismatch, CLI parsing, command surface, no acquisition/deletion path, cloud and local reserve boundaries. |
| `test_recovery_and_leakage.py` | Interrupt → access expiry → refresh revocation → reauthorize → resume on the same session and IDs; 401 mid-chunk; crash before/after **every** state save of an upload (15 points × 2) and before/after the first four occurrences of each remote mutation type; foreign duplicates; tail-byte corruption with and without Drive checksum; plan tampering; local fixture tampering; backup non-promotion; plaintext artifacts; CLI redaction for 9 exception types; non-Windows plaintext-fallback refusal. |
| `test_windows_native.py` | Windows only: DPAPI blob scope flag (calibrated against a machine-scope blob), 7 corrupted-blob shapes, runbook ACL, 4 ACL deviations × 4 protected paths, inheritance, symlink/hard link/junction (root and parent)/UNC, marker–state coexistence, torn `.part` files, failed replacement, first-save failure, elevated default owner, cross-process lock with kill, protected end-to-end interrupt → revoke → reauthorize → resume. |

### Results

Hosted evidence: [`hosted_iqa_run.txt`](oauth_iqa_evidence/hosted_iqa_run.txt). The first hosted run (`9a3858f`) had one Windows failure caused by the test itself: the end-to-end scan treated `client.oauth.json`, which holds the Desktop client secret by design, as a leak. It was fixed in `622c878`, and the rerun is the evidence used here.

| Run | Result |
|---|---|
| Local Linux, Python 3.12.3, IQA suite | **380 passed, 3 xfailed (strict, findings 03/04), 1 module skipped (Windows-only)** — [`linux_iqa_suite.txt`](oauth_iqa_evidence/linux_iqa_suite.txt) |
| Local Linux, inherited | Engineering OAuth 23 passed + 5 Windows skips; `test_low_storage.py` 11 passed; `scripts/low_storage_iqa -k "not sweep"` 136 passed; LS-IQA re-verification suite (`f24063c`) against the candidate (`-k "not java"`): **41 passed**; remote fault sweeps crash, crash-after, lose and timeout: 4 passed — [`linux_inherited_regression.txt`](oauth_iqa_evidence/linux_inherited_regression.txt) |
| Hosted Ubuntu, run [47811664287](https://github.com/2013tib-droid/Xauusd/actions/runs/47811664287) job 146603358918 | Candidate pin printed `CANDIDATE_PIN_OK 9764fb8…`. IQA suite **380 passed, 3 xfailed, Windows module skipped**; engineering OAuth 23 passed + 5 Windows skips; low-storage delta 56 passed. |
| Hosted Windows, same run, job 146603358481 | IQA suite **417 passed, 3 xfailed, 1 skipped** (the Linux-only fallback probe). All **37 Windows-native tests executed**, none skipped. Engineering OAuth **28 passed, 0 skipped** (re-confirms the five native tests). |

Linux results establish protocol, binding, boundary and recovery logic. Only the hosted Windows rows establish
DPAPI, NTFS ACL, link and lock behavior, and only for a hosted runner, not the owner's machine.

## 4. Findings

| ID | Severity | Blocks owner configuration | Title |
|---|---|---|---|
| IQA-OAUTH-01 | LOW | No | Transient token-endpoint failure is reported as an authorization refusal |
| IQA-OAUTH-02 | LOW | No (runbook instruction) | A failed first save leaves the installation permanently refused; elevated shells trigger it |
| IQA-OAUTH-03 | LOW | No | Callback listener enables address reuse |
| IQA-OAUTH-04 | INFO | No | Write-mode guard does not restrict PATCH/DELETE |

No CRITICAL, HIGH or MEDIUM finding.

### IQA-OAUTH-01 — LOW — transient token failure reported as authorization refusal

- **Test:** `test_oauth_protocol.py::test_transient_token_endpoint_failure_is_fail_closed[connection|timeout|503]`.
- **Where:** `oauth_windows.exchange_token` maps every non-`invalid_grant` failure, including `ConnectionError`,
  timeouts and HTTP 5xx, to `AuthorizationExpired`; `drive_diagnostic.main` prints
  `AUTHORIZATION_REQUIRED_OR_REFUSED`, and the runbook table points that code at reauthorization.
- **Impact:** Operational only. State is preserved byte-for-byte, no browser opens, and a retry succeeds. The owner
  may run a needless `reauthorize`. That command is itself safe (same client, account pin, full readback).
- **Minimal remediation:** One runbook sentence: on `AUTHORIZATION_REQUIRED_OR_REFUSED`, check the network and run
  `refresh` once more before reauthorizing. A distinct exit code is optional.

### IQA-OAUTH-02 — LOW — failed first save leaves a permanent refusal

- **Tests:** `test_windows_native.py::test_first_save_failure_leaves_installation_unusable`,
  `::test_elevated_default_owner_fails_closed`.
- **Where:** `WindowsStore.save` writes `installation.locked` before `state.dpapi`. If the state write or its ACL check
  fails, the marker stays, and `WindowsStore.load` then refuses with "Original protected state is missing". One
  realistic trigger is a process whose default owner for new files is the Administrators group, which is how Windows
  can be configured for elevated administrator shells. The hosted runner's default owner was already the user, so
  the test sets the Administrators owner explicitly. The directory (created with an explicit `SetOwner`) still
  passes, so `preflight` succeeds, and the first `authorize` would fail only after browser consent. Both tests passed
  on hosted Windows, so the behavior is confirmed.
- **Impact:** Fail-closed. No secret is exposed, no remote state exists yet, and nothing is rebound. The owner gets a
  persistent `CREDENTIAL_PROTECTION_REFUSED` with no documented recovery for a brand-new installation.
- **Minimal remediation:** Runbook: run every command from a normal, non-elevated PowerShell. If a first
  `authorize` fails, stop and escalate rather than editing files. Optional code change: write the marker after the
  state, or have `preflight` probe ownership of a new file.

### IQA-OAUTH-03 — LOW — callback listener enables address reuse

- **Test:** `test_oauth_protocol.py::test_callback_listener_does_not_enable_address_reuse` (strict xfail; the
  socket reports `SO_REUSEADDR=1`).
- **Where:** `oauth_windows.browser_grant`, `class Listener(HTTPServer)` inherits `allow_reuse_address = 1`.
- **Impact:** On Windows, address reuse can let another local process bind the same ephemeral port and receive the
  callback. The intercepted code is useless without the in-memory PKCE verifier, and a forged callback lacks the
  state, so the impact is denial of that authorization attempt. This is inside the documented boundary that a
  hostile local process can disrupt the listener.
- **Minimal remediation:** `allow_reuse_address = False` on `Listener` (optionally `SO_EXCLUSIVEADDRUSE` on Windows).
  Can ride with any future change; not required before setup.

### IQA-OAUTH-04 — INFO — write-mode guard does not restrict PATCH/DELETE

- **Test:** `test_binding_and_boundaries.py::test_write_mode_refuses_patch_and_delete[PATCH|DELETE]` (strict xfail),
  with `::test_full_flows_never_issue_patch_delete_or_permission_writes` proving no flow issues them.
- **Where:** `BoundDrive.request` restricts POST to two endpoints and PUT to session URLs, but lets other methods
  through in write mode.
- **Impact:** None today: no code path issues PATCH or DELETE, the base `Drive` has no such method, and
  `Archive.delete_source` raises. Defense in depth only.
- **Minimal remediation:** Refuse any method other than GET, POST and PUT in `BoundDrive.request`.

### Verified properties (no finding)

- **OAuth.** S256 always, verifier ≥ 43 chars, never in the URL, fresh per attempt; state compared in constant time
  and fresh per attempt; wrong state, foreign `error` and wrong Host get 400 and do not end the wait; replay after
  success hits a closed socket; listener refuses non-loopback addresses; a 6-connection trickle flood cannot extend
  the absolute deadline beyond ~2 s; token exchange goes only to the pinned `oauth2.googleapis.com/token` with
  verifier and redirect URI, no Authorization header; the client file cannot redirect auth or token endpoints;
  urllib redirects are refused on a live socket and the redirect target never receives the request; Drive bearer
  tokens are released only to `https://www.googleapis.com`, and session PUTs only to
  `/upload/drive/v3/files?upload_id=…`; initial grants require exactly `drive.file` (10 variants refused), refresh
  may omit scope only after an exact saved grant, a changed refresh scope is refused; revoked refresh preserves
  state and never opens a browser; concurrent refresh serializes; a token is not used before it is durably saved;
  a refresh that fails account/folder validation is not installed.
- **Windows credentials (Linux-provable part).** No plaintext fallback exists: `WindowsStore` refuses off Windows,
  `main` uses only `WindowsStore`, and on Linux every command prints `CREDENTIAL_PROTECTION_REFUSED` and writes
  nothing. CLI output is a single uppercase code for all 9 exception types tried, including ones carrying tokens,
  session URLs and paths. Session URLs and refresh tokens exist only in the encrypted state; no other file holds them.
- **Binding.** Email (case-insensitive) plus pinned permission ID, client ID, folder ID, My Drive parent,
  `ownedByMe`, not shared, not a shared drive, sole owner, single owner permission, no pagination. Every command
  enforces them, including `refresh` (validated before install). A changed client is refused before any network
  call. `authorize` on an existing installation and a second `provision` are refused before browser or mutation.
  Reauthorization reads every byte of every pinned object and keeps the previous grant on corruption, absence or
  size change.
- **Boundaries.** `preflight`, `inspect`, `reconcile`, `refresh`, `reauthorize` issued zero Drive mutations in
  new, provisioned, interrupted and published states. Each write command accepts only its own grant token. The
  CLI exposes exactly ten commands, accepts no paths, and the diagnostic archive ignores any supplied partition or
  roots. Neither module imports acquisition code or calls a delete primitive.
- **Recovery.** All crash points converge to exactly the planned objects plus the reservation, no duplicate keys,
  and the original folder, reservation and plan IDs. A 401 mid-chunk resumes on the same session without re-sending
  the confirmed chunk. Foreign duplicates and plan tampering are refused. A single flipped tail byte is caught by
  full SHA-256 readback even when Drive omits its checksum. Cloud reserve is exact at 50 GB + 26 MiB and is
  rechecked before each transfer; local reserve is exact at 20 GB and precedes state and network access. The
  catalog always records `BACKUP_NOT_ESTABLISHED` with eviction disabled; OAuth success cannot promote it.

## 5. Regression scope

Only the OAuth delta and the `archive.py` hook refactor were regressed. The refactor routes journal load/save and
reservation creation through overridable methods with identical default behavior. The adopted low-storage IQA suite
(136), the implementer low-storage suite (11) and the LS-IQA re-verification suite pass against the candidate
locally, and the hosted engineering run already covered the five fault sweeps. Trading strategy, realtime collector,
HDR2 and QuantLab audits were not rerun: their paths are byte-identical to the baseline.

## 6. Engineering acceptance vs native qualification

Accepted here: protocol logic, binding and boundary rules, recovery and redaction, and hosted-runner Windows
mechanisms. Not established, and still native gates: Google behavior under `drive.file` (My Drive root metadata,
`about.user`, generated-ID folder creation, permission listing, session URL host/form, status probes, post-refresh
and post-reauthorization visibility), refresh across a real process restart, Testing-mode 7-day refresh expiry,
DPAPI and ACLs on the owner's actual non-elevated account and volume, true process interruption, and independent
restore. **NATIVE_VERIFICATION_NOT_EXECUTED**, **BACKUP_NOT_ESTABLISHED**, **HISTORICAL_PILOT_NO_GO** stand.

## 7. Proposed canonical master-log update (not applied)

Propose event **1.17**, dated 7 December 2026, after the engineering-proposed 1.16 (or as 1.16 if that was not
recorded):

> Targeted independent OAuth QA of candidate `9764fb857adeb21c1c323bf265278d3fae4729ab` on
> `claude/xauusd-oauth-independent-qa-1i5983` (tests `622c8780d93464fb6df7a3abafcf25f9351cb825`, hosted run 47811664287; report commit = branch head). Provenance verified: baseline ancestry,
> docs-only report head `383f819`, hosted run 47787394217 7/7 with five native Windows DPAPI tests executed.
> Independent adversarial suite passed on Linux and hosted Ubuntu/Windows. Findings: 0 critical/high/medium, 3 LOW
> (01 transient token error wording, 02 first-save failure/elevated shell, 03 listener address reuse), 1 INFO (04).
> **OAUTH_ENGINEERING_ACCEPTED**; WINDOWS_OFFLINE_PREFLIGHT, OWNER_GOOGLE_CONFIGURATION, REAL_OAUTH_AUTHORIZATION,
> NATIVE_READ_ONLY_DIAGNOSTIC and SYNTHETIC_TRANSFER **GO** as recommendations, each requiring separate owner
> consent. NATIVE_VERIFICATION_NOT_EXECUTED, BACKUP_NOT_ESTABLISHED and HISTORICAL_PILOT_NO_GO retained. No merge,
> deployment, acquisition or backup qualification authorized.

Phase 02B row: change "independent OAuth review requested" to "independent OAuth review accepted; owner preflight
and Google configuration may start". Add this report to references. Keep Windows/account/quota, native Drive,
independent restore, provider rights, calendar and pilot blockers.

## 8. Minimal next owner action

On the owner's Windows PC, from a **normal (non-administrator) PowerShell 7**, follow runbook §1 at candidate
`9764fb857adeb21c1c323bf265278d3fae4729ab` up to `preflight` and expect `OFFLINE_PREFLIGHT_OK`. Then, as a separate
decision, do the Google configuration in runbook §2. If `authorize` or any command later prints
`AUTHORIZATION_REQUIRED_OR_REFUSED`, run `refresh` once more before considering `reauthorize`.
