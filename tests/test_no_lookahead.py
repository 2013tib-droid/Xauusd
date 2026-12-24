"""Kunci jaminan "tidak ada lookahead" di backtester.

Kontraknya (lihat ``strategies/base.py``): sinyal di baris ke-t hanya boleh
memakai informasi sampai bar ke-t close, dan engine mengeksekusinya di open bar
ke-(t+1). Tes di sini membuktikannya secara empiris, dengan dua cara yang saling
melengkapi:

* **Pemotongan** — hitung ulang dengan data yang berhenti di bar t. Semua yang
  ada sampai t harus identik dengan versi data penuh.
* **Perturbasi masa depan** — biarkan bar ≤ t, acak semua bar > t (harga,
  wick, arah tren). Hasil ≤ t tidak boleh berubah satu bit pun.

Pemotongan menangkap fungsi yang "mengintip" ujung data (``shift(-k)``,
``groupby().max()`` atas hari yang belum selesai, dan sejenisnya); perturbasi
menangkap fungsi yang membaca masa depan tanpa mengubah panjang data.

Perbandingannya **eksak**, bukan pendekatan: indikator yang kausal menghitung
prefiks yang sama dengan urutan operasi yang sama, jadi bit-nya pun sama. Kalau
salah satu tes di sini merah, itu kebocoran — bukan tes yang rewel (CLAUDE.md).

Padanan JS-nya: ``web/tests/no_lookahead.mjs``.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from xauusd.data import add_session, load_csv
from xauusd.engine import Backtest, Config
from xauusd.indicators import adx, atr, ema, htf_bias, swing_high, swing_low
from xauusd.strategies import REGISTRY
from xauusd.strategies.base import Strategy
from xauusd.strategies.smc import SmartMoney

FIXTURE = Path(__file__).resolve().parents[1] / "web" / "tests" / "fixture.csv.gz"
OHLC = ["open", "high", "low", "close"]
SIGNAL_COLS = ["side", "sl", "tp", "inv_level"]

# 8.000 bar ≈ 12 minggu: cukup untuk EMA50 di H4 (≈ 8 hari) matang, cukup untuk
# tiap strategi menghasilkan sinyal, dan tetap cepat.
BARS = 8000


# ------------------------------------------------------------------ data uji
@pytest.fixture(scope="module")
def base() -> pd.DataFrame:
    """Fixture paritas yang sama dengan yang dipakai sisi JS — dua bahasa, satu data."""
    return load_csv(FIXTURE, source_tz="UTC").iloc[:BARS].copy()


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Persiapan yang sama dengan ``Backtest.__init__`` sebelum ``generate``."""
    out = add_session(df)
    out["atr"] = atr(out, 14)
    return out


def perturb(df: pd.DataFrame, t: int, seed: int) -> pd.DataFrame:
    """Ganti semua bar > t dengan OHLC acak yang tetap konsisten (low ≤ o,c ≤ high).

    Mode-nya bergantian supaya yang diacak bukan cuma noise kecil: lompatan
    harga besar (memicu sweep/breakout palsu), tren kuat berlawanan (membalik
    bias HTF), dan rentang sempit (memicu "konsolidasi").
    """
    rng = np.random.default_rng(seed)
    out = df.copy()
    m = len(df) - t - 1
    if m <= 0:
        return out
    level = float(df["close"].iat[t])
    mode = seed % 3
    if mode == 0:      # lompatan + volatilitas liar
        steps = rng.normal(0, 6.0, m)
        level *= rng.choice([0.9, 1.1])
    elif mode == 1:    # tren kuat ke satu arah
        steps = rng.normal(rng.choice([-1.5, 1.5]), 1.0, m)
    else:              # pasar diam: rentang sangat sempit
        steps = rng.normal(0, 0.05, m)
    close = level + np.cumsum(steps)
    open_ = np.concatenate([[level + rng.normal(0, 3.0)], close[:-1]])
    wick = np.abs(rng.normal(0, 2.0 if mode != 2 else 0.02, (2, m)))
    out.iloc[t + 1:, out.columns.get_loc("open")] = open_
    out.iloc[t + 1:, out.columns.get_loc("close")] = close
    out.iloc[t + 1:, out.columns.get_loc("high")] = np.maximum(open_, close) + wick[0]
    out.iloc[t + 1:, out.columns.get_loc("low")] = np.minimum(open_, close) - wick[1]
    return out


