# Phase 02B INT-CAL engine compatibility

**Compatible on the tested synthetic, frame-aligned M5 and M15 streams.** The unchanged Python loader and backtest and the unchanged JavaScript parser and backtest received byte-identical input in one run per engine. Each recorded the exact exported UTC timestamp sequence.

| Probe | Observed result in both engines |
|---|---|
| Weekend gap at M5 and M15 | A pre-close long remained open across the closure. Balance was still 10,000 at the last pre-close bar. Both engines stopped out at the first reopening bar at its observed bid of 95, through the stop of 98. |
| Same-day scheduled closure | A realized loss of 150 before the closure activated the configured daily loss gate and suppressed a post-reopening signal. Disabling the gate allowed that entry and a later take-profit fill. |
| Cutoff extension | Closed candles and previously completed trades matched the prefix. The truncated control deliberately realized a terminal fill on an outstanding trade, while the extended run later took profit. |

The probes compare the full timestamp, balance, equity and trade/fill outputs for the chosen cases. A deterministic fixture strategy supplies known signals through the public strategy interface. The existing dense-input parity suite provides independent regression coverage for approved strategies and execution behavior.

The compatibility claim covers one continuous run with the engines' existing next-observed-bar, stop and terminal rules. It does not establish sparse-stream parity for every approved strategy, risk setting, holding policy, news blackout, partial fill, or higher-timeframe indicator configuration. In particular, bars-held time stops count observed bars and existing strategies retain their own session labels. The probes establish continuity for the tested open position and same-day loss gate. They do not establish the desired business rules for every reopen or week rollover. Native M1 latency beyond its close, non-frame-aligned internal boundaries and calendar changes published during the window are outside the admitted profile.
