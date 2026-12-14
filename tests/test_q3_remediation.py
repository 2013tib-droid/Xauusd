"""Engineering probes for C10 (synthetic only)."""

import csv
from dataclasses import replace
from datetime import timedelta

import numpy as np
import pytest

from test_forward import _acuan, _patuh
from test_phase04_bridge import QUOTES, T0, _account, _convert
from test_q3_independent import SPEC, execute, opportunity
from xauusd import forward
from xauusd.phase04.bridge import units_from_account
from xauusd.phase04.skipmap import SkipMap
from xauusd.phase04.synthetic import PROPOSAL_MAP
from xauusd.smallcap.kelayakan import evaluate_profile
from xauusd.smallcap.units import load_csv, units_digest, write_csv


@pytest.mark.parametrize("change", ["direction", "duplicate signal", "duplicate rejection", "duplicate trade"])
def test_bridge_rejects_inconsistent_identity(change):
    account = _account(rejected=("NEWS_BLACKOUT",))
    if change == "direction":
        account.trades[0]["direction"] = "SHORT"
    elif change == "duplicate signal":
        account.signals[1] = account.signals[0]
    elif change == "duplicate rejection":
        account.events.append(account.events[-1].copy())
    else:
        account.trades.append(account.trades[0].copy())
    with pytest.raises(ValueError):
        _convert(account)


def test_bridge_fold_binding_and_round_trip(tmp_path):
    account = _account(rejected=("SUPERSEDED",))
    opts = dict(segment=2, fold=1, rollover_hour_utc=22, triple_weekday=2)
    skip_map = SkipMap.load(PROPOSAL_MAP)
    with pytest.raises(ValueError, match="batas fold"):
        units_from_account(account, QUOTES, skip_map, **opts, fold_window=(T0, T0 + timedelta(hours=1)))
    units, ledger = units_from_account(account, QUOTES, skip_map, **opts,
                                      fold_window=(T0 - timedelta(hours=1), T0 + timedelta(hours=2)))
    assert ledger.sources[0]["signal_timestamp"] == units[0].source_id
    assert ledger.sources[0]["trade_id"] == 1
    assert ledger.sources[1]["reason"] == "SUPERSEDED"
    assert ledger.sources[1]["fold_window"] == ledger.sources[0]["fold_window"]
    path = tmp_path / "units.csv"
    write_csv(units, path)
    assert units_digest(load_csv(path)) == units_digest(units)


def test_forged_development_reference_and_direct_api_are_blocked(tmp_path, monkeypatch):
    path = _acuan(tmp_path / "summary.json", data={"qualified": True, "reviewer_independent": True,
                                                  "sha256": "a" * 64})
    with pytest.raises(forward.JurnalError, match="BLOCKED"):
        forward.baca_acuan(path, "trend")
    monkeypatch.setattr(forward, "qualification_gate", lambda _: None)
    with pytest.raises(forward.JurnalError, match="provenance independen"):
        forward.evaluasi([], strategi="trend", tahap="demo",
                         acuan=forward._read_summary(path, "trend"), equity_awal=1000)


def _fills(tmp_path, *, duplicate=False, overlap=False, partial=False):
    path = tmp_path / "fills.csv"
    rows = _patuh(2)
    rows[0].update(trade_id="a", exit_time_wib=f"{rows[1]['tanggal']}T14:00:00",
                   exit_fill=1989, financing_usd=1, commission_usd=1,
                   planned_execution_cost_usd=1, planned_financing_usd=1)
    rows[1].update(trade_id="a" if duplicate else "b", exit_time_wib=f"{rows[1]['tanggal']}T16:00:00",
                   exit_fill=2003, financing_usd=0, commission_usd=0,
                   planned_execution_cost_usd=0, planned_financing_usd=0)
    if overlap:
        rows[0]["exit_time_wib"] = f"{rows[1]['tanggal']}T15:30:00"
    if partial:
        rows[0]["exit_fill"] = ""
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=(*forward.COLUMNS, *forward.FILL_COLUMNS))
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_fill_accounting_ignores_claimed_risk_and_r(tmp_path):
    trades = forward.baca_jurnal(_fills(tmp_path))
    forward.audit(trades, tahap="demo", equity_awal=910)
    result = forward.metrik(trades)
    # Net -13 and +3, with independent planned risk of 11 and 9.
    assert result["pnl_usd"] == -10
    assert result["total_r"] == pytest.approx(-13 / 11 + 3 / 9)
    assert any("risiko dihitung 11.00" in p for p in trades[0].pelanggaran)
    assert any("equity (8.97)" in p for p in trades[1].pelanggaran)
    old = [list(t.pelanggaran) for t in trades]
    forward.audit(trades, tahap="demo", equity_awal=910)
    assert [t.pelanggaran for t in trades] == old


@pytest.mark.parametrize("arg", ["duplicate", "overlap", "partial"])
def test_incomplete_or_conflicting_fill_evidence_is_rejected(tmp_path, arg):
    with pytest.raises(forward.JurnalError):
        forward.baca_jurnal(_fills(tmp_path, **{arg: True}))


@pytest.mark.parametrize("center, below, at", [(0.02, 0, 0.010), (0.022, 0.010, 0.011)])
def test_sizing_at_and_both_sides_of_step(center, below, at):
    row = opportunity(2, 1, entry_spread=0, exit_spread=0, adverse_spread=0, favorable_spread=0)
    spec = replace(SPEC, commission_per_lot_side=0, slippage=0)
    for rate, expected in [(np.nextafter(center, 0), below),
                           (center, at), (np.nextafter(center, np.inf), at)]:
        result = execute([row], rate, spec=spec)
        assert result["lots"][0, 0] == expected


def test_carry_allowance_and_realized_overrun():
    row = opportunity(2, -1.95, exit_reason="STOP", nights=1, carry_nights=1)
    spec = replace(SPEC, financing_per_lot_night=10)
    planned = execute([row], 0.05, spec=spec)
    overrun = execute([replace(row, nights=4)], 0.05, spec=spec)
    assert planned["lots"][0, 0] == overrun["lots"][0, 0] == 0.021
    assert planned["loss_pct"][0, 0] == pytest.approx(4.935)
    assert overrun["loss_pct"][0, 0] > 5
    assert not planned["censored"][0] and overrun["censored"][0]


def test_feasibility_refuses_unknown_carry_and_includes_known_debit():
    raw = dict(contract_size=100, min_lot=0.01, lot_step=0.001, financing_per_lot_night=10)
    zero = evaluate_profile("fixture", raw, 100, [2], 0, nights=0)
    carry = evaluate_profile("fixture", raw, 100, [2], 0, nights=1)
    assert zero["rows"][2]["min_lot_fits"]
    assert not carry["rows"][2]["min_lot_fits"]
    unknown = evaluate_profile("fixture", {**raw, "financing_per_lot_night": None}, 100, [2], 0, nights=1)
    assert unknown["status"] == "TIDAK DAPAT DIHITUNG"
