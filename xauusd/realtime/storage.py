"""Atomic SQLite event journal, derived views and deterministic reconciliation."""

from contextlib import closing, contextmanager
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
from time import monotonic_ns

from .models import MarketEvent, encode

SCHEMA = """
CREATE TABLE IF NOT EXISTS configs (hash TEXT PRIMARY KEY, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS market_events (
    id INTEGER PRIMARY KEY, event_key TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS candles (
    id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES market_events,
    timeframe TEXT NOT NULL, opens_at TEXT NOT NULL, payload TEXT NOT NULL, UNIQUE(timeframe, opens_at)
);
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES market_events,
    signal_id TEXT UNIQUE NOT NULL, timeframe TEXT NOT NULL, strategy_id TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS signals_series ON signals(timeframe, strategy_id, id);
CREATE INDEX IF NOT EXISTS candles_event ON candles(event_id);
CREATE INDEX IF NOT EXISTS signals_event ON signals(event_id);
CREATE TABLE IF NOT EXISTS health_events (
    id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES market_events, payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS health_event ON health_events(event_id);
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES market_events, payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_event ON audit_logs(event_id);
CREATE TABLE IF NOT EXISTS checkpoint (
    singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
    event_id INTEGER NOT NULL, config_hash TEXT NOT NULL REFERENCES configs,
    status TEXT NOT NULL, market TEXT NOT NULL
);
"""


class ReconciliationError(RuntimeError):
    pass


