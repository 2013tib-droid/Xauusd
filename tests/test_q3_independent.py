"""Independent Q3 reference and negative controls, all synthetic."""
from dataclasses import replace
from decimal import Decimal, ROUND_FLOOR
from pathlib import Path
from random import Random

import numpy as np
import pytest

from test_forward import _acuan, _patuh, _tulis
from test_phase04_bridge import _account, _convert
from xauusd import forward
from xauusd.smallcap import simulate as simulator
from xauusd.smallcap.bootstrap import block_indices, probability
from xauusd.smallcap.spec import BrokerSpec, Stress
from xauusd.smallcap.units import Unit, to_arrays, validate_stream


def d(value):
    return Decimal(str(value))


SPEC = BrokerSpec(100, 0.01, 0.001, 1, 1000, 20, 5, 0.05)


def opportunity(distance, move, **changes):
    row = Unit(segment=0, opened="2026-01-05T00:00:00+00:00",
               closed="2026-01-05T00:15:00+00:00", side=1,
               entry_mid=2000, entry_spread=0.1, stop=2000 - distance,
               exit_mid=2000 + move, exit_spread=0.1, exit_reason="TIME",
               adverse_mid=min(2000, 2000 + move), adverse_spread=0.1,
               favorable_mid=max(2000, 2000 + move), favorable_spread=0.1)
    return replace(row, **changes)


def execute(rows, rate, policy="fixed", equity=100, spec=SPEC, impl=simulator.simulate):
    for row in rows:
        row.validate()
    return impl(to_arrays(rows), np.arange(len(rows))[None, :], spec, rate, policy,
                Stress(), equity)


@pytest.mark.parametrize("rate", (0.005, 0.01, 0.02, 0.03, 0.05, 0.07))
@pytest.mark.parametrize("distance", (12, 21))
def test_usd100_minimum_lot(rate, distance):
    # Stop is a bid level, so only half the spread enters planned stop loss.
    assert d(rate) * 100 < d(distance) + d("0.25")
    result = execute([opportunity(distance, 1)], rate)
    assert result["skips"]["MIN_LOT"][0] == 1
    assert result["terminal"][0] == 100


def reference(moves, rate, policy):
    equity = peak = d(100)
    drawdown = d(0)
    lots = []
    for move in map(d, moves):
        dd = (peak - equity) / peak
        multiplier = d(1)
        if policy == "adaptive":
            if dd >= d("0.20"):
                multiplier = d("0.50")
            elif dd >= d("0.10"):
                multiplier = d("0.75")
        # USD 2.25 per oz to stop, 0.1 oz per lot step.
        steps = (equity * d(rate) * multiplier / d("0.225")).to_integral_value(
            rounding=ROUND_FLOOR)
        lot = steps / 1000 if steps >= 10 else d(0)
        lots.append(float(lot))
        if lot:
            ounces = 100 * lot
            # Full round-trip cost for market marks and exit is USD 0.30/oz.
            best = equity + ounces * (max(move, 0) - d("0.30"))
            worst = equity + ounces * (min(move, 0) - d("0.30"))
            peak = max(peak, best)
            drawdown = max(drawdown, (peak - worst) / peak)
            equity += ounces * (move - d("0.30"))
    return lots, float(equity), float(drawdown)


def compare_oracle(moves, policy, impl=simulator.simulate):
    lots, equity, drawdown = reference(moves, 0.05, policy)
    result = execute([opportunity(2, move) for move in moves], 0.05, policy, impl=impl)
    assert result["lots"][0] == pytest.approx(lots, abs=1e-12)
    assert result["terminal"][0] == pytest.approx(equity, abs=1e-9)
    assert result["max_dd"][0] == pytest.approx(drawdown, abs=1e-12)


@pytest.mark.parametrize("policy", ("fixed", "adaptive"))
def test_decimal_accounting(policy):
    rng = Random(713)
    for _ in range(32):
        compare_oracle([rng.choice((-1.5, -0.5, 0.3, 2, 3)) for _ in range(18)], policy)


