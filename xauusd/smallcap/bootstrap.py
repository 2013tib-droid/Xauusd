"""Circular moving-block bootstrap per segmen OOS, Wilson interval, ringkasan jalur."""

import math

import numpy as np

from . import BLOCK, SEED


def block_indices(segments, paths, block=BLOCK, seed=SEED):
    """Indeks (paths, n): blok kontigu panjang `block`, melingkar di dalam segmennya.

    Titik awal diambil seragam atas semua unit, sehingga segmen terpilih sebanding
    panjangnya. Jalur dipangkas ke n = jumlah trade OOS yang teramati.
    """
    segments = np.asarray(segments)
    n = len(segments)
    if n == 0:
        raise ValueError("tidak ada unit")
    if np.any(np.diff(segments) < 0):
        raise ValueError("segmen harus non-menurun")
    starts_of = {}
    lens_of = {}
    for s in np.unique(segments):
        pos = np.flatnonzero(segments == s)
        starts_of[s], lens_of[s] = pos[0], len(pos)
    seg_start = np.array([starts_of[s] for s in segments])
    seg_len = np.array([lens_of[s] for s in segments])
    rng = np.random.Generator(np.random.PCG64(seed))
    nblocks = -(-n // block)
    first = rng.integers(0, n, size=(paths, nblocks))
    off = np.arange(block)
    s0, ln = seg_start[first], seg_len[first]
    local = (first - s0)[..., None] + off
    idx = s0[..., None] + local % ln[..., None]
    return idx.reshape(paths, nblocks * block)[:, :n]


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    # k = 0 dan k = n diberi batas eksak: float bisa membuat interval tak membungkus p.
    return (0.0 if k == 0 else max(0.0, c - h), 1.0 if k == n else min(1.0, c + h))


def probability(hit, censored):
    """Probabilitas empiris + batas yang menghitung jalur censored sebagai kena DAN tidak."""
    n = len(hit)
    definite = int(np.sum(hit & ~censored))
    upper = int(np.sum(hit | censored))
    return {
        "p": float(np.mean(hit)), "wilson95": wilson(int(np.sum(hit)), n),
        "bound_low": definite / n, "bound_high": upper / n,
        "bound_low_wilson95": wilson(definite, n)[0], "bound_high_wilson95": wilson(upper, n)[1],
    }


def pct(x):
    return {f"p{q}": float(np.percentile(x, q)) for q in (5, 50, 95)}