def cut_points(df: pd.DataFrame, extra=()) -> list[int]:
    """Titik potong: acak + batas H1/H4/hari WIB/UTC (tempat resample dan groupby
    paling mungkin bocor) + titik dari pemanggil (mis. bar sinyal)."""
    rng = np.random.default_rng(2026)
    n = len(df)
    lo = 300  # biar indikator lambat sudah punya nilai
    picks = set(rng.integers(lo, n - 5, 12).tolist())
    idx = df.index
    wib = idx.tz_convert("Asia/Jakarta")
    for boundary in (
        np.flatnonzero((idx.minute == 0) & (idx.hour % 4 == 0)),   # awal periode H4
        np.flatnonzero(idx.minute == 0),                            # awal periode H1
        np.flatnonzero((wib.hour == 0) & (wib.minute == 0)),        # awal hari WIB
        np.flatnonzero((idx.hour == 0) & (idx.minute == 0)),        # awal hari UTC
    ):
        boundary = boundary[(boundary > lo) & (boundary < n - 5)]
        for b in rng.choice(boundary, size=min(3, len(boundary)), replace=False):
            picks.update({int(b) - 1, int(b), int(b) + 1})
    for e in extra:
        if lo <= e < n - 1:
            picks.update({e - 1, e, e + 1, e + 2})
    return sorted(picks)


def assert_prefix_equal(full, part, t: int, label: str) -> None:
    """Nilai 0..t harus identik bit-per-bit (NaN di posisi sama dianggap sama)."""
    a = np.asarray(full)[: t + 1]
    b = np.asarray(part)[: t + 1]
    assert a.shape == b.shape, label
    if a.dtype.kind in "fc" or b.dtype.kind in "fc":
        a, b = a.astype(float), b.astype(float)
        same = (a == b) | (np.isnan(a) & np.isnan(b))
    else:
        same = a == b
    if not same.all():
        k = int(np.flatnonzero(~same.reshape(len(same), -1).all(axis=1))[0])
        raise AssertionError(
            f"{label}: kebocoran — nilai di bar {k} (≤ t={t}) berubah: "
            f"{a[k]!r} (data penuh) vs {b[k]!r}"
        )


# ------------------------------------------------- indikator dan bias H4/H1
INDICATORS = {
    "ema20": lambda d: ema(d["close"], 20),
    "ema50": lambda d: ema(d["close"], 50),
    "atr14": lambda d: atr(d, 14),
    "adx14": lambda d: adx(d, 14),
    "swing_high": lambda d: swing_high(d),
    "swing_low": lambda d: swing_low(d),
    "bias_h4": lambda d: htf_bias(d, "4h"),
    "bias_h1": lambda d: htf_bias(d, "1h"),
    "smc_pool_high": lambda d: SmartMoney._liquidity_pools(add_session(d))[0],
    "smc_pool_low": lambda d: SmartMoney._liquidity_pools(add_session(d))[1],
}


@pytest.mark.parametrize("name", list(INDICATORS))
def test_indicator_prefix_is_independent_of_future(base, name):
    fn = INDICATORS[name]
    full = fn(base)
    for k, t in enumerate(cut_points(base)):
        assert_prefix_equal(full, fn(base.iloc[: t + 1]), t, f"{name} potong@{t}")
        assert_prefix_equal(full, fn(perturb(base, t, k)), t, f"{name} perturbasi@{t}")


