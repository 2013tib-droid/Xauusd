"""Transactional capture and deterministic replay for unqualified batch observations."""

from dataclasses import asdict
import json
from pathlib import Path
import sqlite3

from .batch import MINUTE, SECOND, Tick


SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS inputs (
    id INTEGER PRIMARY KEY, kind TEXT NOT NULL, at_ms INTEGER NOT NULL, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS state (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1), cursor_ms INTEGER NOT NULL,
    sealed_ms INTEGER NOT NULL, recovery_until_ms INTEGER NOT NULL, accepted_ms INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS ticks (
    event_ms INTEGER NOT NULL, fingerprint TEXT NOT NULL, multiplicity INTEGER NOT NULL,
    first_receipt_ms INTEGER NOT NULL, PRIMARY KEY(event_ms, fingerprint)
);
CREATE TABLE IF NOT EXISTS quality (
    start_ms INTEGER NOT NULL, reason TEXT NOT NULL, PRIMARY KEY(start_ms, reason)
);
CREATE TABLE IF NOT EXISTS candles (
    start_ms INTEGER PRIMARY KEY, available_ms INTEGER NOT NULL, coverage TEXT NOT NULL,
    bid TEXT NOT NULL, ask TEXT NOT NULL, first_receipt_cutoff_ms INTEGER NOT NULL
);
CREATE TRIGGER IF NOT EXISTS immutable_candle_update BEFORE UPDATE ON candles
    BEGIN SELECT RAISE(ABORT, 'published candles are immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_candle_delete BEFORE DELETE ON candles
    BEGIN SELECT RAISE(ABORT, 'published candles are immutable'); END;
CREATE TABLE IF NOT EXISTS corrections (
    input_id INTEGER NOT NULL, start_ms INTEGER NOT NULL, reasons TEXT NOT NULL,
    bid TEXT NOT NULL, ask TEXT NOT NULL, PRIMARY KEY(input_id, start_ms)
);
CREATE VIEW IF NOT EXISTS tick_timing AS
    SELECT event_ms, fingerprint, first_receipt_ms,
           first_receipt_ms - event_ms AS observation_delay_ms FROM ticks;
CREATE VIEW IF NOT EXISTS candle_quality AS
    SELECT start_ms, coverage, 0 AS qualified, 0 AS execution_allowed FROM candles
    WHERE start_ms NOT IN (SELECT start_ms FROM quality)
    UNION ALL
    SELECT start_ms,
           CASE WHEN max(reason = 'SCHEDULED_CLOSURE') THEN 'SCHEDULED_CLOSURE'
                WHEN max(reason IN ('RECOVERED', 'RECOVERY_WINDOW')) THEN 'RECOVERED_UNVERIFIED'
                ELSE 'DEGRADED' END, 0, 0 FROM quality GROUP BY start_ms;
CREATE VIEW IF NOT EXISTS batch_health AS
    SELECT state.cursor_ms, state.sealed_ms, state.recovery_until_ms,
           state.accepted_ms, inputs.kind AS last_capture_status, inputs.at_ms AS status_ms,
           (SELECT max(event_ms) FROM ticks) AS latest_event_ms,
           0 AS qualified, 0 AS execution_allowed
    FROM state LEFT JOIN inputs ON inputs.id = (
        SELECT max(id) FROM inputs WHERE kind IN ('BATCH', 'FAULT', 'RECONNECT'));
CREATE TABLE IF NOT EXISTS reconciliation (
    input_id INTEGER PRIMARY KEY, start_ms INTEGER NOT NULL, status TEXT NOT NULL,
    native_bid TEXT, ask_status TEXT NOT NULL CHECK (ask_status = 'NOT_VALIDATED')
);
"""

def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def minute(ms):
    return ms // MINUTE * MINUTE


def private_path(path):
    path = Path(path).expanduser().resolve()
    if any((parent / ".git").is_file() or (parent / ".git" / "HEAD").is_file()
           for parent in path.parents):
        raise ValueError("Batch data must be stored outside Git")
    return path


class TickJournal:
    def __init__(self, path, binding, origin_ms, closures=()):
        # Closures are explicit, owner-supplied UTC intervals for this broker/symbol.
        if origin_ms <= 0 or any(not 0 < a < b for a, b in closures):
            raise ValueError("Invalid origin or closure interval")
        self.closures = tuple(sorted(closures))
        self.config = encode({"binding": binding, "origin_ms": origin_ms, "closures": self.closures})
        self.db = sqlite3.connect(path)
        try:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript(SCHEMA)
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                stored = self.db.execute("SELECT value FROM settings").fetchone()
                if stored is None:
                    self.db.execute("INSERT INTO settings VALUES (?)", (self.config,))
                    self.db.execute("INSERT INTO state VALUES (1, ?, ?, ?, 0)",
                                    (minute(origin_ms), minute(origin_ms), 0))
                    if origin_ms % MINUTE:
                        self._mark(minute(origin_ms), "PARTIAL_START")
                elif stored[0] != self.config:
                    raise RuntimeError("Batch journal binding or configuration changed")
        except BaseException:
            self.db.close()
            raise

    def close(self):
        self.db.close()

    def checkpoint(self):
        return self.db.execute("""
            SELECT cursor_ms, sealed_ms, recovery_until_ms, accepted_ms,
                   (SELECT COALESCE(MAX(id), 0) FROM inputs) FROM state
        """).fetchone()

    def append(self, kind, at_ms, payload, *, expected=None):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            checkpoint = self.checkpoint()
            if expected is not None and expected != checkpoint:
                raise RuntimeError("Concurrent batch collector")
            input_id = self.db.execute("INSERT INTO inputs(kind, at_ms, payload) VALUES (?, ?, ?)",
                                       (kind, at_ms, encode(payload))).lastrowid
            if kind == "BATCH":
                self._apply(input_id, at_ms, payload, checkpoint)
            elif kind in ("RECONNECT", "FAULT"):
                self.db.execute("UPDATE state SET recovery_until_ms = max(recovery_until_ms, ?)",
                                (at_ms,))
            elif kind == "NATIVE":
                self._reconcile(input_id, at_ms, payload)
            else:
                raise ValueError("Unknown journal input")

    def ingest(self, pages, at_ms, checkpoint):
        self.append("BATCH", at_ms, [
            {"start": p.start_ms, "end": p.end_ms, "received": p.retrieved_ms,
             "retrieval_ns": p.retrieval_ns, "ticks": [(asdict(tick), count) for tick, count in p.ticks]}
            for p in pages
        ], expected=checkpoint)

    def _mark(self, start, reason):
        self.db.execute("INSERT OR IGNORE INTO quality VALUES (?, ?)", (start, reason))

    def _apply(self, input_id, at_ms, pages, checkpoint):
        cursor, sealed, recovery_until, accepted_ms, _ = checkpoint
        if (not pages or pages[0]["start"] > cursor or pages[-1]["end"] <= cursor
                or at_ms < accepted_ms):
            raise ValueError("Invalid cursor advancement or clock regression")
        changed = {}
        previous_end = pages[0]["start"]
        previous_receipt = accepted_ms
        for page in pages:
            low, high, received = page["start"], page["end"], page["received"]
            if not (low == previous_end < high <= received <= at_ms and received >= previous_receipt):
                raise ValueError("Invalid page interval or receipt")
            previous_end, previous_receipt = high, received
            self._apply_page(page, cursor, recovery_until, changed)
        for start in range(minute(cursor), min(previous_end, recovery_until), MINUTE):
            self._mark(start, "RECOVERY_WINDOW")
        for start, reasons in sorted(changed.items()):
            for reason in reasons:
                self._mark(start, reason)
            if start < sealed and self.db.execute(
                    "SELECT 1 FROM candles WHERE start_ms=?", (start,)).fetchone():
                bid, ask, _ = self._prices(start)
                self.db.execute("INSERT INTO corrections VALUES (?, ?, ?, ?, ?)",
                                (input_id, start, encode(sorted(reasons)), encode(bid), encode(ask)))
        # The cursor trails the request clock. Wait five additional seconds of
        # cursor progression before sealing, while continuing a wider overlap.
        while sealed + MINUTE + 5 * SECOND <= previous_end:
            self._seal(sealed, at_ms)
            sealed += MINUTE
        self.db.execute("UPDATE state SET cursor_ms=?, sealed_ms=?, accepted_ms=?",
                        (previous_end, sealed, at_ms))

    def _apply_page(self, page, cursor, recovery_until, changed):
        low, high, received = page["start"], page["end"], page["received"]
        old = {(stamp, key): count for stamp, key, count in self.db.execute(
            "SELECT event_ms, fingerprint, multiplicity FROM ticks WHERE event_ms>=? AND event_ms<?",
            (low, high))}
        for row, count in page["ticks"]:
            tick = Tick(**row)
            stamp, key = tick.event_ms, encode(row)
            if not low <= stamp < high or count < 1:
                raise ValueError("Tick outside page or invalid multiplicity")
            prior = old.pop((stamp, key), 0)
            if prior == count:
                continue
            reasons = set()
            if count > 1 or prior > 1:
                reasons.add("AMBIGUOUS_MULTIPLICITY")
            if prior:
                reasons.add("OVERLAP_DISAGREEMENT")
            elif stamp < cursor:
                reasons.add("LATE_TICK")
            if stamp < recovery_until:
                reasons.add("RECOVERED")
            if not prior and received - stamp > 15 * SECOND:
                reasons.add("DELAYED_RECEIPT")
            if reasons:
                changed.setdefault(minute(stamp), set()).update(reasons)
            self.db.execute("""
                INSERT INTO ticks VALUES (?, ?, ?, ?)
                ON CONFLICT(event_ms, fingerprint) DO UPDATE SET
                    multiplicity=max(ticks.multiplicity, excluded.multiplicity)
            """, (stamp, key, count, received))
        for stamp, _ in old:
            changed.setdefault(minute(stamp), set()).add("OVERLAP_DISAGREEMENT")

    def _prices(self, start):
        rows = [Tick(**json.loads(key)) for (key,) in self.db.execute(
            "SELECT fingerprint FROM ticks WHERE event_ms>=? AND event_ms<?",
            (start, start + MINUTE))]
        rows.sort()
        if not rows:
            return None, None, rows

        def ohlc(prices):
            return prices[0], max(prices), min(prices), prices[-1]

        return ohlc([tick.bid for tick in rows]), ohlc([tick.ask for tick in rows]), rows

    def _seal(self, start, available):
        end = start + MINUTE
        bid, ask, rows = self._prices(start)
        same_stamp_prices = {}
        for tick in rows:
            same_stamp_prices.setdefault(tick.event_ms, set()).add((tick.bid, tick.ask))
        if any(len(prices) > 1 for prices in same_stamp_prices.values()):
            self._mark(start, "AMBIGUOUS_ORDER")
        if any(tick.ask - tick.bid > 1.0 for tick in rows):
            self._mark(start, "SPREAD")
        if not rows and any(a <= start and end <= b for a, b in self.closures):
            self._mark(start, "SCHEDULED_CLOSURE")
            return
        before = self.db.execute("SELECT max(event_ms) FROM ticks WHERE event_ms<?",
                                 (start,)).fetchone()[0]
        stamps = [start, *(tick.event_ms for tick in rows), end]
        if rows and before is not None and before >= start - MINUTE:
            stamps.insert(0, before)
            stamps.remove(start)
        if max(b - a for a, b in zip(stamps, stamps[1:])) > 20 * SECOND:
            self._mark(start, "UNEXPLAINED_GAP")
        if any(a < end and start < b for a, b in self.closures):
            self._mark(start, "SESSION_BOUNDARY")
        reasons = self.db.execute("SELECT reason FROM quality WHERE start_ms=?", (start,)).fetchall()
        if reasons or not rows:
            return
        cutoff = self.db.execute("SELECT max(first_receipt_ms) FROM ticks WHERE event_ms>=? AND event_ms<?",
                                 (start, end)).fetchone()[0]
        self.db.execute("INSERT INTO candles VALUES (?, ?, 'BATCH_UNVERIFIED', ?, ?, ?)",
                        (start, available, encode(bid), encode(ask), cutoff))

    def next_reconciliation(self, after, now):
        row = self.db.execute("""
            SELECT start_ms FROM candles WHERE start_ms > ?
            AND start_ms NOT IN (
                SELECT r.start_ms FROM reconciliation r JOIN inputs i ON r.input_id = i.id
                WHERE r.status != 'MISSING' OR i.at_ms > ?
            )
            ORDER BY start_ms LIMIT 1
        """, (after, now - MINUTE)).fetchone()
        return row[0] if row else None

    def _reconcile(self, input_id, at_ms, payload):
        start, status, native, tolerance = payload
        row = self.db.execute("SELECT bid FROM candles WHERE start_ms=? AND available_ms<=?",
                              (start, at_ms)).fetchone()
        if row is None or start + MINUTE > at_ms:
            raise ValueError("Only available closed candles can be reconciled")
        if status == "COMPARABLE":
            bid = json.loads(row[0])
            status = "MATCH" if all(abs(a - b) <= tolerance for a, b in zip(bid, native)) else "MISMATCH"
        self.db.execute("INSERT INTO reconciliation VALUES (?, ?, ?, ?, 'NOT_VALIDATED')",
                        (input_id, start, status, encode(native)))


def replay_ticks(source, output):
    source, output = private_path(source), private_path(output)
    if source == output:
        raise ValueError("Replay requires a separate output")
    # Reserve exclusively before opening SQLite, so replay cannot replace a capture.
    output.touch(exist_ok=False, mode=0o600)
    try:
        with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as db:
            db.execute("BEGIN")
            config = json.loads(db.execute("SELECT value FROM settings").fetchone()[0])
            journal = TickJournal(output, **config)
            try:
                for kind, at_ms, payload in db.execute("SELECT kind, at_ms, payload FROM inputs ORDER BY id"):
                    journal.append(kind, at_ms, json.loads(payload))
            finally:
                journal.close()
    except BaseException:
        output.unlink()
        raise
