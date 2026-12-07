"""Kalender terjadwal (penutupan/pembukaan kembali) dan sensor akhir input pada kedua jalur.

DQA-CL-01 (temuan IQA ini): setelah pembukaan kembali dari penutupan terjadwal, replay candle 03B
tidak mengevaluasi stop pada bar lengkap pertama dan menutup posisi lewat DATA_GAP di quote
berikutnya. Jalur M1 memodelkan stop yang sama dengan benar. Tes pertama menegaskan perilaku yang
benar dan karenanya GAGAL pada kandidat 03B; ia sengaja tidak ditandai xfail.
"""
from datetime import datetime, timedelta, timezone

import pytest

from xauusd.research.calendar import Closure, MarketCalendar
from xauusd.research.market import Quote

from scripts.dqa_r01_closure_iqa.harness import Path, candle

UTC = timezone.utc
CLOSE = datetime(2024, 3, 5, 23, tzinfo=UTC)
REOPEN = CLOSE + timedelta(hours=1)
CAL = MarketCalendar((Closure(CLOSE, REOPEN, CLOSE - timedelta(days=1)),))


def carried_over_closure(minutes, side, breach_shape):
    step = timedelta(minutes=minutes)
    entry = CLOSE - 2 * step
    path = Path(minutes, side, calendar=CAL, entry=entry)
    path.bar(candle(entry, minutes, 2000, 2000.5, 1999.5, 2000))
    path.quote(Quote(entry + step, 2000, 2000.2))
    path.bar(candle(entry + step, minutes, 2000, 2000.5, 1999.5, 2000))
    path.quote(Quote(REOPEN, 2000, 2000.2))  # pembukaan kembali terjadwal, tepat waktu
    sl = path.plan.sl
    if side == 1:
        o, h, l = (2000, 2003.5, sl - 1) if breach_shape == "touch" else (sl - 2, 2003.5, sl - 3)
    else:
        o, h, l = (2000, sl + 1 - 0.2, 1996.5) if breach_shape == "touch" else (sl + 2 - 0.2, sl + 3 - 0.2, 1996.5)
    path.bar(candle(REOPEN, minutes, o, h, l, 2000 + side * 3))
    path.quote(Quote(REOPEN + step, 2000 + side * 3, 2000.2 + side * 3))
    return path


@pytest.mark.parametrize("breach_shape", ["touch", "through"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("minutes", [1, 15])
def test_stop_breach_in_first_bar_after_scheduled_reopen(minutes, side, breach_shape):
    path = carried_over_closure(minutes, side, breach_shape)
    exits = path.exits
    assert len(exits) == 1
    assert exits[0]["reason"] == "STOP", (minutes, exits[0], round(path.pnl, 2))
    assert path.pnl <= -path.plan.planned_loss_usd + 1e-9


@pytest.mark.parametrize("side", [1, -1])
def test_scheduled_reopen_paths_agree(side):
    pnl = [round(carried_over_closure(m, side, "touch").pnl, 6) for m in (1, 15)]
    assert pnl[0] == pytest.approx(pnl[1]), pnl


@pytest.mark.parametrize("breach_last", [False, True])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("minutes", [1, 15])
def test_end_of_input_censoring_after_unconfirmed_chain(minutes, side, breach_last):
    """Rantai quote pembuka hilang lalu input berakhir: tanpa exit karangan; stop terakhir tetap dihitung."""
    path = Path(minutes, side)
    step = path.step
    t0 = datetime(2024, 3, 5, 10, tzinfo=UTC)
    path.bar(candle(t0, minutes, 2000, 2000.5, 1999.5, 2000))
    for k in range(1, 4):
        t = t0 + k * step
        if breach_last and k == 3:
            sl = path.plan.sl
            o, h, l = (2000, 2000.5, sl - 1) if side == 1 else (2000, sl + 1 - 0.2, 1999.5)
        else:
            o, h, l = 2000, 2000.5, 1999.5
        path.bar(candle(t, minutes, o, h, l, 2000))
    if minutes == 1:
        path.r.finish(t0 + 4 * step)
    if breach_last:
        assert [e["reason"] for e in path.exits] == ["STOP"]
        assert path.exits[0]["observed_at"] == (t0 + 4 * step).isoformat() or minutes == 1
        assert path.pnl == pytest.approx(-path.plan.planned_loss_usd)
    else:
        assert not path.exits and path.open
        if minutes == 1:
            assert path.r.events[-1]["event"] == "INCOMPLETE"
            assert path.r.events[-1]["reason"] == "INPUT_ENDED_OPEN"
