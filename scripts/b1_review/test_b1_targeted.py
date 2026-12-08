"""Probe terarah B1. Angka P&L di bagian "angka tangan" dihitung manual oleh peninjau:

  Entry long: bid 2000.00 / ask 2000.20, ATR 2, stop 1.5 ATR = 3.00, RR 2, slippage 0.05, komisi 7/lot.
  ref = 2000.25, SL = 1997.25, TP = 2006.25. Risiko 0.25% x 10.000 = 25; rugi/lot = (3.00+0.05)x100+7 = 312
  -> lot = floor(25/312, 0.01) = 0.08; rugi rencana = 0.08 x 312 = 24.96.
  STOP tepat SL   : fill 1997.20 -> 0.08 x ((1997.20-2000.25)x100 - 7) = -24.96
  STOP open 1995  : fill 1994.95 -> 0.08 x (-530 - 7)                  = -42.96
  TARGET          : fill 2006.25 -> 0.08 x ( 600 - 7)                  = +47.44
  DATA_GAP @2003  : fill 2002.95 -> 0.08 x ( 270 - 7)                  = +21.04
  Short simetris  : bid 2000.00 / ask 2000.20 -> ref 1999.95, SL 2002.95, TP 1993.95, angka sama.
"""
from dataclasses import replace
from datetime import timedelta
from itertools import product

import pytest

import b1_harness as H
from b1_harness import SEC, T0, Engine03B, EngineM1, Scenario, Slot
from xauusd.research.calendar import Closure, MarketCalendar
from xauusd.research.market import Quote

ENGINES = [Engine03B, EngineM1]
IDS = ["03B", "M1"]
SIDES = [1, -1]


def flat(side):
    o = 2000.0 if side == 1 else 2000.2
    return (o, o + 0.5, o - 0.5, o)


def run_slots(side, slots, recovery, engine_cls, calendar=None, finish=True):
    sc = Scenario(side, slots, recovery)
    events, cal, rec = H.build_events(sc, engine_cls)
    eng = engine_cls(side, calendar if calendar is not None else cal)
    for _, _, _, kind, payload in events:
        (eng.bar if kind == "bar" else eng.quote)(payload)
    if finish:
        eng.finish(max(e[0] for e in events) + timedelta(minutes=1))
    return sc, eng


def mirror(side, x):
    """Harga long -> harga sisi lawan untuk short (cermin di sekitar 2000.10)."""
    return x if side == 1 else round(4000.2 - x, 10)


# --------------------------------------------------------------------------------- angka tangan
@pytest.mark.parametrize("side", SIDES, ids=["long", "short"])
@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
def test_hand_numbers_plan(engine_cls, side):
    plan = engine_cls(side).plan
    assert plan.lot == pytest.approx(0.08)
    assert plan.planned_loss_usd == pytest.approx(24.96)
    assert plan.sl == pytest.approx(1997.25 if side == 1 else 2002.95)
    assert plan.tp == pytest.approx(2006.25 if side == 1 else 1993.95)


@pytest.mark.parametrize("side", SIDES, ids=["long", "short"])
@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
@pytest.mark.parametrize("case,expected_pnl", [
    ("stop_exact", -24.96), ("stop_through_open", -42.96), ("target", 47.44), ("data_gap", 21.04)])
def test_hand_numbers(engine_cls, side, case, expected_pnl):
    plan = engine_cls(side).plan
    m = lambda x: mirror(side, x)  # noqa: E731
    if case == "stop_exact":       # bar 1 tanpa open tepat waktu, low tepat di SL
        slots = [Slot("ok", flat(side), "timely"),
                 Slot("ok", (m(2000.5), m(2001.0), plan.sl, m(2000.0)) if side == 1
                      else (m(2000.5), plan.sl, m(2001.0), m(2000.0)), "missing")]
    elif case == "stop_through_open":   # dua open hilang, open bar 2 sudah 1995 (tembus SL)
        o = m(1995.0)
        slots = [Slot("ok", flat(side), "timely"), Slot("ok", flat(side), "late"),
                 Slot("ok", (o, m(1996.0), m(1994.0), m(1995.5)) if side == 1
                      else (o, m(1994.0), m(1996.0), m(1995.5)), "missing")]
    elif case == "target":
        hi = m(2007.0)
        slots = [Slot("ok", flat(side), "timely"),
                 Slot("ok", (m(2001.0), hi, m(2000.5), m(2006.0)) if side == 1
                      else (m(2001.0), m(2000.5), hi, m(2006.0)), "timely")]
    else:                          # open hilang tanpa sentuhan, lalu quote 2003
        slots = [Slot("ok", flat(side), "timely"), Slot("ok", flat(side), "missing")]
    sc, eng = run_slots(side, slots, m(2003.0) if side == 1 else m(2003.0), engine_cls)
    assert len(eng.exits()) == 1, eng.exits()
    assert eng.pnl() == pytest.approx(expected_pnl, abs=1e-6), eng.exits()


