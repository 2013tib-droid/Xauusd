"""Gladi sintetis integrasi Paket F–J (#125–#129): sambungan antarpaket, bukan uji ulang unitnya.

Setiap paket F–J punya tes unit sendiri. Yang belum pernah diuji adalah sambungannya:

- G menerima baris ``latest`` asli dari API v2 mock (writer + journal SQLite), bukan baris buatan tangan.
- F (taksonomi) dan laporan Paket C yang dibaca viewer J menyebut kandidat yang sama.
- I (tangga modal) dan sel R3 Paket C/J memakai tangga modal yang sama.

Semua masukan sintetis. Tidak ada data pasar, holdout, broker, order, historical backtest atau pilot.
Laporan Paket C lambat dibuat (±2–3 menit), jadi tes yang membutuhkannya membaca berkas dari
``PAKET_C_JSON`` (keluaran ``python -m xauusd.riset.paket_c``) dan dilewati bila variabel itu kosong.
H (checkpoint/resume) sudah diuji ujung-ke-ujung di ``tests/test_synthetic_checkpoint_registry.py``.
"""

from dataclasses import replace
from datetime import datetime
import json
import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from xauusd.realtime import storage
from xauusd.realtime.adapters import event_for
from xauusd.realtime.adapters_v2 import WatermarkedMockAdapter
from xauusd.realtime.api_v2 import create_v2_app
from xauusd.realtime.mock_receipt import MockReceiptConsumer, envelope_from_latest
from xauusd.realtime.storage import Journal
from xauusd.research.discovery import inventory
from xauusd.smallcap import ladder_smoke
from xauusd.smallcap.kelayakan import CAPITAL_LADDER

# Helper writer/API v2 dari Fase 05A dipakai ulang.
from synthetic_watermark import SyntheticWatermark
from test_phase_05a_latency_v2 import BUY, entry_quote, make_v2, warm_input
from test_phase_05a_writer_integration import SECOND, US, ControlledClock, latest

R3_CELLS = ("R3-100", "R3-250", "R3-500", "R3-1000", "R3-2000")


def _paket_c():
    path = os.environ.get("PAKET_C_JSON")
    if not path:
        pytest.skip("PAKET_C_JSON tidak diisi (laporan Paket C dibuat terpisah)")
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    assert report["label"] == "SYNTHETIC" and report["historical_execution"] == "BLOCKED"
    return report


@pytest.fixture
def mock_writer(tmp_path, monkeypatch):
    """Seperti fixture ``writer`` Fase 05A, tetapi provider tetap ``MOCK_V1`` dari adapter mock.

    Fixture 05A sengaja mengganti provider menjadi ``TEST_FIXTURE``; G hanya menerima ``MOCK_V1``.
    """
    tf, scenario, _ = BUY
    instrument = WatermarkedMockAdapter(scenario, int(tf[1:])).connect()
    as_mock = lambda event: replace(event, provider=instrument.provider)  # noqa: E731
    prefix, strict = warm_input(BUY)
    prefix = tuple(as_mock(e) for e in prefix)
    path = tmp_path / "mock.db"
    watermark = SyntheticWatermark(path.with_suffix(".anchor"))
    watermark.provision()
    sim = ControlledClock(prefix[0].received_at, watermark)
    with Journal(path, make_v2(instrument), writer_timing=sim.timing) as journal:
        for event in prefix:
            sim.set(event.received_at)
            journal.append(event)
    close = strict.timestamp
    sim = ControlledClock(sim.origin, SyntheticWatermark(path.with_suffix(".anchor")))
    sim.set(close)
    monkeypatch.setattr(storage, "monotonic_ns", lambda: sim.ns)
    with Journal(path, make_v2(instrument), writer_timing=sim.timing) as journal:
        client = TestClient(create_v2_app(path, clock=lambda: sim.read().wall, writer_timing=sim.timing))
        assert journal.append(event_for(instrument, "HEARTBEAT", close))
        yield journal, client, sim, close, as_mock


def test_g_receives_real_mock_api_v2_row_once_and_never_orders(mock_writer):
    journal, client, sim, close, as_mock = mock_writer
    sim.set(close + SECOND)
    assert journal.append(as_mock(entry_quote(BUY, close, 1)))
    row = latest(client)
    assert row["current_eligibility"] == "ELIGIBLE" and row["source"]["provider"] == "MOCK_V1"
    observed = sim.read().wall
    payload = envelope_from_latest(row, observed_at=observed)
    # FJ-INT-01: fixture 05A memakai provider TEST_FIXTURE; baris ELIGIBLE seperti itu ditolak G.
    with pytest.raises(ValueError, match="not eligible for receipt"):
        envelope_from_latest({**row, "source": {**row["source"], "provider": "TEST_FIXTURE"}}, observed_at=observed)
    assert payload["config_hash"] == row["config_hash"] and payload["generation"] == row["generation"]

    consumer = MockReceiptConsumer(config_hash=row["config_hash"], generation=row["generation"])
    results = [consumer.consume(payload, at=observed),
               consumer.consume(payload, at=observed + US)]
    assert [r["receipt"] for r in results] == ["RECEIVED_MOCK", "DUPLICATE"]
    late = MockReceiptConsumer(config_hash=row["config_hash"], generation=row["generation"])
    results.append(late.consume(payload, at=datetime.fromisoformat(payload["expires_at"])))
    assert results[-1]["receipt"] == "EXPIRED"
    other = MockReceiptConsumer(config_hash=row["config_hash"], generation=row["generation"] + 1)
    results.append(other.consume(payload, at=observed))
    assert results[-1]["receipt"] == "IDENTITY_MISMATCH"
    assert all(r["order_created"] is False for r in results)

    # Sesudah jendela habis, baris API yang sama EXPIRED dan G menolak membuat amplop.
    sim.set(close + 5 * SECOND)
    expired_row = latest(client)
    assert expired_row["current_eligibility"] == "EXPIRED"
    with pytest.raises(ValueError):
        envelope_from_latest(expired_row, observed_at=sim.read().wall)


def test_i_ladder_matches_r3_cells_and_is_deterministic():
    assert tuple(f"R3-{c}" for c in CAPITAL_LADDER) == R3_CELLS
    first, second = ladder_smoke.report(), ladder_smoke.report()
    assert first["sha256"] == second["sha256"]
    assert first["historical_execution"] == "BLOCKED" and first["qualified"] is False
    assert first["capital_selection"] is None
    assert [c["capital_usd"] for c in first["cases"] if c["profile"] == "standard"] == list(CAPITAL_LADDER)
    assert [c["capital_usd"] for c in first["cases"] if c["profile"] == "micro"] == [CAPITAL_LADDER[0]]


def test_f_inventory_matches_paket_c_candidates_seen_by_j():
    report = _paket_c()
    planned = sorted(cid for f in inventory()["families"] for cid in f["candidate_ids"])
    assert sorted(report["evidence"]["R2"]["parameter_space"]["candidate_ids"]) == planned
    assert inventory()["qualification"] == "NO QUALIFIED STRATEGY"


def test_r3_cells_in_paket_c_follow_i_ladder_and_stay_blocked():
    report = _paket_c()
    ids = [c["id"] for c in report["cells"]]
    assert [i for i in ids if i.startswith("R3-")] == sorted(R3_CELLS, key=lambda i: int(i[3:]))
    assert all(c["status"] == "BLOCKED" for c in report["cells"])
    assert set(report["evidence"]["R3-100"]) >= {"standard", "micro"}
