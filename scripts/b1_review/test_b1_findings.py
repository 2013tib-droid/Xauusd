"""Temuan review B1 dalam bentuk reproduksi persis.

Tes bertanda xfail(strict=True) menyatakan PERILAKU YANG DIHARAPKAN peninjau (konservatif) dan saat ini gagal
di 933cce5; begitu perilakunya berubah, xfail strict akan menjadi XPASS -> gagal, sehingga temuan tidak bisa
diam-diam hilang. Tes tanpa xfail mengunci perilaku INFO yang sudah benar/konservatif.
Angka (lot 0.08, ref 2000.25, SL 1997.25, TP 2006.25, slip 0.05, komisi 7) dihitung tangan, lihat test_b1_targeted.
"""
import pytest

import b1_harness as H
from b1_harness import T0, Engine03B, EngineM1, Scenario, Slot

ENGINES = [Engine03B, EngineM1]
IDS = ["03B", "M1"]
FLAT = (2000.0, 2000.5, 1999.5, 2000.0)


def run(engine_cls, slots, recovery):
    sc = Scenario(1, slots, recovery)
    events, cal, _ = H.build_events(sc, engine_cls)
    eng = engine_cls(1, cal)
    for _, _, _, kind, payload in events:
        (eng.bar if kind == "bar" else eng.quote)(payload)
    return eng


# F1 (MEDIUM) — bukti SL dari bar yang sah diabaikan sesudah bukti stop putus; DATA_GAP bisa untung.
@pytest.mark.parametrize("broken", ["incomplete", "late_big", "overlap", "absent", "bad_ohlc"])
@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
@pytest.mark.xfail(strict=True, reason="F1: SL teramati di bar sah sesudah bukti putus diabaikan; DATA_GAP +21.04")
def test_f1_breach_after_evidence_break_should_not_book_profit(engine_cls, broken):
    # bar0 ok (entry) | bar1 rusak, tanpa sentuhan, open hilang | bar2 LENGKAP & TEPAT WAKTU, low 1990 < SL 1997.25,
    # open hilang | quote pemulihan tepat waktu bid 2003.0 -> engine: DATA_GAP 2002.95, P&L +21.04.
    eng = run(engine_cls, [Slot("ok", FLAT, "timely"), Slot(broken, FLAT, "missing"),
                           Slot("ok", (2000.0, 2001.0, 1990.0, 2000.5), "missing")], 2003.0)
    assert eng.exits()[0]["reason"] == "DATA_GAP"
    assert eng.pnl() <= -eng.plan.planned_loss_usd + 1e-9, eng.pnl()


@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
def test_f1_magnitude_documented(engine_cls):
    """Mengunci angka F1 agar laporan bisa dicek: +21.04 dibanding batas konservatif -24.96."""
    eng = run(engine_cls, [Slot("ok", FLAT, "timely"), Slot("incomplete", FLAT, "missing"),
                           Slot("ok", (2000.0, 2001.0, 1990.0, 2000.5), "missing")], 2003.0)
    e = eng.exits()
    assert len(e) == 1 and e[0]["reason"] == "DATA_GAP"
    assert e[0]["observed_at"] == (T0 + 3 * engine_cls.step).isoformat()
    assert eng.pnl() == pytest.approx(21.04, abs=1e-6)


# F1-varian (LOW) — 03B: bar terlambat dalam toleransi (<= 60 s) yang menyentuh SL tiba SESUDAH quote batas
# berikutnya. Saat quote itu diproses bukti belum ada (urutan ketersediaan benar), tetapi P&L akhir tidak pernah
# dikoreksi walau bar yang sah kemudian membuktikan SL tersentuh sebelum quote.
@pytest.mark.xfail(strict=True, reason="F1-varian: bar telat-tapi-ditoleransi dengan SL kalah cepat dari quote")
def test_f1_variant_03b_tolerated_late_bar_after_recovery_quote():
    eng = run(Engine03B, [Slot("ok", FLAT, "timely"),
                          Slot("late_small", (2000.0, 2001.0, 1990.0, 2003.0), "missing")], 2003.0)
    assert eng.exits()[0]["reason"] == "DATA_GAP"
    assert eng.pnl() <= -eng.plan.planned_loss_usd + 1e-9, eng.pnl()


# F2 (LOW) — DATA_GAP sesudah bukti target-saja bisa mengisi DI ATAS TP, lebih optimistis daripada TARGET_GAP.
@pytest.mark.parametrize("engine_cls", ENGINES, ids=IDS)
@pytest.mark.xfail(strict=True, reason="F2: DATA_GAP 2008.95 > TP 2006.25 (+69.04 vs maks +47.44)")
def test_f2_data_gap_should_not_exceed_take_profit(engine_cls):
    # bar1: open hilang, high 2009 >= TP, tidak menyentuh SL | quote pemulihan bid 2009.0
    eng = run(engine_cls, [Slot("ok", FLAT, "timely"), Slot("ok", (2000.0, 2009.0, 1999.5, 2008.5), "missing")],
              2009.0)
    e = eng.exits()[0]
    assert e["reason"] == "DATA_GAP"
    assert eng.pnl() == pytest.approx(69.04, abs=1e-6)  # bagian ini lolos; baris berikut gagal
    assert e["price"] <= eng.plan.tp + 1e-9


