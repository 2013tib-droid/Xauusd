"""Reproducible comparison on generated v1 strategy scenarios."""

from argparse import ArgumentParser
from collections import Counter
from dataclasses import asdict
from datetime import timedelta
import json
from pathlib import Path

from xauusd.engine import CONTRACT_SIZE

from ..config import EXPERIMENTS, TIMEFRAMES, load_config as load_strategy
from ..market import Candle, OHLC, Quote
from ..replay import Replay as Legacy
from ..synthetic import INITIAL_EQUITY, SCENARIOS, clear_synthetic_news, event_stream, fixtures
from .execution import Replay
from .metrics import breakdown, equity_metrics, exposure, observed_intraday_drawdown, trade_metrics
from .protocol import digest, evaluate, formal_qualification, load_config, qualification_gate
from .statistics import cost_stress


def generated_stream(bars, resolution):
    events = [(b.available_at, 1, b) for b in bars]
    for bar in bars:
        for i in range(int((bar.closes_at - bar.opens_at).total_seconds()) // 60):
            stamp = bar.opens_at + timedelta(minutes=i)
            # Build both fine streams from the same ordered synthetic path.
            last = stamp + timedelta(minutes=1) == bar.closes_at
            path = [(bar.bid.open, bar.ask.open)]
            if i == 0:
                path += [(bar.bid.high, bar.ask.high), (bar.bid.low, bar.ask.low)]
            if last:
                path.append((bar.bid.close, bar.ask.close))
            if resolution == "M1":
                def ohlc(column):
                    return OHLC(column[0], max(column), min(column), column[-1])

                close = stamp + timedelta(minutes=1)
                minute = Candle(stamp, close, close, *(ohlc(column) for column in zip(*path)))
                events.append((close, 0, minute))
                path = path[:1]
            for j, (bid, ask) in enumerate(path):
                tick = stamp + timedelta(seconds=j * 15)
                events.append((tick, 2, Quote(tick, bid, ask)))
    return sorted(events, key=lambda event: event[:2])


def legacy_summary(events, strategy_cfg):
    entries = {e["trade_id"]: e for e in events if e["event"] == "ENTRY"}
    closed = [e for e in events if e["event"] == "EXIT"]
    net = sum(
        entries[e["trade_id"]]["lot"] * (
            (1 if entries[e["trade_id"]]["direction"] == "LONG" else -1)
            * (e["price"] - entries[e["trade_id"]]["reference_price"]) * CONTRACT_SIZE
            - strategy_cfg.commission_per_lot
        )
        for e in closed
    )
    return dict(trades=len(closed), net_pnl=net, incomplete=len(entries) - len(closed))


def registry(source_sha):
    qualification_gate("synthetic")
    cfg = load_config()
    strategy_cfg = load_strategy(Path(__file__).resolve().parents[3] / "configs" / cfg["strategy_config"])
    verdict, criteria = evaluate({}, cfg["acceptance"])
    result = dict(purpose="SYNTHETIC_SOFTWARE_CORRECTNESS", fixture_version="1.0.0", source_sha=source_sha,
                  config_hash=digest(cfg), strategy_config_hash=strategy_cfg.hash, experiments=[],
                  historical_validation="BLOCKED", profitability="NOT VERIFIED",
                  historical_acceptance=formal_qualification(), numerical_acceptance=verdict,
                  cost_stress_method="FIXED_FILL_SENSITIVITY", criteria=criteria)
    for timeframe in TIMEFRAMES:
        for scenario in SCENARIOS:
            bars = list(fixtures(scenario, timeframe))
            for resolution in ("legacy", "M1", "tick"):
                stream = ([(None, None, event) for event in event_stream(bars)] if resolution == "legacy"
                          else generated_stream(bars, resolution))
                serialized = json.dumps([(kind, asdict(event)) for _, kind, event in stream],
                                        default=lambda stamp: stamp.isoformat())
                dataset_hash = digest(json.loads(serialized))
                for strategy in EXPERIMENTS:
                    kwargs = dict(initial_equity=INITIAL_EQUITY, news=clear_synthetic_news)
                    if resolution == "legacy":
                        run = Legacy(strategy_cfg, timeframe, strategy, **kwargs)
                    else:
                        options = cfg["execution"]
                        run = Replay(strategy_cfg, timeframe, strategy, resolution=resolution,
                                     entry_wait=timedelta(seconds=options["entry_wait_seconds"]),
                                     tick_gap=timedelta(seconds=options["tick_gap_seconds"]), **kwargs)
                    marks = []
                    event_marks = []
                    next_day = bars[0].opens_at.replace(hour=0, minute=0, second=0, microsecond=0)
                    for observed_at, kind, event in stream:
                        if resolution != "legacy":
                            while next_day <= observed_at:
                                marks.append((next_day, run.equity()))
                                next_day += timedelta(days=1)
                        if kind == 0:
                            run.feed_minute(event)
                        else:
                            run.feed(event)
                        if resolution != "legacy":
                            event_marks.append((observed_at, run.equity()))
                    if resolution != "legacy":
                        run.finish(bars[-1].closes_at)
                    events = run.execution.events if resolution == "legacy" else run.events
                    identity = dict(strategy=strategy, timeframe=timeframe, resolution=resolution,
                                    scenario=scenario, dataset_hash=dataset_hash)
                    if resolution == "legacy":
                        metrics = legacy_summary(events, strategy_cfg)
                    else:
                        metrics = dict(trade_metrics(run.trades),
                                       **equity_metrics(marks, periods_per_year=cfg["statistics"]["periods_per_year"]),
                                       exposure=exposure(run.intervals(), bars[0].opens_at, bars[-1].closes_at),
                                       incomplete=int(run.position is not None),
                                       drawdown_scope="DAILY_UTC",
                                       observed_intraday_drawdown=observed_intraday_drawdown(event_marks))
                    result["experiments"].append(dict(
                        **identity, experiment_id=digest(dict(**identity, config=result["config_hash"],
                                                              strategy_config=strategy_cfg.hash, source=source_sha)),
                        events=dict(Counter(e["event"] for e in events)),
                        fallbacks=dict(Counter(e["fallback"] for e in events if e.get("fallback"))),
                        ambiguous_fills=sum(e.get("ambiguous", False) for e in events),
                        reasons=dict(Counter(e["reason"] for e in events if "reason" in e)),
                        metrics=metrics,
                        breakdown=breakdown(run.trades) if resolution != "legacy" else None,
                        cost_stress=cost_stress(run.trades) if resolution != "legacy" else None))
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(registry(args.source_sha), indent=2, sort_keys=True, allow_nan=False) + "\n",
                           encoding="utf-8")


if __name__ == "__main__":
    main()
