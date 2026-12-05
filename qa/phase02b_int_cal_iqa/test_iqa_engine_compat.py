"""IQA-ENG: approved Python and JavaScript engines driven through the actual INT-CAL handoff.

Every replay here runs BOTH engines on the exact handoff CSV bytes and requires the
complete outputs (timestamps, balance and equity at every bar, every trade field and
every fill) to agree. Scripted scenarios require exact equality; approved-strategy
scenarios use the 1e-6 tolerance of the repository's baseline parity suite.
"""
import gzip
import json
import os
import random
import subprocess
import sys
from datetime import timedelta

import pytest

from iqa_support import (BASE_CFG, M, ROOT, Cal, both, build, h, handoff, ms, open_minutes,
                         schedule, t, write_publication)

FLAT = 2000.0


def level_prices(levels, default=FLAT, shapes=None):
    """levels: list of (from_minute_inclusive, level). shapes: {minute: (o,h,l,c)}."""
    shapes = shapes or {}

    def f(at):
        if at in shapes:
            return shapes[at]
        lv = default
        for frm, value in levels:
            if at >= frm:
                lv = value
        return (lv, lv + 0.5, lv - 0.5, lv)
    return f


def bar_index(ho, at):
    return [c.start for c in ho.candles].index(at)


# --------------------------------------------------- continuity, no liquidation
@pytest.mark.parametrize("side,sl,tp", [(1, 1990.0, 2030.0), (-1, 2010.0, 1970.0)])
@pytest.mark.parametrize("frame", [5, 15])
def test_position_carried_across_three_closures_without_liquidation(tmp_path, side, sl, tp, frame):
    t0 = t("2024-01-09 07:00")  # Tue 14:00 WIB
    spans = schedule(t0, [(60, "open", "session"), (60, "closed", "early_close"),
                          (60, "open", "session"), (1260, "closed", "scheduled"),
                          (60, "open", "session"), (1380, "closed", "holiday"),
                          (60, "open", "session")])
    _, _, ho = build(tmp_path, spans, frame=frame)
    cfg = {**BASE_CFG, "timeframe_minutes": frame, "spread": 0.25}
    r = both(ho.csv_bytes, tmp_path, signals=[[0, side, sl, tp]], config=cfg)
    n = len(ho.candles)
    assert len(r["timestamps"]) == n == 240 // frame
    (tr,) = r["trades"]
    assert tr["side"] == side and tr["entry_time"] == ms(ho.candles[1].start)
    assert tr["exit_reason"] == "end_of_data" and tr["exit_time"] == ms(ho.candles[-1].start)
    assert len(tr["fills"]) == 1 and tr["bars_held"] == n - 2
    assert r["balance"][:-1] == [10000.0] * (n - 1)


# --------------------------------------------------------- reopening gaps
GAP_T0 = t("2024-01-09 07:00")
GAP_SPANS = schedule(GAP_T0, [(60, "open", "session"), (1380, "closed", "scheduled"),
                              (60, "open", "session")])
REOPEN = GAP_SPANS[2][0]


@pytest.mark.parametrize("name,side,sl,tp,reopen_level,low_dip,reason,price", [
    ("long_adverse_gap_through_sl", 1, 1990.0, 2030.0, 1980.0, None, "sl", 1980.0),
    ("long_favorable_gap_through_tp", 1, 1990.0, 2030.0, 2050.0, None, "tp", 2030.0),
    ("short_adverse_gap_through_sl", -1, 2010.0, 1970.0, 2025.0, None, "sl", 2025.25),
    ("short_favorable_gap_through_tp", -1, 2010.0, 1970.0, 1950.0, None, "tp", 1970.0),
    ("long_intrabar_sl_after_flat_reopen", 1, 1990.0, 2030.0, 2000.0, 1985.0, "sl", 1990.0),
    ("long_gap_inside_band_no_exit", 1, 1990.0, 2030.0, 1995.0, None, "end_of_data", 1995.0),
])
@pytest.mark.parametrize("frame", [5, 15])
def test_reopening_gap_fills(tmp_path, name, side, sl, tp, reopen_level, low_dip, reason, price, frame):
    shapes = {}
    if low_dip is not None:
        shapes[REOPEN + 2 * M] = (reopen_level, reopen_level + 0.5, low_dip, reopen_level)
    prices = level_prices([(REOPEN, reopen_level)], shapes=shapes)
    _, _, ho = build(tmp_path, GAP_SPANS, prices=prices, frame=frame)
    last_pre = bar_index(ho, REOPEN) - 1
    cfg = {**BASE_CFG, "timeframe_minutes": frame, "spread": 0.25}
    r = both(ho.csv_bytes, tmp_path, signals=[[last_pre - 1, side, sl, tp]], config=cfg)
    (tr,) = r["trades"]
    assert tr["entry_time"] == ms(ho.candles[last_pre].start)  # entered before the closure
    assert tr["exit_reason"] == reason, name
    assert tr["exit"] == pytest.approx(price, abs=1e-9)
    if reason != "end_of_data":
        assert tr["exit_time"] == ms(REOPEN)  # first reopening bar, not a synthetic bar
        # Balance untouched through the closure, settled on the reopening bar.
        i = bar_index(ho, REOPEN)
        assert r["balance"][i - 1] == 10000.0 and r["balance"][i] != 10000.0


