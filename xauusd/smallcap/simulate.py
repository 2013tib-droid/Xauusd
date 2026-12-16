"""Inti simulasi akun, ter-vektorisasi lintas jalur (path).

Satu panggilan mensimulasikan P jalur sekaligus untuk satu akun (base rate + kebijakan)
dan satu skenario stress. Jalur kronologis asli adalah kasus P = 1 dengan indeks 0..n-1.

Urutan per peluang, sesuai preregistrasi:
  1. Ekuitas likuidasi pra-entry (posisi selalu flat karena positions = 1).
  2. Anggaran = base rate x ekuitas (x multiplier drawdown untuk adaptive).
  3. Risiko per lot dihitung dari harga eksekusi entry, level stop, slippage keluar dan
     komisi dua sisi dan allowance carry sintetis; lot dibulatkan KE BAWAH ke lot_step. Di bawah lot minimum -> skip
     MIN_LOT (bukan trade nol, dan risiko tidak pernah dibesarkan untuk mencapai minimum).
  4. Margin yang dibutuhkan > ekuitas -> skip MARGIN.
  5. Mark terburuk yang teramati dinilai pada harga eksekusi penutupan termasuk biaya
     tutup. Margin dinilai ulang di harga mark itu (untuk long dipakai yang lebih besar
     antara margin entry dan margin mark). Margin level <= stop_out_level atau ekuitas <= 0
     -> STOP_OUT paksa di mark itu (konservatif: broker bisa melikuidasi lebih awal di
     harga yang lebih baik).
  6. Exit pada harga eksekusi; komisi dan financing dibebankan.
"""

from decimal import Decimal
from fractions import Fraction
from functools import cache
import math

import numpy as np

from . import INITIAL_EQUITY

SKIP_REASONS = ("MIN_LOT", "MARGIN", "RUINED")


def check_initial_equity(x):
    """LOW-B: modal awal harus angka berhingga > 0 (NaN/inf/0/negatif ditolak)."""
    if isinstance(x, bool) or not isinstance(x, (int, float, np.floating, np.integer)) \
            or not math.isfinite(x) or not x > 0:
        raise ValueError(f"initial_equity harus angka berhingga > 0, bukan {x!r}")


def drawdown_multiplier(dd):
    """1,00 di bawah 10%; 0,75 untuk 10% <= dd < 20%; 0,50 untuk dd >= 20%."""
    return np.where(dd < 0.10, 1.0, np.where(dd < 0.20, 0.75, 0.50))


def _fraction(value):
    # Interpret the shortest round-trip decimal, including adjacent float values.
    return Fraction(str(value))


