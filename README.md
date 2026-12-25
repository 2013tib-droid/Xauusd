# XAUUSD QuantLab

[Bahasa Indonesia](README.id.md) · [Architecture](docs/oss/ARCHITECTURE.md) · [Limitations](docs/oss/LIMITATIONS.md)

QuantLab is a quantitative research framework for gold priced in US dollars (XAUUSD).
It lets researchers inspect how strategy rules, position sizing and execution costs
affect simulated outcomes on five-minute (M5) and fifteen-minute (M15) bars.

**No strategy has qualified. Profitability remains unverified.** Phase 04 is blocked,
the historical pilot is NO-GO, and actionable signals and live trading are unauthorized.
The [Master Log](XAUUSD_MASTER_PROJECT_LOG.md) and [blocker matrix](reports/XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md)
record the decisions and outstanding evidence. No open-source license has been approved.

## Explore the framework

With CPython 3.12, create a fresh environment using `python3 -m venv .venv`
and activate it in Bash with `source .venv/bin/activate`.
See the [English installation, expected output and reproduction guide](docs/oss/QUICKSTART_EN.md)
([original Indonesian quickstart](docs/oss/QUICKSTART.md)).

From the repository root in an activated Python virtual environment, use generated M15 bars.

```bash
python3 -m pip install -r requirements.txt
python3 -m pip check
python3 -m examples.oss.candles
```

The example checks continuity and availability at close for 321 generated bars. Its output provides no
evidence of market performance. Leave private data and the holdout untouched.

| Research question | Where to look |
| --- | --- |
| How do timestamps and bar quality affect the inputs? | [Data conventions](docs/DATA.md) and [CSV diagnostics](xauusd/cekdata.py) |
| Which rules generate candidates? | [Breakout, trend and liquidity strategies](xauusd/strategies/) and the [binding M15 plan](docs/TRADING_PLAN.md) |
| How are fills and results calculated? | [Python engine](xauusd/engine.py), [metrics](xauusd/metrics.py) and [browser implementation](web/js/) |
| How is context presented for review? | [Briefing guide](docs/BRIEFING.md) and [journal evaluation](docs/FORWARD_TEST.md) |

## USD 100 research objective

The owner’s directive in Master Log §9 calls for comparing fixed fractional and
equity-based adaptive risk at **0.5%, 1%, 2%, 3%, 5% and 7% per trade** starting
with USD 100. The targets are **win rate >60% and positive expectancy**; neither has been demonstrated.
The study must weigh growth against drawdown, losing streaks, ruin and the
probability of losing half the capital. Minimum lot size alone can make a setup
unaffordable. The 5–7% scenarios are for research only. Execution remains blocked.

## How to interpret a result

The M15 plan sets full risk at 1% of equity, one position at a time, daily and weekly
loss limits of −2R and −4R, and minimum reward of 1.5 times risk. R denotes initial
trade risk. The plan requires closed M15 bars and no open position from 15 minutes
before through 15 minutes after high-impact news (FOMC: 30 before, 60 after).

Section 8 orders validation from separate strategy backtests through documented
demo evaluation, then 30 separately authorized live trades at 0.25% risk before
full risk can be considered. A failed stage requires stepping back.
[The validation criteria](docs/oss/LIMITATIONS.md) explain why a CLI verdict cannot
qualify a strategy. All existing approvals remain required. Stop if evidence or
authorization is missing.

## Contributions and distribution rights

Share synthetic examples only within the approved scope. Report security concerns privately.
Public visibility is not a distribution license. The proposed grant and publication remain blocked pending clearance.

- [Contributing (English)](docs/oss/CONTRIBUTING_EN.md) · [Indonesian policy](CONTRIBUTING.md)
- [Security (English)](docs/oss/SECURITY_EN.md) · [Indonesian policy](SECURITY.md)
- [Apache-2.0 preparation — not a license grant](docs/oss/APACHE_2_READINESS.md) · [Licensing inventory (ID)](docs/oss/LEGAL_AND_LICENSING.md)
- [Data distribution](docs/oss/DATA_DISTRIBUTION_POLICY.md)
- [Public exposure](docs/oss/PUBLIC_EXPOSURE_POLICY.md)
- [Release policy](docs/oss/RELEASE_POLICY.md)
