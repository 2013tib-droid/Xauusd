"""Oracle skalar peninjau B16, ditulis dari teks dokumen, bukan dari simulate.py.

Sumber aturan:
- preregistrasi: sizing = base rate x ekuitas likuidasi pra-entry (x multiplier DD untuk adaptive,
  1,00 / 0,75 di [10%, 20%) / 0,50 di >= 20%), floor ke lot_step setelah stop diberi harga dengan
  harga sisi eksekusi dan biaya, skip (bukan trade nol) di bawah lot minimum;
- docs/SMALL_CAPITAL_SIMULATOR.md: long masuk di ask + slippage, keluar di bid - slippage (short
  dibalik); stop adalah level sisi eksekusi; risiko per lot = (jarak fill entry ke stop + slippage
  keluar) x kontrak + komisi dua sisi; skip MARGIN bila margin di mid entry > ekuitas pra-entry;
  stop-out dinilai di mark terburuk, margin short dinilai ulang di harga mark itu, long memakai
  margin entry; HWM dinaikkan mark terbaik dulu, lalu mark terburuk, lalu exit; ambang 50% =
  0,5 x modal awal; ruin = stop-out atau ekuitas <= 0; censored bila spread stress membuat harga
  tutup di mark adverse menyentuh stop pada unit yang aslinya bukan STOP.

Loop Python biasa, satu jalur sekali jalan. Lambat, sengaja mudah dibaca.
"""
import math

DD_STEPS = ((0.20, 0.50), (0.10, 0.75))


def multiplier(dd):
    for edge, m in DD_STEPS:
        if dd >= edge:
            return m
    return 1.0


def fill(mid, spread, side, entering, spread_mult, slip):
    sgn = side if entering else -side
    return mid + sgn * (spread_mult * 0.5 * spread + slip)


def run_path(units, spec, rate, policy, stress, eq0=100.0):
    slip = spec.slippage * stress.slippage
    comm = spec.commission_per_lot_side * stress.commission
    lev = spec.leverage * stress.leverage
    k = stress.spread
    step = spec.lot_step
    min_steps = round(spec.min_lot / step)
    max_steps = math.floor(spec.max_lot / step + 1e-9)
    eq = hwm = float(eq0)
    max_dd = 0.0
    alive = True
    out = dict(lots=[], skips={"MIN_LOT": 0, "MARGIN": 0, "RUINED": 0}, executed=0, wins=0, losses=0,
               stop_out=False, hit50=False, censored=False, streak=0, max_streak=0, planned_pct=[])

    def mark(v):
        nonlocal max_dd
        if hwm > 0:
            max_dd = max(max_dd, (hwm - v) / hwm)

    for u in units:
        s = u.side
        if not alive:
            out["skips"]["RUINED"] += 1
            out["lots"].append(0.0)
            continue
        dd = (hwm - eq) / hwm if hwm > 0 else 0.0
        budget = rate * eq * (multiplier(dd) if policy == "adaptive" else 1.0)
        entry = fill(u.entry_mid, u.entry_spread, s, True, k, slip)
        per_lot = (s * (entry - u.stop) + slip) * spec.contract_size + 2 * comm
        n = math.floor(budget / (per_lot * step) + 1e-9) if per_lot > 0 else 0
        n = min(n, max_steps)
        lots = n * step
        if n < min_steps:
            out["skips"]["MIN_LOT"] += 1
            out["lots"].append(0.0)
            continue
        if lots * spec.contract_size * u.entry_mid / lev > eq:
            out["skips"]["MARGIN"] += 1
            out["lots"].append(0.0)
            continue
        oz = lots * spec.contract_size
        fin = u.nights * spec.financing_per_lot_night * lots
        costs = 2 * comm * lots + fin
        adv = fill(u.adverse_mid, u.adverse_spread, s, False, k, slip)
        fav = fill(u.favorable_mid, u.favorable_spread, s, False, k, slip)
        ex = fill(u.exit_mid, u.exit_spread, s, False, k, slip)
        worst = eq + s * (adv - entry) * oz - costs
        best = eq + s * (fav - entry) * oz - costs
        final = eq + s * (ex - entry) * oz - costs
        mark_price = u.entry_mid if s == 1 else max(u.entry_mid, adv)
        margin = lots * spec.contract_size * mark_price / lev
        so = worst <= 0 or (margin > 0 and worst / margin * 100 <= spec.stop_out_level)
        if so:
            final = worst
        trigger = u.adverse_mid - s * k * 0.5 * u.adverse_spread
        if (s * (trigger - u.stop) <= 0 and u.exit_reason != "STOP") or u.censored:
            out["censored"] = True
        hwm = max(hwm, best)
        mark(worst)
        out["hit50"] |= worst <= 0.5 * eq0
        mark(final)
        out["hit50"] |= final <= 0.5 * eq0
        hwm = max(hwm, final)
        pnl = final - eq
        if abs(pnl) < 1e-9:
            pnl = 0.0
        out["planned_pct"].append(lots * per_lot / eq * 100)
        out["lots"].append(lots)
        out["executed"] += 1
        out["wins"] += pnl > 0
        out["losses"] += pnl < 0
        out["streak"] = out["streak"] + 1 if pnl < 0 else 0
        out["max_streak"] = max(out["max_streak"], out["streak"])
        out["stop_out"] |= so
        eq = final
        if so or eq <= 0:
            alive = False
    out.update(terminal=eq, max_dd=max_dd, ruin=out["stop_out"] or eq <= 0)
    return out


def reference_blocks(segments, paths, block, seed):
    """Circular moving-block per segmen dari teks preregistrasi, loop biasa.

    Titik awal blok diambil seragam atas semua posisi (PCG64 `integers(0, n)`), blok melingkar di
    dalam segmen titik awalnya, jalur dipangkas ke n.
    """
    import numpy as np
    segments = list(segments)
    n = len(segments)
    rng = np.random.Generator(np.random.PCG64(seed))
    nb = -(-n // block)
    first = rng.integers(0, n, size=(paths, nb))
    rows = []
    for p in range(paths):
        row = []
        for b in range(nb):
            st = int(first[p, b])
            members = [i for i, sg in enumerate(segments) if sg == segments[st]]
            j = members.index(st)
            row += [members[(j + q) % len(members)] for q in range(block)]
        rows.append(row[:n])
    return rows
