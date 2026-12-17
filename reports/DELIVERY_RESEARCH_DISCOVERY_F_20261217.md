# Paket F · Strategy discovery inventory

Basis main `4bf945bcdcaca7ee54fd67b78f6ef3c3f5958fc3` (#124).

## Delivery

Phase 03B/03C already provides causal strategy rules, configuration hashing,
a frozen candidate manifest, and the integrated walk-forward registry.
The Pre-VPS C fixture exercises all 10 candidates across eight folds.
This package does not reimplement those mechanisms.

The new read-only taxonomy makes the registered families and the deferred
liquidity-sweep idea discoverable together for research planning. It refuses
family, timeframe, implementation registry or regime-route drift instead of
silently adding trials.

| Family | Phase 03C identity |
|---|---|
| Trend following | S01-M5, S01-M15 |
| Mean reversion | S02-M5, S02-M15 |
| Volatility breakout | S03-M5, S03-M15 |
| Session-based | S04-M5, S04-M15 |
| Regime router | S05-M5, S05-M15 |
| Liquidity sweep | Deferred; legacy SMC exists, not in the frozen family |

Do not promote the legacy liquidity-sweep implementation to a sixth trial
family without a separate prospective protocol and owner authorization.
New parameter search, additional trials, and promotion of any strategy
remain outside this package.

## Reproduction

From a clean checkout:

```sh
python -m xauusd.research.discovery
python -m unittest discover -s tests -p test_research_discovery.py
```

Five focused tests passed on Python 3.12.16 using the exact source files
(config, strategies, research package init and configuration JSON) retrieved
from the baseline plus the new module and tests; the local checkout is
partial. CLI JSON parsing and compilation passed. Full suite and GitHub CI
are not part of this local result.

Output is planning metadata only, with candidate IDs and config digest;
it is neither a candidate manifest nor performance evidence. No market
inputs, strategy decisions, orders, holdout access, backtests, gate changes
or qualification claims. The historical/pilot/trading decision is unchanged.