# ------------------------------------------------- rantai open tidak tepat waktu, enumerasi penuh
# missing/late/invalid tidak menghasilkan keputusan apa pun di quote. "mismatch" adalah quote valid tepat waktu
# yang tidak sama dengan open bar: ia memutus konfirmasi bar-nya, dan karena valid ia sendiri bisa menjadi titik
# keputusan. Jadi mismatch hanya boleh di posisi pertama rantai (sesudah itu quote tepat waktu mana pun = DATA_GAP).
UNTIMELY = ("missing", "late", "invalid")
CHAINS = ([c for k in range(1, 6) for c in product(UNTIMELY, repeat=k)]
          + [("mismatch",) + c for k in range(0, 4) for c in product(UNTIMELY, repeat=k)])
BREACH = ("touch_exact", "through_open", "ambiguous_sl_tp")


def breach_bar(side, plan, mode):
    m = lambda x: mirror(side, x)  # noqa: E731
    if mode == "touch_exact":
        lo, hi = plan.sl, m(2001.0)
        o, c = m(2000.0), m(2000.5)
    elif mode == "through_open":
        o = m(1996.0)
        lo, hi, c = m(1995.5), m(1999.0), m(1998.5)
    else:  # bar yang sama menyentuh SL dan TP
        o, c = m(2000.0), m(2003.0)
        lo, hi = m(1990.0), m(2010.0)
    return (o, hi, lo, c) if side == 1 else (o, lo, hi, c)


@pytest.mark.parametrize("mode", BREACH)
@pytest.mark.parametrize("side", SIDES, ids=["long", "short"])
@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
@pytest.mark.parametrize("chain", CHAINS, ids=lambda c: "-".join(c))
def test_untimely_chain_then_breach_books_stop(chain, engine_cls, side, mode):
    """Rantai open missing/late/invalid/mismatch (panjang 1-4), semua bar lengkap & tepat waktu.
    Bar yang belum menyentuh SL selalu menyentuh TP (bukti target-saja). Bar terakhir menyentuh SL.
    Harus: tepat satu STOP, di available_at bar itu, harga SL/open, P&L <= -rugi rencana; lalu quote
    pemulihan yang menguntungkan tidak boleh menghasilkan exit kedua."""
    plan = engine_cls(side).plan
    m = lambda x: mirror(side, x)  # noqa: E731
    target_only = (m(2000.0), m(2007.0), m(1999.0), m(2000.0)) if side == 1 else \
        (m(2000.0), m(1999.0), m(2007.0), m(2000.0))
    slots = [Slot("ok", flat(side), "timely")]
    slots += [Slot("ok", target_only, k) for k in chain[:-1]]
    slots += [Slot("ok", breach_bar(side, plan, mode), chain[-1])]
    sc, eng = run_slots(side, slots, m(2004.0), engine_cls)
    exp = H.oracle(sc, engine_cls, plan)
    exits = eng.exits()
    assert len(exits) == 1, exits
    o = slots[-1].ohlc[0]
    if len(chain) == 1 and chain[0] == "mismatch" and mode == "through_open":
        # quote mismatch (open+0.1) di slot 1 valid & tepat waktu dengan bukti penuh -> gap di quote
        assert exits[0]["reason"] == "STOP_GAP" == exp.reason, (exits, exp)
        assert exits[0]["observed_at"] == (T0 + engine_cls.step).isoformat()
        assert exits[0]["price"] == pytest.approx(o + 0.1 - side * H.SLIP)
        assert eng.pnl() < -plan.planned_loss_usd - 1
        return
    assert exits[0]["reason"] == "STOP" == exp.reason, (exits, exp)
    stamp = T0 + len(slots) * engine_cls.step
    assert exits[0]["observed_at"] == stamp.isoformat()
    base = o if side * (o - plan.sl) < 0 else plan.sl
    assert exits[0]["price"] == pytest.approx(base - side * H.SLIP)
    assert eng.pnl() <= -plan.planned_loss_usd + 1e-9
    if mode == "through_open":
        assert eng.pnl() < -plan.planned_loss_usd - 1  # fill di open yang lebih buruk, bukan di SL
    if engine_cls is EngineM1:
        assert exits[0]["fallback"] == "OHLC_STOP_MODEL"
        # INFO-2: label ambiguous = (bar menyentuh SL dan TP), walau TP tidak eligible (open tak terkonfirmasi).
        assert exits[0]["ambiguous"] is (mode == "ambiguous_sl_tp")


