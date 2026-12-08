"""IQA market calendar fixture with explicit publication dates and no padding."""

from argparse import ArgumentParser
from datetime import datetime, timedelta
import json
from pathlib import Path

from .calendar import Closure, MarketCalendar
from .config import EXPERIMENTS, TIMEFRAMES, load_config
from .market import UTC
from .synthetic import candle, digest, event_stream, experiment, fixture_hash, run_suite

START = datetime(2026, 1, 5, tzinfo=UTC)
FIXTURE_DAYS = 14
TEST_HOLIDAY = 3  # Index from START, no real-world calendar meaning.


def closure_fixture(minutes, *, lose_one=False):
    calendar = MarketCalendar(tuple(
        Closure(
            START + timedelta(days=i, hours=start_hour),
            START + timedelta(days=i + 1),
            START - timedelta(days=1),
        )
        for i in range(FIXTURE_DAYS)
        for start_hour in (0 if i % 7 >= 5 or i == TEST_HOLIDAY else 23,)
    ))
    step = timedelta(minutes=minutes)
    missing = START + timedelta(days=8, hours=12)
    bars = []
    for i in range(timedelta(days=FIXTURE_DAYS) // step):
        t = START + step * i
        if calendar.covers(t, t + step, t) or (lose_one and t == missing):
            continue
        price = 2000 + i * 0.015
        # A close pullback and reclaim once the calendar-aware H1 is warmed.
        if t == START + timedelta(days=7, hours=10):
            price -= 4
        bars.append(candle(t, minutes, price))
    return calendar, bars


def updated_registry(cfg, candidate, original):
    registry = run_suite(cfg, candidate)
    registry["original_candidate"] = original
    registry["iqa_fixture_version"] = "1.0.0"
    registry["calendar_basis"] = "EXPLICITLY_SYNTHETIC_KNOWN_AT"
    for minutes in TIMEFRAMES:
        for lose_one in (False, True):
            calendar, bars = closure_fixture(minutes, lose_one=lose_one)
            intervals = [{
                "start": c.start.isoformat(), "end": c.end.isoformat(), "known_at": c.known_at.isoformat(),
            } for c in calendar.closures]
            calendar_hash = digest(intervals)
            registry.setdefault("calendars", {})[calendar_hash] = intervals
            events = event_stream(bars)
            scenario = "scheduled_plus_data_loss" if lose_one else "scheduled_only"
            for strategy in EXPERIMENTS:
                row = experiment(cfg, minutes, strategy, scenario, events, fixture_hash(events),
                                 calendar=calendar)
                row["calendar_hash"] = calendar_hash
                registry["experiments"].append(row)
    return registry


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--original-sha", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    registry = updated_registry(load_config(), args.source_sha, args.original_sha)
    args.output.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n")
    print(f"Recorded {len(registry['experiments'])} synthetic experiments")


if __name__ == "__main__":
    main()
