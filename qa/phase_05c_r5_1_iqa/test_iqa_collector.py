"""IQA-C: deadline enforcement through the operational collector loop.

The collector runs the supervised operational path on virtual time. The second
foreground BATCH is paused inside ``TickJournal.ingest`` after the collector's
own watchdog has admitted it, at each of the journal's check points.
"""

from contextlib import closing
import sqlite3

import pytest

from iqa_harness import (
    VIEWS, Clock, Feed, Stop, attestation, bounds, faults, pending, rows, views,
)
from xauusd.realtime.market_data import tick_capture as capture
from xauusd.realtime.market_data.tick_journal import TickJournal

WALL = 1_900_000_000_000 + 7_000


def run(tmp_path, monkeypatch, *, jump_call=None, jump_to=None, polls=4, hook=None, after_ack=None):
    path = tmp_path / "capture.db"
    clock = Clock(WALL)
    stop = Stop(clock, polls)
    feed = Feed(clock, stop)
    original = TickJournal.ingest
    state = {"batches": 0, "before": None}

    def ingest(journal, pages, at_ms, checkpoint, **kwargs):
        state["batches"] += 1
        if state["batches"] != 2 or "deadline_ns" not in kwargs:
            return original(journal, pages, at_ms, checkpoint, **kwargs)
        state["before"] = bounds(path)
        state["deadline"] = deadline = kwargs["deadline_ns"]
        timer, calls = kwargs["timer_ns"], [0]

        def scripted():
            index = calls[0]
            calls[0] += 1
            if index == jump_call:
                clock.mono_ns = max(clock.mono_ns, deadline + jump_to)
                clock.wall_ms = WALL + (clock.mono_ns - 5 * 10**12) // 10**6
            if hook and index == 3:
                hook(path)
            return timer()

        kwargs["timer_ns"] = scripted
        result = original(journal, pages, at_ms, checkpoint, **kwargs)
        if after_ack:
            after_ack(clock, deadline)
        return result

    monkeypatch.setattr(TickJournal, "ingest", ingest)
    result = capture.collect_synthetic(feed, path, stop, timer_ns=clock.timer,
                                       clock_attestation=attestation(clock))
    return result, path, state


@pytest.mark.parametrize("call", [0, 1, 2], ids=["pre_begin", "lock_held", "pre_commit"])
def test_expiry_inside_ingest_stops_without_publication(tmp_path, monkeypatch, call):
    result, path, state = run(tmp_path, monkeypatch, jump_call=call, jump_to=0)
    assert result is False
    assert bounds(path) == state["before"], "expired batch must not move cursor or seal"
    assert rows(path, "SELECT count(*) FROM inputs WHERE kind='BATCH'") == [(1,)]
    assert faults(path)[-1] == "CAPTURE_STALE"
    window = rows(path, "SELECT json_extract(payload,'$.window') FROM inputs WHERE kind='FAULT' "
                        "ORDER BY id DESC LIMIT 1")[0][0]
    assert window is not None, "uncommitted expiry books the attempted window for recovery"
    assert pending(path) == []


def test_timely_batch_one_ns_before_deadline_publishes(tmp_path, monkeypatch):
    result, path, state = run(tmp_path, monkeypatch, jump_call=2, jump_to=-1, polls=2)
    assert rows(path, "SELECT count(*) FROM inputs WHERE kind='BATCH'")[0][0] >= 2
    assert pending(path) == []
    assert "CAPTURE_STALE" not in faults(path)


def test_steady_state_has_no_false_watchdog_stops(tmp_path, monkeypatch):
    """Twelve nominal 1 Hz polls: the rolling deadline must re-anchor on each commit."""
    result, path, _ = run(tmp_path, monkeypatch, polls=12)
    assert result is None  # stop requested, not a safe stop
    assert faults(path) == []
    assert rows(path, "SELECT count(*) FROM inputs WHERE kind='BATCH'")[0][0] == 12
    assert pending(path) == []


def test_late_commit_records_overrun_and_quarantines(tmp_path, monkeypatch):
    result, path, state = run(tmp_path, monkeypatch, jump_call=3, jump_to=0)
    assert result is False
    assert faults(path)[-1] == "CAPTURE_COMMIT_OVERRUN"
    assert bounds(path) != state["before"]  # physically advanced
    assert len(pending(path)) == 1
    assert all(r == [] for r in views(path).values())


def test_late_acknowledgement_stops_but_publishes_timely_payload(tmp_path, monkeypatch):
    """Documented contract: a payload confirmed in time may become visible even
    though the acknowledgement itself ran past the deadline."""

    def pause(clock, deadline):
        clock.mono_ns = max(clock.mono_ns, deadline)

    result, path, state = run(tmp_path, monkeypatch, after_ack=pause)
    assert result is False
    assert faults(path)[-1] == "CAPTURE_ACK_OVERRUN"
    assert pending(path) == [] and all(views(path)[v] for v in VIEWS)


def test_ack_lock_contention_escapes_collector_without_fault(tmp_path, monkeypatch):
    """Finding IQA-01: the collector propagates a raw OperationalError, records
    no FAULT, and leaves a timely batch permanently quarantined."""
    holders = []

    def competing_writer(path):
        holder = sqlite3.connect(path, timeout=0, isolation_level=None)
        holder.execute("BEGIN IMMEDIATE")
        holders.append(holder)

    try:
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            run(tmp_path, monkeypatch, hook=competing_writer)
    finally:
        for holder in holders:
            holder.rollback()
            holder.close()
    path = tmp_path / "capture.db"
    assert len(pending(path)) == 1
    assert not any(r.startswith("CAPTURE_") for r in faults(path))
    assert all(r == [] for r in views(path).values())


def test_restarted_collector_cannot_publish_into_quarantine(tmp_path, monkeypatch):
    _, path, _ = run(tmp_path, monkeypatch, jump_call=3, jump_to=0)
    before = bounds(path), rows(path, "SELECT count(*) FROM inputs WHERE kind!='FAULT'")
    monkeypatch.undo()
    clock = Clock(WALL + 30_000)
    stop = Stop(clock, 3)
    feed = Feed(clock, stop)
    with pytest.raises(sqlite3.IntegrityError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        capture.collect_synthetic(feed, path, stop, timer_ns=clock.timer,
                                  clock_attestation=attestation(clock))
    assert (bounds(path), rows(path, "SELECT count(*) FROM inputs WHERE kind!='FAULT'")) == before
    assert len(pending(path)) == 1


def test_pre_connect_storage_budget_stops_before_any_sdk_call(tmp_path):
    from xauusd.realtime.market_data.storage_limits import MIB, StorageLimits

    path = tmp_path / "capture.db"
    with open(path, "wb") as handle:
        handle.truncate(200 * MIB)  # sparse file larger than budget - reserve
    clock = Clock(WALL)
    stop = Stop(clock, 3)
    feed = Feed(clock, stop)
    connects = []
    feed.connect = lambda: connects.append(1)
    result = capture._collect(feed, path, stop, timer_ns=clock.timer,
                              clock_attestation=attestation(clock),
                              storage_limits=StorageLimits(0, 129 * MIB))
    assert result is False and connects == []


def test_pilot_entry_refuses_non_demo_environment(tmp_path):
    from xauusd.realtime.market_data.storage_limits import MIB, StorageLimits

    clock = Clock(WALL)
    feed = Feed(clock, Stop(clock, 1))
    feed.source.environment = "LIVE"
    with pytest.raises(ValueError, match="demo account"):
        capture.collect(feed, tmp_path / "c.db", Stop(clock, 1), storage_limits=StorageLimits(0, 256 * MIB))
