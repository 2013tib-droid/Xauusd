# OSS-I/J · Discoverability, adoption and Codex for Open Source evidence · 22 December 2026

**DRAFT FOR OWNER REVIEW — no external outreach, no application resubmission, no license or release authorization.** Baseline `cc38eb8c76f99e76644bf1929c578c51c671c0b6` (main observed on 22 December). This is an execution handoff for the existing OSS roadmap, not a new engineering audit or a change to feature freeze.

## I. Discoverability and useful adoption

Reuse [the metadata proposal](../../docs/oss/DISCOVERABILITY.md), [the community roadmap](../../docs/oss/PUBLIC_ROADMAP.md) and [the existing synthetic quickstart](../../docs/oss/QUICKSTART.md); do not duplicate tutorial work. Owner-selected positioning:

> Quantitative research toolkit for XAUUSD M5/M15, with execution-cost modeling, Python/JavaScript parity and reproducible synthetic examples. Research only; historical validation and profitability are not established.

Proposed repository description (pending owner approval): the first sentence above. Proposed topics: xauusd, quantitative-research, quantitative-finance, python, backtesting, risk-management, reproducible-research. No metadata changes were made. Do not use "profitable", "production-ready", "live signals", "verified strategy", or "open source licensed" before corresponding evidence and approval.

### First external reproduction: smallest useful task

Only after license rights, private reporting and public exposure checks are accepted, and owner approves external invitation:
1. Select one real volunteer who wants to learn about execution assumptions or parity, in a relevant community where project sharing is permitted. No mass promotion, paid/fake stars, artificial forks, duplicate accounts or manufactured issues.
2. Ask the volunteer to inspect README, pin the approved public commit, run the existing synthetic quickstart with a clean virtual environment and report success or the first failing step. They need no broker, VPS, account, OAuth or market data. Do not ask them to execute an historical backtest.
3. Collect only voluntarily shared technical details: commit, OS family, Python version, command, exit code, synthetic expected/observed result, and actionable documentation feedback. No names, emails, account identifiers, private logs or personal paths. For sensitive findings direct them privately via verified SECURITY channel.
4. With consent, summarize a reproducibility issue using the community process. Assign a reviewer before labeling any issue. Fix confirmed friction in a scoped PR; retest at the new SHA. Report no participation if no one responds.

Owner-review invitation draft (English, not sent):

> I'm maintaining XAUUSD QuantLab, a research toolkit for studying execution and timing assumptions. I'm looking for a volunteer to try the synthetic-only quickstart from a clean checkout and tell me where the instructions are unclear. No market data, broker account, or trade execution is required. The project is experimental and makes no claim of profitability. If you're interested, please use the contribution guide and share only non-sensitive technical results: https://github.com/2013tib-droid/Xauusd.

### Evidence register (start empty; no invented baseline)

| Signal | Current evidence | How to obtain genuine evidence |
|---|---|---|
| Public repository | GitHub connector confirms public | Recheck repository visibility before sharing |
| External reproductions | Not verified | Count distinct consenting external reproductions at pinned commit, separate PASS/FAIL |
| External contributors | Not verified | Count actual non-maintainer contributions and accepted reviews, excluding AI-generated/self duplicates |
| Community feedback | GitHub issue query returned no results at baseline | Use actual reports; record time to triage only when measured |
| Stars/forks/dependents/downloads | Not retrieved by connector | Owner reads GitHub Insights; record dated raw counts, not targets |
| Release | Candidate preparation only | Verify public tag and artifact only after separate approval |
| Adoption claim | NOT ESTABLISHED | Explain what a genuine user achieved; retain limitations |

No vanity targets. At 7/30/60/90 days after approval, use existing PUBLIC_ROADMAP and update only observed evidence. Stop external promotion if rights or exposure are unresolved.

## J. Application evidence packet