# --------------------------------------------------------- risk-state gates
def loss_then_signal_case(tmp_path, t0, pattern, cfg, frame=15):
    spans = schedule(t0, pattern)
    dip = t0 + 2 * frame * M + 3 * M  # inside bar 2
    prices = level_prices([], shapes={dip: (FLAT, FLAT + 0.5, 1990.0, FLAT)})
    _, _, ho = build(tmp_path, spans, prices=prices, frame=frame)
    reopen = spans[2][0]
    last_pre = bar_index(ho, reopen) - 1
    signals = [[0, 1, 1995.0, 2015.0], [last_pre, 1, 1995.0, 2015.0]]
    return ho, both(ho.csv_bytes, tmp_path, signals=signals, config={**BASE_CFG, **cfg}), reopen


SAME_DAY = [(60, "open", "session"), (60, "closed", "early_close"), (120, "open", "session")]
OVERNIGHT = [(60, "open", "session"), (1380, "closed", "scheduled"), (120, "open", "session")]


def test_daily_gate_persists_across_same_day_closure(tmp_path):
    ho, r, reopen = loss_then_signal_case(tmp_path, t("2024-01-09 07:00"), SAME_DAY,
                                          {"daily_loss_limit_r": 1.0})
    (loss,) = r["trades"]
    assert loss["exit_reason"] == "sl" and loss["r"] == pytest.approx(-1.0)
    # control: without the gate the post-reopen signal is taken at the reopening bar
    _, ctrl, _ = loss_then_signal_case(tmp_path / "c", t("2024-01-09 07:00"), SAME_DAY,
                                       {"daily_loss_limit_r": None})
    assert [x["entry_time"] for x in ctrl["trades"]][1] == ms(reopen)


def test_daily_gate_resets_on_next_wib_day_after_overnight_closure(tmp_path):
    ho, r, reopen = loss_then_signal_case(tmp_path, t("2024-01-09 07:00"), OVERNIGHT,
                                          {"daily_loss_limit_r": 1.0})
    assert [x["entry_time"] for x in r["trades"]] == [ms(ho.candles[1].start), ms(reopen)]


def test_weekly_gate_persists_within_iso_week_and_resets_next_week(tmp_path):
    _, same_week, _ = loss_then_signal_case(tmp_path / "a", t("2024-01-09 07:00"), OVERNIGHT,
                                            {"weekly_loss_limit_r": 1.0})
    assert len(same_week["trades"]) == 1
    weekend = [(60, "open", "session"), (3 * 1440 - 60, "closed", "weekend"), (120, "open", "session")]
    ho, next_week, reopen = loss_then_signal_case(tmp_path / "b", t("2024-01-12 07:00"), weekend,
                                                  {"weekly_loss_limit_r": 1.0})
    assert [x["entry_time"] for x in next_week["trades"]][1] == ms(reopen)


# --------------------------------------------- pending-exit state continuity
@pytest.mark.parametrize("frame", [5, 15])
def test_pending_time_stop_set_before_closure_executes_at_reopen_open(tmp_path, frame):
    prices = level_prices([(REOPEN, 2003.0)])
    _, _, ho = build(tmp_path, GAP_SPANS, prices=prices, frame=frame)
    last_pre = bar_index(ho, REOPEN) - 1
    cfg = {**BASE_CFG, "timeframe_minutes": frame, "time_stop_bars": 2}
    r = both(ho.csv_bytes, tmp_path, signals=[[last_pre - 2, 1, 1990.0, 2030.0]], config=cfg)
    (tr,) = r["trades"]
    assert tr["exit_reason"] == "time_stop" and tr["exit_time"] == ms(REOPEN)
    assert tr["exit"] == 2003.0 and tr["bars_held"] == 2


