"""Transactional capture and deterministic replay for unqualified batch observations."""

import base64
import binascii
from contextlib import closing, contextmanager
from dataclasses import asdict
import errno
import json
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import mkdtemp
import zlib

from ...durable import fsync_directory, fsync_file
from .batch import ClockAnomaly, MINUTE, SECOND, Tick
from .storage_limits import has_journal_sidecars, read_replay_snapshot


RECOVERY_ATTEMPTS = 3
RECOVERY_DELAY_MS = MINUTE
OVERLAP_MS = 15 * SECOND
MAX_ACTIVE_RECOVERY = 1024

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
CREATE TABLE IF NOT EXISTS coverage_intervals (
    start_ms INTEGER NOT NULL, end_ms INTEGER NOT NULL,
    coverage TEXT NOT NULL DEFAULT 'UNVERIFIED' CHECK (coverage = 'UNVERIFIED'),
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_ms INTEGER,
    recovery_status TEXT NOT NULL DEFAULT 'PENDING',
    PRIMARY KEY(start_ms, end_ms), CHECK (start_ms < end_ms)
);
CREATE INDEX IF NOT EXISTS recovery_first ON coverage_intervals(next_attempt_ms, start_ms, end_ms)
    WHERE recovery_status = 'PENDING' AND attempts = 0;
CREATE INDEX IF NOT EXISTS recovery_active ON coverage_intervals(next_attempt_ms, start_ms, end_ms)
    WHERE recovery_status = 'PENDING';
CREATE INDEX IF NOT EXISTS recovery_deferred ON coverage_intervals(end_ms, start_ms)
    WHERE recovery_status = 'DEFERRED';