@pytest.mark.parametrize("rule", ["4h", "1h"])
def test_htf_bias_only_uses_closed_periods(base, rule):
    """Bias pada bar M15 di periode HTF P sama persis dengan bias yang dihitung
    dari data yang berhenti tepat sebelum P dibuka — jadi periode P sendiri
    (yang belum tutup) tidak ikut menentukan."""
    bias = htf_bias(base, rule)
    starts = np.flatnonzero(base.index == base.index.floor(rule))
    rng = np.random.default_rng(4)
    for s in rng.choice(starts[(starts > 300) & (starts < len(base) - 20)], 25, replace=False):
        end = s + int(np.flatnonzero(base.index[s:] >= base.index[s] + pd.Timedelta(rule))[0])
        # Data yang hanya sampai bar terakhir periode SEBELUMNYA, lalu periode P
        # diisi harga acak: bias di sepanjang P tidak boleh bergeser.
        noisy = perturb(base, s - 1, int(s))
        got = htf_bias(noisy, rule).iloc[s:end]
        assert (got == bias.iloc[s:end]).all(), f"bias {rule} periode {base.index[s]}"
        # Dan bias itu konstan di dalam satu periode — tidak berubah per bar M15.
        assert got.nunique() == 1, f"bias {rule} berubah di tengah periode {base.index[s]}"


# ------------------------------------------------------------- sinyal strategi
@pytest.mark.parametrize("name", list(REGISTRY))
def test_strategy_signals_prefix_is_independent_of_future(base, name):
    strat = REGISTRY[name]()
    prepared = prepare(base)
    full = strat.generate(prepared)
    signal_bars = np.flatnonzero(full["side"].to_numpy() != 0)
    assert len(signal_bars) >= 3, f"{name}: data uji tidak menghasilkan cukup sinyal"
    # Semua bar sinyal sudah diuji di test_signal_at_last_closed_bar_…; di sini
    # cukup sampel, supaya suite tetap cepat di CI.
    picked = np.random.default_rng(5).choice(signal_bars, min(12, len(signal_bars)), replace=False)
    points = cut_points(base, extra=sorted(picked.tolist()))

    for k, t in enumerate(points):
        for how, df in (("potong", base.iloc[: t + 1]), ("perturbasi", perturb(base, t, k))):
            s = REGISTRY[name]()
            got = s.generate(prepare(df))
            for col in SIGNAL_COLS:
                assert_prefix_equal(full[col], got[col], t, f"{name}.{col} {how}@{t}")
            if hasattr(s, "invalidate"):
                # Keputusan exit "invalidated" di bar ≤ t juga tidak boleh bergeser.
                pdf = prepare(df)
                for i in range(max(0, t - 8), t + 1):
                    for side in (1, -1):
                        assert s.invalidate(pdf, i, side) == strat.invalidate(
                            prepared, i, side
                        ), f"{name}.invalidate {how}@{t} bar {i}"


@pytest.mark.parametrize("name", list(REGISTRY))
def test_signal_at_last_closed_bar_matches_full_history(base, name):
    """Kasus briefing: sinyal yang dilihat di bar terakhir data sama dengan sinyal
    yang kelak tercatat di bar itu ketika datanya sudah lebih panjang."""
    full = REGISTRY[name]().generate(prepare(base))
    for t in np.flatnonzero(full["side"].to_numpy() != 0):
        last = REGISTRY[name]().generate(prepare(base.iloc[: t + 1])).iloc[-1]
        assert last["side"] == full["side"].iat[t]
        for col in ("sl", "tp", "inv_level"):
            a, b = last[col], full[col].iat[t]
            assert a == b or (np.isnan(a) and np.isnan(b)), f"{name}.{col} @ {t}"


# --------------------------------------------------------------------- engine
ENGINE_CONFIGS = {
    "default": {},
    # undersized="min" membuat hampir semua setup jadi trade → lebih banyak keputusan diuji.
    "min_lot": {"undersized_policy": "min", "partial_at_r": None},
}


