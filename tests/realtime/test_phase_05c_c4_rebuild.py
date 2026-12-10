"""C4: rebuild journal yang dikarantina dan inventaris retensi (offline, sintetis)."""

from contextlib import closing
import hashlib
import json
import sqlite3

import pytest

from qa.phase_05c_r5.test_independent import last_fault, query, virtual
from test_phase_05c_r3_iqa_delta import BINDING, START
from xauusd.realtime.market_data import journal_rebuild as jr
from xauusd.realtime.market_data.storage_limits import open_readonly
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks

DERIVED = ("state", "ticks", "candles", "quality", "corrections", "coverage_intervals",
           "coverage_reads", "clock_trust", "reconciliation")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(source, target):
    with closing(sqlite3.connect(source)) as db, closing(sqlite3.connect(target)) as copy:
        db.backup(copy)


def derived(path):
    with closing(open_readonly(path)) as db:
        return {table: db.execute(f"SELECT * FROM {table} ORDER BY 1, 2").fetchall() for table in DERIVED}


def inputs(path, where=""):
    with closing(open_readonly(path)) as db:
        return db.execute(f"SELECT id, kind, at_ms, payload FROM inputs {where} ORDER BY id").fetchall()


def quarantine(tmp_path, monkeypatch, how):
    """Journal sintetis yang dikarantina di BATCH kedua, plus snapshot tepat sebelumnya."""
    path = tmp_path / "capture.db"
    before = tmp_path / "before.db"
    sim, _, run = virtual(path, seed=63, polls=2)
    append = TickJournal.append
    connect = sqlite3.connect
    count = 0
    locked = []

    def traced(journal, kind, *args, **kwargs):
        nonlocal count
        if kind != "BATCH":
            return append(journal, kind, *args, **kwargs)
        count += 1
        if count != 2:
            return append(journal, kind, *args, **kwargs)
        snapshot(path, before)
        if how == "overrun":
            fired = []

            def trace(sql):
                if sql == "COMMIT" and not fired:
                    fired.append(sql)
                    sim.elapse(1.2)

            journal.db.set_trace_callback(trace)
            try:
                return append(journal, kind, *args, **kwargs)
            finally:
                journal.db.set_trace_callback(None)
        timer = kwargs["timer_ns"]
        calls = 0

        def lock_at_ack():
            nonlocal calls
            calls += 1
            if calls == 4:  # sesudah COMMIT payload, sebelum transaksi ACK
                holder = connect(path, timeout=0, isolation_level=None)
                holder.execute("BEGIN IMMEDIATE")
                locked.append(holder)
            return timer()

        try:
            return append(journal, kind, *args, **dict(kwargs, timer_ns=lock_at_ack))
        finally:
            for holder in locked:
                holder.close()

    monkeypatch.setattr(TickJournal, "append", traced)
    assert run() is False
    monkeypatch.setattr(TickJournal, "append", append)
    expected = {"overrun": "CAPTURE_COMMIT_OVERRUN", "ack": "CAPTURE_ACK_FAILED"}[how]
    assert last_fault(path) == [(expected,)]
    return path, before


@pytest.mark.parametrize("how", ["overrun", "ack"])
def test_rebuild_equals_replay_of_the_journal_just_before_quarantine(tmp_path, monkeypatch, how):
    path, before = quarantine(tmp_path, monkeypatch, how)
    pending = query(path, "SELECT input_id FROM capture_publication_pending")
    assert len(pending) == 1
    cutoff = pending[0][0]
    source_hash = sha(path)
    output = tmp_path / "rebuild.db"

    manifest = jr.rebuild_quarantined(path, output)

    # Sumber tidak berubah dan tetap dikarantina.
    assert sha(path) == source_hash
    assert query(path, "SELECT input_id FROM capture_publication_pending") == pending
    with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        replay_ticks(path, tmp_path / "refused.db")
    # Prefix input identik byte demi byte; input karantina dan sesudahnya tidak ikut.
    assert inputs(output) == inputs(path, f"WHERE id < {cutoff}")
    assert manifest["batas_input_id"] == cutoff
    excluded = manifest["dikecualikan"]
    assert [row["id"] for row in excluded] == [row[0] for row in inputs(path, f"WHERE id >= {cutoff}")]
    assert excluded[0]["dikarantina"] is True and excluded[0]["kind"] == "BATCH"
    assert excluded[-1]["alasan_fault"] in ("CAPTURE_COMMIT_OVERRUN", "CAPTURE_ACK_FAILED")
    # Oracle: state turunan sama dengan replay snapshot sebelum BATCH yang dikarantina.
    reference = tmp_path / "reference.db"
    replay_ticks(before, reference)
    assert inputs(reference) == inputs(output)
    assert derived(reference) == derived(output)
    # Artefak read-only, view diagnostik terbuka, provenance tersimpan.
    with pytest.raises(ValueError, match="read-only"):
        TickJournal(output, BINDING, START)
    assert query(output, "SELECT * FROM batch_health") != []
    stored = json.loads(query(output, "SELECT manifest FROM rebuild_provenance")[0][0])
    assert stored["sumber"]["input"] == manifest["sumber"]["input"]
    assert stored["label"] == jr.LABEL_REBUILD


def test_rebuild_refuses_a_journal_that_is_not_quarantined(tmp_path):
    path = tmp_path / "capture.db"
    _, _, run = virtual(path, seed=63, polls=2)
    assert run() is None
    output = tmp_path / "rebuild.db"
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(path, output)
    assert caught.value.reason == "TIDAK_DIKARANTINA"
    assert not output.exists()