@pytest.mark.parametrize(("original", "mutation"), [
    ("np.floor(np.where(per_lot", "np.ceil(np.where(per_lot"),
    ("comm = spec.commission_per_lot_side * stress.commission", "comm = 0"),
    ("budget = rate * eq * mult", "budget = rate * initial_equity * mult"),
    ("np.maximum(max_dd, dd)", "dd"),
])
def test_oracle_rejects_accounting_mutants(original, mutation):
    path = Path(simulator.__file__)
    source = path.read_text()
    assert source.count(original) == 1
    namespace = dict(vars(simulator))
    exec(compile(source.replace(original, mutation), str(path), "exec"), namespace)
    moves = [3, -1.5, -1.5, -1.5, 3, 3, 2, -0.5]
    compare_oracle(moves, "adaptive")
    with pytest.raises(AssertionError):
        compare_oracle(moves, "adaptive", impl=namespace["simulate"])


@pytest.mark.parametrize("equity", [0, -1, float("nan"), float("inf")])
def test_invalid_equity(equity):
    with pytest.raises(ValueError, match="initial_equity"):
        execute([opportunity(2, 1)], 0.05, equity=equity)


def test_margin_and_equity_exhaustion():
    row = opportunity(2, 1)
    margin = execute([row], 0.05, spec=replace(SPEC, leverage=1))
    assert margin["skips"]["MARGIN"][0] == 1
    result = execute([opportunity(2, -100, exit_reason="STOP"), row], 0.05)
    assert result["terminal"][0] < 0
    assert result["ruin"][0] and result["stop_out"][0]
    assert result["skips"]["RUINED"][0] == 1


@pytest.mark.parametrize(("move", "wins", "losses", "streak"), [
    (1, 3, 0, 0), (-1, 0, 3, 3), (0.30, 0, 0, 0),
])
def test_wins_losses_and_flats(move, wins, losses, streak):
    result = execute([opportunity(2, move)] * 3, 0.05)
    assert (result["wins"][0], result["losses"][0], result["max_streak"][0]) == (
        wins, losses, streak)


def test_empty_nonfinite_and_overlap_rejected():
    row = opportunity(2, 1)
    for rows in ([], [replace(row, entry_mid=float("nan"))], [row, row]):
        with pytest.raises(ValueError):
            validate_stream(rows)


def test_bootstrap_and_identification_bounds():
    segments = np.array([0, 0, 1, 1, 1, 1, 1])
    draws = block_indices(segments, 64, block=5, seed=19)
    np.testing.assert_array_equal(draws, block_indices(segments, 64, block=5, seed=19))
    for block in (draws[:, :5], draws[:, 5:]):
        assert np.all(segments[block] == segments[block[:, :1]])
    report = probability(np.array([True, False, False, True]),
                         np.array([False, True, False, True]))
    assert (report["bound_low"], report["p"], report["bound_high"]) == (0.25, 0.5, 0.75)
    assert report["wilson95"] == pytest.approx((0.1500389892, 0.8499610108))


@pytest.mark.xfail(strict=True, reason="Q3-F1: duplicate event collapses before reconciliation")
@pytest.mark.parametrize("event_index", (0, 1))
def test_bridge_rejects_duplicate_event(event_index):
    account = _account()
    account.events.append(dict(account.events[event_index]))
    with pytest.raises(ValueError):
        _convert(account)


@pytest.mark.xfail(strict=True, reason="Q3-F1: event timestamp is ignored")
def test_bridge_reconciles_exit_event_timestamp():
    account = _account()
    account.events[1]["observed_at"] = account.events[0]["observed_at"]
    with pytest.raises(ValueError):
        _convert(account)


@pytest.mark.xfail(strict=True, reason="Q3-F2: self-declared synthetic negative control passes")
def test_unqualified_forward_reference_is_refused(tmp_path):
    journal = _tulis(tmp_path / "journal.csv", _patuh(44))
    ref_file = _acuan(tmp_path / "reference.json", data={"jendela": "HOLDOUT"})
    # Every byte is fabricated. HOLDOUT is a string in the synthetic metadata.
    try:
        ref = forward.baca_acuan(ref_file, "trend")
    except forward.JurnalError:
        return
    report = forward.evaluasi(forward.baca_jurnal(journal), strategi="trend", tahap="demo",
                              acuan=ref, equity_awal=1000)
    assert report["kode_keluar"] != 0


