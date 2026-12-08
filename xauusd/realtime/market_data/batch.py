"""Bounded terminal reads for an isolated, unqualified MT5 tick audit."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
from operator import index

from ..adapters import AdapterError
from .mt5 import MT5SnapshotAdapter

SECOND = 1000
MINUTE = 60 * SECOND
# Wall-vs-monotonic envelopes are symmetric: the wall clock may neither run
# ahead of nor fall behind the monotonic clock by more than the bound.
# Per step (against the previous sample): consecutive samples are at most one
# poll/back-off cycle apart (<= ~30 s). Even a maximal NTP/W32Time slew of
# 500 ppm moves the wall clock by 15 ms in that time; one Windows timer tick
# is ~15.6 ms. 100 ms leaves headroom for preemption between the two reads and
# treats anything larger as a clock step.
STEP_TOLERANCE_NS = 100_000_000
# Cumulative (against the anchor, i.e. the sample of the last successful
# external UTC attestation): 250 ms over the default 300 s re-attestation
# interval admits ~833 ppm of slew, above the 500 ppm NTP slew ceiling. Longer
# intervals stay fail-closed: legitimate slew may then trip CLOCK_SKEW.
ANCHOR_TOLERANCE_NS = 250_000_000
# Retained name for earlier imports; it now denotes the cumulative bound.
CLOCK_TOLERANCE_NS = ANCHOR_TOLERANCE_NS
READ_BUDGET_NS = 10_000_000_000
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def utc_ms(value):
    if value.utcoffset() != timedelta(0):
        raise ValueError("UTC clock required")
    return (value - EPOCH) // timedelta(milliseconds=1)


def utc_at(ms):
    return EPOCH + timedelta(milliseconds=ms)


@dataclass(frozen=True, order=True)
class Tick:
    event_ms: int
    bid: float
    ask: float
    last: float
    volume: int
    flags: int
    volume_real: float

    @classmethod
    def from_row(cls, row):
        tick = cls(index(row["time_msc"]), float(row["bid"]), float(row["ask"]),
                   float(row["last"]), index(row["volume"]), index(row["flags"]),
                   float(row["volume_real"]))
        if (tick.event_ms <= 0 or index(row["time"]) != tick.event_ms // SECOND
                or not all(math.isfinite(price) for price in
                           (tick.bid, tick.ask, tick.last, tick.volume_real))
                or not 0 < tick.bid <= tick.ask or min(tick.volume, tick.volume_real, tick.flags) < 0):
            raise ValueError("Invalid MT5 tick")
        return tick


@dataclass(frozen=True)
class Page:
    start_ms: int
    end_ms: int
    retrieved_ms: int
    retrieval_ns: int
    ticks: tuple[tuple[Tick, int], ...]


class IncompleteBatch(AdapterError):
    """The current cursor must remain in place."""


class ClockAnomaly(IncompleteBatch):
    """Reject the complete attempt if either clock breaks continuity."""


class ReadClock:
    def __init__(self, wall, monotonic, previous=None):
        self.wall = wall
        self.monotonic = monotonic
        self.previous = previous
        self.anchor = previous

    def sample(self):
        # Compare UTC at full datetime precision before truncating for storage.
        wall = self.wall()
        try:
            utc_ms(wall)
        except (AttributeError, TypeError, ValueError, OverflowError):
            raise ClockAnomaly("CLOCK_INVALID_WALL") from None
        stamp = (wall - EPOCH) // timedelta(microseconds=1)
        current = stamp, self.monotonic()
        if self.previous is not None:
            if current[0] < self.previous[0]:
                raise ClockAnomaly("CLOCK_REGRESSION")
            if current[1] < self.previous[1]:
                raise ClockAnomaly("CLOCK_MONOTONIC_REGRESSION")
            if any(abs((current[0] - prior[0]) * 1000 - (current[1] - prior[1])) > limit
                   for prior, limit in ((self.previous, STEP_TOLERANCE_NS),
                                        (self.anchor, ANCHOR_TOLERANCE_NS))):
                raise ClockAnomaly("CLOCK_SKEW")
        else:
            self.anchor = current
        self.previous = current
        return current[0] // 1000, current[1]

    def reanchor(self, attested):
        """Reset the cumulative envelope to a sample that was just attested.

        Call only after an external UTC attestation of exactly the latest
        sample has been durably accepted; anything else fails closed.
        """
        if attested is None or attested != self.previous:
            raise ClockAnomaly("CLOCK_REANCHOR_UNATTESTED")
        self.anchor = attested


class MT5TickBatchAdapter(MT5SnapshotAdapter):
    """Reuse terminal identity and trading-disable guards from snapshot capture."""


    def _read(self, call, *args):
        try:
            self._account_guard()
            result = call(*args)
            self._account_guard()
        except AdapterError:
            raise
        except Exception:
            raise AdapterError("MT5_BATCH_READ_FAILED") from None
        if result is None:
            raise AdapterError("MT5_BATCH_UNAVAILABLE")
        return result

    def pages(self, start_ms, end_ms, *, limit=2048, max_calls=32, timer_ns, read_clock=None):
        """Read a half-open UTC range with whole-second, non-overlapping leaves.

        On a saturated call require a sorted page and a witness at or beyond
        the exclusive boundary, or bisect. A saturated second cannot be
        paged past safely without a provider sequence/offset.
        """
        if not 0 < start_ms < end_ms or start_ms % SECOND or end_ms % SECOND:
            raise ValueError("Whole-second UTC window required")
        if limit < 2 or max_calls < 1:
            raise ValueError("Invalid page bounds")
        clock = read_clock or ReadClock(self.clock, timer_ns)
        attempt_ns = None
        pending = [(start_ms, end_ms)]
        completed = []
        for _ in range(max_calls):
            if not pending:
                break
            low, high = pending.pop()
            _, began = clock.sample()
            if attempt_ns is None:
                attempt_ns = began
            if began - attempt_ns >= READ_BUDGET_NS:
                raise IncompleteBatch("PAGE_TIMEOUT")
            rows = self._read(self.api.copy_ticks_from, self.symbol, utc_at(low),
                              limit, self.api.COPY_TICKS_ALL)
            retrieved, finished = clock.sample()
            if finished - attempt_ns >= READ_BUDGET_NS:
                raise IncompleteBatch("PAGE_TIMEOUT")
            elapsed = finished - began
            try:
                ticks = [Tick.from_row(row) for row in rows]
            except (IndexError, KeyError, OverflowError, TypeError, ValueError):
                raise IncompleteBatch("INVALID_TICK") from None
            stamps = [tick.event_ms for tick in ticks]
            if len(ticks) > limit or any(stamp < low or stamp > retrieved for stamp in stamps):
                raise IncompleteBatch("TIMESTAMP_OR_PAGE_CONTRACT")
            if len(ticks) == limit and (stamps != sorted(stamps) or stamps[-1] < high):
                middle = low + ((high - low) // (2 * SECOND)) * SECOND
                if middle == low:
                    raise IncompleteBatch("SATURATED_SECOND")
                pending.extend(((middle, high), (low, middle)))
                continue
            counts = Counter(tick for tick in ticks if tick.event_ms < high)
            completed.append(Page(low, high, retrieved, elapsed, tuple(sorted(counts.items()))))
        if pending:
            raise IncompleteBatch("PAGE_BUDGET_EXHAUSTED")
        return tuple(completed)

    def native_bid_m1(self, start_ms):
        """Read only an exact M1 opening timestamp for a BID chart."""
        info = self._read(self.api.symbol_info, self.symbol)
        if getattr(info, "chart_mode", None) != 0 or start_ms % MINUTE:
            return "INCOMPARABLE", None
        rows = self._read(self.api.copy_rates_range, self.symbol, self.api.TIMEFRAME_M1,
                          utc_at(start_ms), utc_at(start_ms))
        if len(rows) == 0:
            return "MISSING", None
        try:
            if len(rows) != 1 or index(rows[0]["time"]) * SECOND != start_ms:
                return "INCOMPARABLE", None
            prices = tuple(float(rows[0][key]) for key in ("open", "high", "low", "close"))
        except (TypeError, ValueError, IndexError, KeyError, OverflowError):
            return "INCOMPARABLE", None
        if not all(math.isfinite(price) and price > 0 for price in prices):
            return "INCOMPARABLE", None
        if not prices[2] <= min(prices[0], prices[3]) <= max(prices[0], prices[3]) <= prices[1]:
            return "INCOMPARABLE", None
        return "COMPARABLE", prices
