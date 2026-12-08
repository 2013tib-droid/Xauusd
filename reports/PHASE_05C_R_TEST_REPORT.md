# Phase 05C-R test report

Base `d6931bd0c1e76dccd4144f8946eb75631354a684`. GitHub Actions workflow
`phase-05c-r.yml` runs the candidate's checks against the checked-out SHA.
See its run and regression artifact for the exact tested candidate and
hosted result.

The phase-specific suite uses deterministic tick fixtures, NumPy records
matching the MT5 SDK schema, a read-only SDK stub, explicit clocks and SQLite
transaction fault injection.

| Required scenario | Verification |
| --- | --- |
| Intermediate spike | Two snapshots miss the spike. Batch-derived high retains it |
| Same millisecond and duplicate multiplicity | Distinct records survive. The largest observed identical count persists. Ambiguous order, counts and overlap contradictions degrade coverage |
| Overlap, repeat and pagination boundaries | Fingerprints and original receipt times persist. Whole-second pagination preserves boundary cohorts |
| Truncation and pagination budget | A saturated second and exhausted budget cause failures without advancing the cursor |
| Out-of-order and delayed ticks | Journal produces deterministic ordering and records late corrections independently of published bars |
| Historical recovery and restart | Stub disconnect/reconnect resumes capture. Recovery windows exclude affected candles |
| Atomicity | Trigger abort rolls back input, cursor and tick writes. Stale checkpoints and account rebinding are rejected |
| Partial and current candles | Capture gates keep partial and open candles out |
| Broker candles | BID match, mismatch and incomparable evidence. Ask remains unvalidated |
| Clock and timezone | Future timestamps, skew, non-UTC input and inconsistent epoch fields are rejected |
| Session gaps | Explicit full closure distinguished from an unexplained quiet minute |
| No lookahead and deterministic replay | Pre-availability read excludes the candle. Prefix and full replay preserve identical published bars and late corrections remain separate |
| Execution isolation and baseline | Capture database has no signal table and exports ineligible diagnostics. Candidate allowlist protects inherited research, snapshots, dashboard and execution |

Full regression includes the Phase 05C Python suite, Phase 05A smokes, legacy
web parity and fixture comparison, dashboard unit tests and browser flows.
Hosted Actions exercises these gates without an MT5 installation or broker
credentials. Owner UAT, live licensing, historical validation and profitability
require evidence outside this suite.
