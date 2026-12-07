"""Consolidated IQA: RT-DQA-01 trusted-watermark provider absence / substitution."""
import os
import shutil
import sys
from pathlib import Path

CANDIDATE = Path(os.environ["IQA_CANDIDATE_ROOT"]).resolve()
sys.path.insert(0, str(CANDIDATE / "scripts" / "coordinated_delta_iqa"))
import pytest  # noqa: E402
from test_dqa_realtime_writer import Clock, prefix_db, make_v2, SOURCE, S  # noqa: E402,F401
from synthetic_watermark import SyntheticWatermark  # noqa: E402
from xauusd.realtime.adapters import event_for  # noqa: E402
from xauusd.realtime.storage import Journal, ReconciliationError  # noqa: E402


def copy(prefix_db, tmp_path):
    source, close, origin = prefix_db
    path = tmp_path / "w.db"
    shutil.copyfile(source, path)
    shutil.copyfile(source.with_suffix(".anchor"), path.with_suffix(".anchor"))
    return path, close, origin


def test_observed_journal_refuses_without_provider(prefix_db, tmp_path):
    path, close, origin = copy(prefix_db, tmp_path)
    clock = Clock(origin, None)
    clock.set(close)
    with pytest.raises(ReconciliationError, match="watermark"):
        Journal(path, make_v2(), writer_timing=clock.timing)


def test_fresh_provider_cannot_be_substituted(prefix_db, tmp_path):
    """Re-provisioning a new anchor (GENESIS) must not adopt a nonempty journal."""
    path, close, origin = copy(prefix_db, tmp_path)
    fresh = SyntheticWatermark(tmp_path / "fresh.anchor")
    fresh.provision()
    clock = Clock(origin, fresh)
    clock.set(close)
    with pytest.raises(ReconciliationError, match="watermark"):
        Journal(path, make_v2(), writer_timing=clock.timing)


def test_cross_stream_anchor_substitution_refused(prefix_db, tmp_path):
    """An anchor that advanced with a different copy of the stream is not accepted."""
    (tmp_path / "a").mkdir()
    a, close, origin = copy(prefix_db, tmp_path / "a")
    b_dir = tmp_path / "b"
    b_dir.mkdir()
    b = b_dir / "w.db"
    shutil.copyfile(a, b)
    shutil.copyfile(a.with_suffix(".anchor"), b.with_suffix(".anchor"))
    clock_b = Clock(origin, SyntheticWatermark(b.with_suffix(".anchor")))
    clock_b.set(close)
    with Journal(b, make_v2(), writer_timing=clock_b.timing) as journal:
        journal.append(event_for(SOURCE, "HEARTBEAT", close))
    clock_a = Clock(origin, SyntheticWatermark(b.with_suffix(".anchor")))  # B's anchor, A's journal
    clock_a.set(close)
    with pytest.raises(ReconciliationError, match="watermark"):
        Journal(a, make_v2(), writer_timing=clock_a.timing)
