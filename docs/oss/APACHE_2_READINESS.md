# Apache-2.0 readiness — proposal only

**22 December 2026 · BLOCKED for licensing or release.** The owner asked us to prepare Apache-2.0, not to grant it. This document is a preparation checklist, not a license, representation of ownership, or permission to distribute code, data, or binaries. Recheck the candidate SHA and obtain explicit, separate owner approval before any license grant or publication.

Baseline: main `cc38eb8c76f99e76644bf1929c578c51c671c0b6` (#199). Previous [legal inventory](LEGAL_AND_LICENSING.md) and [OSS-D review](../../reports/oss/OSS_D_INTEGRATION_REVIEW.md) remain relevant. A lookup of root `LICENSE` returned not found; that alone is not a complete license or history inventory.

## 1. Clearance register (private evidence, public status only)

Reviewed 22 December 2026 against the baseline tree. "Checked" describes what Git and the tracked files show. It is not a finding that anyone holds or may grant the rights.

| Candidate scope | Checked | Still required | Status |
| --- | --- | --- | --- |
| Python source (`xauusd/`, `examples/`) | No copyright, SPDX or "copied/adapted from" marker for third-party code. Third-party packages are imported, not vendored | Rights chain (section 2); confirmation that no snippet was copied without a marker | UNVERIFIED |
| JavaScript port and dashboard (`web/`) | No external script, font or style. Icons are an emoji and inline SVG chart marks written in the source. The dashboard build embeds Zod | Rights chain; Zod notice if a build is ever distributed | UNVERIFIED |
| Scripts, tools, deployment, tests, schemas and configs | JForex Java files import the Dukascopy API and Python exporters import MetaTrader5; neither SDK is in the tree | Rights chain; review of the SDK terms that apply to published client code | UNVERIFIED |
| Synthetic fixtures (`web/tests/`, `tests/phase02b_int/fixtures/`) | The browser fixture comes from a seeded generator and CI regenerates it without differences. The JForex and XM fixtures are a few rows labelled or patterned as synthetic | Author confirmation that the hand-written rows are not market data | UNVERIFIED |
| Documentation (`docs/`, root Markdown) | No marker of copied text found; a text search cannot rule it out | Rights chain; review of dated macro notes that summarize outside sources | UNVERIFIED |
| `reports/`, `qa/`, `news/` | 23 tracked PNG files, all dashboard screenshots under `reports/`; vendor-derived tables and operational evidence | Per-file rights and privacy review | EXCLUDED from proposed grant |
| Historical data and private operational evidence | Not opened in this review | Dataset-specific permission | EXCLUDED; no rights inferred |

For each component, keep privately: candidate SHA, path set, origin, rights holder, authority to grant, exceptions, third-party terms, reviewer and owner disposition. Never put identity documents, contracts, raw logs, credentials or broker data in Git.

## 2. Rights chain shown by Git

History has one root commit and 805 commits at the baseline. Commit names are self-declared, so this table shows whom to ask, not who owns the work.

| Commit identity | Commits | What must be established |
| --- | ---: | --- |
| Repository owner account | 318 | Owner stated on 23 December 2026 that all of the work is theirs and no employer, client or other party has a claim |
| A second GitHub account, separate from the owner account | 220 | Holder identified: the owner stated on 23 December 2026 that this account is theirs. The statement above covers it |
| Claude, including the VPS session | 246 | Owner stated that all sessions ran from their own accounts. Still open: the terms in force and review for reproduced third-party code |
| Codex | 21 | Same as above |

The owner's statement resolves who holds the second account; Git cannot verify it independently. By `git blame -w` that account last touched about 48% of lines in `xauusd/`, 49% in `web/`, 43% in `scripts/`, 40% in `tests/`, 41% in `docs/`, and all of `examples/` and `schemas/`. These are owner statements, not independently verified evidence. The remaining open items are the AI service terms and uncredited third-party snippets. Line share measures the last edit, not authorship or legal ownership.

## 3. Attribution inventory

**A source-only release redistributes none of the packages below**, because no dependency is vendored. It would not need their notices on that basis alone. A wheel bundle, container, installer or dashboard build would.

Licenses were read from the metadata and license files inside the downloaded artifacts on 22 December 2026 (Linux x86_64, CPython 3.12; pywin32 and MetaTrader5 from their Windows wheels). Every wheel contained at least one license file. Versions not pinned by a requirements file will drift, so repeat this for the final candidate and record hashes then.

| Source | Packages as resolved |
| --- | --- |
| `requirements.txt` | numpy 2.5.5 (BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0; bundles OpenBLAS), pandas 3.1.2 (BSD-3-Clause; carries further component licenses), python-dateutil 4.0.0 (BSD-3-Clause), tzdata 2026.6 (Apache-2.0), pytest 9.2.0, pluggy 1.7.0 and iniconfig 2.3.1 (MIT), packaging 26.4 (Apache-2.0 OR BSD-2-Clause), Pygments 2.21.0 (BSD-2-Clause) |
| `requirements-data.txt`, additional | PyYAML 6.0.3 and duckdb 1.4.3 (MIT), pyarrow 21.0.0 (Apache-2.0, **ships a NOTICE**) |
| `requirements-realtime.txt`, additional | fastapi 0.141.1, pydantic 2.14.4, pydantic_core 2.50.5, anyio 4.16.0, h11 0.16.0, annotated-doc 0.0.7, annotated-types 0.8.0 and typing-inspection 0.4.5 (MIT), starlette 0.52.1, uvicorn 0.52.1, httpx 0.28.1, httpcore 1.0.9, click 8.5.1 and idna 3.22 (BSD-3-Clause), typing_extensions 4.16.0 (PSF-2.0), certifi 2026.11.20 (**MPL-2.0**) |
| `requirements-drive-oauth.txt`, additional | google-auth 2.63.6 and google-auth-oauthlib 1.2.2 (Apache-2.0), requests 2.34.2 (Apache-2.0, **ships a NOTICE**), requests-oauthlib 2.0.0 (ISC), oauthlib 4.0.1 (BSD-3-Clause), pyasn1 0.6.5 (BSD-2-Clause), pyasn1_modules 0.4.2 (BSD), urllib3 2.8.1 and charset-normalizer 3.5.3 (MIT), cryptography 51.0.1 (Apache-2.0 OR BSD-3-Clause), cffi 2.1.1 (MIT-0), pycparser 3.12 (BSD-3-Clause) |
| `requirements-low-storage-backup.txt`, additional | cryptography 50.0.0 (Apache-2.0 OR BSD-3-Clause), PyNaCl 1.6.2 (Apache-2.0), pywin32 311 (PSF; four license files) |
| Optional or CI only | MetaTrader5 5.0.6231 (package metadata says MIT; the terminal has separate terms), jsonschema 4.26.0 (MIT) |
| Dashboard lock file | 29 entries: zod 4.6.7, esbuild 0.28.2 and 26 optional esbuild platform packages (MIT), typescript 5.9.3 (Apache-2.0) |

**Dashboard build.** `npm run build` embeds Zod in `dashboard.js` and `market-data.js`, and neither output contains its copyright or MIT text. The build output is ignored by Git and `web/build.sh` does not copy it to Pages. Before anyone distributes it, ship the Zod license text alongside. esbuild and TypeScript are build tools and are not embedded as packages.

**NOTICE.** Nothing in a source-only candidate currently calls for a NOTICE file. If the owner wants a project attribution, add it with the license, not before. Do not create a dummy NOTICE to imply clearance.

## 4. Proposed grant sequence (not authorized)

1. Confirm every included path and exception with evidence. Inspect original history, public Pages output, source archive contents, and the final release artifact allowlist. Exclude unresolved files or stop; never assume a GitHub-public source is licensed.
2. Confirm the proposed grant is Apache-2.0 **only for cleared project-owned code** and obtain advice on compatibility/rights if uncertain. Review third-party terms separately. The [official English Apache-2.0 text](https://www.apache.org/licenses/LICENSE-2.0.txt) is the source for the future unmodified license; see [ASF application guidance](https://www.apache.org/licenses/LICENSE-2.0.html), and [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).
3. Stage a private or non-published review of exact scope, full license text, notices, attribution, copyright-holder names and exceptions. Do not commit a root LICENSE, per-file grant or SPDX declaration to a public branch as a draft; doing so could create an apparent grant.
4. Independent reviewer checks scope, provenance evidence, obligations and public artifact exposure. Owner confirms authority and gives written final authorization **for the exact SHA/scope and text**. Until both, stop.
5. After explicit approval in a separate PR, apply required license and notices to that exact reviewed scope and align README. Verify the final result; release approval is separate under [release policy](RELEASE_POLICY.md). State the excluded paths in the README and beside the license, because a root LICENSE and GitHub source archives would otherwise appear to cover `reports/`, `qa/` and `news/`. A license does not authorize market-data reuse, pilot operation, historical research, broker access or trading.

No GitHub release, tag, artifact, external submission, or license activation follows from this checklist. See [data distribution](DATA_DISTRIBUTION_POLICY.md) and [publication review](PUBLIC_EXPOSURE_POLICY.md).

## 5. Owner decisions

Answers given by the owner on 23 December 2026. They set the proposal and grant nothing.

1. **Second GitHub account:** belongs to the owner.
2. **Other claims:** none from an employer, client or other party. All AI-assisted sessions ran from the owner's accounts.
3. **Proposed scope:** code, tests and `docs/`. `reports/`, `qa/`, `news/` and historical data stay excluded. Unresolved items in section 1 still have to be cleared or excluded.
4. **Copyright-holder name:** `2013tib-droid`.
5. **Security channel:** GitHub private vulnerability reporting. **Not active yet:** it was still disabled when checked on 23 December 2026, and the owner has to enable it.
6. **Open — final approval:** after the channel is enabled and an independent review is complete, approve or reject Apache-2.0 for one exact SHA, scope and text.
