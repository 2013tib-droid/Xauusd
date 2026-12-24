# OSS-G/H · Preview release and community readiness · 22 December 2026

**DRAFT ONLY — NO RELEASE, TAG, ISSUE OR COMMUNITY INVITATION AUTHORIZED.** The proposal is synthetic-only and independent of VPS acceptance. It does not authorize historical backtesting, holdout access, data collection, pilot, DEMO, signals or live trading. Feature freeze remains in effect. No production, license or safety-gate changes are included.

## Reconciliation

- Inspected main at `cc38eb8c76f99e76644bf1929c578c51c671c0b6` (after #199). PR #198 touched the Master Log and progress page only; it was open at inspection and was **closed without merge** on 2026-12-23 09:36 UTC, so nothing from it needs reconciling. This lane does not edit those files.
- [OSS-D #91](https://github.com/2013tib-droid/Xauusd/pull/91) integrated existing documentation and synthetic smoke. Its findings are preserved. The [Fase 6 release draft](../fase6_delivery_e_20261215/RELEASE_NOTES.md) refers to an engineering checkpoint (5f17bab); **not** a product release or current candidate.
- The [release policy](../../docs/oss/RELEASE_POLICY.md) already proposes the version and mandates rights review, reproducibility, independent QA and separate approval. This document operationalizes it rather than replacing it.
- Inspected main push workflow [run 50948614175](https://github.com/2013tib-droid/Xauusd/actions/runs/50948614175): in progress at inspection. **Final result, checked 2026-12-24: success** on `cc38eb8` (jobs `uji`, `build` and `deploy` all succeeded, completed 2026-12-22 02:12 UTC). This covers that SHA only and is not release evidence; gate G5 still needs CI on the chosen candidate. GitHub issue search returned no issues. Tag/release state not reverified by the available connector; verify before selecting a version.
- `web/build.sh` copies all docs to Pages. This staging file is intentionally under reports/oss (still visible on GitHub), contains public-safe synthetic information only, and is not the eventual release artifact.

## G · Draft first release notes (English, owner review)

Proposed title: **XAUUSD QuantLab v0.1.0-preview.1 — Synthetic research preview**

This initial preview is intended for researchers and developers who want to reproduce basic candle-availability, cross-language parity and lookahead controls using fabricated input. It is not a trading product or an investment-performance claim. No historical strategy has qualified.

Proposed scope:

- In-memory M15 candle example and its continuity and time-availability checks; no broker, credentials, journal or market feed required.
- Python and JavaScript simulated-engine parity against the repository’s synthetic fixture; documented no-lookahead checks.
- Reproducibility instructions, explicit limitations and contributor guidance. The software research scope can include M5 and M15; the first public example and parity fixture exercise M15.
- Research-only methodology for execution costs, sizing and assumptions. Outputs are illustrative software checks, not evidence of returns or trading readiness.

Start at the [synthetic quickstart](../../docs/oss/QUICKSTART.md) and [reproduction guide](../../docs/oss/REPRODUCIBLE_RESEARCH.md) from the eventually approved release SHA. Expected sample is 321 generated M15 candles; verify the exact output at the candidate rather than treating this as a new test result. See [limitations](../../docs/oss/LIMITATIONS.md).

There is no preceding product release to compare against. The project log version is not a software version. The preview scope deliberately excludes private data and native operational artifacts; the actual distributable source subset, including GitHub-generated source archives, must first pass rights and privacy review. The current public repository is **not yet under an approved OSS license**. This draft confers no redistribution rights.

### Candidate selection and acceptance record (fail-closed)

The inspected SHA is a reference, **not a selected release SHA**. After documentation lanes and review are integrated, the owner/maintainer must pin one approved main SHA. Fill the following evidence record only using results for that exact candidate.

| Gate | Evidence required | Status today |
|---|---|---|
| G1 version and scope | Check existing tags/releases; owner selects preview version, candidate SHA, supported contract/exclusions | OPEN |
| G2 rights | Confirm chain of code/asset rights, notices, dependency and data obligations; approved Apache-2.0 scope separately | BLOCKED pending OSS-E / owner |
| G3 exposure | Check tracked source and GitHub automatic archives, Pages output and all proposed artifacts for secrets, data, unsupported/proprietary assets; verified safe manifest | OPEN |
| G4 reproducibility | Record clean checkout SHA, Python/Node/OS, exact resolved versions, fixture outputs and two independent clean build manifests with SHA-256; explain differences | OPEN; earlier evidence not inherited |
| G5 CI | Required check(s) and negative controls on exact final SHA; record Actions run, skip/fail counts and platform limitations | OPEN |
| G6 independent QA | Independent reviewer repeats relevant checks, records findings and scope at same SHA; do not self-approve | OPEN |
| G7 distribution | Private vulnerability reporting path confirmed; owner approves actual tag, notes, scope and every artifact separately | BLOCKED |
| G8 post-publication (future only) | Verify immutable tag and downloaded source/approved artifact checksums from fresh environment; corrective release rather than moving tags | NOT STARTED / NOT AUTHORIZED |

No gate is closed merely by preparing release notes or creating a PR.

### Candidate verification worksheet for Codex

Only clean, disposable cloud checkout, declared synthetic fixtures, no credentials, no broker, no Drive, no native host, no holdout. Before running the full pytest selection used by CI, inspect its test boundaries and confirm every selected test complies; otherwise stop, report blocked and run only explicitly synthetic targets. Reuse existing workflow instead of adding CI or audit.

1. Pin approved full SHA; record `git rev-parse HEAD`, `git status --short`, OS, Python 3.12 and Node 22; use a fresh virtual environment and declared requirements as in [CI](../../.github/workflows/pages.yml). Capture dependency manifest and `python -m pip check`. Resolve version differences explicitly.
2. Run `python -m examples.oss.candles` twice with distinct PYTHONHASHSEED per reproduction guide; compare output and reference. Run explicitly synthetic H1 availability target in Quickstart. Report command, exact exit code, observed output, test count and limitation.
3. Run `node web/tests/parity.mjs` and `node web/tests/no_lookahead.mjs` against stored synthetic fixture. Regenerate only in disposable clean checkout with `python3 web/tests/make_fixture.py`; require `git diff --exit-code -- web/tests/`. Stop on differences; never commit regenerated data merely to silence a mismatch.
4. Reproduce existing authorized synthetic CI path, including dashboard build, provenance and negative control checks. Do not install extra services. Review full-suite test selection as in step 1. Record exact counts and skips; CI build and deploy are separate jobs. Report not-run accurately.
5. In two fresh clean checkouts of identical SHA with identical recorded dependencies, run documented dashboard build and `bash web/build.sh` locally; collect sorted relative path plus SHA-256 manifests of output, compare byte-for-byte. Exclude no unexpected files silently. Review inventory against [public exposure policy](../../docs/oss/PUBLIC_EXPOSURE_POLICY.md). No deployment or upload.
6. Compare the approved distribution list against the Git tree at the SHA, including assets copied into Pages and automatic source archives. No publication until OSS-E verifies rights and owner confirms the exact scope. Review tracked-data and credential checks, but do not infer that a clean scan proves the full history safe.
7. Independent reviewer repeats the relevant checks using same SHA and reports findings. If main changes, re-evaluate affected evidence; if approvals are missing, stop at draft. Do not create a GitHub release (including draft release object), tag, package, archive upload, or private/public issue in this sprint.

## H · Community backlog ready for review (no issues opened)

The [existing community roadmap](../../docs/oss/PUBLIC_ROADMAP.md) has six useful task proposals. Reuse those rather than generating activity or introducing features. On the inspected SHA the two first target files below are absent (GitHub contents API 404). No actual contributor, issue count target, adoption metric or responsiveness promise is asserted. Open **at most one** first task after owner approves invitation, confirms a reviewer, verifies rights/permissions and checks duplicate issues/PRs again. Issue language is English for accessibility; contributions follow established project conventions and owner review.

### Issue draft 1 — priority P1 (preferred starter)

Title: `[docs] Explain the synthetic Python–JavaScript parity output`

Proposed labels: `documentation`, `good first issue` (only after a mentor is assigned; verify labels exist), optionally `help wanted` if maintainership capacity permits.

**File, section and baseline:** `docs/oss/PARITY_OUTPUT.md` (new, one file only), `web/tests/parity.mjs`, `web/tests/make_fixture.py`, inspected main SHA above.

**Reader and obstacle:** The runner prints cases, trades and bars; a new contributor may misread these as market evidence or confuse totals. The fixture generator defines 30,000 synthetic M15 bars, seed 7. The runner sums expected trades across cases and exits with 1 for a mismatch; verify actual totals at the working revision rather than freezing a count from an old run.

**Proposed correction:** Write short bilingual glossary/output guide with one successful example from a fresh synthetic run and one explicitly hypothetical mismatch. Distinguish tolerances, per-case trade totals and fixture bars; clarify neither matching numbers nor green tests qualify a strategy. Link relevant source and quickstart, explain stop-on-mismatch without regenerating tracked fixture.

**Acceptance:** Run `node web/tests/parity.mjs` from clean checkout; include SHA, Node version, command, exit code, observed output; compare each label to runner source. PR limited to target doc and no private data. No engine, CI, fixture or gate changes.

### Issue draft 2 — priority P2 (queue after task 1)

Title: `[docs] Distinguish PR test checks from Pages build and deployment`

Proposed labels: `documentation`, `good first issue` after mentor confirmation.

**File, section and baseline:** `docs/oss/READING_CHECKS.md` (new, one file only); `.github/workflows/pages.yml`.

**Reader and obstacle:** Contributors may mistake a skipped Pages deploy on PR for a failure or assume a green test check authorizes a pilot. Existing workflow runs on PR and push main, and builds only when event is not pull_request; deploy depends on build and default branch.

**Proposed correction:** Document event/job matrix, dependency conditions and difference between pending, skipped, failure and success. Verify actual required contexts from current repository rules; do not invent settings. Include one factual public PR run and one push run, SHA and observation time, redacted where necessary. Exclude deployment instructions.

**Acceptance:** Compare narrative to current workflow; explain how users find exact SHA and verify expected check status. No workflow, permission, Pages setting or gate changes. No external jobs triggered.

### Remaining roadmap queue

Only after task 1 receives real feedback and available reviewer capacity: safe bug report example, bilingual terminology glossary, Pages link map and dashboard test explanation. Recheck overlap with OSS-F translations and OSS-I usability before opening. No further tasks are needed just to increase issue counts.

### Community maintainer operating sheet

- Entry gate: approved license rights and permissions for contributions, private reporting channel tested without sending sensitive content, Code of Conduct contact/reviewer assigned, issue owner confirms capacity. Until then, do not solicit contributions or invite researchers.
- For any issue, triage whether duplicate, documentation, synthetic bug, or out of scope; route vulnerabilities privately, never request credentials/raw data. Record exact evidence and SHA; no new functionality under feature freeze. Assign one reviewer, preserve protected PR checks, do not self-approve.
- Capture only real opt-in feedback: anonymous record ID, date, documented SHA, OS/runtime version, check attempted/result, confusing step, actual follow-up PR/issue and closure. No contact details, raw logs, account identifiers or private data.
- Report denominators: observed independent successful clean runs / observed attempts, unresolved reports, accepted contributions, actual time to first response if available. No samples means “not measured”; no claims of ecosystem usage. Avoid posting repeatedly or inviting contributors without permission.
- Existing [SECURITY.md](../../SECURITY.md) remains authoritative. Private reporting availability and fallback are **unverified**; owner must confirm through settings/approved channel before invitations.

## Handoff / remaining owner decisions

Approvals needed: final rights scope (OSS-E), candidate SHA and version, safe artifact list, private security path and moderator/mentor, independent QA results, final tag/artifact publication and issue/invitation authorization. Until these are recorded, status is **DRAFT PREPARED / RELEASE & COMMUNITY ACTIVATION BLOCKED**.

OSS-G/H does not alter operational status. Sole integrator reconciles Master Log and progress with concurrent OSS lanes (#198 is closed without merge); no status jump merely because draft documents exist. Merging this file by owner decision stores a draft. It does not close any gate or authorize a tag, release, issue, invitation or license.
