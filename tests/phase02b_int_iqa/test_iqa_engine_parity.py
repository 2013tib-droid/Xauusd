"""IQA: kompatibilitas engine Python ↔ JavaScript pada keluaran jembatan engine_csv().

Dataset sintetis kontinu (24/7, ditandai synthetic) dipublikasikan ke karantina,
diekspor sebagai CSV M15, lalu dijalankan di engine Python dan port JS yang
disetujui. Tidak ada klaim profitabilitas: yang dibandingkan hanya kesamaan.
"""
import json
import math
import shutil
import subprocess
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from _iqa_common import SHA, START, make_receipt
from _reference import m1_csv, random_m1

from tools.phase02b_int.engine import engine_csv
from tools.phase02b_int.publication import publish
from xauusd.data import load_csv
from xauusd.engine import Backtest, Config
from xauusd.strategies import REGISTRY

MIN = timedelta(minutes=1)
DAYS = 45
HERE = Path(__file__).resolve().parent


@pytest.fixture(scope="module")
def published(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("parity")
    path = tmp / "m1.csv"
    path.write_text(m1_csv(random_m1(11, START, DAYS * 1440, gap_prob=0)))
    out = publish(tmp / "pub", [(path, make_receipt(path, "paired-m1-csv"))],
                  START, START + DAYS * 1440 * MIN, SHA)
    csv15 = tmp / "m15.csv"
    csv15.write_text(engine_csv(out, synthetic_fixture=True))
    csv1 = tmp / "m1_engine.csv"
    csv1.write_text(engine_csv(out, timeframe=1, synthetic_fixture=True))
    return out, csv15, csv1


def test_bridge_values_equal_published_bars(published):
    out, csv15, csv1 = published
    bars = [json.loads(line) for line in (out / "M15.jsonl").read_text().splitlines()]
    df = load_csv(csv15, source_tz="UTC")
    assert len(df) == len(bars) == DAYS * 96
    for (stamp, row), bar in zip(df.iterrows(), bars):
        assert stamp.isoformat() == bar["bar_start_utc"]  # label = open bar, UTC
        for k in ("open", "high", "low", "close"):
            assert Decimal(repr(float(row[k]))) == Decimal(bar[f"bid_{k}"])
    m1 = load_csv(csv1, source_tz="UTC")
    rebuilt = m1.resample("15min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"})
    assert (rebuilt[["open", "high", "low", "close"]].values == df[["open", "high", "low", "close"]].values).all()


def test_bridge_refuses_quarantined_real_and_unaligned(published, tmp_path):
    out, _, _ = published
    with pytest.raises(ValueError, match="qualified publication or explicit synthetic"):
        engine_csv(out)
    with pytest.raises(ValueError):
        engine_csv(out, timeframe=5, synthetic_fixture=True)


@pytest.mark.skipif(shutil.which("node") is None, reason="node tidak tersedia")
def test_python_js_engine_parity_on_bridge_output(published):
    _, csv15, _ = published
    js = json.loads(subprocess.run(["node", str(HERE / "js_backtest.mjs"), str(csv15)],
                                   check=True, capture_output=True, text=True).stdout)
    df = load_csv(csv15, source_tz="UTC")
    assert js["bars"] == len(df)
    assert js["ts"] == [t.isoformat() for t in df.index]
    for i, k in enumerate(("open", "high", "low", "close")):
        assert js["ohlc"][i] == df[k].tolist()
    total = 0
    configs = {"default": {}, "min_lot": {"undersized_policy": "min", "partial_at_r": None}}
    for name, cls, cfg in ((f"{c}/{n}", k, o) for c, o in configs.items() for n, k in REGISTRY.items()):
        bt = Backtest(df, cls(), Config(**cfg)).run()
        py = [{"entry_time": t.entry_time.isoformat(), "exit_time": t.exit_time.isoformat(),
               "side": t.side, "entry": t.entry, "exit": t.exit, "pnl": t.pnl, "lot": t.lot}
              for t in bt.trades]
        theirs = js["cases"][name]
        assert len(py) == len(theirs), name
        for a, b in zip(py, theirs):
            for key in ("entry_time", "exit_time", "side"):
                assert a[key] == b[key], (name, key)
            for key in ("entry", "exit", "pnl", "lot"):
                assert math.isclose(a[key], b[key], rel_tol=0, abs_tol=1e-6), (name, key)
        total += len(py)
    assert total >= 20  # perbandingan tidak boleh hampa
