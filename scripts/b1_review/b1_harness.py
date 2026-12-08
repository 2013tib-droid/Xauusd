"""Harness dan oracle milik peninjau B1.

Oracle di sini dirumuskan dari spesifikasi DQA-R-01 sebagaimana ditulis di handoff dan laporan lintas-agen,
dalam bentuk "prefiks" (semua bar sebelum titik ini sah / semua open terkonfirmasi), bukan dalam bentuk kursor
seperti kode yang ditinjau. Harga SL/TP/lot diambil dari RiskPlan engine (sizing di luar lingkup B1); semua harga
fill, waktu observasi, dan P&L dihitung ulang di sini.
"""
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
import random

from xauusd.research.calendar import Closure, MarketCalendar
from xauusd.research.config import EXPERIMENTS, load_config
from xauusd.research.market import OHLC, Candle, Quote
from xauusd.research.phase03c.execution import Replay as M1Replay
from xauusd.research.replay import Execution
from xauusd.research.risk import NewsStatus
from xauusd.research.signals import Signal

UTC = timezone.utc
T0 = datetime(2025, 2, 11, 9, 0, tzinfo=UTC)  # Selasa, jauh dari akhir pekan
SEC = timedelta(seconds=1)
SPREAD = 0.2
LOT_UNIT = 100.0  # kontrak XAUUSD standar: 100 oz per lot
SLIP = 0.05
COMMISSION = 7.0
CFG = replace(load_config(), slippage=SLIP, commission_per_lot=COMMISSION)
STRATEGY = sorted(EXPERIMENTS)[0]


def clear_news(_stamp):
    return NewsStatus.CLEAR


def signal(side, at=T0):
    return Signal(timestamp=at, strategy_id=STRATEGY, timeframe="M15", regime="TRENDING",
                  feature_snapshot={"atr": 2.0}, reason_codes=(), candidates=(),
                  source_strategy_id=STRATEGY, direction="LONG" if side == 1 else "SHORT",
                  score=None, sl=None, tp=None, risk=None, config_version="1.0.0",
                  config_hash="b1-review", entry_at=at, session_end=None)


def sides_from(side, o, h, l, c):
    """Bangun bid/ask dari seri sisi posisi (long: bid, short: ask), spread tetap."""
    s = OHLC(o, h, l, c)
    if side == 1:
        return s, OHLC(o + SPREAD, h + SPREAD, l + SPREAD, c + SPREAD)
    return OHLC(o - SPREAD, h - SPREAD, l - SPREAD, c - SPREAD), s


def quote_from(side, price, ts, observed=None):
    bid, ask = (price, price + SPREAD) if side == 1 else (price - SPREAD, price)
    return Quote(ts, bid, ask, available_at=observed)


# ------------------------------------------------------------------------------------- engines
class Engine03B:
    name, step, tolerance = "03B", timedelta(minutes=15), timedelta(seconds=CFG.max_candle_delay_seconds)

    def __init__(self, side, calendar=None, cfg=CFG):
        self.ex = Execution(cfg, 15, 10_000.0, clear_news, calendar)
        self.ex.on_quote(quote_from(side, 2000.0 if side == 1 else 2000.2, T0), signal(side))
        assert len(self.ex.positions) == 1, self.ex.events
        self.plan = self.ex.positions[0].plan

    def bar(self, candle):
        self.ex.on_candle(candle)

    def quote(self, q):
        self.ex.on_quote(q, None)

    def finish(self, at):
        pass

    def exits(self):
        return [e for e in self.ex.events if e["event"] == "EXIT"]

    def pnl(self):
        return self.ex.balance - 10_000.0

    def open_positions(self):
        return len(self.ex.positions)


class EngineM1:
    name, step, tolerance = "M1", timedelta(minutes=1), timedelta(0)

    def __init__(self, side, calendar=None, cfg=CFG):
        self.r = M1Replay(cfg, 15, STRATEGY, initial_equity=10_000.0, news=clear_news,
                          calendar=calendar, resolution="M1")
        self.r.pending = signal(side)
        self.r.feed(quote_from(side, 2000.0 if side == 1 else 2000.2, T0))
        assert self.r.position is not None, self.r.events
        self.plan = self.r.position.plan

    def bar(self, candle):
        self.r.feed_minute(candle)

    def quote(self, q):
        self.r.feed(q)

    def finish(self, at):
        self.r.finish(at)

    def exits(self):
        return [e for e in self.r.events if e["event"] == "EXIT"]

    def pnl(self):
        return sum(t["net"] for t in self.r.trades)

    def open_positions(self):
        return int(self.r.position is not None)


ENGINES = (Engine03B, EngineM1)


# ------------------------------------------------------------------------------------ scenario
QUOTE_KINDS = ("timely", "missing", "late", "invalid", "mismatch")
QUOTE_W = (45, 20, 15, 8, 12)
BAR_KINDS = ("ok", "absent", "incomplete", "late_small", "late_big", "overlap", "bad_ohlc")
BAR_W = (60, 8, 8, 8, 6, 6, 4)
DELAY = {"late_small": timedelta(seconds=30), "late_big": timedelta(seconds=75)}