def _closed_by(bt: Backtest, stamp) -> list[tuple]:
    return [
        (t.entry_time, t.exit_time, t.side, t.entry, t.exit, t.sl, t.tp, t.lot, t.pnl,
         t.exit_reason, len(t.fills))
        for t in bt.trades if t.exit_time <= stamp
    ]


@pytest.mark.parametrize("cfg_name", list(ENGINE_CONFIGS))
@pytest.mark.parametrize("name", list(REGISTRY))
def test_backtest_decisions_up_to_t_ignore_the_future(base, name, cfg_name):
    """Trade yang sudah selesai sampai bar t, serta balance/equity sampai t,
    tidak boleh berubah saat bar > t diacak."""
    cfg = ENGINE_CONFIGS[cfg_name]
    full = Backtest(base, REGISTRY[name](), Config(**cfg)).run()
    assert full.trades, f"{name}/{cfg_name}: tidak ada trade untuk diuji"
    exits = [base.index.get_loc(t.exit_time) for t in full.trades]
    entries = [base.index.get_loc(t.entry_time) for t in full.trades]
    rng = np.random.default_rng(9)
    points = sorted(set(rng.choice(exits + entries, min(15, len(exits)), replace=False).tolist())
                    | set(rng.integers(500, len(base) - 5, 5).tolist()))

    for k, t in enumerate(points):
        stamp = base.index[t]
        noisy = Backtest(perturb(base, t, k), REGISTRY[name](), Config(**cfg)).run()
        assert _closed_by(noisy, stamp) == _closed_by(full, stamp), f"{name}/{cfg_name} trade @ {t}"
        assert_prefix_equal(full.balance_curve, noisy.balance_curve, t, f"{name} balance @ {t}")
        assert_prefix_equal(full.equity_curve, noisy.equity_curve, t, f"{name} equity @ {t}")

        # Pemotongan: bar t sendiri ditutup paksa (end_of_data), jadi yang
        # dibandingkan hanya sampai t − 1.
        cut = Backtest(base.iloc[: t + 1], REGISTRY[name](), Config(**cfg)).run()
        prev = base.index[t - 1]
        assert _closed_by(cut, prev) == _closed_by(full, prev), f"{name}/{cfg_name} potong @ {t}"
        assert_prefix_equal(full.equity_curve, cut.equity_curve, t - 1, f"{name} equity potong @ {t}")


@pytest.mark.parametrize("name", list(REGISTRY))
def test_every_entry_is_next_bar_open_after_signal(base, name):
    """Tiap trade: sinyal ada di bar i−1, entry di stempel bar i dengan harga
    open bar i (+ spread untuk buy, + slippage searah), SL dari sinyal i−1. TP dari
    sinyal i−1, atau kelipatan jarak SL dari entry bila strategi mengisi `tp_rr`."""
    # BE/trailing dimatikan karena Trade.sl mencatat SL terakhir setelah digeser.
    cfg = Config(undersized_policy="min", spread=0.3, slippage=0.05,
                 breakeven_at_r=None, trail_at_r=None)
    bt = Backtest(base, REGISTRY[name](), cfg).run()
    assert bt.trades
    sig = bt.signals
    for trade in bt.trades:
        i = base.index.get_loc(trade.entry_time)
        assert i >= 1
        assert sig["side"].iat[i - 1] == trade.side
        assert trade.sl == sig["sl"].iat[i - 1]
        expected = base["open"].iat[i] + (cfg.spread if trade.side == 1 else 0) + trade.side * cfg.slippage
        assert trade.entry == pytest.approx(expected, abs=1e-12)
        if name == "smc":
            assert "tp_rr" not in sig and trade.tp == sig["tp"].iat[i - 1]
        else:
            risk = trade.side * (expected - trade.sl) + cfg.slippage
            target = expected + trade.side * 1.5 * risk
            if name == "trend" and trade.side * (sig["tp_level"].iat[i - 1] - target) > 0:
                target = sig["tp_level"].iat[i - 1]
            assert trade.tp == pytest.approx(target, abs=1e-9)
        # Ambang RR 1,5 tetap berlaku untuk semua trade, sesudah spread dan slippage.
        assert trade.side * (trade.tp - expected) >= 1.5 * (trade.side * (expected - trade.sl) + cfg.slippage) - 1e-8
        assert trade.exit_time > trade.entry_time or trade.bars_held == 0


