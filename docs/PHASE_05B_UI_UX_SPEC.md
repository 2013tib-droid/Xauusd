# XAUUSD QuantLab · Phase 05B UI/UX

The responsive terminal is a read-only surface for Phase 05A execution v2. It uses an English UI, a charcoal palette, gold branding and monospace market figures. BUY is green, SELL is red, NO TRADE is gray, and pending, expired or unverified windows use amber. Every state also has a text label.

| View | Information and interaction |
| --- | --- |
| Overview | Last received bid, ask, spread, source, age and feed status. M1/M5/M15/H1 closed bid candles, with a keyboard-accessible inspection panel. Shows the newest publication batch for each timeframe by journal order. Simultaneous publications appear as equally weighted disclosures. Explore all series through Signals. |
| Signals | M5 and M15 each contain Trend Following, Mean Reversion, Volatility Breakout, Session Breakout and Regime Adaptive. Publication and current eligibility appear on separate labeled rows. |
| History | Forward journal order with Previous/Next, timeframe and strategy filters, and a native details dialog. UTC and Asia/Jakarta change display timestamps. The dialog includes signal, experiment and configuration identity and immutable reason codes. |
| Research | Engineering readiness, historical qualifications, strategy qualification, live connectivity, trading and profitability gates. |
| System | Fixture transport, circuit and health, calendar/news, account readiness, server timestamps, event count, baseline, config and execution version. |

The sidebar becomes bottom navigation at 740 px. Market information and diagnostics stack at narrow widths. Controls follow DOM tab order, focus is visible, and the details dialog supports Escape. The clock and direction accents communicate status alongside their labels. A displayed historical plan is distinctly labeled and stays separate from the validated reference. Missing values are marked with an em dash or an empty-state message. The top status bar reports loading, stale feed, retry/revalidation, errors and browser disconnection.