def simulate(arr, idx, spec, rate, policy, stress, initial_equity=INITIAL_EQUITY):
    """arr: dict array dari units.to_arrays; idx: int array (P, L) indeks unit per jalur."""
    if policy not in ("fixed", "adaptive"):
        raise ValueError("policy harus fixed atau adaptive")
    check_initial_equity(initial_equity)
    if "upstream_skip" in arr and np.any(arr["upstream_skip"][idx]):
        # Unit skip hulu tidak pernah dieksekusi; run.py memisahkannya sebelum memanggil simulate.
        raise ValueError("simulate menerima unit skip hulu: pisahkan dulu (lihat run.chronological)")
    P, L = idx.shape
    cs = spec.contract_size
    step = spec.lot_step
    exact_step = _fraction(step)
    min_steps = math.ceil(_fraction(spec.min_lot) / exact_step)
    max_steps = _fraction(spec.max_lot) // exact_step
    # Canonical decimal grid avoids a second rounding from steps * binary float step.
    if max_steps > np.iinfo(np.int64).max:
        raise ValueError("jumlah lot_step broker melampaui kapasitas simulator")
    # The decimal step has a power-of-ten denominator before reduction.
    step_decimal = Decimal(str(step))
    step_units = step_decimal.as_integer_ratio()
    scale = 10 ** max(0, -step_decimal.as_tuple().exponent)
    step_ticks = step_units[0] * scale // step_units[1]
    carry = arr.get("carry_nights", arr["nights"])
    slip = spec.slippage * stress.slippage
    comm = spec.commission_per_lot_side * stress.commission
    lev = spec.leverage * stress.leverage
    so = spec.stop_out_level

    eq = np.full(P, float(initial_equity))
    hwm = eq.copy()
    min_eq = eq.copy()
    max_dd = np.zeros(P)
    alive = np.ones(P, bool)
    hit50 = np.zeros(P, bool)
    stopped_out = np.zeros(P, bool)
    censored = np.zeros(P, bool)
    streak = np.zeros(P, int)
    max_streak = np.zeros(P, int)
    n_exec = np.zeros(P, int)
    n_win = np.zeros(P, int)
    n_loss = np.zeros(P, int)
    skips = {r: np.zeros(P, int) for r in SKIP_REASONS}
    pnl_sum = np.zeros(P)
    gross_profit = np.zeros(P)
    gross_loss = np.zeros(P)
    lots_sum = np.zeros(P)
    planned_pct = np.full((P, L), np.nan)
    loss_pct = np.full((P, L), np.nan)
    lots_taken = np.zeros((P, L))

    @cache
    def exact_exit_pnl_per_lot(unit):
        # Living paths have only ordinary exits in their history.
        movement = int(arr["side"][unit]) * (
            _fraction(arr["exit_mid"][unit]) - _fraction(arr["entry_mid"][unit])
        )
        spread = _fraction(stress.spread) * (
            _fraction(arr["entry_spread"][unit]) + _fraction(arr["exit_spread"][unit])
        ) / 2
        execution = spread + 2 * _fraction(spec.slippage) * _fraction(stress.slippage)
        commission = 2 * _fraction(spec.commission_per_lot_side) * _fraction(stress.commission)
        financing = int(arr["nights"][unit]) * _fraction(spec.financing_per_lot_night)
        return (movement - execution) * _fraction(cs) - commission - financing

    exact_balances = {}

    def exact_balance(path, end):
        start, balance = exact_balances.get(path, (0, _fraction(initial_equity)))
        for offset in np.flatnonzero(lots_taken[path, start:end]):
            j = start + offset
            balance += _fraction(lots_taken[path, j]) * exact_exit_pnl_per_lot(int(idx[path, j]))
        exact_balances[path] = (end, balance)
        return balance

    @cache
    def exact_best_pnl_per_lot(unit):
        # Mark favorable (sebelum exit) per lot, rumus yang sama dengan `best` di bawah.
        movement = int(arr["side"][unit]) * (
            _fraction(arr["favorable_mid"][unit]) - _fraction(arr["entry_mid"][unit])
        )
        spread = _fraction(stress.spread) * (
            _fraction(arr["entry_spread"][unit]) + _fraction(arr["favorable_spread"][unit])
        ) / 2
        execution = spread + 2 * _fraction(spec.slippage) * _fraction(stress.slippage)
        commission = 2 * _fraction(spec.commission_per_lot_side) * _fraction(stress.commission)
        financing = int(arr["nights"][unit]) * _fraction(spec.financing_per_lot_night)
        return (movement - execution) * _fraction(cs) - commission - financing

    exact_hwms = {}

    def exact_hwm(path, end):
        # Q24-F1: HWM eksak (favorable dulu, lalu exit), mengikuti urutan update `hwm` float.
        start, balance, high = exact_hwms.get(path, (0, _fraction(initial_equity), _fraction(initial_equity)))
        for offset in np.flatnonzero(lots_taken[path, start:end]):
            j = start + offset
            lot = _fraction(lots_taken[path, j])
            unit = int(idx[path, j])
            high = max(high, balance + lot * exact_best_pnl_per_lot(unit))
            balance += lot * exact_exit_pnl_per_lot(unit)
            high = max(high, balance)
        exact_hwms[path] = (end, balance, high)
        return high

    def mark(i, value):
        nonlocal hwm, max_dd, min_eq
        dd = np.where(hwm > 0, (hwm - value) / hwm, 0.0)
        max_dd = np.where(i, np.maximum(max_dd, dd), max_dd)
        min_eq = np.where(i, np.minimum(min_eq, value), min_eq)

    for t in range(L):
        u = idx[:, t]
        side = arr["side"][u]
        half = 0.5 * stress.spread
        entry_px = arr["entry_mid"][u] + side * (half * arr["entry_spread"][u] + slip)
        exit_px = arr["exit_mid"][u] - side * (half * arr["exit_spread"][u] + slip)
        adv_px = arr["adverse_mid"][u] - side * (half * arr["adverse_spread"][u] + slip)
        fav_px = arr["favorable_mid"][u] - side * (half * arr["favorable_spread"][u] + slip)
        stop = arr["stop"][u]

        # Stress yang melebarkan spread bisa memicu stop yang di data asli tidak kena:
        # lintasan itu tidak bisa diselesaikan, jadi dicatat censored (bukan ditebak).
        trigger = arr["adverse_mid"][u] - side * half * arr["adverse_spread"][u]
        unresolved = (side * (trigger - stop) <= 0) & ~arr["is_stop"][u]
        unresolved |= arr["censored"][u].astype(bool)

        dd_now = np.where(hwm > 0, (hwm - eq) / hwm, 0.0)
        mult = np.array(drawdown_multiplier(dd_now), dtype=float) if policy == "adaptive" else 1.0
        # Q24-F1: di dekat ambang 10%/20% multiplier dipilih dari drawdown eksak, bukan float.
        edge = (alive & ((np.abs(dd_now - 0.10) <= 1e-9) | (np.abs(dd_now - 0.20) <= 1e-9))
                if policy == "adaptive" else np.zeros(P, bool))
        for i in np.flatnonzero(edge):
            high = exact_hwm(i, t)
            exact_dd = (high - exact_balance(i, t)) / high if high > 0 else Fraction(0)
            # `budget` dan blok koreksi grid di bawah sama-sama memakai mult[i] ini.
            mult[i] = 1.0 if exact_dd < Fraction(1, 10) else 0.75 if exact_dd < Fraction(1, 5) else 0.5
        budget = rate * eq * mult
        nights = arr["nights"][u]
        allowance = carry[u]
        financing = spec.financing_per_lot_night
        unresolved |= (financing > 0) & (nights > allowance)
        entry_spread = arr["entry_spread"][u]
        entry_mid = arr["entry_mid"][u]
        # Nonnegative terms avoid cancellation from reconstructing entry_px then subtracting stop.
        per_oz = side * (entry_mid - stop) + half * entry_spread + 2 * slip
        per_lot = per_oz * cs + 2 * comm + allowance * max(0, financing)
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            n_steps = np.floor(np.where(per_lot > 0, budget / (per_lot * step), 0))
            ratio = budget / (per_lot * step)
        n_steps = np.clip(n_steps, 0, max_steps).astype(np.int64)
        nearest = np.rint(ratio)
        # Recompute near a grid boundary from the original cost/budget inputs.
        # The tolerance selects the exact calculation only and never promotes a lot.
        with np.errstate(invalid="ignore"):
            near = alive & (nearest >= min_steps) & (nearest <= max_steps) & (
                abs(ratio - nearest) <= 1e-12 * np.maximum(1, abs(nearest))
            )
        for i in np.flatnonzero(near):
            distance = int(side[i]) * (_fraction(entry_mid[i]) - _fraction(stop[i]))
            spread = _fraction(stress.spread) * _fraction(entry_spread[i]) / 2
            exact_slip = _fraction(spec.slippage) * _fraction(stress.slippage)
            exact_comm = _fraction(spec.commission_per_lot_side) * _fraction(stress.commission)
            cost = (distance + spread + 2 * exact_slip) * _fraction(cs) + 2 * exact_comm
            cost += int(allowance[i]) * _fraction(max(0, financing))
            exact_budget = _fraction(rate) * exact_balance(i, t)
            if policy == "adaptive":
                exact_budget *= _fraction(mult[i])
            n_steps[i] = min(max_steps, exact_budget // (cost * exact_step))
        if step_ticks > 0 and max_steps * step_ticks <= 2**53 and scale <= 2**53:
            lots = (n_steps * step_ticks) / scale
        else:
            lots = np.array([float(int(n) * exact_step) for n in n_steps])

        ruined_skip = ~alive
        min_skip = alive & (n_steps < min_steps)
        margin = lots * cs * arr["entry_mid"][u] / lev
        margin_skip = alive & ~min_skip & (margin > eq)
        go = alive & ~min_skip & ~margin_skip
        skips["RUINED"] += ruined_skip
        skips["MIN_LOT"] += min_skip
        skips["MARGIN"] += margin_skip

        size = lots * cs
        fin = nights * financing * lots
        worst = eq + side * (adv_px - entry_px) * size - 2 * comm * lots - fin
        best = eq + side * (fav_px - entry_px) * size - 2 * comm * lots - fin
        # Margin level dinilai dengan margin di harga mark (MT5: kontrak x harga berjalan /
        # leverage). Untuk short, mark adverse > entry sehingga margin membesar dan level
        # turun. Untuk long, margin di entry dipertahankan (lebih besar = konservatif).
        margin_mark = lots * cs * np.maximum(arr["entry_mid"][u], adv_px) / lev
        level = np.where(margin_mark > 0, worst / np.where(margin_mark > 0, margin_mark, 1) * 100, np.inf)
        so_hit = go & ((worst <= 0) | (level <= so))
        final = eq + side * (exit_px - entry_px) * size - 2 * comm * lots - fin
        final = np.where(so_hit, worst, final)

        censored |= go & unresolved
        # Jalur waktu: favorable dulu menaikkan HWM (konservatif untuk adaptive), lalu
        # adverse, lalu exit.
        hwm = np.where(go, np.maximum(hwm, best), hwm)
        mark(go, worst)
        hit50 |= go & (worst <= initial_equity * 0.5)
        mark(go, final)
        hit50 |= go & (final <= initial_equity * 0.5)
        hwm = np.where(go, np.maximum(hwm, final), hwm)

        pnl = np.where(go, final - eq, 0.0)
        # Toleransi floating point: |P&L| < 1e-9 USD adalah trade flat (memutus streak).
        pnl = np.where(np.abs(pnl) < 1e-9, 0.0, pnl)
        planned_pct[:, t] = np.where(go, lots * per_lot / eq * 100, np.nan)
        loss_pct[:, t] = np.where(go & (pnl < 0), -pnl / eq * 100, np.nan)
        lots_taken[:, t] = np.where(go, lots, 0.0)
        n_exec += go
        n_win += go & (pnl > 0)
        n_loss += go & (pnl < 0)
        pnl_sum += pnl
        gross_profit += np.maximum(pnl, 0)
        gross_loss += np.maximum(-pnl, 0)
        lots_sum += np.where(go, lots, 0.0)
        streak = np.where(go & (pnl < 0), streak + 1, np.where(go, 0, streak))
        max_streak = np.maximum(max_streak, streak)

        stopped_out |= so_hit
        eq = np.where(go, final, eq)
        dead = so_hit | (eq <= 0)
        alive &= ~dead

    return {
        "terminal": eq, "max_dd": max_dd, "min_equity": min_eq, "hit50": hit50,
        "ruin": stopped_out | (eq <= 0), "stop_out": stopped_out, "censored": censored,
        "max_streak": max_streak, "executed": n_exec, "wins": n_win, "losses": n_loss,
        "gross_profit": gross_profit, "gross_loss": gross_loss,
        "skips": skips, "pnl_sum": pnl_sum, "lots_sum": lots_sum,
        "planned_pct": planned_pct, "loss_pct": loss_pct, "lots": lots_taken,
    }
