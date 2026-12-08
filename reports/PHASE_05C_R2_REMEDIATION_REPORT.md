# Phase 05C-R2 market data integrity remediation

**Handoff gate: Delta Independent QA.** Engineering implemented the controls and
preserved the original independent findings. Approval remains with independent QA.

The origin is `https://github.com/2013tib-droid/Xauusd.git`. The failed candidate
`74648128f17e15bd7afa704b7f4a94dda088f5ed` has sole parent
`d6931bd0c1e76dccd4144f8946eb75631354a684`. Its parent diff has 11 files and
1,269 additions. The QA branch resolved to
`fbe4252777305d3a1022fd9d36fb57ead9a6a0b6`, with the failed candidate as sole
parent and merge base. The candidate-to-QA diff added four reports and the
independent tests, totaling 5 files and 593 insertions. The remediation branch
descends from the QA commit and preserves the original reports. The three
strict xfail decorators were removed after reproducing their respective
failures and verifying the underlying assertions. The scan-only omission
assertion is unchanged.

| Finding | Severity | Status | Engineering disposition |
| --- | --- | --- | --- |
| IQA-01 | Medium | RESOLVED | Shared ambiguity analysis for sealing and corrections. Distinct observations and maximum observed multiplicities are retained, with null corrected endpoints where multiple same-millisecond prices are possible. |
| IQA-02 | Medium | RESOLVED | Rejects backward UTC steps, backwards monotonic samples and UTC/monotonic drift beyond two seconds. Validates pages, reconnect and the publication decision. Uses monotonic time for the read budget. |
| IQA-03 | High | RESOLVED | Builds a sibling SQLite artifact, validates it, finalizes journaling, flushes it and publishes atomically. Replacement is explicit and restricted to completed replay artifacts. |
| IQA-04 | High | PARTIALLY RESOLVED | Durable unresolved coverage and bounded quarantined recovery close the scan/coverage model gap. Provider-side silent omission and actual coverage remain unverified. |

Detailed provenance, regression commands, root causes and remaining
limitations are in the [test report](PHASE_05C_R2_TEST_REPORT.md),
[finding resolution](PHASE_05C_R2_FINDING_RESOLUTION.json),
[coverage model](PHASE_05C_R2_COVERAGE_MODEL.md) and
[replay durability report](PHASE_05C_R2_REPLAY_DURABILITY_REPORT.md).

The protected engine, signal strategy, historical research, dataset
qualification, synthetic execution journal and eligibility rules are outside
the remediation diff. MT5 batch and backfill data remain diagnostic. Live
connectivity, actual tick completeness, provider qualification, historical
strategy validation, Owner UAT, production readiness and profitability remain
unverified.