def test_breakeven_amendment_carried_across_closure(tmp_path):
    shapes = {GAP_T0 + 47 * M: (FLAT, 2011.0, FLAT - 0.5, 2006.0)}
    prices = level_prices([(GAP_T0 + 48 * M, 2006.0), (REOPEN, 1999.0)], shapes=shapes)
    _, _, ho = build(tmp_path, GAP_SPANS, prices=prices)
    cfg = {**BASE_CFG, "breakeven_at_r": 1.0}
    r = both(ho.csv_bytes, tmp_path, signals=[[1, 1, 1990.0, 2030.0]], config=cfg)
    (tr,) = r["trades"]
    assert tr["exit_reason"] == "be_stop" and tr["exit_time"] == ms(REOPEN)
    assert tr["exit"] == 1999.0  # gap through the amended stop fills at the reopening bid


# ------------------------------------------------------- prefix invariance
def scripted(ho, seed):
    rng = random.Random(seed)
    sig = []
    for i in range(2, len(ho.candles) - 1, 5):
        close = float(ho.candles[i].ohlc[3])
        side = rng.choice((1, -1))
        risk = rng.uniform(1.5, 4.0)
        sig.append([i, side, round(close - side * risk, 2), round(close + side * 2.2 * risk, 2)])
    return sig


def multi_session_spans():
    t0 = t("2024-01-08 07:00")  # Monday
    return schedule(t0, [(240, "open", "session"), (60, "closed", "early_close"),
                         (180, "open", "session"), (1020, "closed", "scheduled"),
                         (240, "open", "session"), (1200, "closed", "holiday"),
                         (240, "open", "session")])


def wave_prices(seed):
    rng = random.Random(seed)
    spans = multi_session_spans()
    mins = open_minutes(spans)
    out, lv, prev = {}, FLAT, None
    for m in mins:
        if prev is not None and m - prev > M:
            lv += rng.gauss(0, 6)  # reopening gap
        o = round(lv, 2)
        c = round(o + rng.gauss(0, 0.6), 2)
        out[m] = (o, round(max(o, c) + abs(rng.gauss(0, 0.4)), 2),
                  round(min(o, c) - abs(rng.gauss(0, 0.4)), 2), c)
        lv, prev = c, m
    return spans, out


@pytest.mark.parametrize("seed", [11, 12, 13])
def test_prefix_invariance_of_decisions_and_fills(tmp_path, seed):
    spans, p = wave_prices(seed)
    _, _, full = build(tmp_path / "full", spans, prices=lambda m: p[m])
    sig = scripted(full, seed)
    cfg = {**BASE_CFG, "spread": 0.25, "time_stop_bars": 6, "daily_loss_limit_r": 2.0,
           "breakeven_at_r": 1.0}
    ref = both(full.csv_bytes, tmp_path, signals=sig, config=cfg)
    assert sum(tr["exit_reason"] == "end_of_data" for tr in ref["trades"]) <= 1
    assert len(ref["trades"]) >= 5
    cut_points = [spans[1][0] + 15 * M, spans[2][0] + 30 * M, spans[4][0] + 45 * M,
                  spans[6][0] + 15 * M, spans[6][0] + 120 * M]
    for k, cut in enumerate(cut_points):
        _, _, part = build(tmp_path / f"cut{k}", spans, prices=lambda m: p[m], as_of=cut)
        assert part.candles == full.candles[:len(part.candles)]
        got = both(part.csv_bytes, tmp_path, signals=sig, config=cfg)
        n = len(part.candles)
        assert got["balance"][:-1] == ref["balance"][:n - 1]
        assert got["equity"][:-1] == ref["equity"][:n - 1]
        last = ms(part.candles[-1].start)
        done = [tr for tr in got["trades"] if tr["exit_reason"] != "end_of_data"]
        assert done == [tr for tr in ref["trades"] if tr["exit_time"] <= last
                        and tr["exit_reason"] != "end_of_data"][:len(done)]
        assert len(done) == sum(tr["exit_time"] <= last for tr in ref["trades"]
                                if tr["exit_reason"] != "end_of_data")
        assert all(tr["exit_time"] == last for tr in got["trades"] if tr["exit_reason"] == "end_of_data")


