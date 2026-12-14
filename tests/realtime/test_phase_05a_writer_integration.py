"""Exercise synthetic timing and completeness through the SQLite writer and API."""

from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient

from test_phase_05a_latency_v2 import BUY, LATEST, SOURCE, entry_quote, make_v2, warm_input
from xauusd.realtime.adapters import event_for
from xauusd.realtime.adapters_v2 import append_collector_minute
from xauusd.realtime.api_v2 import create_v2_app
from xauusd.realtime.market_data.v2_handoff import MinuteEvidence, SyntheticCompleteness
from xauusd.realtime import storage
from xauusd.realtime.storage import Journal, ReconciliationError
from synthetic_watermark import SyntheticWatermark
from xauusd.realtime.timing_v2 import ClockReading, Synchronization, WriterTiming

US = timedelta(microseconds=1)
SECOND = timedelta(seconds=1)
MINUTE = timedelta(minutes=1)
ZERO = timedelta(0)


class ControlledClock:
    def __init__(self, origin, watermark):
        self.origin = origin
        self.trusted = True
        self.wall_step = ZERO
        self.set(origin)
        self.timing = WriterTiming(self.read, self.sync, max_age=20 * SECOND, max_error=1_000 * US, watermark=watermark)

    def set(self, wall):
        self.wall = wall
        self.ns = (wall - self.origin) // US * 1000

    def read(self):
        return ClockReading(self.wall + self.wall_step, self.ns)

    def sync(self):
        # Independent synthetic reference, unaffected by injected wall steps.
        return Synchronization(ClockReading(self.wall, self.ns), ZERO, ZERO, self.trusted)


@pytest.fixture(scope="module")
def observed_prefix(tmp_path_factory):
    prefix, strict = warm_input(BUY)
    path = tmp_path_factory.mktemp("observed") / "prefix.db"
    watermark = SyntheticWatermark(path.with_suffix(".anchor"))
    watermark.provision()
    sim = ControlledClock(prefix[0].received_at, watermark)
    with Journal(path, make_v2(), writer_timing=sim.timing) as journal:
        for event in prefix:
            sim.set(event.received_at)
            journal.append(event)
    return path, strict.timestamp, sim.origin


@pytest.fixture
def writer(observed_prefix, tmp_path):
    source, close, origin = observed_prefix
    path = tmp_path / "writer.db"
    shutil.copyfile(source, path)
    shutil.copyfile(source.with_suffix(".anchor"), path.with_suffix(".anchor"))
    sim = ControlledClock(origin, SyntheticWatermark(path.with_suffix(".anchor")))
    sim.set(close)
    # Waktu replay fixture dikendalikan seperti jam writer. Beban host tidak
    # menentukan apakah sebuah skenario timing dapat masuk ke badan tes.
    with pytest.MonkeyPatch.context() as clock_patch:
        clock_patch.setattr(storage, "monotonic_ns", lambda: sim.ns)
        with Journal(path, make_v2(), writer_timing=sim.timing) as journal:
            client = TestClient(create_v2_app(path, clock=lambda: sim.read().wall, writer_timing=sim.timing))
            assert journal.append(event_for(SOURCE, "HEARTBEAT", close))
            yield journal, client, sim, close, path


def latest(client):
    result = client.get(LATEST)
    assert result.status_code == 200, result.text
    row, = result.json()["items"]
    return row


def test_observed_receipt_contains_actual_processing_and_commit_time(writer):
    journal, client, sim, close, path = writer
    assert latest(client)["current_eligibility"] == "PENDING"
    sim.set(close + SECOND)
    assert journal.append(entry_quote(BUY, close, 1))
    row = latest(client)
    assert row["current_eligibility"] == "ELIGIBLE"
    assert row["validated_executable_reference"]["received_at"] != sim.read().wall.isoformat()
    assert sim.read().wall.isoformat() in journal.connection.execute("SELECT receipts FROM v2_release").fetchone()[0]
    unbound = TestClient(create_v2_app(path, clock=lambda: sim.read().wall))
    assert latest(unbound)["current_eligibility"] == "INVALIDATED"
    sim.set(close + 5 * SECOND - US)
    assert latest(client)["current_eligibility"] == "ELIGIBLE"
    sim.set(close + 5 * SECOND)
    assert latest(client)["current_eligibility"] == "EXPIRED"


