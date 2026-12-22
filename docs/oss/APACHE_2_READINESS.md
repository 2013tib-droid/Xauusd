# Apache-2.0 readiness — proposal only

**22 December 2026 · BLOCKED for licensing or release.** The owner asked us to prepare Apache-2.0, not to grant it. This document is a preparation checklist, not a license, representation of ownership, or permission to distribute code, data, or binaries. Recheck the candidate SHA and obtain explicit, separate owner approval before any license grant or publication.

Baseline: main `cc38eb8c76f99e76644bf1929c578c51c671c0b6` (#199). Previous [legal inventory](LEGAL_AND_LICENSING.md) and [OSS-D review](../../reports/oss/OSS_D_INTEGRATION_REVIEW.md) remain relevant. A lookup of root `LICENSE` returned not found; that alone is not a complete license or history inventory.

## 1. Clearance register (private evidence, public status only)

| Candidate scope | Required proof | Status |
| --- | --- | --- |
| Python source, including research and realtime modules | Component/file inventory, contributor-authority chain, independently sourced material and applicable terms | UNVERIFIED |
| JavaScript port and dashboard | Original source and license compatibility, copied snippets, inline graphics and bundled third-party code | UNVERIFIED |
| Scripts, tests, synthetic generators and fixture artifacts | Originality or compatible grant, generator provenance, output rights and hashes | UNVERIFIED |
| Documentation and assets | Author/publisher authority, copied text/image origin, attribution and permission for distribution | UNVERIFIED |
| Historical data, vendor-derived material and private operational evidence | Dataset-specific distribution rights and privacy review; exclude from candidate by default | EXCLUDED from proposed grant; no rights inferred |
| Dependencies distributed with source or build artifacts | Exact resolved versions, platform, downloaded artifact hashes, full license/notices, compatibility and packaging review | PARTIAL — manifests only |

For each component: record candidate SHA, path or path-set, origin, rights holder, authority to grant, supporting evidence retained privately, exceptions, third-party terms, reviewer, and owner disposition. Review possible employer/client rights, contributor consent or contractual authority, and AI-assisted contributions against applicable terms and source provenance. Never put identity documents, contracts, raw logs, credentials, or broker data in Git. An author listing is not proof of rights.

## 2. Manifest snapshot, not attribution clearance

At the baseline, root `requirements.txt` specifies pandas >=2.0, numpy >=1.24, pytest >=7.0. It does not lock resolved wheel or transitive versions. The dashboard manifest and lock list Zod 4.6.7 (MIT), esbuild 0.28.2 (MIT), TypeScript 5.9.3 (Apache-2.0), and 26 optional esbuild platform entries (MIT); 29 non-root entries in total. Build tools and optional platforms are not necessarily redistributed. Inspect actual artifacts and any embedded code to determine what notices to ship; do not equate the package metadata with the complete distribution terms.

On the final candidate, resolve only the approved synthetic/public build environment; record platform, lock/resolution and hashes; inspect the downloaded distributions, bundled runtime, transitive libraries, wheel-native components and copied assets. Create a **draft** attribution table listing original attribution, license text source, actual distributed artifacts and intended notice location. Preserve required copyright and notices. Do not add a dummy NOTICE file to imply clearance.

## 3. Proposed grant sequence (not authorized)

1. Confirm every included path and exception with evidence. Inspect original history, public Pages output, source archive contents, and the final release artifact allowlist. Exclude unresolved files or stop; never assume a GitHub-public source is licensed.
2. Confirm the proposed grant is Apache-2.0 **only for cleared project-owned code** and obtain advice on compatibility/rights if uncertain. Review third-party terms separately. The [official English Apache-2.0 text](https://www.apache.org/licenses/LICENSE-2.0.txt) is the source for the future unmodified license; see [ASF application guidance](https://www.apache.org/licenses/LICENSE-2.0.html), and [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).
3. Stage a private or non-published review of exact scope, full license text, notices, attribution, copyright-holder names and exceptions. Do not commit a root LICENSE, per-file grant or SPDX declaration to a public branch as a draft; doing so could create an apparent grant.
4. Independent reviewer checks scope, provenance evidence, obligations and public artifact exposure. Owner confirms authority and gives written final authorization **for the exact SHA/scope and text**. Until both, stop.
5. After explicit approval in a separate PR, apply required license and notices to that exact reviewed scope and align README. Verify the final result; release approval is separate under [release policy](RELEASE_POLICY.md). A license does not authorize market-data reuse, pilot operation, historical research, broker access or trading.

No GitHub release, tag, artifact, external submission, or license activation follows from this checklist. See [data distribution](DATA_DISTRIBUTION_POLICY.md) and [publication review](PUBLIC_EXPOSURE_POLICY.md).
