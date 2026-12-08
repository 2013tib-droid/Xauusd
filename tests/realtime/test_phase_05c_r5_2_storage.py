"""R5.2: payload journal ringkas, kompatibilitas mundur, dan sizing storage pilot.

Semua beban di sini sintetis (tanpa broker, tanpa jaringan, tanpa MT5).
"""

import base64
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import sqlite3
import subprocess
import sys
import zlib

import pytest

from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data import tick_capture, tick_journal
from xauusd.realtime.market_data.batch import Page, Tick
from xauusd.realtime.market_data.sdk_worker import SDKWorker, SupervisedBatchAdapter
from xauusd.realtime.market_data.storage_limits import (
    MIB, WAL_ALLOWANCE, WRITE_RESERVE, StorageLimits, measured_bytes_per_poll, recommend_limits,
)
from xauusd.realtime.market_data.tick_journal import (
    PAGES_CODEC, TickJournal, decode_payload, encode, replay_ticks, store_payload,
)

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
DERIVED = ("state", "ticks", "candles", "quality", "corrections", "coverage_reads",
           "coverage_intervals", "reconciliation", "clock_trust")


@dataclass(frozen=True)
class Spec:
    symbol: str = "XAUUSD"
    tick_size: float = 0.01


class Clock:
    def __init__(self, wall_ms):
        self.wall_ms, self.mono_ns = wall_ms, 5 * 10**12

    def wall(self):
        return EPOCH + timedelta(milliseconds=self.wall_ms)

    def timer(self):
        return self.mono_ns

    def advance(self, seconds):
        self.wall_ms += round(seconds * 1000)
        self.mono_ns += round(seconds * 1e9)


class Stop:
    def __init__(self, clock, polls):
        self.clock, self.remaining = clock, polls

    def is_set(self):
        return self.remaining <= 0

    def wait(self, seconds):
        self.remaining -= 1
        self.clock.advance(seconds)


