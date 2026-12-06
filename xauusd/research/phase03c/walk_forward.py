"""Integrated synthetic walk-forward evaluation with owned replay accounts."""

from collections import defaultdict
from hashlib import sha256
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json

from ..market import Candle, OHLC, Quote, utc
from ..synthetic import SCENARIOS
from .inputs import NEWS_POLICY, NewsFixture, Scenario
from .execution import Replay
from .manifest import CandidateManifest
from .metrics import trade_metrics
from .statistics import NOT_COMPUTABLE, block_ci, deflated_sharpe, pbo
from .protocol import Blocked, HOLDOUT_START, digest, formal_qualification, guard_fold, load_config, partition, qualification_gate, select


@dataclass(frozen=True)
class Input:
    """A market event with explicit outcome availability for purging."""

    event: Candle | Quote
    outcome_end: datetime
    sequence: int = 0

    @property
    def available_at(self):
        return self.event.observed_at if type(self.event) is Quote else self.event.available_at

    @property
    def kind(self):
        if type(self.event) is Quote:
            return "quote"
        return "minute" if self.event.closes_at - self.event.opens_at == timedelta(minutes=1) else "candle"

    @property
    def order(self):
        stamp = self.event.timestamp if self.kind == "quote" else self.event.opens_at
        return self.available_at, ("minute", "candle", "quote").index(self.kind), stamp, self.sequence


def _serialize(value):
    return json.loads(json.dumps(value, default=datetime.isoformat, allow_nan=False))


def _inputs(rows, timeframe, fold):
    result = []
    for row in rows:
        if (type(row) is not Input or type(row.event) not in (Candle, Quote)
                or type(row.sequence) is not int or row.sequence < 0):
            raise ValueError("expected typed market input")
        event = row.event
        end = utc(row.outcome_end)
        # Only a pre-holdout candle closing exactly on fold 8's exclusive edge
        # can be discarded here. No price or feature value is consumed.
        if (type(event) is Candle and fold.test_end == HOLDOUT_START
                and event.opens_at < HOLDOUT_START == event.closes_at == row.available_at
                and end >= HOLDOUT_START):
            continue
        if max(row.available_at, end) >= HOLDOUT_START:
            qualification_gate("synthetic", holdout=True)
        if end < row.available_at:
            raise ValueError("outcome availability precedes observation")
        if type(event) is Candle:
            if (type(event.bid) is not OHLC or type(event.ask) is not OHLC
                    or row.sequence != 0 or not event.valid_interval(1 if row.kind == "minute" else timeframe)):
                raise ValueError("invalid candle interval or representation")
        result.append(Input(event, end, row.sequence))
    ordered = sorted(result, key=lambda row: row.order)
    if any(a.order == b.order for a, b in zip(ordered, ordered[1:])):
        raise ValueError("duplicate event identity")
    return ordered


def _daily_realized(trades, start, end, equity):
    """Aligned UTC realized-balance returns for diagnostics on synthetic inputs."""
    by_day = defaultdict(float)
    for trade in trades:
        by_day[trade["closed"].date()] += trade["net"]
    returns = []
    day = start.date()
    last = (end - timedelta(microseconds=1)).date()
    while day <= last:
        pnl = by_day[day]
        if equity <= 0:
            return []
        returns.append(pnl / equity)
        equity += pnl
        day += timedelta(days=1)
    return returns


