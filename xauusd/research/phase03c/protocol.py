"""Chronological split planning and acceptance, without historical I/O."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from hashlib import sha256
from math import isfinite
import json
from operator import eq, ge, gt, le
from pathlib import Path

from ..market import UTC, utc


HOLDOUT_START = datetime(2025, 1, 1, tzinfo=UTC)


class Blocked(RuntimeError):
    pass


def qualification_gate(source, *, holdout=False):
    if holdout:
        raise Blocked("FINAL_HOLDOUT_LOCKED")
    if type(source) is not str or source != "synthetic":
        raise Blocked("HISTORICAL_QUALIFICATION_UNAVAILABLE")


def formal_qualification():
    """Historical evidence verification is unavailable in this phase."""
    return "NO QUALIFIED STRATEGY"


def load_config(path=None):
    path = Path(path) if path is not None else Path(__file__).resolve().parents[3] / "configs/phase_03c.v2.json"
    with path.open(encoding="utf-8") as handle:
        cfg = json.load(handle)
    if cfg["version"] not in ("1.0.0", "2.0.0"):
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
    if holdout[0] != HOLDOUT_START:
        raise Blocked("FINAL_HOLDOUT_LOCKED")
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


def guard_fold(fold, source):
    qualification_gate(source)
    if type(fold) is not Fold or fold not in folds(load_config()):
        raise Blocked("UNAPPROVED_FOLD")


@dataclass(frozen=True)
class Observation:
    available_at: datetime
    outcome_end: datetime


def partition(fold, observations, *, source):
    """Partition observations by availability and final outcome availability."""
    guard_fold(fold, source)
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


def valid_acceptance_number(name, value, *, threshold=False):
    if name in ("trades", "leakage"):
        return type(value) is int and value >= 0
    if type(value) not in (int, float):
        return False
    if name == "profit_factor" and value == float("inf") and not threshold:
        return True
    try:
        finite = isfinite(value)
    except OverflowError:
        return False
    if not finite:
        return False
    if name == "dsr" or (threshold and name == "drawdown"):
        return 0 <= value <= 1
    if name in ("profit_factor", "drawdown"):
        return value >= 0
    return True


def evaluate(metrics, thresholds):
    """Compare numbers only. Formal qualification has a separate closed gate."""
    operators = dict(expectancy=gt, profit_factor=ge, trades=ge, sharpe=ge, drawdown=le,
                     dsr=ge, expectancy_lower=gt, stress_expectancy=gt, leakage=eq)
    if set(thresholds) != set(operators) or any(
            not valid_acceptance_number(name, value, threshold=True)
            for name, value in thresholds.items()):
        raise ValueError("invalid acceptance thresholds")
    results = {}
    for name, op in operators.items():
        value = metrics.get(name)
        if valid_acceptance_number(name, value):
            results[name] = "PASS" if op(value, thresholds[name]) else "FAIL"
        else:
            results[name] = "NOT COMPUTABLE"
    return ("THRESHOLDS MET" if all(v == "PASS" for v in results.values())
            else "THRESHOLDS NOT MET"), results


def warmup_inputs(fold, events, *, availability, source):
    """Yield only feature inputs available strictly before the first scored instant."""
    guard_fold(fold, source)
    cutoff = fold.test_start + fold.embargo
    timed = ((utc(availability(event)), event) for event in events)
    return [event for stamp, event in sorted(timed, key=lambda item: item[0])
            if cutoff - fold.warmup <= stamp < cutoff]


def run_fold(fold, observations, *, source, train_score, test_score):
    """Non-authoritative legacy callback utility. Use walk_forward.run_fold for evidence."""
    training, testing, _ = partition(fold, observations, source=source)
    winner = select(train_score(tuple(training))) if training else None
    return dict(winner=winner, score=test_score(winner, tuple(testing)) if winner and testing else None,
                training_count=len(training), testing_count=len(testing))
