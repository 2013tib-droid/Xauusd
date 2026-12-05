"""Targeted commitment and legacy entry-point regressions, with mocked history only."""

from datetime import datetime
import shutil

import pytest

from scripts import probe_mt5_history as legacy
from scripts.validate_broker_history import jforex_sources, mt5_sources
from scripts.winprep_r1_iqa import test_independent_r1 as qa


def drop_mt5(root, key):
    marker = qa.mt.checkpoint(root, key)
    marker.unlink()
    marker.with_suffix(".chain").unlink()
    for snapshot in (root / "raw").glob(key + ".*.csv"):
        snapshot.unlink()


@pytest.mark.parametrize("chunk,removed", [(5, 1), (1, 3)])
def test_mt5_truncation_never_reacquires(tmp_path, chunk, removed):
    plan = qa.m1_plan(chunk)
    qa.mt.acquire(tmp_path, plan, {}, 60, 2, False, {}, runner=qa.Feed())
    qa.inv.inventory(tmp_path, "mt5")
    for key in qa.keys(plan)[-removed:]:
        drop_mt5(tmp_path, key)
    for verify in (
        lambda: qa.inv.inventory(tmp_path, "mt5"),
        lambda: list(mt5_sources(tmp_path, "m1", {})),
        lambda: qa.mt.acquire(tmp_path, plan, {}, 60, 2, True, {}, runner=qa.forbid),
    ):
        with pytest.raises(ValueError, match="commitment"):
            verify()


def test_mt5_previous_generation_and_missing_store_refused(tmp_path):
    root = tmp_path / "capture"
    root.mkdir()
    plan = qa.m1_plan(5)
    qa.mt.acquire(root, plan, {}, 60, 2, False, {}, runner=qa.Feed())
    database = qa.mt.commitment_path(root)
    saved = tmp_path / "earlier.sqlite"
    shutil.copyfile(database, saved)
    qa.mt.acquire(root, plan, {}, 60, 2, True, {}, runner=qa.Feed())
    qa.inv.inventory(root, "mt5")
    shutil.copyfile(saved, database)
    with pytest.raises(ValueError, match="commitment"):
        qa.mt.acquire(root, plan, {}, 60, 2, True, {}, runner=qa.forbid)
    database.unlink()
    with pytest.raises(ValueError, match="commitment"):
        qa.inv.inventory(root, "mt5")
    assert not database.exists()


def test_jforex_completed_pilot_and_substituted_head(tmp_path, monkeypatch):
    monkeypatch.setattr(qa.w, "repository", lambda _: {"repository_sha": "a" * 40, "exporter_sha256": "b" * 64})
    qa.prepare(tmp_path, monkeypatch)
    window, = qa.mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    root = qa.desktop_export(tmp_path, window)
    low, high = (qa.mt.epoch_ms(datetime.fromisoformat(window[key]))
                 for key in ("start_utc", "end_exclusive_utc"))
    payload = qa.seal_hour(root, low, high)
    assert len(qa.inv.inventory(root, "jforex")[1]) == 1
    store = root.with_name(root.name + ".jforex-commitment")
    record = store / (payload.stem + ".committed")
    saved = record.read_bytes()
    record.write_bytes(saved.replace(saved.split()[2], b"0" * 64))
    with pytest.raises(ValueError, match="commitment"):
        list(jforex_sources(root, {}))
    record.write_bytes(saved)
    for suffix in (".csv", ".receipt", ".sealed"):
        payload.with_suffix(suffix).unlink()
    with pytest.raises(ValueError, match="commitment"):
        qa.inv.inventory(root, "jforex", recovery=True)


def test_legacy_import_bypass_never_touches_sdk():
    class Trap:
        def __getattr__(self, name):
            pytest.fail(f"Legacy probe accessed SDK: {name}")

    with pytest.raises(ValueError, match="disabled"):
        legacy.probe(Trap(), None, [], None)


