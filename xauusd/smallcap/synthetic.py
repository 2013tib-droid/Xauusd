"""Aliran unit SINTETIS untuk uji mekanika. Bukan data pasar, bukan bukti edge."""

import math
from datetime import datetime, timedelta, timezone

import numpy as np

from .units import Unit


def make_units(n=300, win_rate=0.6, rr=1.5, stop_mean=3.0, stop_sd=1.0, spread=0.25,
               segments=4, seed=7, price=2650.0):
    rng = np.random.Generator(np.random.PCG64(seed))
    t = datetime(2030, 1, 7, 8, tzinfo=timezone.utc)  # tanggal fiktif: jelas bukan histori
    out = []
    per = -(-n // segments)
    for i in range(n):
        side = 1 if rng.random() < 0.5 else -1
        dist = max(0.3, float(rng.normal(stop_mean, stop_sd)))
        entry = round(price + float(rng.normal(0, 5)), 2)
        stop = round(entry - side * dist, 2)
        win = rng.random() < win_rate
        exit_mid = round(entry + side * dist * rr if win else stop + side * 0.5 * spread, 2)
        adverse = (min if side == 1 else max)(entry - side * dist * float(rng.uniform(0.1, 0.9)), exit_mid)
        if not win:
            adverse = exit_mid
        favorable = (max if side == 1 else min)(entry + side * float(rng.uniform(0, 1)) * dist, exit_mid, entry)
        opened = t + timedelta(hours=6 * i)
        out.append(Unit(
            segment=i // per, opened=opened.isoformat(), closed=(opened + timedelta(hours=2)).isoformat(),
            side=side, entry_mid=round(entry, 2), entry_spread=spread, stop=stop,
            exit_mid=round(exit_mid, 2), exit_spread=spread, exit_reason="TARGET" if win else "STOP",
            adverse_mid=(math.floor if side == 1 else math.ceil)(adverse * 100) / 100, adverse_spread=spread, favorable_mid=(math.ceil if side == 1 else math.floor)(favorable * 100) / 100,
            favorable_spread=spread,
        ))
    return out