CREATE TABLE IF NOT EXISTS clock_trust (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    status TEXT NOT NULL CHECK (status IN ('TRUSTED', 'UNTRUSTED')),
    at_ms INTEGER NOT NULL, evidence TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS coverage_reads (
    input_id INTEGER NOT NULL, start_ms INTEGER NOT NULL, end_ms INTEGER NOT NULL,
    received_ms INTEGER, observed_first_ms INTEGER, observed_last_ms INTEGER,
    observed_rows INTEGER, result TEXT NOT NULL, suspected_truncation INTEGER NOT NULL,
    detail TEXT, PRIMARY KEY(input_id, start_ms, end_ms)
);
CREATE TABLE IF NOT EXISTS coverage_schema (version INTEGER PRIMARY KEY CHECK (version = 1));
CREATE TABLE IF NOT EXISTS reconciliation (
    input_id INTEGER PRIMARY KEY, start_ms INTEGER NOT NULL, status TEXT NOT NULL,
    native_bid TEXT, ask_status TEXT NOT NULL CHECK (ask_status = 'NOT_VALIDATED')
);
"""

DIAGNOSTIC_VIEWS = {
    "tick_timing": """
    SELECT event_ms, fingerprint, first_receipt_ms,
           first_receipt_ms - event_ms AS observation_delay_ms FROM ticks
    """,
    "candle_quality": """
    SELECT start_ms, coverage, 0 AS qualified, 0 AS execution_allowed FROM candles
    WHERE start_ms NOT IN (SELECT start_ms FROM quality)
    UNION ALL
    SELECT start_ms,
           CASE WHEN max(reason = 'SCHEDULED_CLOSURE') THEN 'SCHEDULED_CLOSURE'
                WHEN max(reason IN ('RECOVERED', 'RECOVERY_WINDOW')) THEN 'RECOVERED_UNVERIFIED'
                ELSE 'DEGRADED' END, 0, 0 FROM quality GROUP BY start_ms
    """,
    "batch_health": """
    SELECT state.cursor_ms, state.sealed_ms, state.recovery_until_ms,
           state.accepted_ms, inputs.kind AS last_capture_status, inputs.at_ms AS status_ms,
           (SELECT max(event_ms) FROM ticks) AS latest_event_ms,
           0 AS qualified, 0 AS execution_allowed
    FROM state LEFT JOIN inputs ON inputs.id = (
        SELECT max(id) FROM inputs WHERE kind IN ('BATCH', 'FAULT', 'RECONNECT'))
    """,
    "unverified_coverage_ranges": """
    WITH ordered AS (
        SELECT start_ms, end_ms, max(end_ms) OVER (ORDER BY start_ms, end_ms
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_end
        FROM coverage_intervals
    ), grouped AS (
        SELECT start_ms, end_ms, sum(CASE WHEN prior_end >= start_ms THEN 0 ELSE 1 END)
            OVER (ORDER BY start_ms, end_ms) AS group_id FROM ordered
    )
    SELECT min(start_ms) AS start_ms, max(end_ms) AS end_ms, 'UNVERIFIED' AS coverage
    FROM grouped GROUP BY group_id
    """,
}


class CaptureDeadlineExpired(Exception):
    """Foreground publication expired or could not be confirmed in time."""

    def __init__(self, *, committed=False):
        self.committed = committed
        super().__init__("CAPTURE_COMMIT_OVERRUN" if committed else "CAPTURE_STALE")


class CaptureAckFailed(Exception):
    """A committed payload could not be acknowledged for publication (R51-IQA-01)."""


def check_capture_deadline(deadline_ns, timer_ns):
    if deadline_ns is not None and timer_ns() >= deadline_ns:
        raise CaptureDeadlineExpired()


def _publication_pending(db):
    return (db.execute("SELECT 1 FROM sqlite_master WHERE name='capture_publication_pending'").fetchone()
            and db.execute("SELECT 1 FROM capture_publication_pending").fetchone())


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


# R5.2: halaman tick BATCH/RECOVERY disimpan ringkas. Teks payload tetap JSON
# yang valid; daftar halaman kanonik dikompres zlib lalu base64. Baris lama
# (daftar halaman JSON polos) tetap dibaca apa adanya.
PAGES_CODEC = "zlib-b64-json/1"
PAGES_CODEC_LEVEL = 9
MAX_DECODED_PAGES_BYTES = 64 * 1024 * 1024
COMPACT_KINDS = ("BATCH", "RECOVERY")
_COMPACT_KEYS = {"pages_codec", "pages_z"}


def _compact_pages(text):
    return {"pages_codec": PAGES_CODEC,
            "pages_z": base64.b64encode(zlib.compress(text.encode("ascii"), PAGES_CODEC_LEVEL)).decode("ascii")}


def _expand_pages(value):
    if value.get("pages_codec") != PAGES_CODEC:
        raise ValueError("JOURNAL_PAYLOAD_CODEC_UNKNOWN")
    data = value.get("pages_z")
    if not isinstance(data, str):
        raise ValueError("JOURNAL_PAYLOAD_CORRUPT")
    try:
        packed = base64.b64decode(data.encode("ascii"), validate=True)
        inflater = zlib.decompressobj()
        raw = inflater.decompress(packed, MAX_DECODED_PAGES_BYTES)
        if inflater.unconsumed_tail or not inflater.eof or inflater.unused_data:
            raise ValueError
        text = raw.decode("ascii")
        pages = json.loads(text)
    except (UnicodeError, binascii.Error, zlib.error, ValueError):
        raise ValueError("JOURNAL_PAYLOAD_CORRUPT") from None
    # Hanya bentuk kanonik yang diterima, jadi teks hasil dekode sama persis
    # dengan yang akan dihasilkan journal format lama untuk input yang sama.
    if not isinstance(pages, list) or encode(pages) != text:
        raise ValueError("JOURNAL_PAYLOAD_CORRUPT")
    return pages


def store_payload(kind, payload):
    """Teks yang disimpan di ``inputs.payload``; BATCH/RECOVERY memakai kodek ringkas."""
    canonical = encode(payload)
    if isinstance(payload, dict) and _COMPACT_KEYS & payload.keys():
        raise ValueError("Journal payload uses reserved codec keys")
    if kind == "BATCH" and isinstance(payload, (list, tuple)):
        stored = encode(_compact_pages(canonical))
    elif (kind == "RECOVERY" and isinstance(payload, dict)
          and isinstance(payload.get("pages"), (list, tuple))):
        rest = {key: item for key, item in payload.items() if key != "pages"}
        stored = encode({**rest, **_compact_pages(encode(payload["pages"]))})
    else:
        return canonical
    if len(stored) >= len(canonical):
        # Halaman kecil (mis. recovery satu detik) tidak diuntungkan kompresi.
        return canonical
    # Tolak tulis bila baris ringkas tidak mengembalikan payload kanonik.
    if encode(decode_payload(kind, stored)) != canonical:
        raise ValueError("JOURNAL_PAYLOAD_ROUNDTRIP")
    return stored


def decode_payload(kind, text):
    """Kebalikan ``store_payload``; juga membaca baris format lama (JSON polos)."""
    value = json.loads(text)
    if kind not in COMPACT_KINDS or not isinstance(value, dict) or not _COMPACT_KEYS & value.keys():
        return value
    if kind == "BATCH":
        if value.keys() != _COMPACT_KEYS:
            raise ValueError("JOURNAL_PAYLOAD_CORRUPT")
        return _expand_pages(value)
    if "pages" in value or not _COMPACT_KEYS <= value.keys():
        raise ValueError("JOURNAL_PAYLOAD_CORRUPT")
    rest = {key: item for key, item in value.items() if key not in _COMPACT_KEYS}
    return {**rest, "pages": _expand_pages(value)}


def minute(ms):
    return ms // MINUTE * MINUTE


def private_path(path):
    path = Path(path).expanduser().resolve()
    if any(part.startswith(".tick-replay-") for part in path.parts):
        raise ValueError("Replay staging paths are private")
    if any((parent / ".git").is_file() or (parent / ".git" / "HEAD").is_file()
           for parent in path.parents):
        raise ValueError("Batch data must be stored outside Git")
    return path


class TickJournal:
    def __init__(self, path, binding, origin_ms, closures=(), *, require_attestation=False, busy_timeout=5):
        # Closures are explicit, owner-supplied UTC intervals for this broker/symbol.
        if origin_ms <= 0 or any(not 0 < a < b for a, b in closures):
            raise ValueError("Invalid origin or closure interval")
        self.closures = tuple(sorted(closures))
        self.config = encode({"binding": binding, "origin_ms": origin_ms, "closures": self.closures})
        # R51-IQA-02: selama karantina publikasi, settings memuat kunci tambahan
        # ini. Replay pra-R5.1 meneruskan settings apa adanya ke konstruktornya
        # dan menolak kunci yang tidak dikenal, jadi ia tidak bisa mengekspor
        # journal yang dikarantina. Ditulis atomik bersama marker karantina.
        self.pending_config = encode(dict(json.loads(self.config), publication_unconfirmed=True))
        self.writer_epoch = None
        self.db = sqlite3.connect(path, timeout=busy_timeout)
        self.db.create_function("r5_writer_protocol", 0, lambda: 1, deterministic=True)
        try:
            if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='replay_complete'").fetchone():
                raise ValueError("Completed replay artifacts are read-only")
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript(SCHEMA)
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                self.db.execute("CREATE TABLE IF NOT EXISTS pilot_clock_policy (required INTEGER PRIMARY KEY)")
                if require_attestation:
                    self.db.execute("INSERT OR IGNORE INTO pilot_clock_policy VALUES (1)")
                    self.db.execute("CREATE TABLE IF NOT EXISTS pilot_utc_challenges (nonce TEXT PRIMARY KEY)")
                self.db.execute("""
                    CREATE TABLE IF NOT EXISTS pilot_writer_epoch (
                        singleton INTEGER PRIMARY KEY CHECK (singleton = 1), epoch INTEGER NOT NULL
                    )
                """)
                if self.db.execute("SELECT 1 FROM pilot_clock_policy").fetchone():
                    # Older SQLite connections have no protocol function and
                    # fail closed if still open across a pilot migration.
                    self.db.execute("""
                        CREATE TRIGGER IF NOT EXISTS pilot_input_protocol BEFORE INSERT ON inputs
                        WHEN r5_writer_protocol() <> 1
                        BEGIN SELECT RAISE(ABORT, 'pilot journal writer protocol required'); END
                    """)
                stored = self.db.execute("SELECT value FROM settings").fetchone()
                if stored is None:
                    self.db.execute("INSERT INTO settings VALUES (?)", (self.config,))
                    self.db.execute("INSERT INTO state VALUES (1, ?, ?, ?, 0)",
                                    (minute(origin_ms), minute(origin_ms), 0))
                    if origin_ms % MINUTE:
                        self._mark(minute(origin_ms), "PARTIAL_START")
                elif stored[0] != self.config and not (
                    stored[0] == self.pending_config and _publication_pending(self.db)
                ):
                    raise RuntimeError("Batch journal binding or configuration changed")
                self._install_publication_guard()
                if stored is not None and stored[0] == self.config and _publication_pending(self.db):
                    # Karantina lama (R5.1/R5.2) dinaikkan ke gerbang skema tanpa
                    # menghapus marker; marker tidak pernah dibersihkan di tempat.
                    self.db.execute("UPDATE settings SET value=?", (self.pending_config,))
                self.db.execute("DROP INDEX IF EXISTS coverage_due")
                if not self.db.execute("SELECT 1 FROM coverage_schema").fetchone():
                    self._restore_coverage(minute(origin_ms))
                    self.db.execute("INSERT INTO coverage_schema VALUES (1)")
                self.db.execute("""
                    UPDATE coverage_intervals SET recovery_status='DEFERRED'
                    WHERE rowid IN (
                        SELECT rowid FROM coverage_intervals WHERE recovery_status='PENDING'
                        ORDER BY next_attempt_ms, start_ms, end_ms LIMIT -1 OFFSET ?
                    )
                """, (MAX_ACTIVE_RECOVERY,))
        except BaseException:
            self.db.close()
            raise

    def _install_publication_guard(self):
        if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='capture_publication_pending'").fetchone():
            return
        self.db.execute("CREATE TABLE capture_publication_pending (input_id INTEGER PRIMARY KEY)")
        self.db.execute("""
            CREATE TRIGGER block_unconfirmed_capture BEFORE INSERT ON inputs
            WHEN new.kind != 'FAULT' AND EXISTS (SELECT 1 FROM capture_publication_pending)
            BEGIN SELECT RAISE(ABORT, 'CAPTURE_PUBLICATION_UNCONFIRMED'); END
        """)
        for name, query in DIAGNOSTIC_VIEWS.items():
            self.db.execute(f"DROP VIEW IF EXISTS {name}")
            self.db.execute(f"""
                CREATE VIEW {name} AS SELECT * FROM ({query})
                WHERE NOT EXISTS (SELECT 1 FROM capture_publication_pending)
            """)

    def close(self):
        self.db.close()

    def checkpoint(self):
        return self.db.execute("""
            SELECT cursor_ms, sealed_ms, recovery_until_ms, accepted_ms,
                   (SELECT COALESCE(MAX(id), 0) FROM inputs) FROM state
        """).fetchone()

    def clock_untrusted(self):
        return self.db.execute("SELECT 1 FROM clock_trust WHERE status='UNTRUSTED'").fetchone() is not None

    def _clock_state(self, status, at_ms, evidence):
        self.db.execute("INSERT OR REPLACE INTO clock_trust VALUES (1, ?, ?, ?)",
                        (status, at_ms, encode(evidence)))

    def attest(self, observation, now_ms, observed_ns, *, renew=False):
        """Record a checked external UTC observation.

        A first attestation claims a new writer epoch (fencing older writers).
        A renewal keeps the epoch, is accepted only from the current owner of a
        trusted journal, and never clears a latch.
        """
        checkpoint = self.checkpoint()
        evidence = observation.check(now_ms, observed_ns, checkpoint[3])
        if renew:
            evidence = dict(evidence, renewal=True)
        self.writer_epoch = self.append("CLOCK_ATTESTED", now_ms, evidence, expected=checkpoint,
                                        _attesting=True, _renewing=renew)

    def append(self, kind, at_ms, payload, *, expected=None, _replay=False, _attesting=False,
               _renewing=False, deadline_ns=None, timer_ns=None, _stored=None):
        claimed_epoch = None
        with self.db:
            check_capture_deadline(deadline_ns, timer_ns)
            try:
                self.db.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as error:
                if getattr(error, "sqlite_errorcode", None) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                    check_capture_deadline(deadline_ns, timer_ns)
                raise
            check_capture_deadline(deadline_ns, timer_ns)
            checkpoint = self.checkpoint()
            if expected is not None and expected != checkpoint:
                raise RuntimeError("Concurrent batch collector")
            required = self.db.execute("SELECT 1 FROM pilot_clock_policy").fetchone() is not None
            epoch = self.db.execute("SELECT epoch FROM pilot_writer_epoch WHERE singleton=1").fetchone()
            owner = epoch is not None and epoch[0] == self.writer_epoch
            if required and _replay:
                raise ValueError("Replay requires a separate staging journal")
            if required and kind == "CLOCK_ATTESTED" and not _attesting:
                raise ValueError("CLOCK_ATTESTATION_REQUIRED")
            if kind in ("BATCH", "RECOVERY", "NATIVE") and (self.clock_untrusted() or (required and not owner)):
                raise ValueError("CLOCK_UNTRUSTED")
            if required and epoch is not None and not (owner or _attesting):
                raise RuntimeError("Stale batch collector")
            if _stored is None:
                stored = store_payload(kind, payload)
            elif _replay and encode(decode_payload(kind, _stored)) == encode(payload):
                # Replay menyalin teks input sumber apa adanya (format lama atau baru).
                stored = _stored
            else:
                raise ValueError("Stored payload does not match the replayed input")
            input_id = self.db.execute("INSERT INTO inputs(kind, at_ms, payload) VALUES (?, ?, ?)",
                                       (kind, at_ms, stored)).lastrowid
            if kind == "BATCH":
                self._apply(input_id, at_ms, payload, checkpoint)
            elif kind == "RECOVERY":
                self._apply_recovery(input_id, at_ms, payload, checkpoint, recorded=_replay)
            elif kind in ("RECONNECT", "FAULT"):
                if kind == "FAULT":
                    self._record_fault(input_id, at_ms, payload,
                                       schedule=not (isinstance(payload, dict) and payload.get("global_recovery")))
                    if isinstance(payload, dict) and payload.get("clock_latch"):
                        self._clock_state("UNTRUSTED", at_ms, payload)
                self.db.execute("UPDATE state SET recovery_until_ms = max(recovery_until_ms, ?)",
                                (checkpoint[3] if kind == "FAULT" and isinstance(payload, dict)
                                 and str(payload.get("reason")).startswith("CLOCK_") else at_ms,))
            elif kind == "CLOCK_ATTESTED":
                if not isinstance(payload, dict) or not str(payload.get("source", "")).strip():
                    raise ValueError("Clock attestation requires an evidence source")
                if at_ms < checkpoint[3]:
                    raise ValueError("Clock attestation precedes accepted journal time")
                if _renewing and not (_attesting and required and owner):
                    raise RuntimeError("Stale batch collector")
                if _renewing and self.clock_untrusted():
                    raise ValueError("CLOCK_UNTRUSTED")
                if _attesting:
                    try:
                        self.db.execute("INSERT INTO pilot_utc_challenges VALUES (?)", (payload["challenge"],))
                    except sqlite3.IntegrityError:
                        raise ClockAnomaly("CLOCK_ATTESTATION_REPLAY") from None
                    if _renewing:
                        claimed_epoch = epoch[0]
                    else:
                        claimed_epoch = 1 if epoch is None else epoch[0] + 1
                        self.db.execute("INSERT OR REPLACE INTO pilot_writer_epoch VALUES (1, ?)",
                                        (claimed_epoch,))
                self._clock_state("TRUSTED", at_ms, payload)
                self.db.execute("UPDATE state SET recovery_until_ms=max(recovery_until_ms, ?)", (at_ms,))
            elif kind == "NATIVE":
                self._reconcile(input_id, at_ms, payload)
            else:
                raise ValueError("Unknown journal input")
            if deadline_ns is not None:
                self.db.execute("INSERT INTO capture_publication_pending VALUES (?)", (input_id,))
                self.db.execute("UPDATE settings SET value=?", (self.pending_config,))
                check_capture_deadline(deadline_ns, timer_ns)
                self.db.commit()
                if timer_ns() >= deadline_ns:
                    raise CaptureDeadlineExpired(committed=True)
                # A durable payload commit was observed within the deadline.
                # Until this acknowledgement commits, readers fail closed.
                # R51-IQA-01: any failure of the acknowledgement transaction is a
                # distinct, classified stop; the marker stays and readers refuse.
                try:
                    self.db.execute("BEGIN IMMEDIATE")
                    self.db.execute("DELETE FROM capture_publication_pending WHERE input_id=?", (input_id,))
                    self.db.execute("UPDATE settings SET value=?", (self.config,))
                    self.db.commit()
                except sqlite3.Error as error:
                    raise CaptureAckFailed("CAPTURE_ACK_FAILED") from error
        return claimed_epoch

    @staticmethod
    def _encode_pages(pages):
        return [
            {"start": p.start_ms, "end": p.end_ms, "received": p.retrieved_ms,
             "retrieval_ns": p.retrieval_ns, "ticks": [(asdict(tick), count) for tick, count in p.ticks]}
            for p in pages
        ]

    def ingest(self, pages, at_ms, checkpoint, *, deadline_ns=None, timer_ns=None):
        timing = {} if deadline_ns is None else {"deadline_ns": deadline_ns, "timer_ns": timer_ns}
        self.append("BATCH", at_ms, self._encode_pages(pages), expected=checkpoint, **timing)

    def next_recovery(self, now_ms, *, first=True):
        if self.clock_untrusted():
            return None
        if first:
            interval = self._select_recovery(now_ms, first=True)
            if interval is not None:
                return interval
        return self._select_recovery(now_ms, first=False)

    def _select_recovery(self, now_ms, *, first):
        # The index scans at most MAX_ACTIVE_RECOVERY entries, including any
        # intervals held inside the realtime overlap.
        first_only = "AND attempts=0" if first else ""
        return self.db.execute(f"""
            SELECT start_ms, end_ms, attempts FROM coverage_intervals
            WHERE recovery_status='PENDING' AND next_attempt_ms <= ?
                AND end_ms <= (SELECT cursor_ms FROM state) - ? {first_only}
            ORDER BY next_attempt_ms, start_ms, end_ms LIMIT 1
        """, (now_ms, OVERLAP_MS)).fetchone()

    def recovery_metrics(self, now_ms):
        counts = dict(self.db.execute("SELECT recovery_status, count(*) FROM coverage_intervals GROUP BY 1"))
        oldest = self.db.execute("""
            SELECT min(end_ms) FROM coverage_intervals WHERE recovery_status IN ('PENDING','DEFERRED')
        """).fetchone()[0]
        mode = "CLOCK_UNTRUSTED" if self.clock_untrusted() else (
            "RECOVERY_OVERLOAD" if counts.get("DEFERRED") else "NORMAL"
        )
        return {
            "mode": mode,
            "active": counts.get("PENDING", 0), "deferred": counts.get("DEFERRED", 0),
            "exhausted": counts.get("EXHAUSTED", 0), "unverified": sum(counts.values()),
            "attempts": self.db.execute("SELECT coalesce(sum(attempts), 0) FROM coverage_intervals").fetchone()[0],
            "oldest_pending_ms": None if oldest is None else max(0, now_ms - oldest),
        }

    def operational_backlog(self, now_ms, deferred_limit):
        oldest, due = self.db.execute("""
            SELECT min(end_ms), min(CASE WHEN end_ms <= (SELECT cursor_ms FROM state) - ?
                                   THEN next_attempt_ms END)
            FROM coverage_intervals WHERE recovery_status='PENDING'
        """, (OVERLAP_MS,)).fetchone()
        deferred_oldest = self.db.execute("""
            SELECT end_ms FROM coverage_intervals WHERE recovery_status='DEFERRED'
            ORDER BY end_ms, start_ms LIMIT 1
        """).fetchone()
        if deferred_oldest is not None:
            oldest = min(oldest if oldest is not None else now_ms, deferred_oldest[0])
        deferred = self.db.execute("""
            SELECT count(*) FROM (
                SELECT 1 FROM coverage_intervals WHERE recovery_status='DEFERRED' LIMIT ?
            )
        """, (deferred_limit,)).fetchone()[0]
        return max(0, now_ms - (oldest or now_ms)), max(0, now_ms - (due or now_ms)), deferred

    def recover(self, interval, pages, at_ms, checkpoint, *, failure=None,
                deadline_ns=None, timer_ns=None):
        # R51-IQA-03: an operational recovery commit obeys the same publication
        # deadline and quarantine marker as a foreground BATCH.
        self.append("RECOVERY", at_ms, {
            "interval": list(interval), "pages": self._encode_pages(pages), "failure": failure,
        }, expected=checkpoint, deadline_ns=deadline_ns, timer_ns=timer_ns)

    def _unresolved(self, low, high, at_ms):
        full = self.db.execute("""
            SELECT 1 FROM coverage_intervals WHERE recovery_status='PENDING'
            LIMIT 1 OFFSET ?
        """, (MAX_ACTIVE_RECOVERY - 1,)).fetchone()
        self.db.execute("""
            INSERT OR IGNORE INTO coverage_intervals(start_ms, end_ms, next_attempt_ms, recovery_status)
            VALUES (?, ?, ?, ?)
        """, (low, high, max(at_ms, high) + RECOVERY_DELAY_MS, "DEFERRED" if full else "PENDING"))

    def _promote_deferred(self):
        self.db.execute("""
            UPDATE coverage_intervals SET recovery_status='PENDING' WHERE rowid = (
                SELECT rowid FROM coverage_intervals WHERE recovery_status='DEFERRED'
                ORDER BY end_ms, start_ms LIMIT 1
            )
        """)

    def _record_page(self, input_id, page, suspected):
        stamps = [row["event_ms"] for row, _ in page["ticks"]]
        self.db.execute("INSERT INTO coverage_reads VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
            input_id, page["start"], page["end"], page["received"], min(stamps, default=None),
            max(stamps, default=None), sum(n for _, n in page["ticks"]),
            "OBSERVED_UNVERIFIED" if stamps else "EMPTY_UNVERIFIED", int(suspected), None,
        ))

    def _record_fault(self, input_id, at_ms, payload, *, schedule=True):
        if not isinstance(payload, dict) or not payload.get("window"):
            return
        low, high = payload["window"]
        reason = payload["reason"]
        self.db.execute("INSERT INTO coverage_reads VALUES (?, ?, ?, NULL, NULL, NULL, NULL, ?, ?, ?)", (
            input_id, low, high, "INCOMPLETE",
            int(reason in ("SATURATED_SECOND", "PAGE_BUDGET_EXHAUSTED")), reason,
        ))
        if schedule:
            # A rejected attempt may overlap both scanned and unscanned time.
            self._unresolved(low, high, high if reason.startswith("CLOCK_") else at_ms)

    def _restore_coverage(self, cursor):
        # Upgrade old journals from the committed input log without touching
        # their original candles, ticks or corrections.
        self.db.execute("""
            CREATE TEMP TABLE coverage_seen (
                stamp INTEGER NOT NULL, fingerprint TEXT NOT NULL, count INTEGER NOT NULL,
                PRIMARY KEY(stamp, fingerprint)
            )
        """)
        for input_id, kind, at_ms, payload in self.db.execute(
                "SELECT id, kind, at_ms, payload FROM inputs WHERE kind IN ('BATCH','FAULT') ORDER BY id"):
            value = decode_payload(kind, payload)
            if kind == "FAULT":
                self._record_fault(input_id, at_ms, value)
                continue
            for page in value:
                low, high = page["start"], page["end"]
                old = self.db.execute(
                    "SELECT stamp, fingerprint, count FROM coverage_seen WHERE stamp>=? AND stamp<?",
                    (low, high))
                reported = {(row["event_ms"], encode(row)): count for row, count in page["ticks"]}
                self._record_page(input_id, page, any(
                    reported.get((stamp, key), 0) < count for stamp, key, count in old))
                self.db.executemany("""
                    INSERT INTO coverage_seen VALUES (?, ?, ?)
                    ON CONFLICT(stamp, fingerprint) DO UPDATE SET count=max(count, excluded.count)
                """, ((stamp, key, count) for (stamp, key), count in reported.items()))
                if high > cursor:
                    self._unresolved(max(cursor, low), high, at_ms)
                    cursor = high
        self.db.execute("DROP TABLE coverage_seen")

    def _apply_recovery(self, input_id, at_ms, payload, checkpoint, *, recorded=False):
        low, high, attempts = payload["interval"]
        eligible = self.db.execute("""
            SELECT attempts, next_attempt_ms, recovery_status FROM coverage_intervals
            WHERE start_ms=? AND end_ms=?
        """, (low, high)).fetchone()
        if (at_ms < checkpoint[3] or high > checkpoint[0] - OVERLAP_MS or not eligible
                or eligible[0] != attempts or eligible[1] is None or eligible[1] > at_ms
                or (eligible[2] != "PENDING" and not recorded)):
            raise ValueError("Recovery interval is stale or ineligible")
        pages, failure = payload["pages"], payload["failure"]
        if failure and not pages:
            self._record_fault(input_id, at_ms, {"window": [low, high], "reason": failure}, schedule=False)
        elif pages and not failure and pages[0]["start"] == low and pages[-1]["end"] == high:
            changed = {}
            previous_end, previous_receipt = low, checkpoint[3]
            for page in pages:
                start, end, receipt = page["start"], page["end"], page["received"]
                if not start == previous_end < end <= receipt <= at_ms or receipt < previous_receipt:
                    raise ValueError("Invalid recovery page interval or receipt")
                previous_end, previous_receipt = end, receipt
                suspected = self._apply_page(page, checkpoint[0], high, changed)
                self._record_page(input_id, page, suspected)
            self._record_changes(input_id, checkpoint[1], changed)
            self.db.execute("UPDATE state SET accepted_ms=?", (at_ms,))
        else:
            raise ValueError("Invalid recovery outcome")
        attempts += 1
        exhausted = attempts >= RECOVERY_ATTEMPTS
        self.db.execute("""
            UPDATE coverage_intervals SET attempts=?, next_attempt_ms=?, recovery_status=?
            WHERE start_ms=? AND end_ms=?
        """, (attempts, None if exhausted else at_ms + RECOVERY_DELAY_MS,
              "EXHAUSTED" if exhausted else eligible[2], low, high))
        if exhausted and eligible[2] == "PENDING":
            self._promote_deferred()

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
            suspected = self._apply_page(page, cursor, recovery_until, changed)
            self._record_page(input_id, page, suspected)
            if high > cursor:
                self._unresolved(max(cursor, low), high, at_ms)
        for start in range(minute(cursor), min(previous_end, recovery_until), MINUTE):
            self._mark(start, "RECOVERY_WINDOW")
        self._record_changes(input_id, sealed, changed)
        # The cursor trails the request clock. Wait five additional seconds of
        # cursor progression before sealing, while continuing a wider overlap.
        while sealed + MINUTE + 5 * SECOND <= previous_end:
            self._seal(sealed, at_ms)
            sealed += MINUTE
        self.db.execute("UPDATE state SET cursor_ms=?, sealed_ms=?, accepted_ms=?",
                        (previous_end, sealed, at_ms))

    def _record_changes(self, input_id, sealed, changed):
        for start, reasons in sorted(changed.items()):
            for reason in reasons:
                self._mark(start, reason)
            if start < sealed and self.db.execute(
                    "SELECT 1 FROM candles WHERE start_ms=?", (start,)).fetchone():
                bid, ask, _, ambiguous = self._prices(start)
                if ambiguous:
                    reasons.add("AMBIGUOUS_ORDER")
                    self._mark_order(start, bid, ask)
                self.db.execute("INSERT INTO corrections VALUES (?, ?, ?, ?, ?)",
                                (input_id, start, encode(sorted(reasons)), encode(bid), encode(ask)))

    def _apply_page(self, page, cursor, recovery_until, changed):
        low, high, received = page["start"], page["end"], page["received"]
        old = {(stamp, key): count for stamp, key, count in self.db.execute(
            "SELECT event_ms, fingerprint, multiplicity FROM ticks WHERE event_ms>=? AND event_ms<?",
            (low, high))}
        suspected = False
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
                suspected |= count < prior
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

        return suspected or bool(old)

    def _prices(self, start):
        rows = [Tick(**json.loads(key)) for (key,) in self.db.execute(
            "SELECT fingerprint FROM ticks WHERE event_ms>=? AND event_ms<?",
            (start, start + MINUTE))]
        rows.sort()
        if not rows:
            return None, None, rows, False

        cohorts = {}
        for tick in rows:
            cohorts.setdefault(tick.event_ms, set()).add((tick.bid, tick.ask))

        def ohlc(side):
            prices = [getattr(tick, side) for tick in rows]
            position = 0 if side == "bid" else 1

            def endpoint(stamp):
                possible = {pair[position] for pair in cohorts[stamp]}
                return possible.pop() if len(possible) == 1 else None

            return endpoint(rows[0].event_ms), max(prices), min(prices), endpoint(rows[-1].event_ms)

        return ohlc("bid"), ohlc("ask"), rows, any(len(prices) > 1 for prices in cohorts.values())

    def _mark_order(self, start, bid, ask):
        self._mark(start, "AMBIGUOUS_ORDER")
        for side, prices in (("BID", bid), ("ASK", ask)):
            if prices[0] is None:
                self._mark(start, f"AMBIGUOUS_{side}_OPEN")
            if prices[-1] is None:
                self._mark(start, f"AMBIGUOUS_{side}_CLOSE")

    def _seal(self, start, available):
        end = start + MINUTE
        bid, ask, rows, ambiguous = self._prices(start)
        if ambiguous:
            self._mark_order(start, bid, ask)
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


def _integrity(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise sqlite3.DatabaseError("Replay database failed integrity check")


def _ids(db):
    return db.execute("SELECT count(*), coalesce(max(id), 0) FROM inputs").fetchone()


def _finish_replay(journal, source):
    db = journal.db
    state = "SELECT cursor_ms, sealed_ms, recovery_until_ms, accepted_ms FROM state"
    if _ids(db) != _ids(source) or db.execute(state).fetchall() != source.execute(state).fetchall():
        raise sqlite3.DatabaseError("Replay did not reconstruct the complete input snapshot")
    _integrity(db)
    with db:
        db.execute("CREATE TABLE replay_complete (input_count INTEGER, last_input_id INTEGER)")
        db.execute("INSERT INTO replay_complete VALUES (?, ?)", _ids(db))
    busy, _, _ = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    if busy or db.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
        raise sqlite3.OperationalError("Replay WAL could not be finalized")


def _sync_directory(path):
    fsync_directory(path)


class ReplayPublicationError(OSError):
    """Kegagalan yang terjadi SETELAH tujuan sempat disentuh (Q6-F1).

    Exception lain dari ``replay_ticks``/``rebuild_quarantined`` berarti tujuan
    belum disentuh: isinya persis seperti sebelum panggilan. Exception ini
    selalu membawa ``outcome`` yang menyatakan keadaan akhir tujuan:

    - ``ROLLED_BACK``: flush direktori sesudah publikasi gagal; tujuan
      dipulihkan ke keadaan sebelum panggilan dan pemulihan itu sudah di-flush.
    - ``ROLLED_BACK_UNSYNCED``: tujuan sudah dipulihkan di namespace, tetapi
      flush direktori pemulihan juga gagal. Setelah crash, tujuan bisa memuat
      replay lama atau baru; keduanya replay lengkap yang lolos integritas.
    - ``ROLLBACK_FAILED``: pemulihan gagal; tujuan memuat replay baru yang
      belum terbukti durable. Replay lama (kalau ada) disimpan di ``preserved``
      dan folder staging tidak dihapus.
    - ``PUBLISHED_STAGING_LEFT``: publikasi sukses dan durable; hanya folder
      staging (``preserved``) yang gagal dihapus.

    ``published`` benar kalau tujuan memuat replay baru.
    """

    ROLLED_BACK = "ROLLED_BACK"
    ROLLED_BACK_UNSYNCED = "ROLLED_BACK_UNSYNCED"
    ROLLBACK_FAILED = "ROLLBACK_FAILED"
    PUBLISHED_STAGING_LEFT = "PUBLISHED_STAGING_LEFT"

    def __init__(self, outcome, cause, *, preserved=None, secondary=None):
        message = f"{outcome}: {cause}"
        if secondary is not None:
            message += f" (lanjutan: {secondary})"
        errno = getattr(cause, "errno", None)
        super().__init__(*((errno, message) if errno is not None else (message,)))
        self.outcome = outcome
        self.cause = cause
        self.secondary = secondary
        self.preserved = preserved
        self.published = outcome in (self.ROLLBACK_FAILED, self.PUBLISHED_STAGING_LEFT)


def _remove_staging(directory, error):
    try:
        shutil.rmtree(directory)
    except OSError as cleanup:
        # Kegagalan utama tetap yang dilaporkan; sisa staging dicatat, tidak dibuang diam-diam.
        error.add_note(f"staging tertinggal di {directory}: {cleanup}")


@contextmanager
def _staging_directory(output):
    """Folder staging privat di samping tujuan; dibersihkan kecuali menyimpan replay lama."""
    directory = Path(mkdtemp(prefix=".tick-replay-", dir=output.parent))
    try:
        yield directory
    except ReplayPublicationError as error:
        if error.outcome != ReplayPublicationError.ROLLBACK_FAILED:
            _remove_staging(directory, error)
        raise
    except BaseException as error:
        _remove_staging(directory, error)
        raise
    try:
        shutil.rmtree(directory)
    except OSError as cleanup:
        raise ReplayPublicationError(ReplayPublicationError.PUBLISHED_STAGING_LEFT, cleanup,
                                     preserved=directory) from cleanup


def _commit_replay(staged, output, replace, directory):
    """Publikasi + flush direktori dengan satu hasil yang pasti (Q6-F1).

    1. Flush direktori tujuan SEBELUM tujuan disentuh. Direktori yang sudah
       tidak bisa di-flush ditolak tanpa mengubah apa pun.
    2. Publikasi (link no-clobber atau rename pengganti). Di POSIX, replay
       lama dipertahankan sebagai hard link di folder staging.
    3. Flush direktori. Kalau gagal, error tidak diabaikan: tujuan dipulihkan
       lalu ``ReplayPublicationError`` dilempar dengan outcome yang jujur.

    Windows: ``fsync_directory`` tidak melakukan apa pun (batasan residual
    W-NAT-01), sehingga langkah 3 tidak bisa gagal dan tidak ada salinan lama.
    """
    _sync_directory(output.parent)
    if os.name != "posix":
        _publish_replay(staged, output, replace)
        _sync_directory(output.parent)
        return
    # Descriptor dipegang selama publikasi: inode replay baru tidak bisa dipakai
    # ulang oleh file lain, jadi rollback hanya menyentuh file yang kita publikasikan.
    fd = os.open(staged, os.O_RDONLY)
    try:
        published = os.fstat(fd)
        previous = _publish_replay(staged, output, replace, directory / "previous.sqlite3")
        try:
            _sync_directory(output.parent)
        except OSError as error:
            _rollback(published, output, previous, error)
    finally:
        os.close(fd)


def _rollback(published, output, previous, error):
    try:
        current = output.stat()
        if (not os.path.samestat(current, published)
                or (current.st_size, current.st_mtime_ns) != (published.st_size, published.st_mtime_ns)):
            raise FileExistsError("Replay destination changed before rollback")
        if previous is None:
            os.unlink(output)
        else:
            os.replace(previous, output)
    except OSError as failure:
        raise ReplayPublicationError(ReplayPublicationError.ROLLBACK_FAILED, error,
                                     preserved=previous, secondary=failure) from error
    try:
        _sync_directory(output.parent)
    except OSError as failure:
        raise ReplayPublicationError(ReplayPublicationError.ROLLED_BACK_UNSYNCED, error,
                                     secondary=failure) from error
    raise ReplayPublicationError(ReplayPublicationError.ROLLED_BACK, error) from error


def _publish_replay(staged, output, replace, keep=None):
    """Publikasikan ``staged`` ke ``output``. Mengembalikan path replay lama yang disimpan, atau None."""
    if not replace or not output.exists():
        if has_journal_sidecars(output):
            raise sqlite3.OperationalError("Replay destination has SQLite sidecars")
        # Atomic, no-clobber publication. Requires same-filesystem hard links.
        published = staged.stat()
        os.link(staged, output)
        try:
            if has_journal_sidecars(output):
                raise FileExistsError(errno.EEXIST, "Replay destination gained SQLite sidecars", output)
        except OSError as error:
            _rollback(published, output, None, error)
        return None

    sidecars = tuple(Path(str(output) + suffix) for suffix in ("-wal", "-shm", "-journal"))
    if any(path.exists() for path in sidecars):
        raise sqlite3.OperationalError("Replay destination has SQLite sidecars")
    original = output.stat()
    with closing(sqlite3.connect(output, timeout=0, isolation_level=None)) as db:
        db.execute("BEGIN EXCLUSIVE")
        if (db.execute("PRAGMA journal_mode").fetchone() != ("delete",)
                or any(path.exists() for path in sidecars)
                or not db.execute("SELECT 1 FROM sqlite_master WHERE name='replay_complete'").fetchone()
                or db.execute("SELECT * FROM replay_complete").fetchall() != [_ids(db)]):
            raise ValueError("Replacement requires a standalone completed replay")
        _verify_unchanged(original, output.stat(), sidecars)
        if os.name == "posix":
            if keep is not None:
                # Q6-F1: replay lama tetap bisa dipulihkan kalau flush direktori gagal.
                os.link(output, keep)
                if not os.path.samestat(keep.stat(), original):
                    raise FileExistsError("Replay destination changed during replacement")
            _rename_replacement(staged, output)
            return keep
    # W-NAT-02 (Windows): MoveFileEx menolak mengganti file yang masih dibuka
    # SQLite tanpa FILE_SHARE_DELETE, sehingga replace di bawah BEGIN EXCLUSIVE
    # selalu gagal (WinError 5). Penjagaan eksklusif dipindah ke handle Windows:
    # dibuka dengan share mode DELETE saja, jadi selama handle dipegang tidak ada
    # proses lain yang bisa membuka tujuan untuk baca/tulis, dan pembuka yang
    # sudah ada membuat CreateFile gagal (sharing violation -> fail-closed).
    # MoveFileEx (os.replace) tetap menolak tujuan yang sedang dibuka walau dengan
    # FILE_SHARE_DELETE, jadi rename memakai semantik POSIX Windows: tujuan diganti
    # secara atomik sementara handle penjaga kita masih terbuka.
    with _held_for_replacement(output) as held:
        _verify_unchanged(original, os.fstat(held), sidecars)
        _rename_replacement(staged, output)
    return None


def _rename_replacement(staged, output):
    """Satu-satunya primitif rename untuk replace=True, di kedua OS."""
    if os.name == "posix":
        os.replace(staged, output)
    else:
        _windows_posix_replace(staged, output)


def _verify_unchanged(original, current, sidecars):
    """Tujuan harus file yang sama, tidak berubah, dan tanpa sidecar SQLite."""
    if (not os.path.samestat(original, current)
            or (current.st_size, current.st_mtime_ns) != (original.st_size, original.st_mtime_ns)
            or any(path.exists() for path in sidecars)):
        raise FileExistsError("Replay destination changed during replacement")


def _windows_posix_replace(source, destination):
    """Rename atomik ``source`` -> ``destination`` dengan FILE_RENAME_FLAG_POSIX_SEMANTICS.

    Butuh Windows 10 1709+ dan NTFS. Sistem berkas yang tidak mendukungnya
    membuat panggilan gagal dengan exception (fail-closed), tanpa jalur cadangan.
    """
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.SetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                  wintypes.DWORD]
    kernel.SetFileInformationByHandle.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    target = "\\\\?\\" + str(Path(destination).resolve())

    class RenameInfo(ctypes.Structure):
        _fields_ = [("flags", wintypes.DWORD), ("root", wintypes.HANDLE),
                    ("length", wintypes.DWORD), ("name", ctypes.c_wchar * (len(target) + 1))]

    info = RenameInfo(0x1 | 0x2, None, len(target) * ctypes.sizeof(ctypes.c_wchar), target)
    handle = kernel.CreateFileW(str(source), 0x00010000 | 0x00100000,  # DELETE | SYNCHRONIZE
                                0x1 | 0x2 | 0x4, None, 3, 0x80, None)
    if handle in (None, wintypes.HANDLE(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not kernel.SetFileInformationByHandle(handle, 22, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())  # FileRenameInfoEx = 22
    finally:
        kernel.CloseHandle(handle)


@contextmanager
def _held_for_replacement(path):
    import _winapi
    import msvcrt
    handle = _winapi.CreateFile(str(path), _winapi.GENERIC_READ, 0x00000004,  # FILE_SHARE_DELETE
                                _winapi.NULL, _winapi.OPEN_EXISTING, 0x80, _winapi.NULL)
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY)
    except BaseException:
        _winapi.CloseHandle(handle)
        raise
    try:
        yield fd
    finally:
        os.close(fd)


def replay_ticks(source, output, *, replace=False):
    source, output = private_path(source), private_path(output)
    if source == output:
        raise ValueError("Replay requires a separate output")
    if not replace and output.exists():
        raise FileExistsError(output)
    with _staging_directory(output) as directory:
        staged = directory / "building.sqlite3"
        staged.touch(mode=0o600, exist_ok=False)
        with read_replay_snapshot(source) as db:
            if _publication_pending(db):
                raise ValueError("CAPTURE_PUBLICATION_UNCONFIRMED")
            config = json.loads(db.execute("SELECT value FROM settings").fetchone()[0])
            journal = TickJournal(staged, **config)
            try:
                for kind, at_ms, payload in db.execute("SELECT kind, at_ms, payload FROM inputs ORDER BY id"):
                    journal.append(kind, at_ms, decode_payload(kind, payload), _replay=True, _stored=payload)
                _finish_replay(journal, db)
            finally:
                journal.close()
        # W-NAT-01: handle baca-saja gagal di FlushFileBuffers Windows (EBADF).
        fsync_file(staged)
        _commit_replay(staged, output, replace, directory)