# --------------------------------------------------------- SL vs TP di bar yang sama, semua jalur
@pytest.mark.parametrize("quote_kind", ["timely", "missing", "late", "invalid", "mismatch"])
@pytest.mark.parametrize("open_at", ["inside", "beyond_tp", "through_sl"])
@pytest.mark.parametrize("side", SIDES, ids=["long", "short"])
@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
def test_same_bar_sl_and_tp_sl_wins(engine_cls, side, open_at, quote_kind):
    plan = engine_cls(side).plan
    m = lambda x: mirror(side, x)  # noqa: E731
    o = {"inside": m(2001.0), "beyond_tp": m(2007.0), "through_sl": m(1996.0)}[open_at]
    ohlc = (o, m(2010.0), m(1990.0), m(2002.0)) if side == 1 else (o, m(1990.0), m(2010.0), m(2002.0))
    slots = [Slot("ok", flat(side), "timely"), Slot("ok", ohlc, quote_kind)]
    sc, eng = run_slots(side, slots, m(2004.0), engine_cls)
    exits = eng.exits()
    assert len(exits) == 1, exits
    e = exits[0]
    # Quote tepat waktu & valid di open yang sudah lewat TP/SL ditangani di quote (gap), sebelum bar.
    if quote_kind in ("timely", "mismatch") and open_at != "inside":
        qp = o + (0.1 if quote_kind == "mismatch" else 0)
        if open_at == "through_sl":
            assert e["reason"] == "STOP_GAP"
            assert e["price"] == pytest.approx(qp - side * H.SLIP)
        else:
            assert e["reason"] in ("TARGET_GAP", "TARGET")
            assert e["price"] == pytest.approx(plan.tp)
        return
    assert e["reason"] == "STOP", e
    base = o if side * (o - plan.sl) < 0 else plan.sl
    assert e["price"] == pytest.approx(base - side * H.SLIP)
    assert eng.pnl() <= -plan.planned_loss_usd + 1e-9
    if engine_cls is EngineM1:
        assert e["ambiguous"] is True  # INFO-2: juga True saat open tidak terkonfirmasi
        assert e["fallback"] == ("TICK_ORDER_UNAVAILABLE" if quote_kind == "timely" else "OHLC_STOP_MODEL")


# ------------------------------------------------------------------------- bukti target-saja
@pytest.mark.parametrize("quote_kind", ["missing", "late", "invalid", "mismatch"])
@pytest.mark.parametrize("side", SIDES, ids=["long", "short"])
@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
def test_target_only_unconfirmed_never_fills_target(engine_cls, side, quote_kind):
    plan = engine_cls(side).plan
    m = lambda x: mirror(side, x)  # noqa: E731
    tgt = (m(2001.0), m(2009.0), m(2000.0), m(2001.0)) if side == 1 else (m(2001.0), m(2000.0), m(2009.0), m(2001.0))
    slots = [Slot("ok", flat(side), "timely"), Slot("ok", tgt, quote_kind), Slot("ok", tgt, "timely")]
    sc, eng = run_slots(side, slots, m(1999.0), engine_cls)
    exits = eng.exits()
    assert len(exits) == 1
    assert exits[0]["reason"] == "DATA_GAP"
    # Exit di quote tepat waktu PERTAMA sesudah open yang tidak terkonfirmasi (slot 2), bukan TARGET.
    assert exits[0]["observed_at"] == (T0 + 2 * engine_cls.step).isoformat()
    assert all(e.get("reason") not in ("TARGET", "TARGET_GAP") for e in exits)