@pytest.mark.xfail(strict=True, reason="Q3-F3: identical journal rows counted twice")
def test_duplicate_forward_trade_is_refused(tmp_path):
    row = _patuh(1)[0]
    with pytest.raises(forward.JurnalError):
        forward.baca_jurnal(_tulis(tmp_path / "journal.csv", [row, row]))


@pytest.mark.xfail(strict=True, reason="Q3-F3: declared risk overrides calculated risk")
def test_forward_catches_underreported_risk(tmp_path):
    row = _patuh(1)[0]
    row["risiko_usd"] = 1
    trades = forward.baca_jurnal(_tulis(tmp_path / "journal.csv", [row]))
    forward.audit(trades, tahap="demo", equity_awal=100)
    assert trades[0].pelanggaran


@pytest.mark.xfail(strict=True, reason="Q3-F4: rounding epsilon promotes an unaffordable lot")
def test_adjacent_budget_below_minimum_is_skipped():
    rate = np.nextafter(0.02, 0)
    assert rate * 100 < 2
    row = opportunity(2, 1, entry_spread=0, exit_spread=0, adverse_spread=0, favorable_spread=0)
    result = execute([row], rate, spec=replace(SPEC, commission_per_lot_side=0, slippage=0))
    assert result["executed"][0] == 0


@pytest.mark.parametrize(("outcomes", "win_rate", "expectancy", "factor"), [
    ([], 0, 0, 0),
    ([1, 1], 100, 1, float("inf")),
    ([-1, -1], 0, -1, 0),
    ([0, 0], 0, 0, 0),
    ([1, 1, 1, 1, -10], 80, -1.2, 0.4),
])
def test_forward_metrics(tmp_path, outcomes, win_rate, expectancy, factor):
    rows = _patuh(len(outcomes))
    for row, outcome in zip(rows, outcomes):
        row["hasil_r"] = outcome
    trades = forward.baca_jurnal(_tulis(tmp_path / "j.csv", rows)) if rows else []
    result = forward.metrik(trades)
    assert result["win_rate_pct"] == win_rate
    assert result["expectancy_r"] == pytest.approx(expectancy)
    assert result["profit_factor"] == factor
    assert result["pnl_usd"] == pytest.approx(sum(outcomes) * 9)


def test_forward_refuses_reversed_entry_order(tmp_path):
    with pytest.raises(forward.JurnalError, match="urut"):
        forward.baca_jurnal(_tulis(tmp_path / "j.csv", _patuh(2)[::-1]))


@pytest.mark.xfail(strict=True, reason="Q3-F3: a repeated audit appends duplicate violations")
def test_forward_audit_is_repeatable(tmp_path):
    rows = _patuh(1)
    rows[0]["sl"] = 2100
    trades = forward.baca_jurnal(_tulis(tmp_path / "j.csv", rows))
    forward.audit(trades, tahap="demo", equity_awal=100)
    first = list(trades[0].pelanggaran)
    forward.audit(trades, tahap="demo", equity_awal=100)
    assert trades[0].pelanggaran == first


def test_quotes_after_exit_do_not_change_bridge_output():
    from datetime import timedelta

    from test_phase04_bridge import QUOTES
    from xauusd.research.market import Quote

    account = _account()
    later = account.trades[0]["closed"] + timedelta(minutes=1)
    before, ledger_before = _convert(account)
    after, ledger_after = _convert(account, quotes=(*QUOTES, Quote(later, 90, 200)))
    assert before == after
    assert ledger_before.as_dict() == ledger_after.as_dict()


@pytest.mark.xfail(strict=True, reason="Q3-F5: known financing omitted from stop risk")
def test_known_financing_stays_inside_all_in_budget():
    row = opportunity(2, -1.95, exit_reason="STOP", nights=1)
    result = execute([row], 0.05, spec=replace(SPEC, financing_per_lot_night=10))
    assert result["loss_pct"][0, 0] <= 5


def test_duplicate_detection_negative_control():
    from xauusd.smallcap import units

    path = Path(units.__file__)
    original = "if prev_close is not None and opened < prev_close:"
    source = path.read_text()
    assert source.count(original) == 1
    namespace = dict(vars(units))
    exec(compile(source.replace(original, "if False:"), str(path), "exec"), namespace)
    rows = [opportunity(2, 1)] * 2
    with pytest.raises(ValueError, match="tumpang-tindih"):
        units.validate_stream(rows)
    namespace["validate_stream"](rows)
