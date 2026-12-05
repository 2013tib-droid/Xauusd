# Phase 02B-HDR2-WINPREP — Independent remediation audit

**Overall verdict: BLOCKED — no remediation candidate exists.**

Audit date: 2026-12-05 (UTC). Scope stopped at candidate resolution, as the brief instructs. The previous full audit was not repeated.

## 1. Candidate resolution

| Reference | SHA | Remote ref (at audit time) |
|---|---|---|
| HDR2-R1 implementation | `435023090abda275938d0d1e59dbe5491943dcb4` | `codex/phase-02b-hdr2-r1` (tip) |
| Previous WINPREP candidate | `726a239400f540392a91b4b5b07ccae6987df2db` | `codex/phase-02b-hdr2-r1-winprep` (tip, 2026-12-04 14:22 UTC) |
| Previous independent audit | `27e7fe5988bdbcf57b51ea343002a607ca6132f1` | `codex/phase-02b-hdr2-r1-winprep-iqa` (tip, 2026-12-04 14:45 UTC) |
| Expected remediation branch | — | `codex/phase-02b-hdr2-r1-winprep-r1` **does not exist** |

How this was checked:

- `git ls-remote origin` and `GET /repos/2013tib-droid/Xauusd/branches` (100 per page): no branch named `*winprep-r1*` or `*remed*`. The only HDR2 refs are the five listed above plus `hdr2-direct-broker` and `hdr2-ops`.
- `git log --remotes --since=<previous audit time>`: the only newer commit on any branch is `ecbbb8d` on `codex/phase-05b-uat-r1`. It is not a descendant of `726a239` and concerns the Phase 05B dashboard.
- Pull requests (open and closed): none relate to the WINPREP remediation.
- `726a239` is still the tip of `codex/phase-02b-hdr2-r1-winprep`. No commit was added after the previous audit.

## 2. Previous finding closure matrix

The implementation paths are byte-identical between `726a239` and the audit tip `27e7fe5` (`git diff --exit-code` over `scripts/windows`, `scripts/mt5_history_export.py`, `scripts/JForexHistoryExport.java`, `scripts/hdr2_evidence.py` and `scripts/validate_broker_history.py`). I re-ran the previous audit's characterization probes (`scripts/winprep_iqa/test_adversarial.py`). These tests assert the defective behaviour, so a pass means the defect still reproduces. Result: **23 passed** (local Linux, Python 3, synthetic fixtures only).

| ID | Severity | Finding | Status | Evidence |
|---|---|---|---|---|
| IQA-01 | HIGH | Direct MT5 and Java exporters reach history capture on a full range without the full-stage gate | **OPEN** | `test_legacy_xm_full_range_reaches_capture_without_token` still passes |
| IQA-02 | HIGH | JForex Pilot resume trusts edited desktop settings and provenance (full target emitted under Pilot) | **OPEN** | `test_jforex_resume_trusts_extended_desktop_plan` still passes |
| IQA-03 | HIGH | Direct editor restart overwrites desktop orphan | **OPEN** | No code change. The Java JF-ORPHAN probe was not re-run here (it needs the pinned JForex JAR). Its last result was hosted CI run 47357404815. |
| IQA-04 | HIGH | Loss of an earlier partial snapshot is silent | **OPEN** | `test_missing_prior_snapshot_is_silent` still passes |
| IQA-05 | MEDIUM | Interrupted first plan cannot be resumed safely | **OPEN** | `test_interrupted_first_plan_cannot_resume` still passes |
| IQA-06 | MEDIUM | Duplicate evidence identifiers collapse and hide a missing file | **OPEN** | `test_duplicate_evidence_ids_are_collapsed` still passes |
| IQA-07 | MEDIUM | Launcher guide: ambiguous `-Evidence`, no exact checkout step, shared preflight exit-code display | **OPEN** | No documentation commit after the audit |

Closed: 0 of 7.

## 3. Evidence classes

| Class | Status in this audit |
|---|---|
| Synthetic fixtures | Previous probes re-run locally: 23/23 reproduce the defects |
| Hosted Windows tests | No new candidate to test. Last hosted run: `27e7fe5`, run [47357404815](https://github.com/2013tib-droid/Xauusd/actions/runs/47357404815) (`windows-launcher-audit` and `offline-regression` success; the defects were also characterized there) |
| Owner desktop execution | None |
| Actual broker connectivity | None. No connection was attempted. |
| Actual historical acquisition | None. No data was requested. |

## 4. Provider verdicts

| Gate | XM MT5 | Dukascopy JForex |
|---|---|---|
| 1. Engineering integrity | **FAIL** (IQA-01, -04, -05, -06 open) | **FAIL** (IQA-01 Java, -02, -03, -04, -06 open) |
| 2. Windows launcher readiness | **PARTIAL**, unchanged (IQA-07 open) | **PARTIAL**, unchanged (IQA-07 open) |
| 3. Connectivity probe readiness | Unchanged from the previous audit: **CONDITIONAL GO** only for demo symbol discovery without `-Symbol`/`-Run`, with no historical request, after the owner checklist | Unchanged: **CONDITIONAL GO** only for demo UI checks, with no historical request |
| 4. Bounded historical pilot readiness | **NO-GO** | **NO-GO** |
| 5. Full acquisition readiness | **NOT AUTHORIZED** | **NOT AUTHORIZED** |
| 6. Provider qualification | **NOT QUALIFIED** (no real evidence) | **NOT QUALIFIED** (no real evidence) |

Phase 04 historical strategy validation remains **NOT AUTHORIZED**.

## 5. Owner pilot prerequisites (unchanged; none met)

1. A remediation commit on a named branch that closes IQA-01 to IQA-07, with green hosted CI on that exact SHA (Linux regression, JForex compile, and Windows PowerShell 5.1 and 7 launchers).
2. An independent re-audit of that SHA with new adversarial tests. The characterization tests in `scripts/winprep_iqa/` must be inverted so that they fail on the defect.
3. The owner checklist in `PHASE_02B_HDR2_R1_WINPREP_IQA_OWNER_CHECKLIST.md`: pinned checkout, host record (build, PowerShell, Python architecture, packages, private root, disk), official demo terminals, the exact non-expiring XM symbol, and the Dukascopy XAU/USD subscription and API build.
4. Explicit written owner authorization for one bounded pilot per provider.

## 6. Remaining blocker register

| # | Blocker | Owner |
|---|---|---|
| B-1 | No remediation branch or commit exists (`codex/phase-02b-hdr2-r1-winprep-r1` is missing) | Implementation |
| B-2 | IQA-01 to IQA-04 (HIGH) are open | Implementation |
| B-3 | IQA-05 to IQA-07 (MEDIUM) are open | Implementation |
| B-4 | No hosted CI on a remediation SHA | Implementation, then audit |
| B-5 | No owner desktop, connectivity or acquisition evidence | Owner, after B-1 to B-4 |
| B-6 | No provider licensing or provenance evidence from a real session | Owner |

## 7. What this branch contains

This branch is based on the previous audit tip `27e7fe5` because no remediation candidate exists to branch from. It adds only this report. It adds no new tests: with no new code, new adversarial tests would only repeat the existing probes. No production implementation was changed. Nothing was merged, no broker was contacted, no data was requested and no trade was placed.