Official program: [Codex for Open Source](https://openai.com/form/codex-for-oss/) and [maintainer program](https://developers.openai.com/community/codex-for-oss). Criteria include meaningful project usage or ecosystem relevance and ongoing maintenance; selected maintainers receive six months of ChatGPT Pro with Codex. API credits and Codex Security depend on program terms and eligibility. No guaranteed acceptance or response deadline.

Owner reports an application on 13 December 2026. No confirmation of acceptance or independently verified application ID. Do not submit another application automatically, claim a grant, or imply affiliation with OpenAI. If the team requests updates, the owner can send the factual draft below after refreshing evidence.

| Evidence/criteria | Source | Qualification |
|---|---|---|
| Maintainer responsibility | [Repository](https://github.com/2013tib-droid/Xauusd) | Connected account has admin/maintain permission; application identity must be verified by owner |
| Active maintenance | [PR #91](https://github.com/2013tib-droid/Xauusd/pull/91), [#195](https://github.com/2013tib-droid/Xauusd/pull/195), [#197](https://github.com/2013tib-droid/Xauusd/pull/197), [#199](https://github.com/2013tib-droid/Xauusd/pull/199) | Actual merged PRs; count alone does not demonstrate adoption or all operating checks passing |
| Reproducibility | [OSS-D integration](OSS_D_INTEGRATION_REVIEW.md), [quickstart](../../docs/oss/QUICKSTART.md) | Reported synthetic local checks: 321 candles, 9 parity cases, 4,308 JS no-lookahead checks on dated revisions; not fresh results or historical validation |
| Codex maintenance workflows | [OSS-D PR #91](https://github.com/2013tib-droid/Xauusd/pull/91) and [contribution guide](../../CONTRIBUTING.md) | Review/integration and testing documented; do not assert funded API workflows |
| License | [Rights and obligations](../../docs/oss/LEGAL_AND_LICENSING.md) | No approved license; Apache-2.0 proposal conditioned on rights evidence |
| Operational readiness | [Master Log](../../XAUUSD_MASTER_PROJECT_LOG.md) | Historical research/pilot/live trading remain blocked. Not a performance claim |
| Meaningful usage | No measured external evidence | Must not claim broad adoption, critical infrastructure status or dependents |

### Draft supplemental statement (not submitted)

XAUUSD QuantLab is a public, experimental quantitative research toolkit for XAUUSD M5/M15. It focuses on explicit execution assumptions, risk calculations, temporal correctness, and reproducible comparisons between Python and JavaScript implementations. Its synthetic examples allow developers to inspect research methodology without market data or broker accounts.

As maintainer, I coordinate pull request integration, regression and parity testing, reproducibility documentation, and review of safety boundaries. I use Codex and other development tools to assist these maintenance workflows. The project has an active development history, but external adoption is not yet established. Licensing is pending rights verification; we are preparing Apache-2.0 and a synthetic research preview, not a production trading release. Historical performance and profitability are unverified.

If selected, I would use the program for contributor onboarding, PR triage, reviewing reproducibility and regression evidence, improving docs, and preparing verifiable releases. I would not use program support as evidence of strategy quality or imply endorsement by OpenAI.

### Owner controls
- Confirm identity and authority, license rights, private reporting, publication and external invitation separately.
- Watch the email used for the application, including spam. Submit additional evidence only through an official channel if asked or otherwise appropriate.
- No new application, email, post, issue, tag, release, metadata update, data access or VPS action was performed by OSS-I/J.
- No changes to B22/S15/V0a/L8, historical backtest, holdout, pilot, trading, or safety gate counts. Main operational work remains independent.

## Integration
E/F owns license readiness and English docs; G/H owns preview and community drafts; I/J owns this evidence packet. Only the appointed integrator edits Master Log and web/progres.html. Check #198 and newer PRs before merge; stale VPS log must not override newer decisions. Review final file paths/link targets and CI at final SHA. This document can be removed by reverting its PR.