@dataclass
class Slot:
    bar_kind: str
    ohlc: tuple           # seri sisi posisi: (o, h, l, c)
    quote_kind: str       # kind of the opening quote of THIS bar (slot 0 = entry quote)


@dataclass
class Scenario:
    side: int
    slots: list
    recovery: float
    closures: list = field(default_factory=list)


def levels(side, plan):
    base = [2000.0 + side * 0.5 * k for k in range(-12, 17)]
    return sorted(set(base + [plan.sl, plan.tp]))


def make_scenario(seed, side, plan):
    rng = random.Random(seed * 2 + (side == -1))
    lv = levels(side, plan)
    n = rng.randint(1, 6)
    slots = []
    for i in range(n):
        bk = rng.choices(BAR_KINDS, BAR_W)[0]
        if i == 0 and bk == "overlap":
            bk = "ok"  # penutupan di bar entry membuat entry ditolak (MARKET_CLOSED_ENTRY), bukan objek uji
        qk = "timely" if i == 0 else rng.choices(QUOTE_KINDS, QUOTE_W)[0]
        o = (2000.0 if side == 1 else 2000.2) if i == 0 else rng.choice(lv)
        c = rng.choice(lv)
        # condong ke sentuhan tepat di SL/TP dan bar yang menyentuh keduanya
        extra = [rng.choice(lv) for _ in range(2)] + rng.choices([plan.sl, plan.tp], k=rng.randint(0, 2))
        pts = [o, c] + extra
        ohlc = (o, max(pts), min(pts), c)
        slots.append(Slot(bk, ohlc, qk))
    return Scenario(side, slots, rng.choice(lv))


def build_events(sc, engine_cls):
    """Daftar event berurut ketersediaan: (time, rank, ts, kind, payload). Bar sebelum quote pada waktu sama."""
    step, side = engine_cls.step, sc.side
    events, closures = [], []
    for i, s in enumerate(sc.slots):
        opens = T0 + i * step
        if i > 0:
            qprice = s.ohlc[0]
            if s.quote_kind == "timely":
                events.append((opens, 1, opens, "quote", quote_from(side, qprice, opens)))
            elif s.quote_kind == "late":
                events.append((opens + SEC, 1, opens, "quote", quote_from(side, qprice, opens, opens + SEC)))
            elif s.quote_kind == "mismatch":
                events.append((opens, 1, opens, "quote", quote_from(side, qprice + 0.1, opens)))
            elif s.quote_kind == "invalid":
                events.append((opens, 1, opens, "quote", Quote(opens, qprice + 1.0, qprice)))
        if s.bar_kind == "absent":
            continue
        closes = opens + step
        avail = closes + DELAY.get(s.bar_kind, timedelta(0))
        o, h, l, c = s.ohlc
        # bad_ohlc: high < low -> OHLC tidak sah (bentuk rusak), apa pun angka slot-nya
        bid, ask = sides_from(side, o, l - 1.0, h + 1.0, c) if s.bar_kind == "bad_ohlc" else sides_from(side, *s.ohlc)
        candle = Candle(opens, closes, avail, bid, ask, complete=s.bar_kind != "incomplete")
        if s.bar_kind == "overlap":
            closures.append(Closure(opens + 5 * SEC, opens + 6 * SEC, T0 - timedelta(days=1)))
        events.append((avail, 0, opens, "bar", candle))
    rec = T0 + len(sc.slots) * step
    events.append((rec, 1, rec, "quote", quote_from(side, sc.recovery, rec)))
    events.sort(key=lambda e: e[:3])
    return events, MarketCalendar(tuple(closures)), rec


def run(sc, engine_cls):
    events, calendar, rec = build_events(sc, engine_cls)
    eng = engine_cls(sc.side, calendar)
    for _, _, _, kind, payload in events:
        (eng.bar if kind == "bar" else eng.quote)(payload)
    eng.finish(max(e[0] for e in events) + timedelta(minutes=1))
    return eng


# --------------------------------------------------------------------------------------- oracle
@dataclass
class Expected:
    reason: str | None       # None = posisi masih terbuka di akhir input (censored)
    price: float | None = None
    observed_at: datetime | None = None
    pnl: float = 0.0


def touches_stop(side, ohlc, sl):
    o, h, l, c = ohlc
    return (l <= sl) if side == 1 else (h >= sl)


def touches_target(side, ohlc, tp):
    o, h, l, c = ohlc
    return (h >= tp) if side == 1 else (l <= tp)


def money(side, plan, fill):
    return plan.lot * (side * (fill - plan.reference_price) * LOT_UNIT - COMMISSION)