def test_rebuild_never_overwrites_an_existing_output(tmp_path, monkeypatch):
    path, _ = quarantine(tmp_path, monkeypatch, "overrun")
    output = tmp_path / "rebuild.db"
    output.write_bytes(b"milik owner")
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(path, output)
    assert caught.value.reason == "OUTPUT_SUDAH_ADA"
    assert output.read_bytes() == b"milik owner"


def test_rebuild_refuses_marker_without_eligible_prefix(tmp_path):
    path = tmp_path / "capture.db"
    with closing(TickJournal(path, BINDING, START)) as journal, journal.db:
        journal.db.execute("INSERT INTO capture_publication_pending VALUES (1)")
    output = tmp_path / "rebuild.db"
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(path, output)
    assert caught.value.reason == "MARKER_TANPA_INPUT"
    assert not output.exists()
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".tick-replay-")]


def test_rebuild_refuses_unknown_settings(tmp_path, monkeypatch):
    path, _ = quarantine(tmp_path, monkeypatch, "overrun")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DROP TRIGGER IF EXISTS block_unconfirmed_capture")
        stored = json.loads(db.execute("SELECT value FROM settings").fetchone()[0])
        db.execute("UPDATE settings SET value=?", (json.dumps(dict(stored, extra=1)),))
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(path, tmp_path / "rebuild.db")
    assert caught.value.reason == "SETTINGS_TIDAK_DIKENAL"


def test_inventory_classifies_without_touching_files(tmp_path, monkeypatch):
    quarantined, _ = quarantine(tmp_path, monkeypatch, "overrun")
    (tmp_path / "before.db").unlink()
    jr.rebuild_quarantined(quarantined, tmp_path / "rebuild.db")
    closed = tmp_path / "closed.db"
    _, _, run = virtual(closed, seed=63, polls=2)
    assert run() is None
    replay_ticks(closed, tmp_path / "closed-replay.db")
    lonely = tmp_path / "lonely.db"
    _, _, run = virtual(lonely, seed=64, polls=2)
    assert run() is None
    busy = tmp_path / "busy.db"
    _, _, run = virtual(busy, seed=65, polls=2)
    assert run() is None
    (tmp_path / "busy.db-wal").write_bytes(b"halaman WAL belum di-checkpoint")
    (tmp_path / "notes.db").write_bytes(b"bukan sqlite sama sekali" * 10)
    before = {p.name: sha(p) for p in tmp_path.iterdir() if p.is_file()}

    result = jr.inventory(tmp_path)

    assert {p.name: sha(p) for p in tmp_path.iterdir() if p.is_file()} == before
    status = {r["nama"]: r for r in result["berkas"]}
    assert status["capture.db"]["status"] == "DIKARANTINA"
    assert status["capture.db"]["rebuild_tersedia"] is True
    assert status["rebuild.db"]["status"] == "ARTEFAK_REBUILD"
    assert status["closed.db"]["status"] == "JOURNAL_TERTUTUP"
    assert status["closed.db"]["retensi"] == "TERCADANG"
    # replay_ticks meninggalkan -wal kosong/-shm pada sumbernya; itu bukan tanda aktif.
    assert status["closed.db"].get("sidecar_kosong_tersisa") is True
    assert status["closed-replay.db"]["status"] == "ARTEFAK_REPLAY"
    assert status["lonely.db"]["retensi"] == "BELUM_TERCADANG"
    assert status["busy.db"]["status"] == "MUNGKIN_AKTIF"
    assert status["notes.db"]["status"] == "BUKAN_JOURNAL"
    assert result["penghapusan"] == jr.NO_DELETION


def test_cli_exit_codes_and_manifest(tmp_path, monkeypatch, capsys):
    path, _ = quarantine(tmp_path, monkeypatch, "ack")
    manifest = tmp_path / "manifest.json"
    output = tmp_path / "rebuild.db"
    assert jr.main(["rebuild", "--source", str(path), "--output", str(output),
                    "--json", str(manifest)]) == jr.EXIT_OK
    assert json.loads(manifest.read_text(encoding="utf-8"))["hasil"]["nama"] == "rebuild.db"
    assert jr.main(["rebuild", "--source", str(path), "--output", str(output)]) == jr.EXIT_REFUSED
    assert '"OUTPUT_SUDAH_ADA"' in capsys.readouterr().out
    assert jr.main(["inventaris", "--folder", str(tmp_path / "tidak-ada")]) == jr.EXIT_REFUSED
    assert jr.main(["rebuild"]) == jr.EXIT_ARGS
    assert jr.main(["inventaris", "--folder", str(tmp_path)]) == jr.EXIT_OK


def test_rebuild_refuses_a_replay_that_drops_an_input(tmp_path, monkeypatch):
    path, _ = quarantine(tmp_path, monkeypatch, "overrun")
    append = TickJournal.append
    dropped = []

    def lossy(journal, kind, *args, **kwargs):
        if kwargs.get("_replay") and kind == "RECONNECT" and not dropped:
            dropped.append(kind)
            return None
        return append(journal, kind, *args, **kwargs)

    if not [row for row in inputs(path) if row[1] == "RECONNECT"]:
        pytest.skip("fixture tanpa RECONNECT")
    monkeypatch.setattr(TickJournal, "append", lossy)
    output = tmp_path / "rebuild.db"
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(path, output)
    assert caught.value.reason == "REPLAY_TIDAK_IDENTIK"
    assert not output.exists()