def _attempt(candidate, warmup, scoring, start, end, news):
    cfg, execution = candidate.configurations()
    account = Replay(cfg, candidate.timeframe, candidate.strategy_id,
                     initial_equity=execution.initial_equity, news=news,
                     resolution=execution.resolution,
                     entry_wait=timedelta(seconds=execution.entry_wait_seconds),
                     tick_gap=timedelta(seconds=execution.tick_gap_seconds))
    # Only the owned feature engine sees warmup. It cannot create signals or orders.
    for row in warmup:
        account.engine.features.update(row.event)
    initial = dict(equity=account.equity(), balance=account.balance,
                   open_positions=int(account.position is not None),
                   pending_orders=int(account.pending is not None), realized_pnl=0,
                   closed_trades=len(account.trades), recorded_events=len(account.events),
                   next_trade_id=len(account.trades) + 1, clock=account.clock,
                   valuation=account.valuation, opening_quote=account.opening,
                   risk_lockout="NOT_APPLICABLE_STANDALONE")
    used = [row for row in scoring if row.kind != "minute" or execution.resolution == "M1"]
    result = dict(
        candidate_id=candidate.candidate_id, candidate_hash=digest(asdict(candidate)),
        strategy_id=candidate.strategy_id, timeframe=candidate.timeframe,
        strategy_config_hash=candidate.strategy_config_hash,
        execution_config_hash=candidate.execution_config_hash, source_sha=candidate.source_sha,
        scoring_start=start.isoformat(), scoring_end_exclusive=end.isoformat(),
        input_hash=digest(_serialize({"warmup": [asdict(row) for row in warmup],
                                      "scoring": [asdict(row) for row in used]})),
        warmup_candles=len(warmup), scoring_events=len(used), account_initialization=initial,
    )
    score, reason = None, None
    try:
        for row in used:
            if row.kind == "minute":
                account.feed_minute(row.event)
            else:
                account.feed(row.event, sequence=row.sequence)
        account.finish(end - timedelta(microseconds=1))
        score = trade_metrics(account.trades)["expectancy_usd"]
    except (ValueError, OverflowError) as exc:
        reason = type(exc).__name__
    entries = [event for event in account.events if event["event"] == "ENTRY"]
    return dict(result, daily_realized_returns=_daily_realized(account.trades, start, end, execution.initial_equity),
                score=score, status="UNSUCCESSFUL" if reason else
                ("UNDEFINED_SCORE" if score is None else "SCORED"), failure_reason=reason,
                censored_open_trade_count=int(account.position is not None),
                censored_pending_order_count=int(bool(account.events)
                                                and account.events[-1].get("reason") == "INPUT_ENDED_PENDING"),
                terminal_balance=account.balance, closed_trade_count=len(account.trades),
                terminal_open_positions=int(account.position is not None),
                first_entry=entries[0] if entries else None,
                trace_hash=digest(_serialize([account.events, account.trades])))


def _train(manifest, training, fold, news):
    attempts = [_attempt(entry, (), training[entry.timeframe], fold.train_start,
                         fold.test_start - fold.embargo, news) for entry in manifest.candidates]
    minimum = load_config()["selection"]["minimum_closed_trades"]
    for row in attempts:
        row["selection_status"] = (
            "INSUFFICIENT_CLOSED_TRADES" if row["closed_trade_count"] < minimum else
            "REPLAY_FAILED" if row["failure_reason"] else "SCORE_AVAILABLE"
        )
    scores = {row["candidate_id"]: row["score"] for row in attempts
              if row["selection_status"] == "SCORE_AVAILABLE" and row["score"] is not None}
    winner = select(scores)
    if winner is None:
        reason = "NO_ELIGIBLE_TRAINING_SCORE"
    elif sum(score == scores[winner] for score in scores.values()) > 1:
        reason = "HIGHEST_TRAINING_SCORE_ASCENDING_ID_TIE_BREAK"
    else:
        reason = "HIGHEST_TRAINING_SCORE"
    return attempts, winner, reason


def _statistics(attempts, *, aligned_family):
    config = load_config()
    policy = config["statistics"]
    minimum = config["selection"]["minimum_closed_trades"]
    matrix, diagnostics = {}, {}
    for row in attempts:
        name = row["candidate_id"]
        returns = row.pop("daily_realized_returns")
        enough = row["closed_trade_count"] >= minimum and not row["failure_reason"] and len(returns) >= 30
        ci = block_ci(returns, block=policy["bootstrap_block"], draws=policy["bootstrap_draws"],
                      seed=policy["seed"]) if enough else NOT_COMPUTABLE
        diagnostics[name] = dict(
            status="AVAILABLE" if ci != NOT_COMPUTABLE else "INSUFFICIENT_SAMPLE",
            mean_daily_return_ci=ci, dsr=NOT_COMPUTABLE)
        if enough:
            matrix[name] = returns
    probability = NOT_COMPUTABLE
    trial_count = config["selection"]["family_size"]
    if aligned_family and len(matrix) == trial_count:
        periods = policy["periods_per_year"]
        sharpes = [mean(values) / stdev(values) * sqrt(periods)
                   for values in matrix.values() if stdev(values) > 0]
        if len(sharpes) == trial_count:
            for name, returns in matrix.items():
                diagnostics[name]["dsr"] = deflated_sharpe(
                    returns, sharpes, effective_trials=trial_count, trial_periods_per_year=periods)
        probability = pbo(matrix, blocks=policy["pbo_blocks"])
    return dict(unit="UTC_CALENDAR_DAY_REALIZED_BALANCE_RETURN", pbo=probability, candidates=diagnostics)