class _At(Strategy):
    name = "at"

    def __init__(self, at, side, sl, tp):
        self.at, self.side, self.sl, self.tp = at, side, sl, tp

    def generate(self, df):
        sig = self.empty_signals(df)
        sig.iloc[self.at] = [self.side, self.sl, self.tp, np.nan]
        return sig


def _bars(rows, start="2026-03-02 07:00"):
    idx = pd.date_range(start, periods=len(rows), freq="15min", tz="UTC")
    arr = np.asarray(rows, dtype=float)
    return pd.DataFrame({"open": arr[:, 0], "high": arr[:, 1], "low": arr[:, 2],
                         "close": arr[:, 3], "volume": 1}, index=idx)


_PLAIN = dict(initial_equity=50_000.0, spread=0.0, commission_per_lot=0.0, partial_at_r=None,
              breakeven_at_r=None, trail_at_r=None, time_stop_bars=None)


def test_signal_on_last_bar_is_never_filled():
    """Sinyal di bar terakhir belum punya 'open berikutnya' — tidak boleh jadi trade."""
    df = _bars([(4000, 4001, 3999, 4000)] * 4)
    bt = Backtest(df, _At(3, 1, 3990.0, 4030.0), Config(**_PLAIN)).run()
    assert bt.trades == []


def test_entry_uses_next_open_not_signal_close():
    """Close bar sinyal 4001, open bar berikutnya 4020 (gap). Entry harus 4020;
    kalau engine diam-diam memakai close bar sinyal, entry-nya 4001."""
    df = _bars([
        (4000, 4002, 3998, 4001),
        (4020, 4021, 4019, 4020),
        (4020, 4021, 4019, 4020),
    ])
    bt = Backtest(df, _At(0, 1, 3990.0, 4080.0), Config(**_PLAIN)).run()
    assert bt.trades[0].entry == 4020.0
    assert bt.trades[0].entry_time == df.index[1]


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("variant", ["plain", "partial", "costs", "entry_bar"])
def test_bar_touching_both_sl_and_tp_counts_as_sl(side, variant):
    """Data M15 tidak memberi tahu mana yang duluan; SL selalu dianggap kena."""
    cfg = dict(_PLAIN)
    if variant == "partial":
        cfg.update(partial_at_r=1.0, breakeven_at_r=1.0, trail_at_r=2.0)
    if variant == "costs":
        cfg.update(spread=0.25, commission_per_lot=7.0, slippage=0.1)
    entry = 4000.0
    sl, tp = entry - side * 5.0, entry + side * 20.0
    # Bar entry tenang, lalu satu bar yang rentangnya mencakup SL dan TP (dengan
    # margin melebihi spread, supaya keduanya pasti tersentuh dari sisi mana pun).
    rows = [(4000, 4001, 3999, 4000), (entry, entry + 1, entry - 1, entry)]
    wide = (entry, entry + 30, entry - 30, entry + side * 3)
    if variant == "entry_bar":
        rows[1] = wide   # bar entry itu sendiri yang menyentuh keduanya
    else:
        rows.append(wide)
    rows.append((4000, 4001, 3999, 4000))
    df = _bars(rows)
    bt = Backtest(df, _At(0, side, sl, tp), Config(**cfg)).run()
    trade = bt.trades[0]
    assert trade.exit_reason == "sl", (variant, side, trade.exit_reason)
    assert not any(f["reason"] in ("tp", "partial") for f in trade.fills)
    assert trade.exit == pytest.approx(sl - side * cfg.get("slippage", 0.0))
    assert trade.r < 0
