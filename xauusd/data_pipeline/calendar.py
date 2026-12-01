from bisect import bisect_right
from datetime import UTC, timedelta

from .config import pinned_zone
from .schema import MINUTE, utc

CLOSURES = {"weekend_closure", "daily_maintenance", "public_holiday", "early_close"}
ACTIVE = {"active", "dst_transition", "unexpected_outage"}


class Calendar:
    def __init__(self, provider, entries):
        self.entries = []
        for entry in entries:
            if entry["provider"] != provider:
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

    def closed(self, start, end):
        all_states = {self.state(start + i * MINUTE)
                      for i in range((end - start) // MINUTE)}
        return bool(all_states) and all_states <= CLOSURES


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