# --------------------------------------------------- interupsi: tidak lengkap / terlambat / kalender
@pytest.mark.parametrize("broken", ["incomplete", "late_big", "bad_ohlc", "absent", "overlap"])
@pytest.mark.parametrize("side", SIDES, ids=["long", "short"])
@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
def test_broken_evidence_no_stale_fill_and_recovery_at_valid_quote(engine_cls, side, broken):
    """Bar 1 rusak (tanpa sentuhan), open bar 2 hilang, bar 2 lengkap tepat waktu tanpa sentuhan.
    Quote invalid, quote terlambat, dan quote saat pasar tutup TIDAK boleh menjadi pemulihan;
    quote tepat waktu valid berikutnya menutup sebagai DATA_GAP di harga quote itu sendiri."""
    plan = engine_cls(side).plan
    m = lambda x: mirror(side, x)  # noqa: E731
    step = engine_cls.step
    slots = [Slot("ok", flat(side), "timely"), Slot(broken, flat(side), "missing"), Slot("ok", flat(side), "missing")]
    sc = Scenario(side, slots, m(2001.0))
    events, cal, _ = H.build_events(sc, engine_cls)
    events = [e for e in events if not (e[3] == "quote" and e[2] == T0 + 3 * step)]  # buang pemulihan bawaan
    t4, t5, t6 = T0 + 4 * step, T0 + 5 * step, T0 + 6 * step
    closures = list(cal.closures) + [Closure(t5, t5 + SEC, T0 - timedelta(days=1))]
    eng = engine_cls(side, MarketCalendar(tuple(closures)))
    for _, _, _, kind, payload in events:
        (eng.bar if kind == "bar" else eng.quote)(payload)
    eng.quote(Quote(t4, m(2001.0) + 1, m(2001.0)))                      # invalid (bid > ask), tepat waktu
    eng.quote(H.quote_from(side, m(2001.5), t4, t4 + 5 * SEC))           # valid tapi terlambat
    eng.quote(H.quote_from(side, m(2002.0), t5))                         # valid, tepat waktu, pasar tutup
    assert eng.exits() == []
    eng.quote(H.quote_from(side, m(2002.5), t6))
    exits = eng.exits()
    assert len(exits) == 1
    assert exits[0]["reason"] == "DATA_GAP"
    assert exits[0]["observed_at"] == t6.isoformat()
    assert exits[0]["price"] == pytest.approx(m(2002.5) - side * H.SLIP)


@pytest.mark.parametrize("side", SIDES, ids=["long", "short"])
def test_03b_late_but_tolerated_bar_is_stop_evidence_with_its_availability(side):
    """03B menerima bar terlambat <= max_candle_delay_seconds. Bila open berikutnya juga tidak tepat waktu
    (quote belum datang), bar itu tetap memberi STOP pada available_at-nya sendiri."""
    plan = Engine03B(side).plan
    slots = [Slot("ok", flat(side), "timely"), Slot("late_small", breach_bar(side, plan, "touch_exact"), "missing"),
             Slot("ok", flat(side), "missing")]
    sc, eng = run_slots(side, slots, mirror(side, 2004.0), Engine03B)
    exits = eng.exits()
    assert len(exits) == 1 and exits[0]["reason"] == "STOP"
    assert exits[0]["observed_at"] == (T0 + 2 * Engine03B.step + 30 * SEC).isoformat()
    assert eng.pnl() == pytest.approx(-24.96)