def _test(entry, fold, testing, inputs, news):
    start = fold.test_start + fold.embargo
    warmup = [row for row in inputs if row.kind == "candle"
              and start - fold.warmup <= row.available_at < start]
    return _attempt(entry, warmup, testing, start, fold.test_end, news)


def run_fold(fold, inputs_by_timeframe, *, source, manifest, dataset=None, news=None, holdout=False):
    """Evaluate the entire frozen manifest, then replay only its training winner."""
    qualification_gate(source, holdout=holdout)
    guard_fold(fold, source)
    if type(manifest) is not CandidateManifest:
        raise ValueError("expected frozen candidate manifest")
    manifest.validate()
    if type(dataset) is not tuple or not dataset or any(type(item) is not Scenario for item in dataset):
        raise Blocked("SYNTHETIC_RECIPE_REQUIRED")
    if any(type(item.anchor) is not datetime or item.name not in SCENARIOS
           or item.resolution not in ("tick", "M1") or type(item.complete) is not bool for item in dataset):
        raise Blocked("UNREGISTERED_SYNTHETIC_RECIPE")
    if type(news) is not NewsFixture or news != NewsFixture.for_fold(fold):
        raise Blocked("UNTRUSTED_NEWS_FIXTURE")
    from .walk_forward_registry import scenario_inputs

    timeframes = sorted({entry.timeframe for entry in manifest.candidates})
    inputs = {tf: _inputs(inputs_by_timeframe[tf], tf, fold) for tf in timeframes}
    for tf in timeframes:
        expected = _inputs(
            (row for recipe in dataset
             for row in scenario_inputs(recipe.anchor, tf, scenario=recipe.name,
                                        resolution=recipe.resolution, complete=recipe.complete)),
            tf, fold,
        )
        if inputs[tf] != expected:
            raise Blocked("SYNTHETIC_CONTENT_MISMATCH")
    root = Path(__file__).resolve().parents[3]
    paths = sorted((root / "xauusd/research").rglob("*.py"))
    paths.extend(root / "configs" / name for name in ("phase_03b.v1.json", "phase_03c.v2.json"))
    source_files = {path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest() for path in paths}
    provenance = dict(policy=NEWS_POLICY, candidate_manifest=manifest.manifest_hash,
                      source_tree=digest(source_files),
                      news=digest(_serialize(asdict(news))),
                      dataset=digest(_serialize({tf: [asdict(row) for row in rows]
                                                 for tf, rows in inputs.items()})),
                      recipe=digest(_serialize([asdict(item) for item in dataset])))
    return _evaluate_fold(fold, manifest, inputs, news, provenance)


def _evaluate_fold(fold, manifest, inputs, news, provenance):
    partitions = {tf: partition(fold, rows, source="synthetic") for tf, rows in inputs.items()}
    training, winner, reason = _train(manifest, {tf: parts[0] for tf, parts in partitions.items()}, fold, news)
    test = None
    if winner is not None:
        entry = manifest.resolve(winner)
        test = _test(entry, fold, partitions[entry.timeframe][1], inputs[entry.timeframe], news)
    statistics = _statistics(training, aligned_family=True)
    if test is not None:
        statistics["selected_test"] = _statistics([test], aligned_family=False)
    boundaries = dict(train_start=fold.train_start.isoformat(),
                      train_end_exclusive=(fold.test_start - fold.embargo).isoformat(),
                      test_boundary=fold.test_start.isoformat(),
                      test_start=(fold.test_start + fold.embargo).isoformat(),
                      test_end_exclusive=fold.test_end.isoformat(),
                      warmup_start=(fold.test_start + fold.embargo - fold.warmup).isoformat())
    return dict(fold_id=digest(boundaries), boundaries=boundaries, manifest_hash=manifest.manifest_hash,
                run_manifest=provenance, run_manifest_hash=digest(provenance),
                source="synthetic", purpose="SYNTHETIC_SOFTWARE_CORRECTNESS",
                historical_validation="BLOCKED", qualification=formal_qualification(),
                winner=winner, selection_reason=reason, training_attempt_count=len(training),
                training=training, test=test, statistics=statistics)
