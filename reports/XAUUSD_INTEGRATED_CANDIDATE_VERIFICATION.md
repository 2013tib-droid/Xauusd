# Integrated candidate verification

- Main baseline `18f7510802f4fc8bde244564a787fe4e9377bdd9` and readiness audit `db34963263e0fba6b97bb37e4cae55ea58af22b5`.
- Synthetic integration implementation `97d4419270648493379612864b0c141725a80c01` on `codex/xauusd-integration-rc`. The report commit on that branch adds only the four handoff reports. The push workflow stamps and tests the actual checkout SHA.
- Isolated calendar QA `e601b10d99e463a6db4b1bab211d193d9c86b60a` and dashboard QA `69b45062ebb8b615b46f200c28a078e71b4e503c`. Neither ref is part of the synthetic integration candidate.

## Executed evidence

| Scope | Result |
|---|---|
| Synthetic integration local | Python 3.12.14 and Node 24.22.3 on Linux. `pytest tests/ scripts/test_phase_02b_alt2.py -q -rs` recorded 589 passed, 3 expected failures, zero skips. Dataset commit guard, Pages local build, fixture regeneration and 10 archived 03C checksums passed. The regenerated synthetic walk-forward registry matched the archive byte-for-byte at SHA-256 `6baa1d4c625f772cb4781e7c55be385f46e6dd38e34712a2e2fdd2b210b2ce8d`. Baseline engine, data, web, tools and dataset scripts compare byte-identical to main. |
| Engine parity | Nine parity scenarios, 420 trades and 30,000 fixture bars. 68 JS cases covering execution, invalid config, annualization and precision. Fixture regeneration left the tracked parity artifacts unchanged. |
| Calendar shallow integration simulation | Local merge with main `8a5a24598ee4b0fabd4b0133de11eb2e1fa5b8e7`, depth one. 426 passed, 3 expected failures, zero skips in the repository suite plus ALT2 script. Dataset guard, parity and fixture check passed. |
| Calendar hosted dedicated workflow | Exact remediation SHA, regression job successful. [Run 47626543839](https://github.com/2013tib-droid/Xauusd/actions/runs/47626543839) |
| Dashboard TypeScript/JS and browser | TypeScript build and 13 Node cases passed. Chromium 156 passed regular/expired views at four viewport sizes, targeted signal and failed-bundle checks, the diagnostic route, and four cached History scenarios with the collector enabled and a synthetic 503. The publication/fencing suite passed 22 tests and the targeted API isolation suite passed four tests (19 unrelated cases deselected). The collector source and 24 inherited R5 evidence hashes were verified. See the exact-SHA job and scenario output for conclusions. [Run 47626274588](https://github.com/2013tib-droid/Xauusd/actions/runs/47626274588) |
| Integrated hosted candidate | Push workflow executes repository, parity and archive checks on the published report tip using Node 22. Consult the run with the exact published checkout SHA for conclusion. [Candidate workflow runs](https://github.com/2013tib-droid/Xauusd/actions/workflows/xauusd-integration-qa.yml?query=branch%3Acodex%2Fxauusd-integration-rc) |

Situs & Uji on a pull request remains an independent release gate. Existing PR #11 stays at its original failing head. The alternative synthetic checks are evidence against the remediation and candidate refs, and the local shallow simulation exercises the original check without opening or editing a PR. Existing deployment workflows are unchanged.

Local browser and collector tests use generated journals and mocked inputs. Initial sandbox fault tests stalled without local worker transport and were retried with local transport enabled. An overlapping browser retry collided on a loopback port and was rerun on distinct ports. Three inherited, checksum-pinned 03C evidence files carry trailing whitespace from their archived diff/log format. Review of new changes passes the whitespace check. The isolated QA refs preserve their upstream hold conditions. Linux, synthetic and hosted results supply no evidence of native Windows Job Objects, NTFS behavior, broker connectivity or MT5 operation. Historical dataset qualification, live observation and owner acceptance remain pending. [Remediation and IQA scope](XAUUSD_INTEGRATION_IQA_HANDOFF.md)
