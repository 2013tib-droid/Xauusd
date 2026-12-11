"""Q7: review independen integrasi C1 (R51-IQA-01/02/03 di atas R5.2).

Semua input sintetis dan journal sekali pakai di ``tmp_path``. Tidak ada data pasar.
Laporan: ``reports/XAUUSD_Q7_C1_INDEPENDENT_REVIEW.md``. Kontrol negatif (mutan):
``tests/independent/q7_c1_mutants.py``.

Tes di sini sengaja tidak memakai helper urutan panggilan ``timer_ns`` milik tes
penulis, kecuali di dua tes collector yang memang perlu menyisipkan lock tepat di
antara COMMIT payload dan transaksi ACK.
"""

from contextlib import closing
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import types

import pytest

from qa.phase_05c_r5.test_independent import bounds, last_fault, query
from test_phase_05c_r3_iqa_delta import (
    BINDING, START, SimStop, SupervisedSimFeed, _due_backlog, attestation,
)
from xauusd.realtime.market_data import tick_journal as storage
from xauusd.realtime.market_data.batch import Page, Tick
from xauusd.realtime.market_data.sdk_worker import SDKWorker
from xauusd.realtime.market_data.tick_capture import collect_synthetic
from xauusd.realtime.market_data.tick_density import DensityError, measure
from xauusd.realtime.market_data.tick_journal import (
    CaptureAckFailed, CaptureDeadlineExpired, TickJournal, replay_ticks,
)

ROOT = Path(__file__).resolve().parents[2]
VIEWS = ("batch_health", "tick_timing", "candle_quality", "unverified_coverage_ranges")


# --------------------------------------------------------------------------- helpers

def _page(low, *, ticks=0, received=None):
    rows = tuple((Tick(low + 1 + i, 2650.10 + i / 100, 2650.35 + i / 100, 0.0, 0, 6, 0.0), 1)
                 for i in range(ticks))
    return Page(low, low + 1000, received or low + 2000, 0, rows)


class Steps:
    """Timer deterministik: nilai ke-n dari daftar, lalu nilai terakhir seterusnya."""

    def __init__(self, *values):
        self.values, self.calls = list(values), 0

    def __call__(self):
        self.calls += 1
        return self.values[min(self.calls, len(self.values)) - 1]


def _settings(path):
    return json.loads(query(path, "SELECT value FROM settings")[0][0])


def _markers(path):
    return query(path, "SELECT input_id FROM capture_publication_pending ORDER BY 1")


def _assert_quarantined(path, tmp_path):
    """Kondisi karantina R51: marker, gerbang settings, view kosong, replay ditolak."""
    assert _markers(path), "marker karantina hilang"
    assert _settings(path).get("publication_unconfirmed") is True
    for view in VIEWS:
        assert query(path, f"SELECT * FROM {view}") == []
    output = tmp_path / "refused.db"
    with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        replay_ticks(path, output)
    assert not output.exists()


class _Injecting(sqlite3.Connection):
    """Koneksi yang melempar galat terpilih di transaksi ACK (BEGIN IMMEDIATE kedua)."""

    plan = None          # (titik, exception)
    begins = 0
    commits = 0
    fired = []

    def execute(self, sql, *args):
        plan = type(self).plan
        if plan is not None:
            point, error = plan
            if sql == "BEGIN IMMEDIATE":
                type(self).begins += 1
                if point == "begin" and type(self).begins == 2:
                    type(self).fired.append(point)
                    raise error
            elif type(self).begins == 2 and (
                    (point == "delete" and sql.startswith("DELETE FROM capture_publication_pending"))
                    or (point == "settings" and sql.startswith("UPDATE settings"))):
                type(self).fired.append(point)
                raise error
        return super().execute(sql, *args)

    def commit(self):
        plan = type(self).plan
        if plan is not None:
            type(self).commits += 1
            if plan[0] == "commit" and type(self).commits == 2:
                type(self).fired.append("commit")
                raise plan[1]
        return super().commit()