@pytest.mark.parametrize("side", SIDES, ids=["long", "short"])
@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
def test_scheduled_closure_bars_inside_ignored_reopen_gap_rules(engine_cls, side):
    """Penutupan terjadwal tepat dari batas bar 1 sampai pembukaan kembali. Bar di dalam penutupan (bahkan
    yang 'menyentuh' SL) diabaikan. Quote pembukaan yang sudah tembus SL -> STOP_GAP di harga quote itu."""
    plan = engine_cls(side).plan
    m = lambda x: mirror(side, x)  # noqa: E731
    step = engine_cls.step
    start, reopen = T0 + step, T0 + 4 * step
    cal = MarketCalendar((Closure(start, reopen, T0 - timedelta(days=1)),))
    eng = engine_cls(side, cal)
    bid, ask = H.sides_from(side, *flat(side))
    eng.bar(H.Candle(T0, start, start, bid, ask))
    for i in (1, 2, 3):
        bid, ask = H.sides_from(side, *breach_bar(side, plan, "touch_exact"))
        eng.bar(H.Candle(T0 + i * step, T0 + (i + 1) * step, T0 + (i + 1) * step, bid, ask))
    assert eng.exits() == []
    eng.quote(H.quote_from(side, m(1995.0), reopen))
    exits = eng.exits()
    assert len(exits) == 1 and exits[0]["reason"] == "STOP_GAP"
    assert exits[0]["price"] == pytest.approx(m(1995.0) - side * H.SLIP)
    assert eng.pnl() == pytest.approx(0.08 * ((1994.95 - 2000.25) * 100 - 7), abs=1e-6)


# ------------------------------------------------------------------------- censoring akhir input
@pytest.mark.parametrize("side", SIDES, ids=["long", "short"])
def test_m1_censoring_no_trade_no_phantom_fill_valuation_from_confirmed_only(side):
    plan = EngineM1(side).plan
    m = lambda x: mirror(side, x)  # noqa: E731
    # Bar 1 dengan open hilang: close-nya 2005 tidak boleh menjadi valuasi (belum terkonfirmasi).
    up = (m(2001.0), m(2005.5), m(2000.5), m(2005.0)) if side == 1 else (m(2001.0), m(2000.5), m(2005.5), m(2005.0))
    slots = [Slot("ok", flat(side), "timely"), Slot("ok", up, "missing")]
    sc = Scenario(side, slots, m(2000.0))
    events, cal, _ = H.build_events(sc, EngineM1)
    events = [e for e in events if not (e[3] == "quote" and e[2] == T0 + 2 * EngineM1.step)]
    eng = EngineM1(side, cal)
    for _, _, _, kind, payload in events:
        (eng.bar if kind == "bar" else eng.quote)(payload)
    # Bar terlambat yang menyentuh SL tiba SESUDAH akhir input: tidak boleh diproses / mengisi.
    finish_at = T0 + 2 * EngineM1.step + 10 * SEC
    eng.finish(finish_at)
    assert eng.r.events[-1] == {"event": "INCOMPLETE", "observed_at": finish_at.isoformat(),
                                "reason": "INPUT_ENDED_OPEN", "resolution": "M1"}
    assert eng.r.trades == [] and eng.exits() == []
    bid0, ask0 = H.sides_from(side, *flat(side))
    assert eng.r.valuation == (bid0.close, ask0.close)
    with pytest.raises(ValueError):
        bid, ask = H.sides_from(side, *breach_bar(side, plan, "touch_exact"))
        eng.bar(H.Candle(T0 + 2 * EngineM1.step, T0 + 3 * EngineM1.step, T0 + 3 * EngineM1.step, bid, ask))


def test_03b_censoring_counted_as_incomplete_by_legacy_summary():
    from xauusd.research.phase03c.registry import legacy_summary
    eng = Engine03B(1)
    slots = [Slot("ok", flat(1), "timely")]
    bid, ask = H.sides_from(1, *slots[0].ohlc)
    eng.bar(H.Candle(T0, T0 + Engine03B.step, T0 + Engine03B.step, bid, ask))
    summary = legacy_summary(eng.ex.events, H.CFG)
    assert summary == dict(trades=0, net_pnl=0, incomplete=1)
    assert eng.open_positions() == 1 and eng.pnl() == 0
