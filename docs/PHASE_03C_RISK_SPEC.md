# Phase 03C portfolio risk specification

The XAUUSD portfolio decision surface is `Portfolio.mark`, `reserve`, and `release` in `xauusd.research.phase03c.portfolio`. The caller serializes these steps in a single account actor and supplies a current equity mark and one batch per arbitration instant. A successful reservation occupies capacity until release following cancel, reject, or close confirmation. Repeated order IDs are rejected. Simultaneous signals are sorted lexicographically by strategy, timeframe, and unique order ID. Entry decisions made by this actor have no effect on standalone replays.

| Proposal | Default |
|---|---:|
| Trade planned-risk cap | 0.25% of marked equity |
| Aggregate open planned-risk cap | 0.25% of marked equity |
| Global concurrent position cap | 1 |
| Daily loss lock | 1% |
| Weekly loss lock | 3% |

Marked equity is cash equity after realized PnL and booked costs plus unrealized liquidation PnL net of estimated remaining costs. Planned loss is the stop loss in dollars including modeled costs. Actual gap and slippage loss can exceed this amount. The caller supplies a marked equity value from which entry risk is capped with a fixed fractional rule, independent of loss streak. Pending orders count as open exposure for admission. A second XAUUSD position is rejected, including add-ons, averaging down, and hedged entries.

All periods use UTC. Days change at 00:00 and ISO weeks change Monday at 00:00. Supply marks at boundaries when possible. The previous observed equity anchors each new period and the first observed equity initializes the account. This attributes a mark change across a boundary to the new period. Loss is equity change from period start, including realized and unrealized PnL. A breach at or beyond either percentage latches the corresponding lock until its reset. A lock gates entries and does not close a live position. Restart and broker reconciliation require external persistence and venue integration. Deposits and withdrawals require caller-side adjustment before computing strategy equity.
