"""Independent reference calculations. Written from the indicator definitions,
not from the candidate code. Array-at-once style, so a streaming-state defect in
the candidate cannot be mirrored here by construction."""
from datetime import timedelta
from fractions import Fraction
from statistics import pstdev


def ema(xs, n):
    out, v = [], None
    for i, x in enumerate(xs):
        v = x if v is None else v + (x - v) * 2 / (n + 1)
        out.append(v if i + 1 >= n else None)
    return out


def wilder(xs, n):
    """Wilder smoothing seeded with the simple mean of the first n inputs."""
    out, v = [], None
    for i, x in enumerate(xs):
        if x is None:
            out.append(None)
            continue
        if v is None:
            k = sum(1 for y in xs[: i + 1] if y is not None)
            if k == n:
                v = sum(y for y in xs[: i + 1] if y is not None) / n
        else:
            v = v + (x - v) / n
        out.append(v)
    return out


def true_range(h, l, c):
    return [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
                            for i in range(1, len(h))]


def adx(h, l, c, n):
    tr = true_range(h, l, c)
    pdm, mdm, trs = [None], [None], [None]
    for i in range(1, len(h)):
        up, dn = h[i] - h[i - 1], l[i - 1] - l[i]
        pdm.append(up if up > max(0, dn) else 0.0)
        mdm.append(dn if dn > max(0, up) else 0.0)
        trs.append(tr[i])
    sp, sm, st = wilder(pdm, n), wilder(mdm, n), wilder(trs, n)
    dx = []
    for p, m, t in zip(sp, sm, st):
        if t is None:
            dx.append(None)
            continue
        pdi = 100 * p / t if t else 0
        mdi = 100 * m / t if t else 0
        dx.append(100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0)
    return wilder(dx, n)


def ltf(candles, cfg):
    o = [b.bid for b in candles]
    h, l, c = [x.high for x in o], [x.low for x in o], [x.close for x in o]
    atr = wilder(true_range(h, l, c), cfg.atr_period)
    res = dict(ema_fast=ema(c, cfg.ema_fast), ema_slow=ema(c, cfg.ema_slow), atr=atr,
               adx=adx(h, l, c, cfg.adx_period), bb_upper=[], bb_lower=[], donchian_high=[],
               donchian_low=[], contraction=[], expansion=[])
    n, d, lb = cfg.bollinger_period, cfg.donchian_period, cfg.volatility_lookback
    for i in range(len(c)):
        if i + 1 >= n:
            m, w = sum(c[i + 1 - n:i + 1]) / n, cfg.bollinger_multiplier * pstdev(c[i + 1 - n:i + 1])
            res["bb_upper"].append(m + w)
            res["bb_lower"].append(m - w)
        else:
            res["bb_upper"].append(None)
            res["bb_lower"].append(None)
        res["donchian_high"].append(max(h[i - d:i]) if i >= d else None)
        res["donchian_low"].append(min(l[i - d:i]) if i >= d else None)
        hist = [a for a in atr[:i] if a is not None]  # ATR values strictly before bar i
        if len(hist) >= lb + 1:
            prior, base = hist[-1], sum(hist[-lb - 1:-1]) / lb
            res["contraction"].append(prior / base)
            res["expansion"].append(atr[i] / prior)
        else:
            res["contraction"].append(None)
            res["expansion"].append(None)
    return res


def hourly(candles, minutes, cfg):
    """Complete H1 bars built only from the given LTF bars, keyed by H1 close."""
    groups = {}
    for b in candles:
        key = b.opens_at.replace(minute=0)
        groups.setdefault(key, []).append(b.bid)
    hours = [(k + timedelta(hours=1), v) for k, v in sorted(groups.items()) if len(v) == 60 // minutes]
    h = [max(x.high for x in v) for _, v in hours]
    l = [min(x.low for x in v) for _, v in hours]
    c = [v[-1].close for _, v in hours]
    ef, es, ad = ema(c, cfg.ema_fast), ema(c, cfg.ema_slow), adx(h, l, c, cfg.adx_period)
    return {close: dict(h1_ema_fast=ef[i], h1_ema_slow=es[i], h1_adx=ad[i], ohlc=(hours[i][1][0].open, h[i], l[i], c[i]))
            for i, (close, _) in enumerate(hours)}


def lot(equity, risk_pct, distance, slippage, commission, step, lo, hi, contract=100):
    """Largest lot multiple whose round-turn loss stays within the budget."""
    budget = Fraction(str(equity)) * Fraction(str(risk_pct)) / 100
    per = (Fraction(str(distance)) + Fraction(str(slippage))) * contract + Fraction(str(commission))
    k = 0
    stepf, cap = Fraction(str(step)), Fraction(str(hi))
    # Linear search from a float estimate keeps the oracle independent of floor-division tricks.
    k = max(0, int(float(budget / per / stepf)) - 2)
    while (k + 1) * stepf * per <= budget and (k + 1) * stepf <= cap:
        k += 1
    value = k * stepf
    return None if value < Fraction(str(lo)) else value