@pytest.mark.parametrize("fault", ("queue", "processing", "commit", "clock-untrusted", "backward", "forward"))
def test_writer_never_releases_a_rejected_checkpoint(writer, monkeypatch, fault):
    journal, client, sim, close, path = writer
    at = close + SECOND
    sim.set(at)
    quote = entry_quote(BUY, close, 1)
    if fault == "queue":
        sim.set(close + 5 * SECOND)
    if fault == "clock-untrusted":
        sim.trusted = False
    if fault in ("backward", "forward"):
        sim.wall_step = SECOND if fault == "forward" else -SECOND
    if fault == "processing":
        apply = journal.processor.apply

        def slow_apply(event):
            result = apply(event)
            sim.set(close + 5 * SECOND)
            return result

        monkeypatch.setattr(journal.processor, "apply", slow_apply)
    if fault == "commit":
        transaction = journal.transaction

        @contextmanager
        def slow_commit():
            with transaction():
                yield
            # The diagnostic transaction really committed. Inspect its externally
            # visible state before the writer can issue a receipt.
            if sim.wall == at:
                assert latest(client)["current_eligibility"] == "INVALIDATED"
                sim.set(close + 5 * SECOND)

        monkeypatch.setattr(journal, "transaction", slow_commit)
    assert journal.append(quote)
    monkeypatch.undo()
    with sqlite3.connect(path) as reader:
        assert reader.execute("SELECT 1 FROM v2_release").fetchone() is None
    row = latest(client)
    assert row["current_eligibility"] in ("INVALIDATED", "EXPIRED")
    assert row["candidate_entry_plan"] is row["validated_executable_reference"] is None


def test_observed_restart_cannot_republish_a_prior_entry(writer):
    journal, client, sim, close, path = writer
    sim.set(close + SECOND)
    journal.append(entry_quote(BUY, close, 1))
    assert latest(client)["current_eligibility"] == "ELIGIBLE"
    with Journal(path, make_v2(), writer_timing=sim.timing) as restarted:
        assert latest(client)["current_eligibility"] == "INVALIDATED"
        reboot_quote = entry_quote(BUY, close, 2, sequence="2")
        with pytest.raises(ReconciliationError, match="session was replaced"):
            journal.append(reboot_quote)
        assert restarted.append(reboot_quote)
        assert latest(client)["current_eligibility"] == "INVALIDATED"
    with pytest.raises(ReconciliationError, match="clock mode changed"):
        Journal(path, make_v2())


@pytest.mark.parametrize("budget", ("events", "time"))
def test_recovery_budget_exhaustion_withdraws_pre_restart_receipt(writer, monkeypatch, budget):
    journal, client, sim, close, path = writer
    sim.set(close + SECOND)
    journal.append(entry_quote(BUY, close, 1))
    assert latest(client)["current_eligibility"] == "ELIGIBLE"
    if budget == "time":
        recovery_times = iter((sim.ns, sim.ns + Journal.OBSERVED_RECOVERY_NS))
        monkeypatch.setattr(storage, "monotonic_ns", lambda: next(recovery_times))
    else:
        monkeypatch.setattr(Journal, "OBSERVED_RECOVERY_EVENTS", 1)
    with pytest.raises(ReconciliationError, match="recovery budget exhausted"):
        Journal(path, make_v2(), writer_timing=sim.timing)
    assert latest(client)["current_eligibility"] == "INVALIDATED"


@pytest.mark.parametrize("changes, reason", [
    ({"acknowledged": False}, "ACKNOWLEDGEMENT_FAILED"),
    ({"recovery_elapsed_ns": 150_000_000}, "RECOVERY_SESSION_LOST"),
    ({"complete": False}, "COMPLETENESS_UNVERIFIED"),
    ({"generation": 1}, "STALE_GENERATION"),
])
def test_collector_fault_stops_actual_writer_projection(writer, changes, reason):
    journal, client, sim, close, _ = writer
    at = close + US
    sim.set(at)
    journal.append(entry_quote(BUY, close, 1))
    assert latest(client)["current_eligibility"] == "ELIGIBLE"
    state = SyntheticCompleteness(2, close)
    receipt = MinuteEvidence(2, close, True, True, 0, (close,), (0,), 0, 1)
    assert not append_collector_minute(journal, state, replace(receipt, **changes), (), received_at=at)
    assert state.stopped
    row = latest(client)
    assert row["current_eligibility"] == "INVALIDATED"
    assert row["invalidation_reason"] == reason
    assert row["validated_executable_reference"] is None
    assert not append_collector_minute(journal, state, receipt, (), received_at=at + US)


def test_verified_collector_minute_creates_one_committed_heartbeat(tmp_path, observed_prefix):
    _, start, _ = observed_prefix
    end = start + MINUTE
    state = SyntheticCompleteness(2, start)
    evidence = MinuteEvidence(2, start, True, True, 149_999_999, (start,), (0,), 0, 1)
    quote = entry_quote(BUY, start, sequence="0")
    with Journal(tmp_path / "collector.db", make_v2()) as journal:
        journal.append(event_for(SOURCE, "CONNECTED", start))
        assert append_collector_minute(journal, state, evidence, (quote,), received_at=end)
        kinds = journal.connection.execute(
            "SELECT json_extract(payload, '$.kind') FROM market_events ORDER BY id"
        ).fetchall()
        assert kinds == [("CONNECTED",), ("QUOTE",), ("HEARTBEAT",)]