@pytest.fixture
def injecting(monkeypatch):
    connect = sqlite3.connect
    _Injecting.plan, _Injecting.begins, _Injecting.commits, _Injecting.fired = None, 0, 0, []

    def factory(*args, **kwargs):
        kwargs.setdefault("factory", _Injecting)
        return connect(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", factory)
    yield _Injecting
    _Injecting.plan = None


# ---------------------------------------------------------------- 1. R51-IQA-01 (ACK)

ACK_POINTS = ("begin", "delete", "settings", "commit")
ACK_ERRORS = (
    sqlite3.OperationalError("disk I/O error"),
    sqlite3.DatabaseError("database disk image is malformed"),
    sqlite3.IntegrityError("constraint failed"),
    sqlite3.ProgrammingError("Cannot operate on a closed database."),
)


@pytest.mark.parametrize("error", ACK_ERRORS, ids=lambda e: type(e).__name__)
@pytest.mark.parametrize("point", ACK_POINTS)
def test_q7_every_sqlite_error_inside_ack_is_classified(tmp_path, injecting, point, error):
    """Setiap sqlite3.Error di titik mana pun dalam transaksi ACK menjadi CAPTURE_ACK_FAILED."""
    path = tmp_path / "ack.db"
    with closing(TickJournal(path, BINDING, START)) as journal:
        checkpoint = journal.checkpoint()
        injecting.plan = (point, error)
        with pytest.raises(CaptureAckFailed) as raised:
            journal.ingest((_page(START, ticks=3),), START + 2000, checkpoint,
                           deadline_ns=10, timer_ns=Steps(0))
        injecting.plan = None
    assert injecting.fired == [point]
    assert str(raised.value) == "CAPTURE_ACK_FAILED"
    assert raised.value.__cause__ is error
    # Payload sudah durable (COMMIT tepat waktu), tetapi tetap dikarantina.
    assert bounds(path)[0] == START + 1000
    assert query(path, "SELECT count(*) FROM inputs WHERE kind='BATCH'") == [(1,)]
    _assert_quarantined(path, tmp_path)


def test_q7_non_sqlite_error_inside_ack_is_unclassified_but_fails_closed(tmp_path, injecting):
    """Di luar sqlite3.Error tidak diklasifikasi (sesuai desain), tetapi karantina tetap utuh."""
    path = tmp_path / "ack.db"
    with closing(TickJournal(path, BINDING, START)) as journal:
        checkpoint = journal.checkpoint()
        injecting.plan = ("delete", MemoryError())
        with pytest.raises(MemoryError):
            journal.ingest((_page(START),), START + 2000, checkpoint, deadline_ns=10, timer_ns=Steps(0))
        injecting.plan = None
    _assert_quarantined(path, tmp_path)


def test_q7_timely_ack_leaves_no_marker_and_plain_settings(tmp_path):
    """Kontrol positif: ACK yang berhasil mengembalikan settings polos dan journal bisa direplay."""
    path = tmp_path / "ok.db"
    with closing(TickJournal(path, BINDING, START)) as journal:
        journal.ingest((_page(START, ticks=3),), START + 2000, journal.checkpoint(),
                       deadline_ns=10, timer_ns=Steps(0))
        config = journal.config
    assert _markers(path) == []
    assert query(path, "SELECT value FROM settings") == [(config,)]
    replay_ticks(path, tmp_path / "replay.db")
    assert bounds(tmp_path / "replay.db") == bounds(path)


# ------------------------------------------------------------ collector (BATCH dan RECOVERY)

def _operational(path, polls=3):
    sim = _due_backlog(path)
    stop = SimStop(sim, polls)
    feed = SupervisedSimFeed(sim)
    feed.worker = SDKWorker(stop, object)

    def run():
        return collect_synthetic(feed, path, stop, timer_ns=sim.timer, clock_attestation=attestation(sim))
    return sim, run


def _lock_at_ack(path, timer, locked):
    """Timer yang memegang write lock tepat sesudah COMMIT payload (panggilan ke-4 di append)."""
    calls = 0

    def wrapped():
        nonlocal calls
        calls += 1
        if calls == 4 and not locked:
            holder = sqlite3.connect(path, timeout=0, isolation_level=None)
            holder.execute("BEGIN IMMEDIATE")
            locked.append(holder)
        return timer()
    return wrapped


def test_q7_collector_recovery_ack_failure_is_classified(tmp_path, monkeypatch):
    """R51-IQA-01 di jalur RECOVERY collector (penulis hanya menguji jalur BATCH)."""
    path = tmp_path / "capture.db"
    _, run = _operational(path)
    recover = TickJournal.recover
    locked, calls = [], []

    def contended(journal, *args, **kwargs):
        calls.append(sorted(kwargs))
        if "timer_ns" in kwargs and not locked:
            kwargs = dict(kwargs, timer_ns=_lock_at_ack(path, kwargs["timer_ns"], locked))
            try:
                return recover(journal, *args, **kwargs)
            finally:
                for holder in locked:
                    holder.close()
        return recover(journal, *args, **kwargs)

    monkeypatch.setattr(TickJournal, "recover", contended)
    assert run() is False
    assert calls[0] == ["deadline_ns", "timer_ns"]
    assert len(locked) == 1
    assert last_fault(path) == [("CAPTURE_ACK_FAILED",)]
    kinds = [kind for (kind,) in query(path, "SELECT kind FROM inputs ORDER BY id DESC LIMIT 2")]
    assert kinds == ["FAULT", "RECOVERY"]
    _assert_quarantined(path, tmp_path)


def test_q7_collector_recovery_commit_overrun_is_quarantined(tmp_path, monkeypatch):
    """R51-IQA-03 di tingkat collector: deadline capture benar-benar diteruskan ke recover()."""
    path = tmp_path / "capture.db"
    sim, run = _operational(path)
    recover = TickJournal.recover
    fired = []

    def late(journal, *args, **kwargs):
        if kwargs.get("failure") is None and not fired:
            def trace(sql):
                if sql == "COMMIT" and not fired:
                    fired.append(sql)
                    # Recovery pertama jatuh di masa tenggang awal (3 s, belum ada BATCH);
                    # 3,5 s di dalam COMMIT melewati deadline capture apa pun.
                    sim.elapse(3.5)
            journal.db.set_trace_callback(trace)
            try:
                return recover(journal, *args, **kwargs)
            finally:
                journal.db.set_trace_callback(None)
        return recover(journal, *args, **kwargs)

    monkeypatch.setattr(TickJournal, "recover", late)
    assert run() is False
    assert fired == ["COMMIT"]
    assert last_fault(path) == [("CAPTURE_COMMIT_OVERRUN",)]
    _assert_quarantined(path, tmp_path)


def test_q7_fault_write_failure_after_ack_failure_still_fails_closed(tmp_path, monkeypatch):
    """Q7-F1 (sisi aman): kalau FAULT gagal ditulis dengan DatabaseError, karantina tetap utuh."""
    path = tmp_path / "capture.db"
    _, run = _operational(path)
    append = TickJournal.append
    ack_failed = []

    def faulty(journal, kind, *args, **kwargs):
        if kind == "BATCH" and "deadline_ns" in kwargs and not ack_failed:
            locked = []
            kwargs = dict(kwargs, timer_ns=_lock_at_ack(path, kwargs["timer_ns"], locked))
            try:
                return append(journal, kind, *args, **kwargs)
            except CaptureAckFailed:
                ack_failed.append(True)
                raise
            finally:
                for holder in locked:
                    holder.close()
        if kind == "FAULT" and ack_failed:
            raise sqlite3.DatabaseError("database disk image is malformed")
        return append(journal, kind, *args, **kwargs)

    monkeypatch.setattr(TickJournal, "append", faulty)
    with pytest.raises(sqlite3.DatabaseError):
        run()
    assert ack_failed
    _assert_quarantined(path, tmp_path)


@pytest.mark.xfail(strict=True, reason=(
    "Q7-F1 (LOW): stop_publication hanya menangkap OperationalError/RuntimeError dari penulisan "
    "FAULT. sqlite3.DatabaseError/IntegrityError lolos dari _collect sebagai exception mentah, "
    "bukan stop terklasifikasi (return False). Tetap fail-closed: marker tetap, replay ditolak."))
def test_q7_f1_fault_write_failure_is_a_classified_stop(tmp_path, monkeypatch):
    path = tmp_path / "capture.db"
    _, run = _operational(path)
    append = TickJournal.append
    ack_failed = []

    def faulty(journal, kind, *args, **kwargs):
        if kind == "BATCH" and "deadline_ns" in kwargs and not ack_failed:
            locked = []
            kwargs = dict(kwargs, timer_ns=_lock_at_ack(path, kwargs["timer_ns"], locked))
            try:
                return append(journal, kind, *args, **kwargs)
            except CaptureAckFailed:
                ack_failed.append(True)
                raise
            finally:
                for holder in locked:
                    holder.close()
        if kind == "FAULT" and ack_failed:
            raise sqlite3.DatabaseError("database disk image is malformed")
        return append(journal, kind, *args, **kwargs)

    monkeypatch.setattr(TickJournal, "append", faulty)
    assert run() is False


# ------------------------------------------------------------ 2. R51-IQA-02 (gerbang skema)

def _quarantine_commit_overrun(path, *, ticks=0, module=storage):
    """Karantina CAPTURE_COMMIT_OVERRUN lewat jalur publik: timer melewati deadline sesudah COMMIT."""
    with closing(module.TickJournal(path, BINDING, START)) as journal:
        with pytest.raises(module.CaptureDeadlineExpired) as raised:
            journal.ingest((_page(START, ticks=ticks),), START + 2000, journal.checkpoint(),
                           deadline_ns=5, timer_ns=Steps(0, 0, 0, 10))
    assert raised.value.committed


def _r5_style_constructor(path, binding, origin_ms, closures=(), *, require_attestation=False,
                          busy_timeout=5):
    """Signature konstruktor TickJournal R5 (``4bd6979``); hanya dipakai untuk binding argumen."""


def test_q7_r5_signature_rejects_gated_settings_before_reading_inputs(tmp_path):
    path = tmp_path / "q.db"
    _quarantine_commit_overrun(path)
    config = _settings(path)
    with pytest.raises(TypeError, match="publication_unconfirmed"):
        inspect.signature(_r5_style_constructor).bind(tmp_path / "staged.db", **config)
    # Kontrol: settings polos (tanpa kunci gerbang) diterima signature yang sama.
    config.pop("publication_unconfirmed")
    inspect.signature(_r5_style_constructor).bind(tmp_path / "staged.db", **config)


def test_q7_reopen_upgrade_is_idempotent_and_never_clears_marker(tmp_path):
    path = tmp_path / "q.db"
    with closing(TickJournal(path, BINDING, START)) as journal, journal.db:
        journal.db.execute("INSERT INTO capture_publication_pending VALUES (7)")
    for _ in range(3):
        with closing(TickJournal(path, BINDING, START)) as reopened:
            assert _settings(path).get("publication_unconfirmed") is True
            with pytest.raises(sqlite3.IntegrityError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
                reopened.append("RECONNECT", START + 1, None)
    assert _markers(path) == [(7,)]
    _assert_quarantined(path, tmp_path)


def test_q7_gated_settings_without_marker_is_refused_not_trusted(tmp_path):
    """Settings bergerbang tanpa marker (tidak konsisten) tidak diterima diam-diam."""
    path = tmp_path / "q.db"
    _quarantine_commit_overrun(path)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM capture_publication_pending")
    with pytest.raises(RuntimeError, match="configuration changed"):
        TickJournal(path, BINDING, START)
    with pytest.raises(TypeError, match="publication_unconfirmed"):
        replay_ticks(path, tmp_path / "out.db")
    assert not (tmp_path / "out.db").exists()


def test_q7_limitation_raw_tables_remain_readable(tmp_path):
    """Batasan terdokumentasi: gerbang tidak menahan pembaca yang membaca tabel mentah."""
    path = tmp_path / "q.db"
    _quarantine_commit_overrun(path, ticks=5)
    assert query(path, "SELECT count(*) FROM ticks") == [(5,)]
    assert query(path, "SELECT cursor_ms FROM state") == [(START + 1000,)]
    for view in VIEWS:
        assert query(path, f"SELECT * FROM {view}") == []


def _historic(rev, name, *, windows_replay_flush=False):
    """Muat tick_journal.py dari commit lama sebagai modul terpisah (butuh riwayat git penuh)."""
    try:
        source = subprocess.run(
            ["git", "show", f"{rev}:xauusd/realtime/market_data/tick_journal.py"],
            cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip(f"objek git {rev} tidak tersedia (checkout dangkal)")
    if windows_replay_flush and os.name == "nt":
        # R5 mencapai flush setelah merekonstruksi snapshot. CRT Windows
        # menolak fsync pada handle baca-saja; pertahankan fsync dan ubah
        # hanya akses handle staging dalam probe historis ini.
        old_flush = 'with staged.open("rb") as handle:\n            os.fsync(handle.fileno())'
        assert source.count(old_flush) == 1, rev
        source = source.replace(old_flush, old_flush.replace('"rb"', '"r+b"'))
    module = types.ModuleType(name)
    module.__package__ = "xauusd.realtime.market_data"
    exec(compile(source, f"<{rev}:tick_journal.py>", "exec"), module.__dict__)
    return module


def test_q7_real_r5_replay_refuses_c1_quarantine(tmp_path):
    """Pembaca R5 asli (``4bd6979``) gagal di konstruktor sebelum membaca input."""
    r5 = _historic("4bd6979", "tick_journal_r5")
    path = tmp_path / "q.db"
    _quarantine_commit_overrun(path, ticks=3)
    output = tmp_path / "r5.db"
    with pytest.raises(TypeError, match="publication_unconfirmed"):
        r5.replay_ticks(path, output)
    assert not output.exists()


@pytest.mark.parametrize("rev,ticks,leaks", [
    ("5acf8ec", 3, True),    # R5.1: payload JSON polos
    ("0a3a760", 0, True),    # R5.2 pra-C1: halaman kecil tetap JSON polos (kompresi tidak menguntungkan)
    ("0a3a760", 3, False),   # R5.2 pra-C1: payload ringkas; R5 kebetulan gagal (KeyError), bukan gerbang
], ids=["r5_1", "r5_2_polos", "r5_2_ringkas"])
def test_q7_limitation_unreopened_old_quarantine_is_exported_by_r5(tmp_path, rev, ticks, leaks):
    """Batasan: karantina buatan R5.1/R5.2 pra-C1 yang belum dibuka ulang oleh kode C1 tidak bergerbang."""
    old = _historic(rev, f"tick_journal_{rev}")
    r5 = _historic("4bd6979", "tick_journal_r5", windows_replay_flush=leaks)
    path = tmp_path / "old.db"
    _quarantine_commit_overrun(path, ticks=ticks, module=old)
    assert _markers(path) and "publication_unconfirmed" not in _settings(path)
    exported = tmp_path / "exported.db"
    if leaks:
        r5.replay_ticks(path, exported)      # bocor: R5 tidak mengenal marker
        assert bounds(exported) == bounds(path)
        assert query(exported, "SELECT count(*) FROM ticks") == [(ticks,)]
    else:
        with pytest.raises(KeyError):
            r5.replay_ticks(path, exported)
        assert not exported.exists()
    # Sesudah dibuka ulang oleh kode C1, karantina dinaikkan dan R5 tertahan.
    with closing(TickJournal(path, BINDING, START)):
        pass
    with pytest.raises(TypeError, match="publication_unconfirmed"):
        r5.replay_ticks(path, tmp_path / "again.db")
    assert _markers(path)


# ---------------------------------------------------------- 3. R51-IQA-03 (deadline recovery)

def _due_interval(path):
    sim = _due_backlog(path)
    journal = TickJournal(path, BINDING, START)
    interval = journal.next_recovery(sim.wall_ms)
    assert interval is not None
    return sim, journal, interval


def test_q7_recovery_deadline_expired_before_begin_writes_nothing(tmp_path):
    path = tmp_path / "r.db"
    sim, journal, interval = _due_interval(path)
    with closing(journal):
        before = journal.checkpoint()
        low, high, _ = interval
        with pytest.raises(CaptureDeadlineExpired) as raised:
            journal.recover(interval, (Page(low, high, sim.wall_ms, 0, ()),), sim.wall_ms, before,
                            deadline_ns=5, timer_ns=Steps(5))
        assert not raised.value.committed
        assert journal.checkpoint() == before
        assert journal.next_recovery(sim.wall_ms) == interval
    assert _markers(path) == []


def test_q7_failed_recovery_without_pages_has_no_deadline_and_publishes_nothing(tmp_path):
    """Recovery gagal (tanpa halaman) sengaja tanpa deadline: tidak memajukan cursor/seal/tick."""
    path = tmp_path / "r.db"
    sim, journal, interval = _due_interval(path)
    tables = ("ticks", "candles", "corrections")
    with closing(journal):
        before = journal.checkpoint()
        counts = [query(path, f"SELECT count(*) FROM {t}") for t in tables]
        journal.recover(interval, (), sim.wall_ms, before, failure="SDK_TIMEOUT")
        after = journal.checkpoint()
    assert after[:4] == before[:4] and after[4] == before[4] + 1
    assert [query(path, f"SELECT count(*) FROM {t}") for t in tables] == counts
    assert _markers(path) == []
    assert "publication_unconfirmed" not in _settings(path)
    low, high, attempts = interval
    assert query(path, f"SELECT attempts FROM coverage_intervals WHERE start_ms={low} AND end_ms={high}") \
        == [(attempts + 1,)]


def test_q7_collector_passes_deadline_only_to_successful_operational_recovery():
    """Struktur: satu-satunya recover() dengan deadline dijaga ``operational and failure is None``."""
    source = inspect.getsource(collect_synthetic.__globals__["_collect"])
    guarded = re.search(r"if operational and failure is None:\s+journal\.recover\([^)]*deadline_ns="
                        r"capture_deadline\(\), timer_ns=timer_ns\)", source)
    assert guarded, "jalur recovery operasional tidak meneruskan deadline capture"
    assert source.count("journal.recover(") == 2


# ------------------------------------------------- 4. Interaksi dengan R5.2 dan W-NAT-01

def test_q7_compact_payload_quarantine_refused_without_staging_or_fsync(tmp_path, monkeypatch):
    path = tmp_path / "compact.db"
    _quarantine_commit_overrun(path, ticks=40)
    stored = json.loads(query(path, "SELECT payload FROM inputs WHERE kind='BATCH'")[0][0])
    assert isinstance(stored, dict) and stored.get("pages_codec") == storage.PAGES_CODEC
    synced, published = [], []
    monkeypatch.setattr(storage, "fsync_file", lambda p: synced.append(p))
    monkeypatch.setattr(storage, "_publish_replay", lambda *a: published.append(a))
    _assert_quarantined(path, tmp_path)
    assert synced == [] and published == []
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".tick-replay-")]
    with pytest.raises(DensityError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        measure(path, synthetic=True)


def test_q7_replace_onto_existing_artifact_is_refused_and_artifact_untouched(tmp_path):
    good, bad = tmp_path / "good.db", tmp_path / "bad.db"
    with closing(TickJournal(good, BINDING, START)) as journal:
        journal.ingest((_page(START, ticks=3),), START + 2000, journal.checkpoint())
    artifact = tmp_path / "artifact.db"
    replay_ticks(good, artifact)
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    stat = artifact.stat()
    _quarantine_commit_overrun(bad, ticks=3)
    with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        replay_ticks(bad, artifact, replace=True)
    assert hashlib.sha256(artifact.read_bytes()).hexdigest() == digest
    assert (artifact.stat().st_ino, artifact.stat().st_mtime_ns) == (stat.st_ino, stat.st_mtime_ns)


def test_q7_no_production_path_clears_the_marker():
    """Struktur: hanya ACK (DELETE ... WHERE input_id=?) yang menghapus marker; tidak ada DROP/UPDATE."""
    hits = []
    for file in sorted((ROOT / "xauusd").rglob("*.py")):
        text = file.read_text(encoding="utf-8")
        for match in re.finditer(r"(DELETE\s+FROM|DROP\s+TABLE(?:\s+IF\s+EXISTS)?|UPDATE|ALTER\s+TABLE)"
                                 r"\s+capture_publication_pending[^\"']*", text, re.IGNORECASE):
            hits.append((file.relative_to(ROOT).as_posix(), match.group(0).strip()))
    assert hits == [("xauusd/realtime/market_data/tick_journal.py",
                     "DELETE FROM capture_publication_pending WHERE input_id=?")]


def test_q7_quarantine_survives_fault_and_reopen_with_compact_payload(tmp_path):
    """FAULT diizinkan selama karantina, tetapi tidak pernah menghapus marker atau gerbang."""
    path = tmp_path / "q.db"
    _quarantine_commit_overrun(path, ticks=40)
    with closing(TickJournal(path, BINDING, START)) as journal:
        journal.append("FAULT", journal.checkpoint()[3], {"reason": "CAPTURE_COMMIT_OVERRUN", "window": None})
    with closing(TickJournal(path, BINDING, START)):
        pass
    assert last_fault(path) == [("CAPTURE_COMMIT_OVERRUN",)]
    _assert_quarantined(path, tmp_path)
    assert os.path.getsize(path) > 0
