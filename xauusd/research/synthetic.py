"""Generated software-correctness scenarios and their experiment registry."""

from argparse import ArgumentParser
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path

from .config import EXPERIMENTS, TIMEFRAMES, canonical_json, load_config
from .market import Candle, OHLC, Quote, UTC
from .replay import Replay
from .risk import NewsStatus

FIXTURE_VERSION = "1.0.0"
START = datetime(2026, 3, 26, tzinfo=UTC)
INITIAL_EQUITY = 10_000.0


def clear_synthetic_news(timestamp):
    return NewsStatus.CLEAR


def candle(opens, minutes, close, *, half_range=0.5, spread=0.02, bid_high=None, bid_low=None):
    closed = opens + timedelta(minutes=minutes)
    high = bid_high if bid_high is not None else close + half_range
    low = bid_low if bid_low is not None else close - half_range
    return Candle(opens, closed, closed, OHLC(close, high, low, close),
                  OHLC(close + spread, high + spread, low + spread, close + spread))


def fixtures(name, minutes):
    step = timedelta(minutes=minutes)
    hour = 5 if name == "donchian_expansion" else 7
    anchor = datetime(2026, 3, 29, hour, tzinfo=UTC)  # 07:00 UTC = 08:00 London after DST shift
    warmup = (anchor - START) // step
    direction = -1 if name == "bearish_reclaim" else 1
    trend = name in ("bullish_reclaim", "bearish_reclaim")
    volatility = name in ("donchian_expansion", "wick_only", "london_expansion")
    for i in range(warmup + 5):
        base = 2000 + (i * 0.05 * direction if trend else 0)
        wide = name == "london_only" or (volatility and i < warmup - 18)
        width = 5 if wide else 0.5
        high = None
        if trend and i == warmup:
            base -= 3 * direction
        if name == "bollinger_reentry" and i == warmup:
            base -= 2
        if name in ("donchian_expansion", "london_expansion") and i >= warmup:
            base += 24
        if name == "london_only" and i >= warmup:
            base += 45
        if name == "wick_only" and i == warmup:
            high = base + 24
        yield candle(START + i * step, minutes, base, half_range=width, bid_high=high)


SCENARIOS = {
    "bullish_reclaim": ("S01", "LONG"),
    "bearish_reclaim": ("S01", "SHORT"),
    "bollinger_reentry": ("S02", "LONG"),
    "donchian_expansion": ("S03", "LONG"),
    "wick_only": (None, None),
    "london_expansion": ("S03", "LONG"),
    "london_only": ("S04", "LONG"),
}


def event_stream(bars):
    """Create executable opens as separate events, in availability order."""
    events = [
        ((bar.opens_at, 1, bar.opens_at), Quote(bar.opens_at, bar.bid.open, bar.ask.open))
        for bar in bars
    ]
    events.extend(((bar.available_at, 0, bar.opens_at), bar) for bar in bars)
    return [event for _, event in sorted(events, key=lambda pair: pair[0])]


def digest(value):
    return sha256(canonical_json(value).encode()).hexdigest()


def run_suite(cfg, source_sha):
    """Replay every registered strategy on the same independent fixture accounts."""
    registry = {
        "fixture_version": FIXTURE_VERSION, "purpose": "SYNTHETIC_SOFTWARE_CORRECTNESS",
        "source_sha": source_sha, "config_hash": cfg.hash, "configuration": asdict(cfg),
        "initial_equity_usd": INITIAL_EQUITY, "news_fixture": "CONSTANT_CLEAR_V1", "experiments": [],
    }
    for minutes in TIMEFRAMES:
        for scenario in SCENARIOS:
            events = event_stream(list(fixtures(scenario, minutes)))
            input_hash = fixture_hash(events)
            for strategy in EXPERIMENTS:
                registry["experiments"].append(
                    experiment(cfg, minutes, strategy, scenario, events, input_hash)
                )
    return registry


def experiment(cfg, minutes, strategy, scenario, events, input_hash, *, calendar=None):
    replay = Replay(cfg, minutes, strategy, initial_equity=INITIAL_EQUITY,
                    news=clear_synthetic_news, calendar=calendar)
    for event in events:
        replay.feed(event)
    trace = [signal.as_json() for signal in replay.signals]
    return {
        "strategy_id": strategy, "timeframe": f"M{minutes}", "scenario": scenario,
        "config_hash": cfg.hash, "fixture_hash": input_hash,
        "directions": dict(Counter(s.direction for s in replay.signals)),
        "sources": dict(Counter(s.source_strategy_id for s in replay.signals if s.risk)),
        "events": dict(Counter(e["event"] for e in replay.execution.events)),
        "open_positions": len(replay.execution.positions),
        "pending_entry": replay.pending is not None,
        "trace_hash": digest([trace, replay.execution.events]),
    }


def fixture_hash(events):
    rows = [asdict(event) for event in events]
    for row in rows:
        if row.get("available_at") is None:
            row.pop("available_at", None)
    payload = json.dumps(rows, default=datetime.isoformat,
                         sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(payload.encode()).hexdigest()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    cfg = load_config(args.config) if args.config else load_config()
    registry = run_suite(cfg, args.source_sha)
    args.output.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n")
    print(f"Recorded {len(registry['experiments'])} synthetic experiments; config {cfg.hash}")


if __name__ == "__main__":
    main()