# INFO-1 (03B) — quote INVALID tepat waktu di batas berikutnya yang tiba sebelum bar terlambat (<= 60 s)
# menggantikan last_open, sehingga TARGET bar itu ditolak walau open-nya terkonfirmasi. Konservatif.
def test_info1_invalid_quote_before_tolerated_late_bar_voids_target():
    eng = run(Engine03B, [Slot("ok", FLAT, "timely"),
                          Slot("late_small", (2000.0, 2007.0, 1999.5, 2006.5), "timely"),
                          Slot("ok", FLAT, "invalid")], 2001.0)
    # Bar1 terkonfirmasi (quote 09:15 tepat waktu), tapi tiba 09:30:30 sesudah quote 09:30 yang INVALID.
    e = eng.exits()
    assert len(e) == 1 and e[0]["reason"] == "DATA_GAP"
    # Bandingkan: tanpa quote invalid, bar yang sama memberi TARGET.
    eng2 = run(Engine03B, [Slot("ok", FLAT, "timely"),
                           Slot("late_small", (2000.0, 2007.0, 1999.5, 2006.5), "timely"),
                           Slot("ok", FLAT, "missing")], 2001.0)
    assert eng2.exits()[0]["reason"] == "TARGET"


# INFO-2 (M1) — flag ambiguous=True juga dipasang ketika TP tidak eligible (open tidak terkonfirmasi).
def test_info2_m1_ambiguous_label_on_unconfirmed_bar():
    eng = run(EngineM1, [Slot("ok", FLAT, "timely"), Slot("ok", (2000.0, 2010.0, 1990.0, 2003.0), "missing")],
              2003.0)
    e = eng.exits()[0]
    assert e["reason"] == "STOP" and e["fallback"] == "OHLC_STOP_MODEL"
    assert e["ambiguous"] is True  # label saja; fill tetap SL (benar)
    assert eng.pnl() == pytest.approx(-24.96, abs=1e-6)


# F0 (HIGH, pra-ada) — 03B tidak pernah melanjutkan cakupan sesudah penutupan pasar terjadwal.
# on_quote tidak memajukan covered_until/stop_covered_until saat celah tertutup kalender (scheduled), jadi bar
# PERTAMA sesudah buka kembali — lengkap, tepat waktu, open terkonfirmasi — dilewati, termasuk sentuhan SL-nya,
# lalu quote berikutnya menutup DATA_GAP. Engine M1 (03C) di skenario yang sama memberi STOP -24.96.
def _closure_run(engine_cls):
    from datetime import timedelta
    from xauusd.research.calendar import Closure, MarketCalendar
    st = engine_cls.step
    start, reopen = T0 + st, T0 + 3 * st
    eng = engine_cls(1, MarketCalendar((Closure(start, reopen, T0 - timedelta(days=1)),)))
    bid, ask = H.sides_from(1, *FLAT)
    eng.bar(H.Candle(T0, start, start, bid, ask))
    eng.quote(H.quote_from(1, 2000.5, reopen))                 # buka kembali: quote valid, tanpa gap
    bid, ask = H.sides_from(1, 2000.5, 2001.0, 1990.0, 2000.5)  # bar lengkap, tepat waktu, low < SL
    eng.bar(H.Candle(reopen, reopen + st, reopen + st, bid, ask))
    eng.quote(H.quote_from(1, 2003.0, reopen + st))
    return eng


@pytest.mark.xfail(strict=True, reason="F0: 03B melewatkan SL di bar pertama sesudah penutupan; DATA_GAP +21.04")
def test_f0_03b_stop_after_scheduled_reopen():
    eng = _closure_run(Engine03B)
    assert eng.exits()[0]["reason"] == "STOP", eng.exits()
    assert eng.pnl() == pytest.approx(-24.96, abs=1e-6)


def test_f0_control_m1_and_03b_magnitude():
    m1 = _closure_run(EngineM1)
    assert m1.exits()[0]["reason"] == "STOP" and m1.pnl() == pytest.approx(-24.96, abs=1e-6)
    b = _closure_run(Engine03B)
    e = b.exits()
    assert len(e) == 1 and e[0]["reason"] == "DATA_GAP"
    assert e[0]["observed_at"] == (T0 + 4 * Engine03B.step).isoformat()
    assert b.pnl() == pytest.approx(21.04, abs=1e-6)
