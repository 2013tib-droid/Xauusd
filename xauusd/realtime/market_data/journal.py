"""Private SQLite observation log and atomic read projections."""

from contextlib import closing
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from xauusd.research.market import utc

from ..models import encode
from .feed import Observation, Policy, Projection, Source

SCHEMA = (
    """CREATE TABLE feed (
        id INTEGER PRIMARY KEY CHECK(id=1), spec TEXT NOT NULL, policy TEXT NOT NULL,
        mode TEXT NOT NULL, revision INTEGER NOT NULL, state TEXT NOT NULL
    )""",
    """CREATE TABLE observations (
        id INTEGER PRIMARY KEY, input TEXT NOT NULL, outcome TEXT NOT NULL,
        quote_key TEXT UNIQUE, fingerprint TEXT
    )""",
    """CREATE TABLE candles (
        frame INTEGER NOT NULL, opens_at TEXT NOT NULL, bar TEXT NOT NULL,
        PRIMARY KEY(frame, opens_at)
    ) WITHOUT ROWID""",
)
APPLICATION_ID = 0x514C3543
VERSION = 1
LOG = logging.getLogger(__name__)


def _header(db):
    if (db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
            or db.execute("PRAGMA user_version").fetchone()[0] != VERSION):
        raise ValueError("Expected a Phase 05C market data journal")
    return db.execute("SELECT spec, policy, mode, revision, state FROM feed WHERE id=1").fetchone()


def reader(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)


class Journal:
    """Use one collector per feed. A stale writer cannot overwrite another revision."""

    def __init__(self, path, source, policy=Policy(), *, mode="CAPTURE", new=False):
        if mode not in {"CAPTURE", "REPLAY"}:
            raise ValueError("Unsupported journal mode")
        self.source, self.policy = source, policy
        self.projection = Projection(source, policy)
        self.path = Path(path)
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            if new:
                raise
        else:
            os.close(fd)
        self.db = sqlite3.connect(self.path, isolation_level=None)
        try:
            self.db.execute("BEGIN IMMEDIATE")
            app_id = self.db.execute("PRAGMA application_id").fetchone()[0]
            if app_id == 0 and self.db.execute("SELECT count(*) FROM sqlite_schema").fetchone()[0] == 0:
                for statement in SCHEMA:
                    self.db.execute(statement)
                self.db.execute(f"PRAGMA application_id={APPLICATION_ID}")
                self.db.execute(f"PRAGMA user_version={VERSION}")
                self.db.execute("INSERT INTO feed VALUES (1, ?, ?, ?, 0, ?)", (
                    encode(asdict(source)), encode(asdict(policy)), mode, encode(self._state(self.projection)),
                ))
            spec, config, stored_mode, self.revision, payload = _header(self.db)
            if (spec, config, stored_mode) != (encode(asdict(source)), encode(asdict(policy)), mode):
                raise ValueError("Journal source, policy or mode mismatch")
            state = json.loads(payload)
            self.needs_restart = self.revision > 0
            self.projection.counts.update(state["counts"])
            for field in ("observed_at", "high_water"):
                if state[field] is not None:
                    setattr(self.projection, field, datetime.fromisoformat(state[field]))
            self.db.commit()
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.db.close()

    @staticmethod
    def _state(projection):
        return {**projection.status(), "high_water": projection.high_water}

    def record(self, observation):
        if self.needs_restart and observation.kind != "RESTART":
            raise ValueError("Record RESTART before resuming a capture")
        candidate = deepcopy(self.projection)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            revision = self.db.execute("SELECT revision FROM feed WHERE id=1").fetchone()[0]
            if revision != self.revision:
                raise RuntimeError("Another market data writer advanced the journal")

            def lookup(key):
                row = self.db.execute("SELECT fingerprint FROM observations WHERE quote_key=?", (key,)).fetchone()
                return row[0] if row else None

            outcome, accepted, closed = candidate.apply(observation, lookup)
            candidate.counts[outcome] += 1
            revision += 1
            self.db.execute("INSERT INTO observations VALUES (?, ?, ?, ?, ?)", (
                revision, encode(asdict(observation)), outcome,
                accepted.key if accepted else None, accepted.fingerprint if accepted else None,
            ))
            self.db.executemany("INSERT INTO candles VALUES (?, ?, ?)", (
                (frame, bar.opens_at.isoformat(), encode(asdict(bar))) for frame, bar in closed
            ))
            self.db.execute("UPDATE feed SET revision=?, state=? WHERE id=1", (
                revision, encode(self._state(candidate)),
            ))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        self.projection, self.revision, self.needs_restart = candidate, revision, False
        if outcome not in {"ACCEPTED", "DUPLICATE", "HEARTBEAT"}:
            LOG.info("market_data_observation", extra={"outcome": outcome, "revision": revision})
        return outcome


def snapshot(path, frame, limit, now):
    now = utc(now)
    with closing(reader(path)) as db:
        db.execute("BEGIN")
        spec, policy, mode, revision, payload = _header(db)
        bars = db.execute("""
            SELECT bar FROM candles
            WHERE frame=? AND json_extract(bar, '$.available_at') <= ?
            ORDER BY opens_at DESC LIMIT ?
        """, (frame, now.isoformat(), limit)).fetchall()
    state = json.loads(payload)
    observed_at = state["observed_at"]
    quote = state["quote"]
    age = (now - datetime.fromisoformat(quote["market_at"])).total_seconds() if quote else None
    feed_policy = Policy(**json.loads(policy))
    if observed_at and now < datetime.fromisoformat(observed_at):
        state["reason"] = "OBSERVATION_CLOCK_BEHIND"
        state["quote"], age = None, None
    elif age is not None and age >= feed_policy.max_age_seconds:
        state["reason"] = "STALE_QUOTE"
    state.pop("high_water")
    return {
        "contract_version": "1.0.0",
        "source": json.loads(spec),
        "mode": mode,
        "revision": revision,
        "observed_now": now,
        "qualified": False,
        "execution_allowed": False,
        "fresh": (mode == "CAPTURE" and state["connection"] == "CONNECTED"
                  and state["reason"] in {"ACCEPTED", "QUOTE_GAP"}
                  and age is not None and 0 <= age < feed_policy.max_age_seconds),
        "quote_age_seconds": age,
        "health": state,
        "frame": f"M{frame}",
        "candles": [{**json.loads(row[0]), "timeframe": f"M{frame}"} for row in reversed(bars)],
    }


def replay(path, destination):
    """Replay recorded observations at original receipt times into a new offline journal."""
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    with TemporaryDirectory(dir=destination.parent) as temporary, closing(reader(path)) as db:
        db.execute("BEGIN")
        spec, config, _, _, _ = _header(db)
        staged = Path(temporary) / "replay.sqlite3"
        with Journal(staged, Source(**json.loads(spec)), Policy(**json.loads(config)),
                     mode="REPLAY", new=True) as target:
            for payload, expected in db.execute("SELECT input, outcome FROM observations ORDER BY id"):
                if target.record(Observation.from_record(json.loads(payload))) != expected:
                    raise ValueError("Recorded outcome does not match replay")
            # Publish a self-contained file without a WAL, using an exclusive hard link.
            target.db.execute("PRAGMA journal_mode=DELETE")
        os.link(staged, destination)
