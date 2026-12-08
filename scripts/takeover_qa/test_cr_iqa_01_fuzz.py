"""CR-IQA-01: fuzz acak dengan oracle yang ditulis terpisah dari kandidat.

Rantai bar sesudah entry berisi open yang hilang/telat (bukti stop boleh lanjut) dan bar
yang memutus bukti (tidak lengkap, terlambat tersedia, tumpang-tindih penutupan pasar).
OHLC tiap bar diacak, termasuk sentuhan tepat di SL dan open yang menembus SL.

Oracle, dirumuskan dari spesifikasi DQA-R-01, bukan dari kode kandidat:
  * Selama bukti kontinu, bar pertama yang sisi adverse-nya menyentuh SL -> satu exit STOP,
    observed_at = available_at bar itu, harga = (open bila open sudah menembus SL, selain itu
    SL) dikurangi slippage ke arah merugikan.
  * Bar tanpa open tepat waktu tidak pernah memberi TARGET.
  * Setelah bukti putus, bar berikutnya tidak boleh memicu fill apa pun; quote valid
    berikutnya menutup posisi sebagai DATA_GAP di harga quote itu (minus slippage).
  * Engine M1 (03C) dan 15 menit (03B) memberi P&L yang sama untuk skenario yang sama.
"""

from dataclasses import replace
from datetime import timedelta
import random

import pytest

from scripts.coordinated_delta_iqa.research.test_dqa_research_delta import (
    CFG, CLEAR, T0, Sig, SigShort, bar,
)
from xauusd.research.calendar import Closure, MarketCalendar
from xauusd.research.market import Quote
from xauusd.research.phase03c.execution import Replay
from xauusd.research.replay import Execution

SECOND = timedelta(seconds=1)
KINDS = ("missing", "late", "missing", "late", "invalid", "delayed", "closed")
SEEDS = range(400)


def scenario(seed):
    rng = random.Random(seed)
    side = rng.choice((1, -1))
    kinds = []
    for _ in range(rng.randint(1, 7)):
        kinds.append(rng.choice(KINDS))
        if kinds[-1] == "delayed":
            # Replay M1 menolak event yang availability-nya mundur: bar yang terlambat
            # tersedia harus disusul bar biasa, bukan quote batas berikutnya.
            kinds.append("missing")
    bars = []
    for _ in kinds:
        # Harga dibulatkan ke 0,1 agar sentuhan tepat di SL ikut terjadi.
        o = round(2000 + rng.uniform(-6, 6), 1)
        h = round(o + rng.uniform(0, 6), 1)
        lo = round(o - rng.uniform(0, 6), 1)
        bars.append((o, h, lo, round(rng.uniform(lo, h), 1)))
    recovery_bid = round(2000 + rng.uniform(-10, 10), 1)
    return side, kinds, bars, recovery_bid


def run(minutes, side, kinds, bars, recovery_bid):
    cfg = replace(CFG, max_hold_minutes=240)
    step = timedelta(minutes=minutes)
    closures = tuple(
        Closure(T0 + i * step + SECOND, T0 + i * step + 2 * SECOND, T0)
        for i, kind in enumerate(kinds, 1) if kind == "closed"
    )
    calendar = MarketCalendar(closures)
    signal = Sig() if side == 1 else SigShort()
    entry = Quote(T0, 2000, 2000.2)
    if minutes == 1:
        replay = Replay(cfg, 15, "S01", initial_equity=10_000, news=CLEAR,
                        calendar=calendar, resolution="M1")
        replay.pending = signal
        replay.feed(entry)
        feed_quote, feed_bar = replay.feed, replay.feed_minute
        plan = replay.position.plan
    else:
        replay = Execution(cfg, minutes, 10_000, CLEAR, calendar)
        replay.on_quote(entry, signal)
        feed_quote, feed_bar = (lambda q: replay.on_quote(q, None)), replay.on_candle
        plan = replay.positions[0].plan
    feed_bar(bar(T0, minutes, 2000, 2000.5, 1999.5, 2000))
    for i, (kind, ohlc) in enumerate(zip(kinds, bars), 1):
        stamp = T0 + i * step
        if kind == "late":
            feed_quote(Quote(stamp, ohlc[0], ohlc[0] + .2, available_at=stamp + SECOND))
        candle = bar(stamp, minutes, *ohlc)
        if kind == "invalid":
            candle = replace(candle, complete=False)
        if kind == "delayed":
            extra = 1 if minutes == 1 else cfg.max_candle_delay_seconds + 1
            candle = replace(candle, available_at=candle.closes_at + timedelta(seconds=extra))
        feed_bar(candle)
    recovery = T0 + (len(kinds) + 1) * step
    feed_quote(Quote(recovery, recovery_bid, recovery_bid + .2))
    exits = [e for e in replay.events if e["event"] == "EXIT"]
    return plan, cfg, exits, replay.balance - 10_000, step


def oracle(side, kinds, bars, recovery_bid, plan, cfg, step):
    for i, (kind, (o, h, lo, _)) in enumerate(zip(kinds, bars), 1):
        if kind in ("invalid", "delayed", "closed"):
            break
        spread = 0 if side == 1 else 0.2
        adverse = (lo if side == 1 else h) + spread
        opening = o + spread
        if side * (adverse - plan.sl) <= 0:
            base = opening if side * (opening - plan.sl) < 0 else plan.sl
            return "STOP", T0 + (i + 1) * step, base - side * cfg.slippage
    price = recovery_bid if side == 1 else recovery_bid + .2
    return "DATA_GAP", T0 + (len(kinds) + 1) * step, price - side * cfg.slippage


@pytest.mark.parametrize("seed", SEEDS)
def test_fuzz_stop_evidence_matches_oracle(seed):
    side, kinds, bars, recovery_bid = scenario(seed)
    pnls = []
    for minutes in (1, 15):
        plan, cfg, exits, pnl, step = run(minutes, side, kinds, bars, recovery_bid)
        reason, observed, price = oracle(side, kinds, bars, recovery_bid, plan, cfg, step)
        assert len(exits) == 1, (minutes, kinds, exits)
        assert exits[0]["reason"] == reason, (minutes, kinds, bars, exits)
        assert exits[0]["observed_at"] == observed.isoformat()
        assert exits[0]["price"] == pytest.approx(price)
        if reason == "STOP":
            assert pnl <= -plan.planned_loss_usd + 1e-9
        pnls.append(pnl)
    assert pnls[0] == pytest.approx(pnls[1])