def ticks_for(second):
    # Deterministik terhadap pembacaan ulang; harga dua desimal dan tiga tick per detik.
    return tuple(Tick(second + offset, round(2650 + (second // 1000 % 97) / 100 + offset / 10_000, 2),
                      round(2650.25 + (second // 1000 % 89) / 100, 2), 0.0, 0, (2, 4, 6)[offset % 3], 0.0)
                 for offset in (13, 411, 802))


def page(low, high, received):
    rows = [tick for second in range(low, high, 1000) for tick in ticks_for(second)]
    return Page(low, high, received, 0, tuple((tick, 1) for tick in rows))


class Feed(SupervisedBatchAdapter):
    """Jalur operasional collector; worker SDK tidak pernah dijalankan."""

    def __init__(self, clock, stop, fail_foreground=(), fail_recovery=()):
        self.clock_source = clock
        self.poll_seconds = 1.0
        self.capture_timeout = 0.75
        self.source = type("Source", (), {"environment": "DEMO LIVE", "symbol": "XAUUSD"})()
        self.worker = SDKWorker(stop, object)
        self.worker.process = object()
        self.api = None
        self.account = (7001, "r5-2-storage")
        self.instrument = Spec()
        self.fail_foreground, self.fail_recovery = set(fail_foreground), set(fail_recovery)
        self.foreground = self.recovery = 0

    def clock(self):
        return self.clock_source.wall()

    def connect(self):
        self.api = True

    def close(self):
        self.api = None

    def pages(self, low, high, *, timer_ns, read_clock, recovery_timeout=None):
        read_clock.sample()
        if recovery_timeout is None:
            self.foreground += 1
            if self.foreground in self.fail_foreground:
                raise AdapterError("SYNTHETIC_READ_FAILED")
        else:
            self.recovery += 1
            if self.recovery in self.fail_recovery:
                raise AdapterError("SYNTHETIC_RECOVERY_FAILED")
        received, _ = read_clock.sample()
        return (page(low, high, received),)


def capture(path, polls=150):
    clock = Clock(1_900_000_000_000 + 7000)
    stop = Stop(clock, polls)
    feed = Feed(clock, stop, fail_foreground={140}, fail_recovery={7})
    tick_capture.collect_synthetic(feed, path, stop, timer_ns=clock.timer,
                                   clock_attestation=(clock.wall_ms, clock.mono_ns, {"source": "r5.2 test"}))
    return path


def legacy_store(kind, payload):
    # Perilaku R5.1 (5acf8ec): payload ditulis sebagai JSON kanonik polos.
    return encode(payload)


def table(path, name):
    with closing(sqlite3.connect(path)) as db:
        return db.execute(f"SELECT * FROM {name} ORDER BY 1, 2").fetchall()


def inputs(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT id, kind, at_ms, payload FROM inputs ORDER BY id").fetchall()


def decoded(path):
    return [(i, kind, at, encode(decode_payload(kind, text))) for i, kind, at, text in inputs(path)]


@pytest.fixture(scope="module")
def journals(tmp_path_factory):
    root = tmp_path_factory.mktemp("r5_2")
    compact = capture(root / "compact.db")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tick_journal, "store_payload", legacy_store)
        legacy = capture(root / "legacy.db")
    calls = {"n": 0}

    def switching(kind, payload):
        calls["n"] += 1
        return (legacy_store if calls["n"] <= 120 else store_payload)(kind, payload)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tick_journal, "store_payload", switching)
        mixed = capture(root / "mixed.db")
    return {"compact": compact, "legacy": legacy, "mixed": mixed}


def test_workload_exercises_every_compacted_shape(journals):
    rows = inputs(journals["compact"])
    kinds = {kind for _, kind, _, _ in rows}
    assert {"BATCH", "RECOVERY", "FAULT", "CLOCK_ATTESTED"} <= kinds
    recoveries = [json.loads(text) for _, kind, _, text in rows if kind == "RECOVERY"]
    assert any(r["failure"] for r in recoveries) and any(not r["failure"] for r in recoveries)
    for _, kind, _, text in rows:
        value = json.loads(text)  # setiap baris tetap JSON yang valid
        if kind in ("BATCH", "RECOVERY") and "pages_z" in value:
            assert value["pages_codec"] == PAGES_CODEC and "pages" not in value
        else:
            assert text == encode(decode_payload(kind, text))
    assert sum("pages_z" in text for _, kind, _, text in rows if kind == "BATCH") > 100
    assert not any("pages_z" in text for _, _, _, text in inputs(journals["legacy"]))


def test_compact_encoding_builds_byte_identical_state(journals):
    compact, legacy = journals["compact"], journals["legacy"]
    for name in DERIVED:
        assert table(compact, name) == table(legacy, name), name
    assert decoded(compact) == decoded(legacy)
    assert [r[:3] for r in inputs(compact)] == [r[:3] for r in inputs(legacy)]
    size = {name: sum(len(r[3]) for r in inputs(journals[name]) if r[1] == "BATCH")
            for name in ("compact", "legacy")}
    assert size["compact"] * 4 < size["legacy"]


@pytest.mark.parametrize("name", ["compact", "legacy", "mixed"])
def test_replay_is_identical_and_copies_input_text_verbatim(journals, tmp_path, name):
    source = journals[name]
    output = tmp_path / "replay.db"
    replay_ticks(source, output)
    for table_name in DERIVED:
        assert table(output, table_name) == table(source, table_name), table_name
    assert inputs(output) == inputs(source)
    for table_name in DERIVED:
        assert table(output, table_name) == table(journals["legacy"], table_name), table_name


def test_mixed_journal_holds_both_formats(journals):
    rows = [(kind, text) for _, kind, _, text in inputs(journals["mixed"]) if kind == "BATCH"]
    formats = {text.startswith("[") for _, text in rows}
    assert formats == {True, False}


def test_restore_coverage_decodes_compact_rows(journals, tmp_path):
    restored = {}
    for name in ("compact", "legacy"):
        path = tmp_path / f"{name}.db"
        path.write_bytes(journals[name].read_bytes())
        with closing(sqlite3.connect(path)) as db, db:
            config = json.loads(db.execute("SELECT value FROM settings").fetchone()[0])
            db.execute("DELETE FROM coverage_schema")
            db.execute("DELETE FROM coverage_reads")
            db.execute("DELETE FROM coverage_intervals")
        with closing(TickJournal(path, **config)):
            pass
        restored[name] = (table(path, "coverage_reads"), table(path, "coverage_intervals"))
    assert restored["compact"] == restored["legacy"] and restored["compact"][0]


def test_recovery_failure_and_interval_stay_queryable(journals):
    query = """SELECT json_extract(payload, '$.failure'), json_extract(payload, '$.interval')
               FROM inputs WHERE kind='RECOVERY' ORDER BY id"""
    with closing(sqlite3.connect(journals["compact"])) as a, closing(sqlite3.connect(journals["legacy"])) as b:
        assert a.execute(query).fetchall() == b.execute(query).fetchall()
        assert "SYNTHETIC_RECOVERY_FAILED" in {f for f, _ in a.execute(query)}
        faults = "SELECT json_extract(payload, '$.reason') FROM inputs WHERE kind='FAULT' ORDER BY id"
        assert a.execute(faults).fetchall() == b.execute(faults).fetchall() != []


PAGES = [{"end": 2000, "received": 2100, "retrieval_ns": 0, "start": 1000,
          "ticks": [[{"ask": 2650.3, "bid": 2650.1, "event_ms": 1500, "flags": 6, "last": 0.0,
                      "volume": 0, "volume_real": 0.0}, 1]]}]


def packed(text):
    return base64.b64encode(zlib.compress(text.encode())).decode()


def test_store_payload_roundtrips_and_leaves_other_kinds_plain():
    pages = PAGES * 8
    for kind, payload in (("BATCH", pages), ("RECOVERY", {"interval": [1, 2, 0], "pages": pages, "failure": None})):
        stored = store_payload(kind, payload)
        assert json.loads(stored)["pages_codec"] == PAGES_CODEC
        assert len(stored) < len(encode(payload))
        assert encode(decode_payload(kind, stored)) == encode(payload)
    # Kompresi hanya dipakai bila baris memang lebih kecil; selain itu JSON polos.
    for kind, payload in (("FAULT", {"reason": "X", "window": [1, 2]}), ("RECONNECT", None),
                          ("NATIVE", [1, "MISSING", None, 0.005]), ("BATCH", {"not": "pages"}),
                          ("BATCH", []), ("RECOVERY", {"interval": [1, 2, 0], "pages": [], "failure": "X"})):
        assert store_payload(kind, payload) == encode(payload)
    with pytest.raises(ValueError):
        store_payload("FAULT", {"pages_codec": PAGES_CODEC, "reason": "X"})
    with pytest.raises(ValueError):
        store_payload("BATCH", [float("nan")])


GOOD = encode(PAGES)
CORRUPT = {
    "unknown_codec": ("BATCH", {"pages_codec": "zlib-b64-json/2", "pages_z": packed(GOOD)}),
    "missing_data": ("BATCH", {"pages_codec": PAGES_CODEC}),
    "extra_key": ("BATCH", {"pages_codec": PAGES_CODEC, "pages_z": packed(GOOD), "x": 1}),
    "not_base64": ("BATCH", {"pages_codec": PAGES_CODEC, "pages_z": "!!!!"}),
    "not_zlib": ("BATCH", {"pages_codec": PAGES_CODEC, "pages_z": base64.b64encode(b"plain").decode()}),
    "truncated": ("BATCH", {"pages_codec": PAGES_CODEC,
                            "pages_z": base64.b64encode(zlib.compress(GOOD.encode())[:-6]).decode()}),
    "trailing": ("BATCH", {"pages_codec": PAGES_CODEC,
                           "pages_z": base64.b64encode(zlib.compress(GOOD.encode()) + b"x").decode()}),
    "non_canonical": ("BATCH", {"pages_codec": PAGES_CODEC, "pages_z": packed(json.dumps(PAGES))}),
    "not_list": ("BATCH", {"pages_codec": PAGES_CODEC, "pages_z": packed("{}")}),
    "data_not_string": ("BATCH", {"pages_codec": PAGES_CODEC, "pages_z": 7}),
    "recovery_both": ("RECOVERY", {"failure": None, "interval": [1, 2, 0], "pages": PAGES,
                                   "pages_codec": PAGES_CODEC, "pages_z": packed(GOOD)}),
    "recovery_half": ("RECOVERY", {"failure": None, "interval": [1, 2, 0], "pages_z": packed(GOOD)}),
    "recovery_unknown": ("RECOVERY", {"failure": None, "interval": [1, 2, 0],
                                      "pages_codec": "zstd/1", "pages_z": packed(GOOD)}),
}


@pytest.mark.parametrize("case", sorted(CORRUPT))
def test_decoder_rejects_corrupt_or_unknown_payloads(case):
    kind, value = CORRUPT[case]
    with pytest.raises(ValueError, match="JOURNAL_PAYLOAD_(CORRUPT|CODEC_UNKNOWN)"):
        decode_payload(kind, encode(value))


def test_decoder_bounds_expansion(monkeypatch):
    monkeypatch.setattr(tick_journal, "MAX_DECODED_PAGES_BYTES", len(GOOD) - 1)
    with pytest.raises(ValueError, match="JOURNAL_PAYLOAD_CORRUPT"):
        decode_payload("BATCH", encode({"pages_codec": PAGES_CODEC, "pages_z": packed(GOOD)}))


@pytest.mark.parametrize("case", ["unknown_codec", "truncated", "non_canonical"])
def test_replay_refuses_tampered_compact_rows(journals, tmp_path, case):
    source = tmp_path / "source.db"
    source.write_bytes(journals["compact"].read_bytes())
    with closing(sqlite3.connect(source)) as db, db:
        target = db.execute("SELECT id FROM inputs WHERE kind='BATCH' ORDER BY id LIMIT 1 OFFSET 5").fetchone()[0]
        db.execute("UPDATE inputs SET payload=? WHERE id=?", (encode(CORRUPT[case][1]), target))
    output = tmp_path / "replay.db"
    with pytest.raises(ValueError, match="JOURNAL_PAYLOAD"):
        replay_ticks(source, output)
    assert not output.exists()


def test_codec_is_not_an_integrity_seal_replay_follows_stored_input(journals, tmp_path):
    source = tmp_path / "source.db"
    source.write_bytes(journals["compact"].read_bytes())
    with closing(sqlite3.connect(source)) as db, db:
        target, text = db.execute(
            "SELECT id, payload FROM inputs WHERE kind='BATCH' ORDER BY id LIMIT 1 OFFSET 20").fetchone()
        pages = decode_payload("BATCH", text)
        pages[0]["ticks"][0][1] = 3
        db.execute("UPDATE inputs SET payload=? WHERE id=?", (store_payload("BATCH", pages), target))
    output = tmp_path / "replay.db"
    replay_ticks(source, output)
    assert table(output, "ticks") != table(journals["compact"], "ticks")


def test_write_fails_closed_when_roundtrip_does_not_match(journals, tmp_path, monkeypatch):
    path = tmp_path / "copy.db"
    path.write_bytes(journals["compact"].read_bytes())
    with closing(sqlite3.connect(path)) as db:
        config = json.loads(db.execute("SELECT value FROM settings").fetchone()[0])
    with closing(TickJournal(path, **config)) as journal:
        before = journal.checkpoint()
        monkeypatch.setattr(tick_journal, "_expand_pages", lambda value: [])
        with pytest.raises(ValueError, match="JOURNAL_PAYLOAD_ROUNDTRIP"):
            journal.append("BATCH", before[3] + 1000, PAGES * 8, expected=before)
        assert journal.checkpoint() == before
    with pytest.raises(ValueError, match="Stored payload does not match"):
        with closing(TickJournal(tmp_path / "staging.db", **config)) as journal:
            journal.append("BATCH", 1, PAGES, _replay=True, _stored=encode([]))


def test_sizing_formula_is_consistent_with_storage_limits():
    plan = recommend_limits(4000, poll_seconds=1.0, hours=2, margin=2.0)
    assert plan["polls"] == 7200
    projected = 4000 * 7200
    assert plan["journal_budget_mib"] * MIB >= projected * 2 + WAL_ALLOWANCE + WRITE_RESERVE
    assert plan["journal_budget_mib"] * MIB < projected * 2 + WAL_ALLOWANCE + WRITE_RESERVE + MIB
    assert plan["min_free_mib"] == 2 * plan["journal_budget_mib"]
    assert plan["required_free_at_start_mib"] == plan["min_free_mib"] + 128 + plan["journal_budget_mib"]
    limits = StorageLimits(plan["min_free_mib"] * MIB, plan["journal_budget_mib"] * MIB)
    # Journal sebesar proyeksi x margin masih di bawah batas fail-stop.
    assert projected * 2 + WAL_ALLOWANCE + WRITE_RESERVE <= limits.journal_budget_bytes
    # Replay pasca-pilot muat bila journal berhenti tepat di batas budget.
    assert plan["min_free_mib"] * MIB >= 2 * limits.journal_budget_bytes
    longer = recommend_limits(4000, poll_seconds=1.0, hours=4, margin=2.0)
    denser = recommend_limits(8000, poll_seconds=1.0, hours=2, margin=2.0)
    assert longer["journal_budget_mib"] > plan["journal_budget_mib"] < denser["journal_budget_mib"]


@pytest.mark.parametrize("args", [
    (0, 1.0, 2, 2.0), (-1, 1.0, 2, 2.0), (4000, 0.05, 2, 2.0), (4000, 11, 2, 2.0),
    (4000, 1.0, 0, 2.0), (4000, 1.0, 2, 1.0), (float("inf"), 1.0, 2, 2.0), (float("nan"), 1.0, 2, 2.0),
])
def test_sizing_rejects_invalid_inputs(args):
    bytes_per_poll, poll_seconds, hours, margin = args
    with pytest.raises(ValueError):
        recommend_limits(bytes_per_poll, poll_seconds=poll_seconds, hours=hours, margin=margin)


def test_sizing_measures_existing_journal_and_cli(journals):
    per_poll, batches = measured_bytes_per_poll(journals["compact"])
    assert batches == len([1 for r in inputs(journals["compact"]) if r[1] == "BATCH"])
    assert per_poll * batches >= journals["compact"].stat().st_size
    legacy, _ = measured_bytes_per_poll(journals["legacy"])
    assert per_poll < legacy
    result = subprocess.run(
        [sys.executable, "-m", "xauusd.realtime.market_data.tick_capture", "sizing",
         "--from-journal", str(journals["compact"]), "--hours", "2"],
        capture_output=True, text=True, check=True)
    plan = json.loads(result.stdout)
    assert plan == {**recommend_limits(per_poll, poll_seconds=1.0, hours=2.0, margin=2.0),
                    "measured_batches": batches}