# ------------------------------------------------------------- determinism
def test_determinism_api_cli_and_engines(tmp_path):
    spans, p = wave_prices(21)
    pub, cal, a = build(tmp_path / "a", spans, prices=lambda m: p[m])
    _, _, b = build(tmp_path / "b", spans, prices=lambda m: p[m])
    assert a.csv_bytes == b.csv_bytes and a.audit_sha256 == b.audit_sha256
    ev, src = tmp_path / "cal.json", tmp_path / "cal.src"
    ev.write_bytes(cal.payload())
    src.write_bytes(cal.source)
    outs = [subprocess.run([sys.executable, "-m", "tools.phase02b_int_cal", str(pub), str(ev), str(src),
                            "--dataset-version", pub.name, "--calendar-sha256", h(cal.payload())],
                           cwd=ROOT, capture_output=True, check=True).stdout for _ in range(2)]
    assert outs[0] == outs[1]
    env = json.loads(outs[0])
    assert env["csv"].encode() == a.csv_bytes and env["audit_sha256"] == a.audit_sha256
    sig = scripted(a, 21)
    runs = [both(a.csv_bytes, tmp_path, signals=sig, config=BASE_CFG) for _ in range(2)]
    assert runs[0] == runs[1]


# ------------------------------- approved strategies: calendar-aware parity
def gold_like_spans(weeks=6):
    """Sun 23:00 -> Fri 22:00 UTC with a daily 22:00-23:00 break, one early close and
    one full-day holiday. Built minute-by-minute, then compressed to spans."""
    t0 = t("2024-01-07 23:00")
    end = t0 + timedelta(days=7 * weeks) - timedelta(hours=1)
    early = (t("2024-01-15 18:00"), t("2024-01-15 23:00"))
    holiday = (t("2024-01-30 22:00"), t("2024-01-31 23:00"))

    def label(m):
        if early[0] <= m < early[1]:
            return ("closed", "early_close")
        if holiday[0] <= m < holiday[1]:
            return ("closed", "holiday")
        wd = m.weekday()
        if (wd == 4 and m.hour >= 22) or wd == 5 or (wd == 6 and m.hour < 23):
            return ("closed", "weekend")
        if m.hour == 22:
            return ("closed", "scheduled")
        return ("open", "session")

    spans, cur, kind = [], t0, label(t0)
    m = t0
    while m < end:
        nxt = label(m)
        if nxt != kind:
            spans.append((cur, m, *kind))
            cur, kind = m, nxt
        m += M
    spans.append((cur, end, *kind))
    return spans


def gold_like_prices(spans, seed):
    rng = random.Random(seed)
    out, lv, prev = {}, 2030.0, None
    drift = 0.0
    for m in open_minutes(spans):
        if prev is not None and m - prev > M:
            lv += rng.gauss(0, 4 if m - prev > timedelta(hours=2) else 1)
        if m.minute == 0 and m.hour % 6 == 0:
            drift = rng.gauss(0, 0.03)
        o = round(lv, 2)
        c = round(o + drift + rng.gauss(0, 0.45), 2)
        out[m] = (o, round(max(o, c) + abs(rng.gauss(0, 0.3)), 2),
                  round(min(o, c) - abs(rng.gauss(0, 0.3)), 2), c)
        lv, prev = c, m
    return out


CONFIGS = {
    "default": {},
    "min_lot_no_partial": {"undersized_policy": "min", "partial_at_r": None, "risk_pct": 0.5,
                           "spread": 0.4},
    "big_account_no_trail": {"initial_equity": 50000.0, "risk_pct": 2.0, "trail_at_r": None,
                             "commission_per_lot": 0.0, "sessions": ("london", "ny"),
                             "time_stop_bars": 24},
    # Holds until SL/TP so that approved-strategy positions are carried across closures.
    "hold_to_target": {"undersized_policy": "min", "time_stop_bars": None, "trail_at_r": None,
                       "breakeven_at_r": None, "partial_at_r": None},
}


def _blackouts():
    """Synthetic UTC blackout windows (§7 shape): daily 13:30 release 15/15, a 30/60
    window on Wednesdays 19:00, and the first hour after each weekend reopening."""
    out, day = [], t("2024-01-07 00:00")
    while day < t("2024-02-17 00:00"):
        if day.weekday() < 5:
            out.append((day.strftime("%Y-%m-%d") + " 13:30", 15, 15))
        if day.weekday() == 2:
            out.append((day.strftime("%Y-%m-%d") + " 19:00", 30, 60))
        if day.weekday() == 6:
            out.append((day.strftime("%Y-%m-%d") + " 23:00", 0, 60))
        day += timedelta(days=1)
    return tuple(out)


CONFIGS["news_blackout"] = {"undersized_policy": "min", "news_blackout": _blackouts()}


@pytest.fixture(scope="module", params=[2024, 77])
def gold_like_handoffs(tmp_path_factory, request):
    tmp = tmp_path_factory.mktemp(f"gold{request.param}")
    spans = gold_like_spans()
    p = gold_like_prices(spans, request.param)
    out = {}
    for frame in (5, 15):
        out[frame] = build(tmp / f"f{frame}", spans, prices=lambda m: p[m], frame=frame)[2]
    return tmp, spans, out