@contextmanager
def read_database(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN")
        yield connection


def snapshot(connection):
    row = connection.execute("SELECT * FROM checkpoint WHERE singleton = 1").fetchone()
    if row is None:
        raise ReconciliationError("database has no checkpoint")
    latest_event = connection.execute("SELECT COALESCE(MAX(id), 0) FROM market_events").fetchone()[0]
    if row["event_id"] != latest_event:
        raise ReconciliationError("checkpoint event offset differs from the journal")
    return {"event_id": row["event_id"], "status": json.loads(row["status"]),
            "market": json.loads(row["market"])}


class Journal:
    OBSERVED_RECOVERY_EVENTS = 50_000
    OBSERVED_RECOVERY_NS = 20_000_000_000

    def __init__(self, path, processor_factory, *, writer_timing=None):
        self.factory = processor_factory
        self.publication = None
        self.writer_timing = writer_timing
        self.connection = sqlite3.connect(path, isolation_level=None, timeout=5)
        try:
            self.connection.execute("PRAGMA journal_mode = WAL")
            self.connection.execute("PRAGMA synchronous = FULL")
            self.connection.execute("PRAGMA foreign_keys = ON")
            self.connection.executescript(SCHEMA)
            if writer_timing is not None:
                from .execution_v2 import ProcessorV2
                from .publication_v2 import Publication

                if not isinstance(self.factory(), ProcessorV2):
                    raise ValueError("writer timing requires execution v2")
                with self.transaction():
                    self._initialize()
                    self.publication = Publication(self.connection, writer_timing)
                    self.publication.initialize()
                    self.publication.advance_watermark()
            with self.transaction():
                self._initialize()
                self._recover()
                if self.publication is None and self.processor.manifest.get("execution_contract_version") == "2.0.0":
                    from .publication_v2 import Publication

                    self.publication = Publication(self.connection, None)
                    self.publication.initialize()
        except BaseException:
            self.connection.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        try:
            if self.publication and self.writer_timing:
                with self.transaction():
                    # A superseded or inconsistent writer cannot change the trusted state.
                    try:
                        self.publication.verify_epoch()
                        self.publication.verify_watermark()
                    except ReconciliationError:
                        return
                    self.publication.withdraw()
                    self.publication.advance_watermark()
        finally:
            self.connection.close()

    @contextmanager
    def transaction(self):
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            raise

    def _initialize(self):
        if self.connection.execute("SELECT 1 FROM checkpoint").fetchone():
            return
        if self.connection.execute("SELECT 1 FROM market_events LIMIT 1").fetchone():
            raise ReconciliationError("event journal exists without a checkpoint")
        processor = self.factory()
        self.connection.execute("INSERT INTO configs VALUES (?, ?)",
                                (processor.config_hash, encode(processor.manifest)))
        self.connection.execute("INSERT INTO checkpoint VALUES (1, 0, ?, ?, ?)", (
            processor.config_hash, encode(processor.status()), encode(processor.market()),
        ))

    def _recover(self):
        processor = self.factory()
        checkpoint = self.connection.execute(
            "SELECT event_id, config_hash, status, market FROM checkpoint"
        ).fetchone()
        config = self.connection.execute("SELECT payload FROM configs WHERE hash = ?",
                                         (processor.config_hash,)).fetchone()
        if checkpoint[1] != processor.config_hash or config != (encode(processor.manifest),):
            raise ReconciliationError("configuration or source identity changed")
        last_id = 0
        recovery_until = monotonic_ns() + self.OBSERVED_RECOVERY_NS
        counts = dict.fromkeys(("candles", "signals", "health_events", "audit_logs"), 0)
        for event_id, key, fingerprint, payload in self.connection.execute(
                "SELECT id, event_key, fingerprint, payload FROM market_events ORDER BY id"):
            if self.writer_timing and (event_id > self.OBSERVED_RECOVERY_EVENTS
                                       or monotonic_ns() >= recovery_until):
                raise ReconciliationError("v2 observed recovery budget exhausted")
            event = MarketEvent.from_payload(json.loads(payload))
            if (event.key != key or event.fingerprint != fingerprint or event_id != last_id + 1
                    or payload != encode(asdict(event))):
                raise ReconciliationError(f"event integrity failure at {event_id}")
            expected = processor.apply(event)
            for table, items in (("candles", expected.candles), ("signals", expected.signals),
                                 ("health_events", expected.health), ("audit_logs", expected.audit)):
                self._check_projection(table, event_id, items, counts[table])
                counts[table] += len(items)
            last_id = event_id
        if checkpoint != (last_id, processor.config_hash, encode(processor.status()), encode(processor.market())):
            raise ReconciliationError("checkpoint does not match event replay")
        if self.connection.execute("PRAGMA foreign_key_check").fetchone():
            raise ReconciliationError("orphaned projection row")
        self.processor, self.offset = processor, last_id

    def _check_projection(self, table, event_id, items, previous_count):
        fields = {"candles": "timeframe, opens_at, payload",
                  "signals": "signal_id, timeframe, strategy_id, payload"}.get(table, "payload")
        stored = list(self.connection.execute(
            f"SELECT id, {fields} FROM {table} WHERE event_id = ? ORDER BY id", (event_id,)
        ))
        prefix = []
        if table == "candles":
            prefix = [(row["timeframe"], row["opens_at"].isoformat()) for row in items]
        elif table == "signals":
            prefix = [(row["signal_id"], row["timeframe"], row["strategy_id"]) for row in items]
        expected = [
            (row_id, *keys, encode(row))
            for row_id, (keys, row) in enumerate(zip(prefix or [()] * len(items), items), previous_count + 1)
        ]
        if stored != expected:
            raise ReconciliationError(f"{table} projection diverged at event {event_id}")

    def append(self, event):
        instrument = self.processor.instrument
        if (event.provider, event.symbol) != (instrument.provider, instrument.symbol):
            # Log the incident against the configured stream without importing foreign prices.
            event = MarketEvent("FAULT", event.received_at, instrument.provider, instrument.symbol,
                                reason="SOURCE_IDENTITY_MISMATCH")
        changed = False
        try:
            with self.transaction():
                if self.connection.execute("SELECT event_id FROM checkpoint").fetchone() != (self.offset,):
                    raise ReconciliationError("concurrent writer advanced the checkpoint")
                existing = self.connection.execute(
                    "SELECT fingerprint FROM market_events WHERE event_key = ?", (event.key,)
                ).fetchone()
                if existing == (event.fingerprint,):
                    return False
                if existing:
                    event = MarketEvent("FAULT", event.received_at, event.provider, event.symbol,
                                        reason="QUOTE_IDENTITY_CONFLICT:" + event.fingerprint)
                    if self.connection.execute("SELECT 1 FROM market_events WHERE event_key = ?",
                                               (event.key,)).fetchone():
                        return False
                if self.publication:
                    self.publication.verify_watermark()
                cursor = self.connection.execute(
                    "INSERT INTO market_events(event_key, fingerprint, payload) VALUES (?, ?, ?)",
                    (event.key, event.fingerprint, encode(asdict(event))),
                )
                offset = cursor.lastrowid
                changed = True
                if self.publication:
                    self.publication.begin(event)
                result = self.processor.apply(event)
                self._persist(offset, result)
                self.connection.execute("UPDATE checkpoint SET event_id = ?, status = ?, market = ?", (
                    offset, encode(self.processor.status()), encode(self.processor.market()),
                ))
                if self.publication:
                    self.publication.prepare(self.processor, offset)
                    self.publication.advance_watermark()
        except BaseException:
            if changed:
                with self.transaction():
                    self._recover()
            raise
        self.offset = offset
        if self.publication and self.publication.pending:
            from .publication_v2 import checkpoint

            with self.transaction():
                if checkpoint(self.connection) != self.publication.staged:
                    raise ReconciliationError("concurrent writer superseded v2 release")
                self.publication.verify_watermark()
                self.publication.release()
                self.publication.advance_watermark()
        return True

    def _persist(self, offset, result):
        self.connection.executemany(
            "INSERT INTO candles(event_id, timeframe, opens_at, payload) VALUES (?, ?, ?, ?)",
            [(offset, row["timeframe"], row["opens_at"].isoformat(), encode(row)) for row in result.candles],
        )
        self.connection.executemany(
            "INSERT INTO signals(event_id, signal_id, timeframe, strategy_id, payload) VALUES (?, ?, ?, ?, ?)",
            [(offset, row["signal_id"], row["timeframe"], row["strategy_id"], encode(row)) for row in result.signals],
        )
        for table, rows in (("health_events", result.health), ("audit_logs", result.audit)):
            self.connection.executemany(
                f"INSERT INTO {table}(event_id, payload) VALUES (?, ?)",
                [(offset, encode(row)) for row in rows],
            )
