# Phase 02B-HDR decision

**NO QUALIFIED PROVIDER. Phase 04 empirical strategy validation remains unauthorized.**

HistData is the strongest accessible diagnostic candidate. It supplies actual paired quote ticks and repeatable private sampling. The reacquired November M1 snapshot stops on November 13 and reproduces 749 conflicting UTC minute groups. The project needs full-period evidence, resolution of those conflicts, a dated feed calendar, an independent reference and verified usage rights.

Dukascopy JForex is the preferred alternative for recovering a direct documented feed. The tested unauthenticated routes did not deliver market payloads. XM is the preferred target-broker execution reference if the owner has an appropriate account. OANDA bid/ask candles are another candidate for cross-source price checks. Receipt of two-sided OHLC does not establish the historical intrabar quote sequence.

Sepaul's pinned bid series can support a diagnostic comparison. The known public extent, anonymous broker and unverified upstream grant preclude full qualification. Market Data Lab lacks the verified November endpoint and documented transformation and rights. EV lacks verified full M1 coverage and upstream permissions. TrueFX has no established XAUUSD offering, and Tick Data Suite inherits the source-specific gates. [Provider discovery](PHASE_02B_HDR_PROVIDER_DISCOVERY.md)

**Engineering verdict · local regression PASS.** The accepted-export guard remained closed. CI and independent review are separate checks. [Test and QA handoff](PHASE_02B_HDR_INDEPENDENT_QA_HANDOFF.md)

## Next actions

1. Obtain a refreshed complete November ZIP and provider disposition of conflicting prices, acquisition and storage permission, exact upstream feed definition, and dated historical sessions and exceptions from HistData.
2. Use an owner-authorized Dukascopy JForex GMT export or the XM procedure in the handoff. Validate clock, instrument, effective-dated schedule, quote order, archive completeness and rights before authorizing backfill.
3. Establish a genuinely independent reference and resolve material discrepancies. Re-run the existing coverage, export and execution gates over the full 83 months and submit the evidence for independent QA before any Phase 04 authorization.
