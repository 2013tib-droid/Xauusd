# Phase 05C read-only market data

Base candidate `fc9645aec861b0593cba9b635df312f817e4d5a9`. Candidate branch `codex/phase-05c-live-market-data`. Phase 05B Owner UAT is deferred and pending.

The Phase 05C collector records normalized UTC quote observations, lifecycle events and quality outcomes. It builds diagnostic closed bid/ask candles for M1, M5 and M15, preserves committed candles across restart, and reconstructs captures in offline replay. The dashboard exposes the read-only projection at `/market-data` when a Phase 05C journal is configured. The signed-in MT5 terminal is an optional owner-side dependency. Its captured prices are latest snapshots and can omit intermediate quotes.

| Verdict area | Status |
| --- | --- |
| Market data adapter engineering | Implemented and tested with generated fixtures and MT5 SDK stubs |
| Data quality and safety | Fixture-verified. Phase 05C has no execution output |
| Live provider qualification | Blocked pending provider terms and owner-side evidence |
| Live connectivity | Unverified. An authenticated owner-side Windows MT5 demo terminal is required |
| Dashboard integration | Implemented as an opt-in read-only view alongside the synthetic v2 dashboard |
| Owner UAT | Pending and explicitly deferred for Phase 05B |
| Historical validation | Blocked. Historical data qualification remains blocked |
| Live trading | Disabled |
| Profitability | Unverified |

For an owner-side run, confirm capture rights and exact XAU/USD demo symbol, configure a local MT5 terminal with Python trading disabled, then record sanitized connectivity and data-quality observations. Detailed commands are in the deployment runbook. The GitHub workflow checks the exact candidate SHA and uses synthetic fixtures throughout.

- [Architecture decision record](../docs/PHASE_05C_ARCHITECTURE.md)
- [Windows and deployment runbook](../docs/PHASE_05C_WINDOWS_DEPLOYMENT.md)
- [Provider evaluation](PHASE_05C_PROVIDER_EVALUATION.md)
- [Test report](PHASE_05C_TEST_REPORT.md)
