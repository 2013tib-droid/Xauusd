from bisect import bisect_right
from datetime import UTC

from .config import pinned_zone
from .schema import utc

CLOSURES = {"weekend_closure", "daily_maintenance", "public_holiday", "early_close"}
ACTIVE = {"active", "dst_transition", "unexpected_outage"}


class Calendar:
    def __init__(self, provider, entries, *, instrument="XAUUSD", feed_id=None):
        if (provider == "mt5") != bool(feed_id):
            raise ValueError("calendar feed_id is required for MT5 and applies only to MT5")
        self.identity = (provider, instrument, feed_id)
        self.entries = []
        for entry in entries:
            if entry["provider"] != provider:
                continue
            if not entry.get("instrument"):
                raise ValueError("calendar interval requires an explicit instrument")
            if entry["instrument"] != instrument:
                continue
            if (provider == "mt5") != bool(entry.get("feed_id")):
                raise ValueError("calendar interval requires feed_id for MT5 only")
            if entry.get("feed_id") != feed_id:
                continue
            start, end = utc(entry["start"]), utc(entry["end"])
            kind = entry["kind"]
            if (start >= end or any(t.second or t.microsecond for t in (start, end))
                    or kind not in CLOSURES | ACTIVE or not entry.get("evidence")):
                raise ValueError(f"invalid calendar interval: {entry}")
            self.entries.append((start, end, kind))
        self.entries.sort()
        if any(a[1] > b[0] for a, b in zip(self.entries, self.entries[1:])):
            raise ValueError("overlapping calendar intervals")
        self.starts = [entry[0] for entry in self.entries]

    def state(self, timestamp):
        idx = bisect_right(self.starts, timestamp) - 1
        if idx >= 0 and timestamp < self.entries[idx][1]:
            return self.entries[idx][2]
        return "unknown_schedule"

    def classify_gap(self, start, end):
        """Classify a minute-aligned interval using only evidence for this feed."""
        index = max(0, bisect_right(self.starts, start) - 1)
        unverified = False
        cursor = start
        for index in range(index, len(self.entries)):
            first, last, kind = self.entries[index]
            if first >= end:
                break
            if last <= cursor:
                continue
            if kind in ACTIVE:
                return "unexpected_missing"
            unverified |= first > cursor
            cursor = last
        if unverified or cursor < end:
            return "calendar_unverified"
        return "scheduled_closure"

    def closed(self, start, end):
        return start < end and self.classify_gap(start, end) == "scheduled_closure"


def local_to_utc(naive, timezone):
    """Reject non-existent and ambiguous wall times without an explicit source offset."""
    if naive.tzinfo is not None:
        raise ValueError("expected naive wall timestamp")
    zone = pinned_zone(timezone)
    matches = set()
    for fold in (0, 1):
        candidate = naive.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if candidate.astimezone(zone).replace(tzinfo=None) == naive:
            matches.add(candidate)
    if len(matches) != 1:
        raise ValueError("ambiguous or nonexistent local timestamp")
    return matches.pop()
