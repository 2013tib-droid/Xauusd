"""Post-commit eligibility receipts for the synthetic v2 SQLite writer."""

from dataclasses import asdict
from datetime import datetime, timedelta
import json
from uuid import uuid4

from xauusd.research.market import utc

from .models import encode
from .storage import ReconciliationError
from .watermark_v2 import advance_watermark, verify_watermark
from .timing_v2 import ClockReading, Deadline, Synchronization, TimingRejected

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS v2_writer (
        singleton INTEGER PRIMARY KEY CHECK (singleton = 1), mode TEXT NOT NULL, epoch TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS v2_release (
        singleton INTEGER PRIMARY KEY CHECK (singleton = 1), event_id INTEGER NOT NULL,
        checkpoint TEXT NOT NULL, session TEXT NOT NULL, receipts TEXT NOT NULL
    )""",
)


def checkpoint(connection):
    return tuple(connection.execute(
        "SELECT event_id, config_hash, status, market FROM checkpoint"
    ).fetchone())


class Publication:
    def __init__(self, connection, timing):
        self.connection = connection
        self.timing = timing
        self.epoch = uuid4().hex if timing else ""

    def initialize(self):
        for statement in SCHEMA:
            self.connection.execute(statement)
        if self.timing:
            self.verify_watermark()
        mode = "observed" if self.timing else "virtual"
        row = self.connection.execute("SELECT mode FROM v2_writer").fetchone()
        if row is None:
            self.connection.execute("INSERT INTO v2_writer VALUES (1, ?, ?)", (mode, self.epoch))
        elif row != (mode,):
            raise ReconciliationError("v2 writer clock mode changed")
        if self.timing:
            self.connection.execute("UPDATE v2_writer SET epoch = ?", (self.epoch,))
            self.connection.execute("DELETE FROM v2_release")

    def verify_watermark(self):
        if self.timing:
            if self.timing.watermark_update_failed:
                raise ReconciliationError("v2 watermark update failed in this session")
            self.expected_watermark = verify_watermark(self.connection, self.timing.watermark)

    def advance_watermark(self):
        if self.timing:
            try:
                advance_watermark(self.connection, self.timing.watermark, self.expected_watermark)
            except BaseException:
                self.timing.watermark_update_failed = True
                raise

    def withdraw(self):
        self.connection.execute(
            "DELETE FROM v2_release WHERE EXISTS (SELECT 1 FROM v2_writer WHERE epoch = ?)", (self.epoch,),
        )
        # Closing must not restore the pre-release anchor for this checkpoint.
        self.connection.execute("UPDATE v2_writer SET epoch = ? WHERE epoch = ?", (uuid4().hex, self.epoch))

    def verify_epoch(self):
        if self.connection.execute("SELECT epoch FROM v2_writer").fetchone() != (self.epoch,):
            raise ReconciliationError("v2 writer session was replaced")

    def begin(self, event):
        self.verify_epoch()
        previous = self.connection.execute("SELECT receipts FROM v2_release").fetchone()
        self.previous = json.loads(previous[0]) if previous else {}
        self.connection.execute("DELETE FROM v2_release")
        if self.timing:
            self.sync = self.timing.synchronize()
            self.started = self.timing.clock()
        else:
            self.started = ClockReading(event.received_at, 0)
            zero = timedelta(0)
            self.sync = Synchronization(self.started, zero, zero, True)

    def prepare(self, processor, offset):
        self.pending = {}
        if self.started.wall - self.sync.offset < processor.clock:
            self.staged = checkpoint(self.connection)
            return
        finished = self.timing.clock() if self.timing else self.started
        for entry in processor.entries.values():
            if (entry.reason is not None or entry.gate_recheck_at is None
                    or (entry.publication_order != offset and entry.signal_id not in self.previous)):
                continue
            expiry = min(entry.expires_at, entry.gate_recheck_at)
            fence = (self.timing.deadline(self.sync, expiry) if self.timing else
                     Deadline(lambda: self.started, self.sync, expiry,
                              max_age=timedelta(seconds=1), max_error=timedelta(microseconds=1)))
            try:
                start = fence.check(self.started)
                fence.check(finished)
            except TimingRejected:
                continue
            self.pending[entry.signal_id] = (fence, start)
        self.staged = checkpoint(self.connection)

    def release(self):
        self.verify_epoch()
        receipts = {}
        for signal_id, (fence, start) in self.pending.items():
            try:
                committed = fence.check()
            except TimingRejected:
                continue
            receipts[signal_id] = {
                "sync": asdict(self.sync.anchor),
                "offset_us": self.sync.offset // timedelta(microseconds=1),
                "uncertainty_us": self.sync.uncertainty // timedelta(microseconds=1),
                "started": asdict(start), "committed": asdict(committed),
            }
        if receipts:
            self.connection.execute("INSERT INTO v2_release VALUES (1, ?, ?, ?, ?)", (
                self.staged[0], encode(self.staged), self.timing.session if self.timing else "", encode(receipts),
            ))


def released(connection, signal_id, expiry, timing):
    mode = connection.execute(
        "SELECT mode FROM v2_writer"
    ).fetchone() if connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'v2_writer'"
    ).fetchone() else None
    if mode is None:
        return False
    row = connection.execute("SELECT event_id, checkpoint, session, receipts FROM v2_release").fetchone()
    if row is None:
        return False
    current = checkpoint(connection)
    if (row[0], row[1]) != (current[0], encode(current)):
        raise ReconciliationError("v2 receipt differs from the committed checkpoint")
    receipt = json.loads(row[3]).get(signal_id)
    if receipt is None:
        return False
    if mode[0] == "virtual":
        return timing is None and row[2] == ""
    if mode[0] != "observed" or timing is None or row[2] != timing.session:
        return False

    def reading(data):
        return ClockReading(utc(datetime.fromisoformat(data["wall"])), data["monotonic_ns"])

    sync = Synchronization(reading(receipt["sync"]), timedelta(microseconds=receipt["uncertainty_us"]),
                           timedelta(microseconds=receipt["offset_us"]), True)
    fence = timing.deadline(sync, expiry)
    if timing.watermark_update_failed:
        return False
    try:
        fence.check(reading(receipt["started"]))
        fence.check(reading(receipt["committed"]))
        verify_watermark(connection, timing.watermark)
        current_sync = timing.synchronize()
        current = timing.clock()
        timing.deadline(current_sync, expiry).check(current)
        fence.check(current)
    except TimingRejected:
        return False
    return True
