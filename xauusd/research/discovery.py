"""Read-only taxonomy of the frozen research family and deferred ideas.

This is planning metadata, not a candidate manifest, strategy runner, signal
publisher or qualification result. It cannot register a new trial.
"""

from argparse import ArgumentParser
from dataclasses import dataclass
import json

from .config import EXPERIMENTS, TIMEFRAMES, load_config
from .strategies import ROUTES, STRATEGIES


@dataclass(frozen=True)
class Hypothesis:
    family: str
    strategy_id: str
    rule: str


_FROZEN = (
    Hypothesis("trend_following", "S01", "EMA reclaim with H1 trend filter"),
    Hypothesis("mean_reversion", "S02", "Bollinger reentry with H1 ranging filter"),
    Hypothesis("volatility_breakout", "S03", "Contraction and Donchian breakout"),
    Hypothesis("session_based", "S04", "Asian range crossing"),
    Hypothesis("market_regime", "S05", "Regime router with deterministic arbitration"),
)


def inventory():
    """Return the planning inventory, refusing to silently enlarge the family."""
    expected_ids = tuple(h.strategy_id for h in _FROZEN)
    if EXPERIMENTS != expected_ids or TIMEFRAMES != (5, 15):
        raise ValueError("frozen taxonomy needs explicit protocol reconciliation")
    if (set(STRATEGIES) != set(expected_ids[:-1])
            or ROUTES != {"TRENDING": ("S01",), "RANGING": ("S02",),
                          "VOLATILITY_EXPANSION": ("S03", "S04")}):
        raise ValueError("strategy implementation registry needs reconciliation")

    families = [
        {
            "family": h.family,
            "strategy_id": h.strategy_id,
            "rule": h.rule,
            "research_status": "REGISTERED_SYNTHETIC_ONLY",
            "candidate_ids": [f"{h.strategy_id}-M{tf}" for tf in TIMEFRAMES],
        }
        for h in _FROZEN
    ]
    families.append({
        "family": "liquidity_sweep",
        "strategy_id": None,
        "rule": "Legacy SMC (sweep, MSS, FVG); not a registered Phase 03C hypothesis",
        "research_status": "DEFERRED_NOT_REGISTERED",
        "candidate_ids": [],
        "dependency": "Separate prospective protocol and owner authorization",
        "legacy_reference": "xauusd/strategies/smc.py",
    })
    return {
        "schema_version": 1,
        "purpose": "DISCOVERY_PLANNING_METADATA_ONLY",
        "strategy_config_hash": load_config().hash,
        "registered_candidate_count": sum(len(f["candidate_ids"]) for f in families),
        "qualification": "NO QUALIFIED STRATEGY",
        "historical_execution": "BLOCKED",
        "families": families,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(inventory(), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
