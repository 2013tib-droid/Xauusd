# XAUUSD QuantLab — Consolidated independent QA and release readiness

Date: 7 December 2026 · Auditor: Claude (independent; implemented none of the audited code) · Canonical log input: v1.15 at `0515bd5d52366452fd3c7a2b7616e387e828df86` · Output: log v1.16

Closure-oriented, targeted delta audit. Only changes made after the latest recorded audit were examined, plus the
remediation claims that still lacked independent verification. Closed HDR2, 03BC and 05A audits were not repeated.
Evidence types are kept apart throughout: **local** (Linux container, Python 3.13, CI dependency pins),
**hosted** (GitHub Actions, verified through the REST API against exact `head_sha` and job logs), and **native**
(the owner's Windows/MT5 machine; none available to this audit). Skipped tests are never counted as passed.

## 1. Bottom line

| Question | Answer |
|---|---|
| Is the engineering ready? | Mostly. One MEDIUM research defect (CR-IQA-01) still blocks historical validation. Everything else is synthetic PASS WITH LIMITATIONS. |
| Can historical validation start? | **No.** CR-IQA-01 is open, and no qualified data or calendar exists yet. |
| What is the real critical path? | Owner-side work: Google OAuth configuration, a native historical pilot and provider rights. Engineering is no longer the main bottleneck. |
| Is the USD 100 risk research feasible as written? | Only partly. With a 0.01 minimum lot, 0.5% and 1% risk admit stops of at most $0.20 and $0.70 per ounce, so those scenarios will mostly skip trades (RQ-01). |
| Is any strategy profitable? | **NOT VERIFIED.** No qualified historical data has been tested. |

## 2. Source-of-truth reconciliation

| Item | Master log v1.15 says | Repository evidence | Disposition |
|---|---|---|---|
| Google Drive OAuth | "If OAuth implementation remains unavailable" (not recorded) | New candidate `81fde6f` (+3 docs commits to `30ef676`), hosted run 47767079695, 7/7 jobs green; readiness docs `b2ed86e` | **New candidate, audited here (§4).** |
| LS-IQA-01–05 acceptance | "independent acceptance pending" | Claude QA `claude/ls-iqa-01-05-implementation-rd6hq5` @ `f24063c` already published, **not in the log** | Reproduced and accepted (§5). Recorded in v1.16. |
| DQA-R-01 / RT-DQA-01 | "independent closure pending" | No independent audit existed | Audited here (§6, §7). |
| Main protection | "open" | API: `protected:false`, 404 on protection, rulesets `[]` | Confirmed unchanged. |
| PR #11 | merge commit `549054f` with v1.12 first parent | Unchanged; main advanced 3 **log-only** commits | Hosted evidence still materially valid (§8). |
| Master log copy on implementation branches | not recorded | `00f5b01` and `81fde6f` carry a divergent "v1.15" log (6+/18− vs canonical) | New governance finding GOV-IQA-01. |
| Draft PR #13 | "Main adoption pending" | Its workflow is byte-identical to bootstrap `b1d5288`. Merging it now would revert the master log by 212 lines and `web/progres.html`. | Superseded. Close it (GOV-IQA-02). |
| Progress dashboard | expected to track the log | `web/progres.html` on main still says "log v1.4" | Updated to v1.16 on this branch (§12). |

Exact pins: `reports/xauusd_consolidated_release_iqa/evidence/pins.txt`.

## 3. Findings register (this cycle)

| ID | Severity | Candidate SHA | Previous status | Current status | Blocks |
|---|---|---|---|---|---|
| **CR-IQA-01** DQA-R-01 sibling: two consecutive non-timely opens skip a later complete-bar stop breach | **MEDIUM** | `829528b`, `1c50ef6` | DQA-R-01 fix published, closure pending | **FAIL**: original 5 vectors fixed, sibling path reproduces +USD 22.40 vs ≥ −24.00 | Historical strategy validation (Phase 04) |
| **RQ-01** USD 100 + 0.01 min lot makes 0.5–2% scenarios largely untradeable | **HIGH (research design, not code)** | engine `size_position` on main | not recorded | **OPEN**: needs preregistered handling before research | Meaningful small-capital research |
| **GOV-IQA-01** implementation branches carry a divergent master log; OAuth workflow "protects" the divergent copy | MEDIUM | `00f5b01`, `81fde6f` | LS reverify observation O3 | **OPEN** | Merge of low-storage/OAuth branches |
| **GOV-IQA-02** draft PR #13 stale; merge would revert the log and dashboard | LOW | `a71b92e` | "main adoption pending" | **OPEN**: close as superseded by `b1d5288` | Merge hygiene |
| OA-IQA-01 implementer OAuth suite kills only 12/24 guard mutants | LOW | `81fde6f` | new | **OPEN**: adopt independent probes | Native OAuth use (recommended before) |
| OA-IQA-02 transient token-endpoint failure is reported as `AUTHORIZATION_REQUIRED_OR_REFUSED` | INFO | `81fde6f` | new | Accepted (fail-closed, pins kept) | none |
| OA-IQA-03 crash between marker write and first state write leaves the installation permanently refused | INFO | `81fde6f` | new | Accepted (fail-closed; code review only) | none |
| OA-IQA-04 DPAPI without application entropy: any same-user process can decrypt | INFO | `81fde6f` | new | Accepted (documented trust boundary) | none |
| RT-DQA-01 whole-file rollback | LOW | `81d6d7c`, `1c50ef6` | fix published, closure pending | **CLOSED (synthetic)**; native trust provider is a deployment gate | Native realtime only |
| LS-IQA-01 backup independence | MEDIUM | `00f5b01` | remediation published | **PARTIAL** (accepted from `f24063c`, reproduced) | Independent backup |
| LS-IQA-02/03/04/05 | LOW | `00f5b01` | remediation published | **CLOSED** (accepted from `f24063c`, reproduced) | none |
| DC-IQA-01 collector recovery deadline misses | MEDIUM | `a417d0c` | open pending Windows/MT5 | **BLOCKED**: no new candidate or native evidence | Live diagnostic collection |
| CAL-IQA-R-01 / F-02 no main protection or required checks | MEDIUM | main `0515bd5` | open | **OPEN**: owner action | Any merge into main |
| 03BC-06 duplicated sizing knife-edge | LOW | — | partial/deferred | unchanged | none now |

There are no new HIGH engineering defects. RQ-01 is rated HIGH because it decides whether the owner's research
directive can produce results, not because the code is wrong. The code skips undersized trades, which is the
conservative choice.

## 4. Phase 02B — Google Drive OAuth candidate

**Candidate** `81fde6ff7127bb13fc64e1e1db4a994ae5b09e01`, branch head `30ef676` (three docs-only `[skip ci]` commits;
diff confirmed reports-only). Parent: LS remediation `00f5b01`. Code delta: `oauth_windows.py` (312 lines),
`drive_diagnostic.py` (334), three behaviour-preserving `Archive` hooks, secret scanner, workflow and runbook.

**Verdict: engineering PASS WITH LIMITATIONS (synthetic + hosted Windows). Native: NOT VERIFIED.**

Reproduced:
- Pin, ancestry, `diff --check`, secret scan and protected-path gate pass locally.
- Implementer suite: local 22 passed / 5 Windows-only skips. Hosted Windows: **27 passed, 0 skipped**, so the
  five DPAPI/NTFS tests ran on a hosted Windows runner. Hosted Ubuntu: 22 + 5 skipped, 135, Java probe, 136. All five
  sweep jobs green.
- The LS re-verification suite (44 tests) passes on `81fde6f`, so the Archive refactor does not regress LS remediation.

Code review — properties confirmed:
- PKCE S256 with a 64-byte verifier, a random 32-byte state checked with `hmac.compare_digest`, and an explicit
  `drive.file` scope. `access_type=offline`, `prompt=consent select_account`, `include_granted_scopes=false`.
- The callback binds only to `127.0.0.1` on an ephemeral port. It checks the Host header exactly, rejects
  absolute-form targets, and checks state **before** honouring `error=`.
- The token endpoint and auth URI are pinned. Bearer tokens go only to `https://www.googleapis.com`. Redirects are
  disabled. The resumable-session PUT path and query keys are allow-listed.
- An initial grant must state the exact scope and carry a refresh token. A refresh may omit the scope only if an
  exact grant was saved earlier. Refresh is serialized and persisted before it is used. Invalid grants keep the
  previous state.
- The installation pins the email, Drive `permissionId`, client ID, folder and parent. Mutations re-verify account,
  folder privacy and owner-only permissions. Read-only commands cannot call `generateIds`, POST or PUT. Every write
  command needs its own literal grant.

Independent adversarial probes: `scripts/consolidated_release_iqa/test_oauth_iqa.py`, **25 passed**. They cover:
- unauthenticated local `error=access_denied` cannot cancel the flow;
- wrong Host and absolute-form targets are refused;
- 11 malformed initial grants (missing scope or refresh token, `mac` token type, boolean, string, zero or
  over-limit `expires_in`, non-ASCII or spaced token, wider scope);
- refresh scope inheritance and rotation;
- a network failure during refresh keeps the saved grant;
- client endpoint pinning still accepts Google's real Desktop JSON keys;
- `reauthorize` issues no mutation and keeps every pin;
- each write command needs its own grant;
- four forged session URLs, where the token never leaves `www.googleapis.com` and never goes over plain HTTP;
- a 401 on folder creation invalidates the token, and the next run refreshes and keeps the same folder ID;
- a moved folder parent is refused;
- concurrent refresh against a slow endpoint calls the endpoint once;
- no token text appears in exception chains.

Mutation testing (`mutate_oauth.py`, 24 guard mutants, unmutated control exit 0 for both suites):

| | Killed |
|---|---|
| Implementer suite | 12/24 |
| Independent probes | 18/24 |
| Union | **22/24** |

The two survivors are masked, and both were demonstrated to be caught by another guard. M14 (per-request account
check removed) is caught because `run()` re-checks the account at command entry. M22 (reconciliation duplicate
check removed) is caught by the audited Archive duplicate refusal. Evidence: `evidence/oauth_mutation.json`.

Not verified: native Windows 11 owner machine; real Google responses for `files.get('root')` under `drive.file`,
`generateIds` folder creation, ACL field visibility, resumed-session URL form, refresh across process restart, and
Testing-mode 7-day refresh expiry; independent restore.

**Decision:** No further engineering cycle is required before the owner starts Google configuration. OA-IQA-01
(adopt the probes) is recommended but does not block it. **Close OAuth engineering. Next evidence is native and owner-produced.**

## 5. Phase 02B — LS-IQA-01–05 (prior independent re-verification accepted)

The unrecorded Claude QA at `f24063c` (report `XAUUSD_LOW_STORAGE_TARGETED_REVERIFICATION.md`) was read and
spot-reproduced. It is not repeated. Its suite gives 44/44 on both `00f5b01` and `81fde6f`, and both residual
reproductions still hold.
- **LS-IQA-02, 03, 04, 05: CLOSED** (synthetic/Linux).
- **LS-IQA-01: PARTIAL.** A same-account copy is accepted when the account is pinned under another identifier form.
  The HMAC key is held by the publisher. Receipts have no freshness binding. Independent backup stays **NOT
  ESTABLISHED** until native gate N6 is met.
- New operating rule from LS-IQA-03: never lose the reservation pin, and never re-provision a used folder.

## 6. Phase 03B/03C — DQA-R-01 stop execution

**Candidate** research `829528b`; identical `replay.py`/`execution.py` blobs in integrated `1c50ef6`.

Reproduced claims:
- Full research suite: 550 passed / 3 inherited INT xfails.
- Independent suite: 41 passed / 5 skipped locally (dense tests need `--dense`; they are not counted as passed
  here). Hosted research-delta job: 46 passed including dense.
- Hosted: 18/18 research mutation jobs green.
- The five original DQA-R-01 vectors pass with ordinary marker handling.

**CR-IQA-01 (MEDIUM, FAIL).** The fix keys stop evaluation on a single non-timely bar. When a bar's opening quote is
missing or late and that bar does **not** touch the stop, coverage is deliberately not advanced. If the **next**
bar's opening quote is also missing or late, that bar is skipped entirely (`covered_until != bar.opens_at`), even
when its complete, valid range breaches the stop.

Probe example: bid low 1990.0 against SL 1997.2. The position is then closed by `DATA_GAP` at the next timely open
at 2003.0. Result: **+USD 22.40 booked where the model must book ≥ −USD 24.00** (planned loss). This is exactly the
original DQA-R-01 signature.

Reproduced on both pins:
- 03B: 4/4 combinations (none/none, late/late, late/none, none/late).
- 03C M1: 2/2 combinations.

Probe: `scripts/consolidated_release_iqa/test_dqa_r01_consecutive.py` (expected to FAIL until fixed). Evidence:
`evidence/dqa_r01_consecutive.txt`.

Consecutive missing boundary quotes are common in real historical data with gaps; the Sepaul dataset alone has
1,608 gaps. The defect biases results optimistically, so it blocks Phase 04.

Remediation is given in `XAUUSD_CODEX_REMEDIATION_INSTRUCTIONS.md` (C1).

## 7. Phase 05A — RT-DQA-01 trusted watermark

**Candidate** realtime `81d6d7c`; identical blobs in `1c50ef6`.

Reproduced:
- Local: 324 passed (v2, timing, writer integration, handoff) and 49 writer/API passed.
- Hosted: 324 / 292 archived / 49 passed; 21/21 realtime mutation jobs green.

Design review:
- The anchor binds writer mode and epoch, checkpoint, journal tail (id, key, fingerprint, payload) and the release
  receipt.
- Every `advance` is preceded by a `verify` in the same SQLite transaction.
- A CAS that succeeds before a lost commit leaves the anchor ahead, so reopen refuses. An uncertain update fences
  the session.
- Close rotates the epoch, so the pre-release anchor cannot be reused.

New probes (`test_rt_dqa01_provider.py`, 3/3 on both pins):
- an observed journal refuses to open with **no** provider;
- a freshly provisioned GENESIS anchor cannot adopt a non-empty journal;
- an anchor advanced by another copy of the stream is refused.

**Verdict: RT-DQA-01 CLOSED (synthetic).** Still open for native use:
- a trusted provider in a separate trust domain;
- writer liveness;
- incremental recovery (currently capped at 50,000 events and 20 s);
- the native collector bridge;
- native clock.

## 8. Governance, CI provenance and PR readiness

- **Main protection:** none, and zero rulesets (API, today). Owner action O-G1.
- **PR #11** (`6ac0653`). A local trial merge into current main `0515bd5` is clean. Its tree differs from the
  hosted-tested merge ref `549054f` **only** in `XAUUSD_MASTER_PROJECT_LOG.md`, so the hosted checks are
  materially valid. The pinned `check_pr.py` verifies provenance against the current base.
  **Engineering status: READY FOR OWNER MERGE DECISION.** It is not approved by this QA.
- **Bootstrap `b1d5288`** (workflow-only: PR-time INT-CAL provenance plus dependency/build fix in `pages.yml`).
  Trial merge is clean. On a simulated unrelated PR the checker returns "inapplicable" with exit 0, so it is safe
  to require. **Hosted: NOT VERIFIED**, because it has never run on a PR.
- **PR #13** is superseded (GOV-IQA-02). **PR #14** was a verification-only draft against the RC branch; it can be
  closed once the bootstrap is merged.
- Merging to main triggers the Pages deployment. That is intended for dashboard updates. Keep implementation merges
  separate from dashboard-only merges.

## 9. Phase 05C — live collector

No new candidate since `a417d0c`. DC-IQA-01 stays **OPEN/BLOCKED** on target-host Windows/MT5 timing evidence. The
150 ms deadline and fail-closed session stop must be kept. R51-IQA-01/02/03 remain closed. Storage ~1.1 GiB/day in
tested conditions is a sizing input for the pilot, not a defect. No audit cycle is warranted until native evidence
exists.

## 10. Quantitative research readiness (owner directive, USD 100)

What the framework preserves:
- The directive is frozen in the research protocol.
- The engine models `min_lot`, `lot_step`, `spread`, `slippage`, `leverage` and `stop_out_pct`.
- Sizing goes through one function, `engine.size_position`.
- Undersized trades are **skipped** by default rather than forced to the minimum lot.

What is absent, as expected while gated: Monte Carlo, risk of ruin, losing-streak distribution and P(−50%). These
are to be preregistered, not implemented before data exists.

**RQ-01 (computed with `engine.size_position`, contract 100 oz, costs $0.30/oz; `evidence/min_lot_feasibility.txt`):**

| Risk per trade | Budget at USD 100 | Largest stop tradable at 0.01 lot |
|---|---|---|
| 0.5% | $0.50 | $0.20 |
| 1% | $1.00 | $0.70 |
| 2% | $2.00 | $1.70 |
| 3% | $3.00 | $2.70 |
| 5% | $5.00 | $4.70 |
| 7% | $7.00 | $6.70 |

Any setup with a stop wider than these limits is skipped. In practice the low-risk scenarios will produce few or no
trades at USD 100, and the scenarios that admit ordinary M15 stops are the 5–7% research-only ones. This is the
TRADING_PLAN §3.2 fact, now quantified for USD 100.

It must be reported, not hidden. It must not be "fixed" by switching to the `min` policy, which silently raises real
risk above the stated percentage.

Required preregistration items (Codex C4):
- skip policy fixed to `skip`;
- skip rate and effective realized risk reported per scenario;
- stop-distance distribution measured on qualified data first;
- whether the broker offers a smaller contract or a cent account, as an owner question (O-R1). Do not assume it does.

## 11. Phase-by-phase GO/NO-GO

| Gate | Verdict | Basis |
|---|---|---|
| Engineering readiness | **PASS WITH LIMITATIONS (synthetic)**; merge NO-GO | CR-IQA-01 open; governance (protection, GOV-IQA-01/02) |
| Historical data acquisition | **NO-GO** (owner prep may start) | Provider rights/access unverified; native OAuth not run; no pilot authorization. Owner may begin Google configuration and read-only OAuth steps. |
| Historical data qualification | **BLOCKED** | No acquired data |
| Independent backup | **NOT ESTABLISHED / BLOCKED** | LS-IQA-01 PARTIAL; N6 native gate |
| Live diagnostic collection | **NO-GO** | DC-IQA-01 native evidence; written pilot authorization |
| Historical strategy validation (Phase 04) | **NO-GO** | CR-IQA-01; qualified data and calendar; explicit authorization |
| Small-capital risk research | **NO-GO** | Requires Phase 04 output; RQ-01 preregistration |
| Paper trading | **NO-GO** | Requires validated strategy |
| Actionable live trading | **NO-GO** | TRADING_PLAN §8 sequence not started |

## 12. Dashboard

The `web/progres.html` source on this QA branch now reflects log v1.16. It is **deployment pending**: Pages
deploys only from `main`, and this QA does not merge into main. The owner publishes it by merging this
documentation-only branch (or cherry-picking the two documentation files) once satisfied. The live page at
https://2013tib-droid.github.io/Xauusd/progres.html still shows v1.4 until then.

## 13. Closure summary

**Finished (no further audit needed absent new code):**
- HDR2 R3.
- LS-IQA-02–05.
- RT-DQA-01 (synthetic).
- R51-IQA-01/02/03.
- OAuth engineering.
- INT-CAL provenance logic.
- 03BC items other than CR-IQA-01 and 03BC-06.

**Remaining blocked:**
- CR-IQA-01 (Codex).
- Native OAuth, provider rights and historical pilot (owner).
- Independent backup N6 (owner).
- DC-IQA-01 native timing (owner).
- Main protection and merges (owner).
- Calendar/news qualification (Codex + owner).
- RQ-01 preregistration (Codex + owner).

**Is another independent audit necessary?** Yes, but only two narrow ones:
1. A **targeted CR-IQA-01 re-verification** after the fix: run the six probes plus mutation on the changed lines.
   This is one short cycle.
2. **Review of native evidence** when the owner produces it (OAuth native run, historical pilot qualification,
   DC-IQA-01 timing).

No broad or repeated audits are justified.

**Shortest evidence-based path to the first credible historical backtest:**
1. Codex fixes CR-IQA-01, adopts the probes, and restores the canonical log on implementation branches (§C1–C3).
2. Claude runs the targeted CR-IQA-01 re-verification.
3. In parallel, the owner configures Google OAuth and runs the read-only, provisioning and synthetic transfer steps.
   The owner confirms data rights/access for XM MT5 (practical first probe) or Dukascopy.
4. With written authorization, the owner runs a **bounded** historical pilot window (for example, one month) through
   HDR2 bounded mode.
5. Independent qualification of the pilot: UTC, gaps, paired bid/ask, depth and calendar.
6. Full acquisition, Jan 2020–Nov 2026.
7. Explicit Phase 04 authorization, then the preregistered walk-forward with DSR/PBO.

Holdout is confirmatory only. Forward demo is the deciding out-of-sample test.

Profitability, a >60% win rate and positive expectancy remain **NOT VERIFIED** until step 7 completes.

## 14. Deliverables

- `reports/XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md`
- `reports/XAUUSD_CODEX_REMEDIATION_INSTRUCTIONS.md`
- `reports/XAUUSD_OWNER_ACTIONS_RELEASE_READINESS.md` (Bahasa Indonesia)
- Evidence: `reports/xauusd_consolidated_release_iqa/evidence/`
- Probes: `scripts/consolidated_release_iqa/`
- Log v1.16 and `web/progres.html`

No implementation change, merge, settings change, OAuth use, broker connection, acquisition, pilot or trading was
performed or authorized by this audit.
