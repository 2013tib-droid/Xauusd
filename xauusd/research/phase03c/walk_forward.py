"""Integrated synthetic walk-forward evaluation with owned replay accounts."""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json

from ..market import Candle, OHLC, Quote, utc
from ..synthetic import clear_synthetic_news
from .execution import Replay
from .manifest import CandidateManifest
from .metrics import trade_metrics
from .protocol import HOLDOUT_START, digest, formal_qualification, guard_fold, partition, qualification_gate, select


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


def _inputs(rows, timeframe):
    result = []
    for row in rows:
        if (type(row) is not Input or type(row.event) not in (Candle, Quote)
                or type(row.sequence) is not int or row.sequence < 0):
            raise ValueError("expected typed market input")
        event = row.event
        end = utc(row.outcome_end)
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


def _attempt(candidate, warmup, scoring, start, end):
    cfg, execution = candidate.configurations()
    account = Replay(cfg, candidate.timeframe, candidate.strategy_id,
                     initial_equity=execution.initial_equity, news=clear_synthetic_news,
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
        if account.position is not None:
            reason = "INCOMPLETE_POSITION"
        else:
            score = trade_metrics(account.trades)["expectancy_usd"]
    except (ValueError, OverflowError) as exc:
        reason = type(exc).__name__
    entries = [event for event in account.events if event["event"] == "ENTRY"]
    return dict(result, score=score, status="UNSUCCESSFUL" if reason else
                ("UNDEFINED_SCORE" if score is None else "SCORED"), failure_reason=reason,
                terminal_balance=account.balance, closed_trade_count=len(account.trades),
                terminal_open_positions=int(account.position is not None),
                first_entry=entries[0] if entries else None,
                trace_hash=digest(_serialize([account.events, account.trades])))


def _train(manifest, training, fold):
    attempts = [_attempt(entry, (), training[entry.timeframe], fold.train_start,
                         fold.test_start - fold.embargo) for entry in manifest.candidates]
    scores = {row["candidate_id"]: row["score"] for row in attempts}
    winner = select(scores)
    if winner is None:
        reason = "NO_FINITE_TRAINING_SCORE"
    elif sum(score == scores[winner] for score in scores.values()) > 1:
        reason = "HIGHEST_TRAINING_SCORE_ASCENDING_ID_TIE_BREAK"
    else:
        reason = "HIGHEST_TRAINING_SCORE"
    return attempts, winner, reason


def _test(entry, fold, testing, inputs):
    start = fold.test_start + fold.embargo
    warmup = [row for row in inputs if row.kind == "candle"
              and start - fold.warmup <= row.available_at < start]
    return _attempt(entry, warmup, testing, start, fold.test_end)


def run_fold(fold, inputs_by_timeframe, *, source, manifest, holdout=False):
    """Evaluate the entire frozen manifest, then replay only its training winner."""
    qualification_gate(source, holdout=holdout)
    guard_fold(fold, source)
    if type(manifest) is not CandidateManifest:
        raise ValueError("expected frozen candidate manifest")
    manifest.validate()
    timeframes = sorted({entry.timeframe for entry in manifest.candidates})
    inputs = {tf: _inputs(inputs_by_timeframe[tf], tf) for tf in timeframes}
    partitions = {tf: partition(fold, rows, source=source) for tf, rows in inputs.items()}
    training, winner, reason = _train(manifest, {tf: parts[0] for tf, parts in partitions.items()}, fold)
    test = None
    if winner is not None:
        entry = manifest.resolve(winner)
        test = _test(entry, fold, partitions[entry.timeframe][1], inputs[entry.timeframe])
    boundaries = dict(train_start=fold.train_start.isoformat(),
                      train_end_exclusive=(fold.test_start - fold.embargo).isoformat(),
                      test_boundary=fold.test_start.isoformat(),
                      test_start=(fold.test_start + fold.embargo).isoformat(),
                      test_end_exclusive=fold.test_end.isoformat(),
                      warmup_start=(fold.test_start + fold.embargo - fold.warmup).isoformat())
    return dict(fold_id=digest(boundaries), boundaries=boundaries, manifest_hash=manifest.manifest_hash,
                source="synthetic", purpose="SYNTHETIC_SOFTWARE_CORRECTNESS",
                historical_validation="BLOCKED", qualification=formal_qualification(),
                winner=winner, selection_reason=reason, training_attempt_count=len(training),
                training=training, test=test)