def test_completed_mt5_pilot_refuses_total_receipt_loss(tmp_path):
    low, high = qa.w.bounds("2020-01-15")
    plan = qa.m1_plan(60)
    plan.update(start=low.isoformat(), end=high.isoformat(), stage="Pilot",
                terminal="fixture", destination=str(tmp_path),
                evidence={"closures": [{"start": low.isoformat(), "end": high.isoformat(), "evidence": "c" * 64}]})
    # A reviewed closed window still produces a durable receipt, with no provider call.
    options = {"terminal": "fixture", "approval": qa.PILOT}
    report = qa.mt.acquire(tmp_path, plan, options, 60, 2, False, {}, runner=qa.forbid)
    assert report["outcome"] == "COMPLETE"
    drop_mt5(tmp_path, qa.keys(plan)[0])
    with pytest.raises(ValueError, match="commitment"):
        qa.mt.acquire(tmp_path, plan, options, 60, 2, True, {}, runner=qa.forbid)


@pytest.mark.parametrize("mutation", ["INSERT INTO operation", "INSERT INTO pending", "INSERT INTO history"])
@pytest.mark.parametrize("timing", ["before", "after"])
def test_mt5_durable_database_boundaries(tmp_path, monkeypatch, mutation, timing):
    connect = qa.mt.sqlite3.connect

    class Connection:
        def __init__(self, *args, **kwargs):
            self.db = connect(*args, **kwargs)
            self.cut = False

        def execute(self, statement, parameters=()):
            self.cut |= statement.startswith(mutation)
            return self.db.execute(statement, parameters)

        def __enter__(self):
            self.db.__enter__()
            return self

        def __exit__(self, kind, value, traceback):
            if not kind and self.cut and timing == "before":
                self.db.rollback()
                raise KeyboardInterrupt(mutation)
            self.db.__exit__(kind, value, traceback)
            if not kind and self.cut:
                raise KeyboardInterrupt(mutation)

        def close(self):
            self.db.close()

    plan = qa.m1_plan(5)
    feed = qa.Feed()
    with monkeypatch.context() as patch:
        patch.setattr(qa.mt.sqlite3, "connect", Connection)
        with pytest.raises(KeyboardInterrupt, match=mutation):
            qa.mt.acquire(tmp_path, plan, {}, 60, 2, False, {}, runner=feed)
    before = qa.all_bytes(tmp_path)
    qa.mt.acquire(tmp_path, plan, {}, 60, 2, True, {}, runner=feed)
    assert before <= qa.all_bytes(tmp_path)
    assert qa.inv.inventory(tmp_path, "mt5")[1]


def test_recovery_with_registered_intent_refuses_missing_earlier_snapshot(tmp_path, monkeypatch):
    plan = qa.m1_plan(1)
    first, second, *_ = qa.keys(plan)
    write = qa.mt.atomic_json
    marker = qa.mt.checkpoint(tmp_path, second)

    def cut(path, value):
        if path == marker:
            raise KeyboardInterrupt("registered")
        write(path, value)

    with monkeypatch.context() as patch:
        patch.setattr(qa.mt, "atomic_json", cut)
        with pytest.raises(KeyboardInterrupt, match="registered"):
            qa.mt.acquire(tmp_path, plan, {}, 60, 2, False, {}, runner=qa.Feed())
    with qa.mt.commitment(tmp_path, plan) as database:
        assert database.execute("SELECT window FROM pending").fetchone() == (second,)
        history = database.execute("SELECT * FROM history").fetchall()
    next((tmp_path / "raw").glob(first + ".*.csv")).unlink()
    with pytest.raises(ValueError, match="Snapshot fingerprint"):
        qa.mt.acquire(tmp_path, plan, {}, 60, 2, True, {}, runner=qa.forbid)
    with qa.mt.commitment(tmp_path, plan) as database:
        assert database.execute("SELECT window FROM pending").fetchone() == (second,)
        assert database.execute("SELECT * FROM history").fetchall() == history
    assert not marker.exists()
