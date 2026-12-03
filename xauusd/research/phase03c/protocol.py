"""Chronological split planning and acceptance, without historical I/O."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from hashlib import sha256
from math import isfinite
import json
from operator import eq, ge, gt, le
from pathlib import Path

from ..market import UTC, utc


class Blocked(RuntimeError):
    pass


def qualification_gate(source, *, holdout=False):
    if holdout:
        raise Blocked("FINAL_HOLDOUT_LOCKED")
    if source != "synthetic":
        raise Blocked("HISTORICAL_QUALIFICATION_UNAVAILABLE")


def load_config(path=None):
    path = Path(path) if path is not None else Path(__file__).resolve().parents[3] / "configs/phase_03c.v1.json"
    with path.open(encoding="utf-8") as handle:
        cfg = json.load(handle)
    if cfg["version"] != "1.0.0":
        raise ValueError("unsupported Phase 03C configuration version")
    return cfg


def digest(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Fold:
    train_start: datetime
    test_start: datetime
    test_end: datetime
    embargo: timedelta
    warmup: timedelta


def shift_month(stamp, months):
    year, month = divmod(stamp.year * 12 + stamp.month - 1 + months, 12)
    return stamp.replace(year=year, month=month + 1)


def month_boundary(value):
    day = date.fromisoformat(value)
    if day.day != 1:
        raise ValueError("split boundaries must be first days of UTC months")
    return datetime.combine(day, datetime.min.time(), UTC)


def folds(config):
    development, validation, holdout = [tuple(map(month_boundary, config[name]))
                                         for name in ("development", "validation", "holdout")]
    knobs = config["walk_forward"]
    train, test = knobs["train_months"], knobs["test_months"]
    embargo, warmup = (timedelta(days=knobs[name]) for name in ("embargo_days", "warmup_days"))
    if (not development[0] < development[1] == validation[0] < validation[1] == holdout[0] < holdout[1]
            or min(train, test) < 1 or min(embargo, warmup) < timedelta()):
        raise ValueError("invalid chronological windows")
    start = validation[0]
    while (end := shift_month(start, test)) <= validation[1]:
        first = shift_month(start, -train)
        if first < development[0] or start + embargo >= end or first >= start - embargo:
            raise ValueError("fold exceeds development bounds or embargo exhausts a window")
        yield Fold(first, start, end, embargo, warmup)
        start = end


@dataclass(frozen=True)
class Observation:
    available_at: datetime
    outcome_end: datetime


def partition(fold, observations, *, source):
    """Partition observations by availability and final outcome availability."""
    qualification_gate(source)
    rows = list(observations)
    train, test, warmup = [], [], []
    for row in sorted(rows, key=lambda row: utc(row.available_at)):
        start, end = utc(row.available_at), utc(row.outcome_end)
        if end < start:
            raise ValueError("outcome availability precedes observation")
        if fold.train_start <= start <= end < fold.test_start - fold.embargo:
            train.append(row)
        if fold.test_start + fold.embargo <= start <= end < fold.test_end:
            test.append(row)
        if fold.test_start + fold.embargo - fold.warmup <= start < fold.test_start + fold.embargo:
            # Return feature availability only. The caller must replay raw, causal inputs.
            warmup.append(start)
    return train, test, warmup


def select(training_scores):
    """Highest finite training score, with ascending stable candidate ID on ties."""
    valid = [(name, score) for name, score in training_scores.items()
             if score is not None and isfinite(score)]
    return min(valid, key=lambda item: (-item[1], item[0]))[0] if valid else None


def evaluate(metrics, thresholds):
    operators = dict(expectancy=gt, profit_factor=ge, trades=ge, sharpe=ge, drawdown=le,
                     dsr=ge, expectancy_lower=gt, stress_expectancy=gt, leakage=eq)
    if set(thresholds) != set(operators) or any(not isfinite(value) for value in thresholds.values()):
        raise ValueError("invalid acceptance thresholds")
    results = {}
    for name, op in operators.items():
        value = metrics.get(name)
        if (isinstance(value, (int, float)) and
                (isfinite(value) or (name == "profit_factor" and value == float("inf")))):
            results[name] = "PASS" if op(value, thresholds[name]) else "FAIL"
        else:
            results[name] = "NOT COMPUTABLE"
    return ("QUALIFIED" if all(v == "PASS" for v in results.values()) else "NO QUALIFIED STRATEGY"), results


def warmup_inputs(fold, events, *, availability, source):
    """Yield only feature inputs available strictly before the first scored instant."""
    qualification_gate(source)
    cutoff = fold.test_start + fold.embargo
    timed = ((utc(availability(event)), event) for event in events)
    return [event for stamp, event in sorted(timed, key=lambda item: item[0])
            if cutoff - fold.warmup <= stamp < cutoff]


def run_fold(fold, observations, *, source, train_score, test_score):
    """Callbacks receive chronological data; selection occurs before scoring test rows."""
    training, testing, _ = partition(fold, observations, source=source)
    winner = select(train_score(tuple(training))) if training else None
    return dict(winner=winner, score=test_score(winner, tuple(testing)) if winner and testing else None,
                training_count=len(training), testing_count=len(testing))