def oracle(sc, engine_cls, plan):
    """DQA-R-01 dalam bentuk prefiks.

    - Bar i SAH bila ada, OHLC valid, lengkap, tidak tumpang tindih penutupan, dan keterlambatannya <= toleransi
      engine (03B: max_candle_delay_seconds; M1: nol).
    - Open bar i TERKONFIRMASI bila i == 0 (quote entry) atau quote pembukaannya tepat waktu, valid, dan sama
      dengan open bar.
    - STOP di bar i bila semua bar 0..i sah dan bar i menyentuh SL. Fill = open bila open sudah melewati SL,
      selain itu SL; dikurangi slippage; diamati pada saat bar tersedia. SL selalu menang atas TP.
    - TARGET di bar i bila semua bar 0..i sah, semua open 0..i terkonfirmasi, bar menyentuh TP, dan tidak SL.
    - Quote tepat waktu & valid di slot k: bila ada bar j < k yang tidak sah, belum tersedia saat k, atau open-nya
      tidak terkonfirmasi -> DATA_GAP di harga quote (dikurangi slippage). Bila tidak: STOP_GAP / TARGET_GAP.
    - Selain itu posisi tetap terbuka (censored di akhir input).
    """
    events, _, _ = build_events(sc, engine_cls)
    side, sl, tp = sc.side, plan.sl, plan.tp
    n = len(sc.slots)
    tol = engine_cls.tolerance
    step = engine_cls.step

    def admissible(j):
        s = sc.slots[j]
        if s.bar_kind in ("absent", "incomplete", "overlap", "bad_ohlc"):
            return False
        return DELAY.get(s.bar_kind, timedelta(0)) <= tol

    def available(j):
        return T0 + (j + 1) * step + DELAY.get(sc.slots[j].bar_kind, timedelta(0))

    confirmed = [i == 0 or sc.slots[i].quote_kind == "timely" for i in range(n)]
    for when, _, ts, kind, payload in events:
        if kind == "bar":
            i = (ts - T0) // step
            if not all(admissible(j) for j in range(i + 1)):
                continue
            o = sc.slots[i].ohlc[0]
            if touches_stop(side, sc.slots[i].ohlc, sl):
                base = o if side * (o - sl) < 0 else sl
                fill = base - side * SLIP
                return Expected("STOP", fill, when, money(side, plan, fill))
            # Temuan INFO-1 (03B saja): quote tepat waktu yang INVALID di batas berikutnya, bila tiba sebelum bar
            # terlambat ini, menggantikan last_open sehingga open bar ini tidak lagi dianggap terkonfirmasi.
            # Efeknya konservatif (TARGET ditolak); dimodelkan eksplisit agar terlihat.
            voided = engine_cls.name == "03B" and i + 1 < n and sc.slots[i + 1].quote_kind == "invalid" \
                and DELAY.get(sc.slots[i].bar_kind, timedelta(0)) > timedelta(0)
            if all(confirmed[: i + 1]) and not voided and touches_target(side, sc.slots[i].ohlc, tp):
                return Expected("TARGET", tp, when, money(side, plan, tp))
        else:
            q = payload
            if q.observed_at != q.timestamp or not (q.bid > 0 and q.ask >= q.bid):
                continue
            k = (ts - T0) // step
            price = q.bid if side == 1 else q.ask
            full = all(admissible(j) and available(j) <= when and confirmed[j] for j in range(k))
            if not full:
                fill = price - side * SLIP
                return Expected("DATA_GAP", fill, when, money(side, plan, fill))
            if side * (price - sl) <= 0:
                fill = price - side * SLIP
                return Expected("STOP_GAP", fill, when, money(side, plan, fill))
            if side * (price - tp) >= 0:
                # Penamaan saja: 03C memberi label "TARGET" untuk target di quote, 03B "TARGET_GAP".
                name = "TARGET_GAP" if engine_cls.name == "03B" else "TARGET"
                return Expected(name, tp, when, money(side, plan, tp))
    return Expected(None)


def breach_evidence_before(sc, engine_cls, plan, exit_at):
    """Bukti sentuhan SL di OHLC yang sah secara bentuk (tanpa memandang lengkap/terlambat/penutupan)
    untuk rentang pasar sebelum exit. Dipakai hanya untuk mengukur temuan konservatisme."""
    step = engine_cls.step
    for i, s in enumerate(sc.slots):
        if s.bar_kind in ("absent", "bad_ohlc"):
            continue
        if T0 + i * step < exit_at and touches_stop(sc.side, s.ohlc, plan.sl):
            return True
    return False


def admissible_breach_seen_before(sc, engine_cls, plan, exit_at):
    """Versi tajam temuan F1: ada bar yang DIRINYA SENDIRI sah (lengkap, tepat waktu, OHLC valid, tidak
    tumpang tindih penutupan), sudah tersedia sebelum exit DATA_GAP, dan menyentuh SL; bar itu diabaikan hanya
    karena bukti di bar sebelumnya putus."""
    step = engine_cls.step
    for i, s in enumerate(sc.slots):
        if s.bar_kind != "ok":
            continue
        if T0 + (i + 1) * step <= exit_at and touches_stop(sc.side, s.ohlc, plan.sl):
            return True
    return False
