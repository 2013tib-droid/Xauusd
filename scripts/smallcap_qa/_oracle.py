"""Oracle skalar independen: ditulis dari teks preregistrasi/dokumen, tanpa menyalin simulate.py.

Konvensi dari dokumen: harga mid + spread; long masuk di ask (mid + spread/2) + slippage, keluar di
bid (mid - spread/2) - slippage; short kebalikannya. `stop` adalah level di sisi eksekusi, sehingga
fill stop = stop -/+ slippage. Komisi per lot per sisi. Financing = malam x tarif per lot (+ = biaya).
"""
from fractions import Fraction
import math


def px(mid, spread, side, entering, half_mult, slip):
    # entering long -> ask + slip; exiting long -> bid - slip; short dibalik.
    sgn = side if entering else -side
    return mid + sgn * (half_mult * 0.5 * spread + slip)


def size_lots(eq, hwm, u, spec, rate, policy, stress):
    slip = spec.slippage * stress.slippage
    comm = spec.commission_per_lot_side * stress.commission
    entry = px(u.entry_mid, u.entry_spread, u.side, True, stress.spread, slip)
    stop_fill = u.stop - u.side * slip
    risk_oz = u.side * (entry - stop_fill)
    risk_lot = risk_oz * spec.contract_size + 2 * comm
    dd = (hwm - eq) / hwm if hwm > 0 else 0.0
    mult = 1.0 if policy == "fixed" else (1.0 if dd < 0.10 else 0.75 if dd < 0.20 else 0.50)
    budget = rate * eq * mult
    ratio = Fraction(budget) / (Fraction(risk_lot) * Fraction(spec.lot_step))
    n = math.floor(ratio)
    n = min(n, math.floor(Fraction(spec.max_lot) / Fraction(spec.lot_step) + Fraction(1, 10**9)))
    return n, ratio, budget, risk_lot, entry


def trade(eq, u, spec, rate, stress, lots, entry):
    slip = spec.slippage * stress.slippage
    comm = spec.commission_per_lot_side * stress.commission
    oz = lots * spec.contract_size
    fin = u.nights * spec.financing_per_lot_night * lots
    ex = px(u.exit_mid, u.exit_spread, u.side, False, stress.spread, slip)
    adv = px(u.adverse_mid, u.adverse_spread, u.side, False, stress.spread, slip)
    final = eq + u.side * (ex - entry) * oz - 2 * comm * lots - fin
    worst = eq + u.side * (adv - entry) * oz - 2 * comm * lots - fin
    return final, worst, adv


def margin_level_at_mark(worst_equity, lots, spec, stress, mark_price):
    """Margin level (%) dengan margin dinilai ulang pada harga mark (MT5: kontrak x harga / leverage)."""
    margin = lots * spec.contract_size * mark_price / (spec.leverage * stress.leverage)
    return worst_equity / margin * 100
