"""Single-position backtest using bid OHLC and executable bid/ask fills."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np
import pandas as pd

from .data import add_session
from .indicators import atr
from .strategies.base import MIN_RR, RR_TOL

# XAUUSD: 1,00 lot = 100 oz, jadi pergerakan $1,00 = $100 per lot.
CONTRACT_SIZE = 100.0


@dataclass
class Config:
    """Parameter akun dan manajemen risiko.

    Default-nya mencerminkan akun kecil (< $1.000) dengan risiko 1%, sesuai
    jawaban di sesi perencanaan. Perhatikan `min_lot`: lihat TRADING_PLAN §3.2
    soal kenapa akun $1.000 sering tidak bisa menegakkan risiko 1% yang sebenarnya.
    """

    initial_equity: float = 1000.0
    risk_pct: float = 1.0
    spread: float = 0.25          # dalam dollar; gold ritel biasanya $0.15–0.40
    commission_per_lot: float = 7.0  # round-turn per 1,00 lot
    min_lot: float = 0.01
    lot_step: float = 0.01
    max_lot: float = 100.0

    # Apa yang dilakukan saat lot hasil perhitungan < min_lot:
    #   "skip" — trade dilewati (jujur: setup ini memang tak terjangkau modalmu)
    #   "min"  — tetap masuk dengan min_lot, risiko riil jadi > risk_pct
    undersized_policy: str = "skip"

    # Manajemen posisi (TRADING_PLAN §3.4)
    partial_at_r: float | None = 1.0     # tutup sebagian di +1R
    partial_fraction: float = 0.5
    breakeven_at_r: float | None = 1.0   # geser SL ke BE di +1R
    trail_at_r: float | None = 2.0       # mulai trailing di +2R
    trail_atr_mult: float = 2.0
    time_stop_bars: int | None = 12      # 12 bar M15 = 3 jam

    # Rem risiko (TRADING_PLAN §3.3)
    daily_loss_limit_r: float | None = 2.0
    weekly_loss_limit_r: float | None = 4.0
    drawdown_derisk_pct: float = 10.0    # DD 10% → risiko dipotong setengah
    drawdown_derisk_factor: float = 0.5

    sessions: tuple[str, ...] = ("asia", "london", "ny")
    news_blackout: tuple[tuple[str, int, int], ...] = ()
    # ("2026-08-12 19:30", menit_sebelum, menit_sesudah) — stempel dalam UTC

    slippage: float = 0.0  # adverse USD/oz on market and stop fills
    min_rr: float | None = None  # None uses the strategy minimum or MIN_RR
    # Asumsi eksekusi (keputusan owner 24 Des 2026, bukan pasal TRADING_PLAN): setup dilewati
    # bila |open bar entry - close bar sinyal| > nilai ini x ATR(14) bar sinyal, dua arah.
    # Hanya untuk strategi dengan `entry_gap_limited` (breakout, trend). None = tanpa batas.
    # Nilainya ditetapkan sebelum run ulangan dan tidak boleh disetel dari hasil backtest.
    max_entry_gap_atr: float | None = 0.3
    timeframe_minutes: int = 15
    leverage: float | None = None  # None disables margin checks
    stop_out_pct: float | None = None  # equity / used margin × 100

    # Biaya menginap (swap), USD per 1,00 lot per rollover, dibebankan sebagai DEBIT
    # di kedua arah (kredit swap tidak pernah dihitung sebagai keuntungan). 0 = tanpa
    # biaya menginap. Bila > 0, allowance untuk rollover di dalam jendela time stop
    # masuk ke anggaran risiko sebelum entry; time_stop_bars wajib diisi karena tanpa
    # batas tahan, biaya menginap tidak terbatas.
    financing_per_lot_night: float = 0.0
    rollover_hour_utc: int = 21   # jam rollover broker dalam UTC (belum qualified)
    triple_weekday: int = 2       # hari swap 3× (Senin = 0); rollover akhir pekan tidak ada

    def validate(self) -> None:
        positive = {
            "initial_equity": self.initial_equity, "min_lot": self.min_lot,
            "lot_step": self.lot_step, "max_lot": self.max_lot,
            "trail_atr_mult": self.trail_atr_mult,
        }
        nonnegative = {
            "spread": self.spread, "slippage": self.slippage,
            "commission_per_lot": self.commission_per_lot,
            "financing_per_lot_night": self.financing_per_lot_night,
        }
        for name, value in positive.items():
            if not _finite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        for name, value in nonnegative.items():
            if not _finite(value) or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        for name in ("min_rr", "max_entry_gap_atr", "partial_at_r", "breakeven_at_r", "trail_at_r",
                     "daily_loss_limit_r", "weekly_loss_limit_r", "leverage", "stop_out_pct"):
            value = getattr(self, name)
            if value is not None and (not _finite(value) or value <= 0):
                raise ValueError(f"{name} must be None or finite and positive")
        for name in ("risk_pct", "partial_fraction", "drawdown_derisk_pct", "drawdown_derisk_factor"):
            value = getattr(self, name)
            limit = 100 if name.endswith("_pct") else 1
            if not _finite(value) or not 0 < value <= limit:
                raise ValueError(f"{name} must be in (0, {limit}]")
        if self.partial_fraction == 1:
            raise ValueError("partial_fraction must be below 1")
        if self.time_stop_bars is not None and (
            not _finite(self.time_stop_bars) or self.time_stop_bars < 1
            or self.time_stop_bars % 1
        ):
            raise ValueError("time_stop_bars must be None or a positive integer")
        if self.timeframe_minutes not in (5, 15):
            raise ValueError("timeframe_minutes must be 5 or 15")
        if self.undersized_policy not in ("skip", "min"):
            raise ValueError("undersized_policy must be skip or min")
        if self.min_lot > self.max_lot or any(
            not np.isclose(_round_lot(lot, self.lot_step), lot, rtol=0, atol=self.lot_step * 1e-8)
            for lot in (self.min_lot, self.max_lot)
        ):
            raise ValueError("min_lot and max_lot must be ordered multiples of lot_step")
        if self.stop_out_pct is not None and self.leverage is None:
            raise ValueError("stop_out_pct requires leverage")
        for name, upper in (("rollover_hour_utc", 23), ("triple_weekday", 6)):
            value = getattr(self, name)
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) \
                    or not 0 <= value <= upper:
                raise ValueError(f"{name} must be an integer in [0, {upper}]")
        if self.financing_per_lot_night > 0 and self.time_stop_bars is None:
            raise ValueError("financing_per_lot_night requires time_stop_bars (unbounded carry)")


def _finite(value) -> bool:
    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(
        value, (bool, np.bool_)
    ) and bool(np.isfinite(value))



@dataclass
class Trade:
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp | None = None
    side: int = 0
    strategy: str = ""
    session: str = ""
    entry: float = 0.0
    exit: float = 0.0
    sl: float = 0.0
    tp: float = 0.0
    risk_dist: float = 0.0
    lot: float = 0.0
    risk_usd: float = 0.0
    pnl: float = 0.0
    r: float = 0.0
    bars_held: int = 0
    exit_reason: str = ""
    equity_after: float = 0.0
    gross_pnl: float = 0.0
    commission: float = 0.0
    fills: list = field(default_factory=list)
    financing: float = 0.0
    carry_overrun: bool = False


@dataclass
class _Position:
    side: int
    entry: float
    sl: float
    tp: float
    risk_dist: float
    lot: float
    open_lot: float
    risk_usd: float
    entry_time: pd.Timestamp
    entry_index: int
    strategy: str
    session: str
    inv_level: float = float("nan")
    realised_pnl: float = 0.0
    gross_pnl: float = 0.0
    commission: float = 0.0
    financing: float = 0.0
    carry_allowance: int = 0
    entry_ms: int = 0
    exit_due: float = float("nan")  # ms UTC; NaN = tidak ada penutupan menurut jam
    pending_exit: str | None = None
    stop_reason: str = "sl"
    partial_done: bool = False
    be_done: bool = False
    trailing: bool = False
    exits: list = field(default_factory=list)


_DAY_MS = 86_400_000


def rollover_nights(opened_ms: int, closed_ms: int, hour_utc: int, triple_weekday: int) -> int:
    """Jumlah malam swap untuk rollover `hour_utc`:00 UTC dalam (opened, closed].

    Rollover Sabtu/Minggu tidak ada; hari `triple_weekday` (Senin = 0) dihitung 3.
    Aritmetika bilangan bulat milidetik, identik dengan `rolloverNights` di port JS.
    """
    roll = (opened_ms // _DAY_MS) * _DAY_MS + hour_utc * 3_600_000
    if roll <= opened_ms:
        roll += _DAY_MS
    nights = 0
    while roll <= closed_ms:
        weekday = (roll // _DAY_MS + 3) % 7  # 1970-01-01 = Kamis (3)
        if weekday < 5:
            nights += 3 if weekday == triple_weekday else 1
        roll += _DAY_MS
    return nights


def _round_lot(lot: float, step: float) -> float:
    return float(np.floor(lot / step + 1e-9) * step)


def loss_per_lot(
    risk_dist: float, *, cost_per_lot: float = 0.0, contract_size: float = CONTRACT_SIZE
) -> float:
    """Kerugian USD per 1,00 lot kalau SL kena: jarak SL × oz per lot + biaya."""
    return risk_dist * contract_size + cost_per_lot


def ideal_lot(
    equity: float,
    risk_dist: float,
    risk_pct: float = 1.0,
    *,
    cost_per_lot: float = 0.0,
    contract_size: float = CONTRACT_SIZE,
) -> float:
    """Lot sebelum dibulatkan ke lot_step dan sebelum batas min/max lot.

    Hanya untuk ditampilkan ("lot yang dihitung"); keputusan lot tetap dari
    `size_position`, yang memakai fungsi ini juga.
    """
    if not np.isfinite(risk_dist) or risk_dist <= 0 or equity <= 0:
        return 0.0
    per_lot = loss_per_lot(risk_dist, cost_per_lot=cost_per_lot, contract_size=contract_size)
    return equity * risk_pct / 100.0 / per_lot


def size_position(
    equity: float,
    risk_dist: float,
    risk_pct: float = 1.0,
    min_lot: float = 0.01,
    lot_step: float = 0.01,
    max_lot: float = 100.0,
    undersized_policy: str = "skip",
    *,
    cost_per_lot: float = 0.0,
    contract_size: float = CONTRACT_SIZE,
) -> tuple[float, float]:
    """Return lot and planned loss. Costs default to zero for existing callers.

    `contract_size` = oz per 1,00 lot dalam USD. Default 100 (kontrak standar);
    akun cent/micro memakai nilai lebih kecil sesuai spesifikasi broker.
    """
    if not (np.isfinite(risk_dist) and np.isfinite(equity)) or risk_dist <= 0 or equity <= 0:
        return 0.0, 0.0
    per_lot = loss_per_lot(risk_dist, cost_per_lot=cost_per_lot, contract_size=contract_size)
    # Q3-F4 pada engine: jumlah lot_step dihitung dengan aritmetika rasional atas nilai
    # desimal input, tanpa toleransi ke atas. Lot tidak pernah dinaikkan melewati anggaran;
    # port JS (`web/js/engine.js`) memakai aturan yang sama dengan BigInt.
    budget = _dec(equity) * _dec(risk_pct) / 100
    exact_per_lot = _dec(risk_dist) * _dec(contract_size) + _dec(cost_per_lot)
    step = _dec(lot_step)
    steps = budget // (exact_per_lot * step) if budget > 0 else 0
    steps = min(steps, _dec(max_lot) // step)
    lot = float(steps * step)

    if steps * step < _dec(min_lot):
        if undersized_policy == "min":
            lot = min_lot
        else:
            return 0.0, 0.0

    lot = min(lot, max_lot)
    return lot, lot * per_lot


@dataclass(frozen=True)
class EntryPlan:
    """Entry, TP dan RR sebuah setup menurut harga eksekusi. Harga dalam USD/oz."""

    entry: float
    tp: float
    risk_dist: float  # jarak entry ke SL; <= 0 berarti SL di sisi yang salah
    rr: float  # reward / (jarak SL + slippage); 0 bila jarak itu tidak positif
    quote: float  # harga keluar di saat entry: bid untuk BUY, ask untuk SELL
    sl_safe: bool  # SL sah dan belum tersentuh di saat entry
    valid: bool  # sl_safe dan RR memenuhi minimum


def plan_entry(side, bid, sl, tp, *, tp_rr=np.nan, tp_level=np.nan,
               spread: float, slippage: float = 0.0, min_rr: float = MIN_RR) -> EntryPlan:
    """Entry, TP dan RR dari harga bid saat entry. Satu rumus untuk backtester dan briefing.

    BUY masuk di ask (bid + spread), SELL di bid. `tp_rr` dan `tp_level` adalah kolom sinyal
    dengan nama yang sama (lihat `strategies.base`)."""
    entry = bid + (spread if side == 1 else 0) + side * slippage
    quote = bid + (spread if side == -1 else 0)
    risk_dist = side * (entry - sl)
    if np.isfinite(tp_rr):
        # TP kelipatan jarak SL dihitung dari entry sebenarnya. Kalau dari close
        # bar sinyal, spread saja sudah menurunkan RR ke bawah minimum.
        tp = entry + side * tp_rr * (risk_dist + slippage)
        if side * (tp_level - tp) > 0:
            tp = tp_level
    reward = side * (tp - entry)
    risk = risk_dist + slippage
    sl_safe = bool(risk_dist > 0 and side * (quote - sl) > 0)
    return EntryPlan(entry, tp, risk_dist, reward / risk if risk > 0 else 0.0, quote, sl_safe,
                     sl_safe and bool(reward + RR_TOL >= min_rr * risk))


def _dec(value) -> Fraction:
    """Nilai desimal terpendek dari angka (repr round-trip), sebagai rasional eksak."""
    return Fraction(repr(float(value)))


def _blackout_mask(index: pd.DatetimeIndex, windows) -> pd.Series:
    mask = pd.Series(False, index=index)
    for stamp, before, after in windows:
        centre = pd.to_datetime(stamp, utc=True)
        mask |= (index >= centre - pd.Timedelta(minutes=before)) & (
            index <= centre + pd.Timedelta(minutes=after)
        )
    return mask


class Backtest:
    """Run one strategy on M5 or M15 bid candles."""

    def __init__(self, df: pd.DataFrame, strategy, config: Config | None = None):
        self.cfg = config or Config()
        self.cfg.validate()
        self.strategy = strategy
        self.df = add_session(df)
        self.df["atr"] = atr(self.df, 14)
        self.signals = strategy.generate(self.df)
        self.trades: list[Trade] = []
        self.equity_curve: pd.Series | None = None
        self.balance_curve: pd.Series | None = None
        # Setup yang sampai ke titik entry (tidak ada posisi, sesi dan rem risiko lolos) tetapi
        # dilewati. Tiap setup dihitung sekali, menurut penyebab pertama: jam entry, gap, RR, lot minimum.
        self.skipped_entry_time = 0  # bar entry pada jam `entry_due` tidak ada di data
        self.skipped_gap = 0
        self.skipped_rr = 0  # termasuk SL yang sudah terlewati di open: RR-nya tidak ada
        self.skipped_undersized = 0
        self.partial_blocked = 0

    # ---------------------------------------------------------------- sizing
    def _size(self, equity: float, risk_dist: float, carry_nights: int = 0) -> tuple[float, float]:
        """Kembalikan (lot, risiko_usd). Lot 0 berarti trade harus dilewati.

        `carry_nights` = allowance rollover di jendela time stop; biayanya masuk anggaran."""
        cfg = self.cfg
        return size_position(
            equity,
            risk_dist,
            risk_pct=cfg.risk_pct,
            min_lot=cfg.min_lot,
            lot_step=cfg.lot_step,
            max_lot=cfg.max_lot,
            undersized_policy=cfg.undersized_policy,
            cost_per_lot=(cfg.commission_per_lot + cfg.slippage * CONTRACT_SIZE
                          + carry_nights * cfg.financing_per_lot_night),
        )

    # ------------------------------------------------------------------ exit
    def _nights(self, pos: _Position, stamp_ms: int) -> int:
        cfg = self.cfg
        if cfg.financing_per_lot_night <= 0:
            return 0
        return rollover_nights(pos.entry_ms, stamp_ms, cfg.rollover_hour_utc, cfg.triple_weekday)

    def _close(self, pos: _Position, price: float, lot: float, reason: str, stamp, stamp_ms: int) -> float:
        gross = pos.side * (price - pos.entry) * lot * CONTRACT_SIZE
        commission = self.cfg.commission_per_lot * lot
        financing = self._nights(pos, stamp_ms) * self.cfg.financing_per_lot_night * lot
        pnl = gross - commission - financing
        pos.gross_pnl += gross
        pos.commission += commission
        pos.financing += financing
        pos.realised_pnl += pnl
        pos.open_lot = max(0.0, _round_lot(pos.open_lot - lot, self.cfg.lot_step))
        pos.exits.append(dict(time=stamp, price=price, lot=lot, reason=reason,
                              gross_pnl=gross, commission=commission, financing=financing, pnl=pnl))
        return pnl

    def _record(self, pos: _Position, exit_time, exit_price, bars, reason, equity, exit_ms: int) -> None:
        r = pos.realised_pnl / pos.risk_usd if pos.risk_usd else 0.0
        self.trades.append(
            Trade(
                entry_time=pos.entry_time,
                exit_time=exit_time,
                side=pos.side,
                strategy=pos.strategy,
                session=pos.session,
                entry=pos.entry,
                exit=exit_price,
                sl=pos.sl,
                tp=pos.tp,
                risk_dist=pos.risk_dist,
                lot=pos.lot,
                risk_usd=pos.risk_usd,
                pnl=pos.realised_pnl,
                r=r,
                bars_held=bars,
                exit_reason=reason,
                equity_after=equity,
                gross_pnl=pos.gross_pnl,
                commission=pos.commission,
                fills=pos.exits,
                financing=pos.financing,
                carry_overrun=self._nights(pos, exit_ms) > pos.carry_allowance,
            )
        )

    def _mark(self, pos: _Position, quote: float, stamp_ms: int) -> float:
        """Net liquidation value of the remaining position, excluding balance.

        Swap yang sudah jatuh tempo sampai `stamp_ms` ikut dikurangkan."""
        return pos.open_lot * (
            (pos.side * (quote - pos.entry) - self.cfg.slippage) * CONTRACT_SIZE
            - self.cfg.commission_per_lot
            - self._nights(pos, stamp_ms) * self.cfg.financing_per_lot_night
        )

    def _gap_exceeded(self, opens, closes, atr_values) -> np.ndarray:
        """True di bar i bila open-nya terlalu jauh dari close bar i-1 untuk setup dari bar i-1.

        Hanya memakai open bar i (diketahui saat eksekusi) dan close serta ATR bar i-1. Kedua
        harga adalah bid, jadi spread tidak ikut dihitung. Tepat di batas masih diterima."""
        limit = self.cfg.max_entry_gap_atr
        exceeded = np.zeros(len(opens), dtype=bool)
        if limit is not None and getattr(self.strategy, "entry_gap_limited", False):
            exceeded[1:] = ~(np.abs(opens[1:] - closes[:-1]) <= limit * atr_values[:-1] + RR_TOL)
        return exceeded

    def _margin(self, quote: float, lot: float) -> float:
        return quote * lot * CONTRACT_SIZE / self.cfg.leverage if self.cfg.leverage else 0.0

    def _stop_out(self, pos: _Position, quote: float, balance: float, stamp_ms: int) -> bool:
        threshold = self.cfg.stop_out_pct
        margin = self._margin(quote, pos.open_lot)
        return threshold is not None and 100 * (balance + self._mark(pos, quote, stamp_ms)) <= threshold * margin

    def run(self) -> "Backtest":
        cfg, df, sig = self.cfg, self.df, self.signals
        cfg.validate()
        min_rr = cfg.min_rr if cfg.min_rr is not None else getattr(self.strategy, "min_rr", MIN_RR)
        if not _finite(min_rr) or min_rr <= 0:
            raise ValueError("strategy min_rr must be finite and positive")
        self.trades.clear()
        self.skipped_entry_time = 0
        self.skipped_gap = self.skipped_rr = self.skipped_undersized = self.partial_blocked = 0
        n = len(df)
        opens, highs, lows, closes, atr_values = df[["open", "high", "low", "close", "atr"]].to_numpy().T
        sessions = df["session"].to_numpy()
        sides, stops, targets = sig[["side", "sl", "tp"]].to_numpy().T
        invalidation = sig["inv_level"].to_numpy() if "inv_level" in sig else np.full(n, np.nan)
        tp_rr, tp_level = (sig[c].to_numpy(dtype=float) if c in sig else np.full(n, np.nan)
                           for c in ("tp_rr", "tp_level"))
        # Jam entry dan jam tutup dalam milidetik UTC (opsional, lihat `strategies.base`). Strategi
        # lama tidak mengisinya, jadi hasilnya tidak berubah. Belum ada di port web/js: tidak ada
        # strategi di REGISTRY yang memakainya.
        entry_due, exit_due = (sig[c].to_numpy(dtype=float) if c in sig else np.full(n, np.nan)
                               for c in ("entry_due", "exit_due"))
        gap_exceeded = self._gap_exceeded(opens, closes, atr_values)
        blackout = _blackout_mask(df.index, cfg.news_blackout).to_numpy()
        local = df.index.tz_convert("Asia/Jakarta")
        weeks = local.isocalendar()
        week_keys = list(zip(weeks.year, weeks.week))
        daily_r, weekly_r = {}, {}
        balance = equity = peak_equity = cfg.initial_equity
        derisked = False
        balances = np.full(n, balance, dtype=float)
        equities = balances.copy()
        pos = None

        days = local.date
        stamps_ms = df.index.as_unit("ms").asi8
        bar_ms = cfg.timeframe_minutes * 60_000

        def settle_fill(position, price, lot, reason, index):
            nonlocal balance
            pnl = self._close(position, price, lot, reason, df.index[index], int(stamps_ms[index]))
            balance += pnl
            fill_r = pnl / position.risk_usd
            day, week = days[index], week_keys[index]
            daily_r[day] = daily_r.get(day, 0) + fill_r
            weekly_r[week] = weekly_r.get(week, 0) + fill_r

        def try_partial(position, quote, index):
            if cfg.partial_at_r is None or position.partial_done:
                return
            side = position.side
            level = position.entry + side * cfg.partial_at_r * position.risk_dist
            if side * (position.tp - level) <= 0 or side * (quote - level) < 0:
                return
            part = _round_lot(position.open_lot * cfg.partial_fraction, cfg.lot_step)
            residual = _round_lot(position.open_lot - part, cfg.lot_step)
            if part >= cfg.min_lot and residual >= cfg.min_lot:
                settle_fill(position, level, part, "partial", index)
            else:
                self.partial_blocked += 1
            position.partial_done = True

        for i in range(1, n):
            day, week = days[i], week_keys[i]
            stamp = df.index[i]
            # Reserve the open for a carried position, including open exits.
            if (pos is None and balance > 0 and sessions[i] in cfg.sessions and not blackout[i]
                    and (cfg.daily_loss_limit_r is None or daily_r.get(day, 0) > -cfg.daily_loss_limit_r)
                    and (cfg.weekly_loss_limit_r is None or weekly_r.get(week, 0) > -cfg.weekly_loss_limit_r)):
                side, sl, tp = sides[i - 1], stops[i - 1], targets[i - 1]
                if side and np.isfinite(entry_due[i - 1]) and stamps_ms[i] != entry_due[i - 1]:
                    self.skipped_entry_time += 1
                    side = 0
                if side and gap_exceeded[i]:
                    self.skipped_gap += 1
                    side = 0
                if side in (-1, 1) and np.isfinite([sl, tp]).all():
                    plan = plan_entry(side, opens[i], sl, tp, tp_rr=tp_rr[i - 1], tp_level=tp_level[i - 1],
                                      spread=cfg.spread, slippage=cfg.slippage, min_rr=min_rr)
                    if plan.valid:
                        entry, tp, risk_dist, quote = plan.entry, plan.tp, plan.risk_dist, plan.quote
                        effective_equity = equity
                        if derisked:
                            effective_equity *= cfg.drawdown_derisk_factor
                        carry = 0
                        if cfg.financing_per_lot_night > 0:
                            # Allowance swap dari jendela time stop pada jam dinding. Celah data
                            # (akhir pekan) bisa memperpanjang tahan; kelebihannya ditandai
                            # carry_overrun pada trade, bukan diabaikan.
                            hold_ms = cfg.time_stop_bars * cfg.timeframe_minutes * 60_000
                            carry = rollover_nights(int(stamps_ms[i]), int(stamps_ms[i]) + hold_ms,
                                                    cfg.rollover_hour_utc, cfg.triple_weekday)
                        lot, risk_usd = self._size(effective_equity, risk_dist, carry)
                        if lot <= 0:
                            self.skipped_undersized += 1
                        else:
                            candidate = _Position(
                                int(side), entry, sl, tp, risk_dist, lot, lot, risk_usd,
                                stamp, i, getattr(self.strategy, "name", "unknown"), str(sessions[i]),
                                inv_level=invalidation[i - 1], carry_allowance=carry,
                                entry_ms=int(stamps_ms[i]), exit_due=exit_due[i - 1],
                            )
                            margin = self._margin(entry, lot)
                            if ((not margin or balance + self._mark(candidate, quote, int(stamps_ms[i])) >= margin)
                                    and not self._stop_out(candidate, quote, balance, int(stamps_ms[i]))):
                                pos = candidate
                    else:
                        self.skipped_rr += 1

            if pos is not None:
                side = pos.side
                offset = cfg.spread if side == -1 else 0
                opening, closing = opens[i] + offset, closes[i] + offset
                adverse = (lows[i] if side == 1 else highs[i]) + offset
                favorable = (highs[i] if side == 1 else lows[i]) + offset
                bars_held = i - pos.entry_index

                reason = None
                price = opening - side * cfg.slippage
                # The open is observed before range extremes. Limits keep their order prices.
                if side * (opening - pos.sl) <= 0:
                    reason = pos.stop_reason
                else:
                    try_partial(pos, opening, i)
                    if side * (opening - pos.tp) >= 0:
                        reason, price = "tp", pos.tp
                    elif pos.pending_exit == "stop_out" or self._stop_out(pos, opening, balance, int(stamps_ms[i])):
                        reason = "stop_out"
                    elif pos.pending_exit:
                        reason = pos.pending_exit
                    elif stamps_ms[i] >= pos.exit_due:
                        # Open bar pertama pada atau sesudah jam tutup, di harga pasar.
                        reason = "jam_tutup"
                    elif side * (adverse - pos.sl) <= 0:
                        # An ambiguous intrabar stop takes precedence over favorable limits.
                        reason, price = pos.stop_reason, pos.sl - side * cfg.slippage
                    else:
                        try_partial(pos, favorable, i)
                        if side * (favorable - pos.tp) >= 0:
                            reason, price = "tp", pos.tp

                if reason is None and i == n - 1:
                    reason, price = "end_of_data", closing - side * cfg.slippage

                if reason is None:
                    if self._stop_out(pos, closing, balance, int(stamps_ms[i]) + bar_ms):
                        pos.pending_exit = "stop_out"
                    elif ((np.isfinite(pos.inv_level) and side * (closes[i] - pos.inv_level) < 0)
                          or (hasattr(self.strategy, "invalidate") and self.strategy.invalidate(df, i, side))):
                        pos.pending_exit = "invalidated"
                    elif cfg.time_stop_bars is not None and bars_held + 1 >= cfg.time_stop_bars:
                        pos.pending_exit = "time_stop"

                    # Amend only against the executable-side close and only for a continuing trade.
                    if not pos.pending_exit:
                        excursion = side * (favorable - pos.entry) / pos.risk_dist
                        if (cfg.breakeven_at_r is not None and not pos.be_done
                                and excursion >= cfg.breakeven_at_r):
                            level = pos.entry + side * (cfg.commission_per_lot / CONTRACT_SIZE + cfg.slippage)
                            if side * (level - pos.sl) > 0 and side * (closing - level) > 0:
                                pos.sl, pos.stop_reason = level, "be_stop"
                                pos.be_done = True
                        if cfg.trail_at_r is not None and excursion >= cfg.trail_at_r:
                            pos.trailing = True
                        if pos.trailing and np.isfinite(atr_values[i]):
                            level = closing - side * cfg.trail_atr_mult * atr_values[i]
                            if side * (level - pos.sl) > 0 and side * (closing - level) > 0:
                                pos.sl, pos.stop_reason = level, "trail_stop"

                if reason is not None:
                    settle_fill(pos, price, pos.open_lot, reason, i)
                    self._record(pos, stamp, price, bars_held, reason, balance, int(stamps_ms[i]))
                    pos = None

            balance_mark = balance
            if pos is not None:
                balance_mark += self._mark(pos, closes[i] + (cfg.spread if pos.side == -1 else 0),
                                           int(stamps_ms[i]) + bar_ms)
            equity = balance_mark
            # TRADING_PLAN §3.4: sesudah drawdown −10% dari puncak, risiko dipotong
            # sampai equity kembali ke puncak lama (bukan begitu naik di atas −10%).
            if equity >= peak_equity:
                peak_equity, derisked = equity, False
            elif equity <= peak_equity * (1 - cfg.drawdown_derisk_pct / 100):
                derisked = True
            balances[i], equities[i] = balance, equity

        self.balance_curve = pd.Series(balances, index=df.index, name="balance")
        self.equity_curve = pd.Series(equities, index=df.index, name="equity")
        return self

    def trades_frame(self) -> pd.DataFrame:
        if not self.trades:
            return pd.DataFrame(
                columns=[f.name for f in Trade.__dataclass_fields__.values()]
            )
        return pd.DataFrame([t.__dict__ for t in self.trades])