TRADE_COUNTS = {}


@pytest.mark.parametrize("frame", [15, 5])
@pytest.mark.parametrize("cfg_name", list(CONFIGS))
@pytest.mark.parametrize("strategy", ["breakout", "trend", "smc"])
def test_approved_strategies_cross_engine_parity_on_calendar_stream(gold_like_handoffs, frame,
                                                                    cfg_name, strategy):
    tmp, spans, hos = gold_like_handoffs
    ho = hos[frame]
    assert len(ho.audit["closures"]) >= 25
    cfg = {**CONFIGS[cfg_name], "timeframe_minutes": frame}
    r = both(ho.csv_bytes, tmp, strategy=strategy, config=cfg, tol=1e-6)
    closures = [(ms(c["start"]), ms(c["end"])) for c in ho.audit["closures"]]
    spanning = sum(any(tr["entry_time"] < a and tr["exit_time"] >= b for a, b in closures)
                   for tr in r["trades"])
    seed = os.path.basename(str(tmp)).rstrip("0123456789") or str(tmp)
    TRADE_COUNTS[f"{os.path.basename(str(tmp))}/M{frame}/{cfg_name}/{strategy}"] = {
        "bars": len(r["timestamps"]), "trades": len(r["trades"]),
        "trades_held_across_closure": spanning}
    out = os.environ.get("IQA_EVIDENCE_DIR")
    if out:
        with open(os.path.join(out, "calendar_parity_counts.json"), "w") as fh:
            json.dump({"closures_per_stream": len(ho.audit["closures"]), "cases": TRADE_COUNTS,
                       "total_trades": sum(v["trades"] for v in TRADE_COUNTS.values()),
                       "total_held_across_closure": sum(v["trades_held_across_closure"]
                                                        for v in TRADE_COUNTS.values())}, fh,
                      indent=1, sort_keys=True)


def test_calendar_parity_exercised_trades(gold_like_handoffs):
    """Guard against a vacuous parity pass: the gold-like stream must yield trades."""
    tmp, spans, hos = gold_like_handoffs
    total = 0
    for frame, ho in hos.items():
        for cfg_name, cfg in CONFIGS.items():
            for strategy in ("breakout", "trend", "smc"):
                from iqa_support import py_replay
                total += len(py_replay(ho.csv_bytes, tmp, strategy=strategy,
                                       config={**cfg, "timeframe_minutes": frame})["trades"])
    assert total >= 40, total


def test_calendar_parity_exercised_carry_across_closures(gold_like_handoffs):
    """The hold_to_target configuration must actually carry positions through closures."""
    tmp, spans, hos = gold_like_handoffs
    carried = 0
    for frame, ho in hos.items():
        closures = [(ms(c["start"]), ms(c["end"])) for c in ho.audit["closures"]]
        for strategy in ("breakout", "trend", "smc"):
            from iqa_support import py_replay
            r = py_replay(ho.csv_bytes, tmp, strategy=strategy,
                          config={**CONFIGS["hold_to_target"], "timeframe_minutes": frame})
            carried += sum(any(tr["entry_time"] < a and tr["exit_time"] >= b for a, b in closures)
                           for tr in r["trades"])
    assert carried >= 2, carried


def test_baseline_parity_fixture_is_dense_and_cannot_prove_calendar_parity():
    """Distinguishes baseline parity from calendar-aware parity."""
    raw = gzip.decompress((ROOT / "web" / "tests" / "fixture.csv.gz").read_bytes()).decode()
    rows = raw.splitlines()[1:]
    from datetime import datetime
    stamps = [datetime.strptime(r.split(",")[0] + " " + r.split(",")[1], "%Y.%m.%d %H:%M") for r in rows]
    steps = {b - a for a, b in zip(stamps, stamps[1:])}
    assert len(stamps) == 30000 and steps == {timedelta(minutes=15)}


def test_blackout_parity_is_not_vacuous(gold_like_handoffs):
    """The blackout windows must actually change at least one approved-strategy run."""
    from iqa_support import py_replay
    tmp, spans, hos = gold_like_handoffs
    changed = 0
    for frame, ho in hos.items():
        for strategy in ("breakout", "trend", "smc"):
            base = {"undersized_policy": "min", "timeframe_minutes": frame}
            a = py_replay(ho.csv_bytes, tmp, strategy=strategy, config=base)
            b = py_replay(ho.csv_bytes, tmp, strategy=strategy,
                          config={**base, **CONFIGS["news_blackout"]})
            changed += a["trades"] != b["trades"]
    assert changed >= 1, changed
