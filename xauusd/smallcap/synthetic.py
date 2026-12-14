"""Aliran unit SINTETIS untuk uji mekanika. Bukan data pasar, bukan bukti edge.

`make_units` mengembalikan `SyntheticStream`: tuple unit yang membawa parameter generator
dan hash isinya. Mode sintetis di `run.evaluate` hanya menerima aliran yang lolos
`verify_synthetic`, yaitu aliran yang bisa dibangkitkan ulang dari parameter itu dan
hasilnya identik byte-per-nilai. Data lain (misalnya ekspor broker yang belum qualified)
tidak bisa diberi label SYNTHETIC hanya dengan menambah flag.
"""

import math
from datetime import datetime, timedelta, timezone

import numpy as np

from .units import Unit, units_digest

# v2 (LOW-1b): exit STOP dibulatkan ke sen yang PASTI menyentuh stop di harga tutup. v1 membulatkan
# stop + ½ spread ke 2 desimal, sehingga 58/116 unit STOP berselisih ±0,005 dari stop.
GENERATOR = "xauusd.smallcap.synthetic.make_units/v2"
DEFAULTS = dict(n=300, win_rate=0.6, rr=1.5, stop_mean=3.0, stop_sd=1.0, spread=0.25,
                segments=4, seed=7, price=2650.0, folds=1)


class SyntheticStream(tuple):
    """Tuple unit sintetis + bukti asal (parameter generator dan SHA-256 isi)."""

    def __new__(cls, units, params, digest):
        obj = super().__new__(cls, units)
        obj.params = dict(params)
        obj.digest = digest
        return obj

    def provenance(self):
        return {"generator": GENERATOR, "params": dict(self.params), "units_sha256": self.digest}


def _generate(n, win_rate, rr, stop_mean, stop_sd, spread, segments, seed, price, folds):
    if not 1 <= folds <= segments:
        raise ValueError("folds harus 1..segments (segmen bersarang di dalam fold)")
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
        if win:
            exit_mid = round(entry + side * dist * rr, 2)
        else:
            # Harga tutup = mid - side x ½ spread harus berada di/ melewati stop: dibulatkan dalam sen.
            exit_mid = (round(stop * 100) + side * math.floor(50 * spread + 1e-9)) / 100
        adverse = (min if side == 1 else max)(entry - side * dist * float(rng.uniform(0.1, 0.9)), exit_mid)
        if not win:
            adverse = exit_mid
        favorable = (max if side == 1 else min)(entry + side * float(rng.uniform(0, 1)) * dist, exit_mid, entry)
        opened = t + timedelta(hours=6 * i)
        out.append(Unit(
            segment=i // per, fold=(i // per) * folds // segments, opened=opened.isoformat(), closed=(opened + timedelta(hours=2)).isoformat(),
            side=side, entry_mid=round(entry, 2), entry_spread=spread, stop=stop,
            exit_mid=round(exit_mid, 2), exit_spread=spread, exit_reason="TARGET" if win else "STOP",
            adverse_mid=(math.floor if side == 1 else math.ceil)(adverse * 100) / 100, adverse_spread=spread, favorable_mid=(math.ceil if side == 1 else math.floor)(favorable * 100) / 100,
            favorable_spread=spread,
        ))
    return out


def make_units(**kw):
    unknown = set(kw) - set(DEFAULTS)
    if unknown:
        raise TypeError(f"parameter tidak dikenal: {sorted(unknown)}")
    params = {**DEFAULTS, **kw}
    units = _generate(**params)
    return SyntheticStream(units, params, units_digest(units))


def verify_synthetic(units):
    """Pastikan `units` benar-benar keluaran generator ini; kalau tidak, PermissionError.

    Tiga syarat: bertipe SyntheticStream, hash isinya cocok dengan hash yang dibawa, dan
    pembangkitan ulang dari parameter yang dibawa menghasilkan hash yang sama.
    """
    if not isinstance(units, SyntheticStream):
        # Aliran jembatan Phase 04 sintetis (fixture 03C -> replay -> unit) membawa bukti asal
        # sendiri dan diverifikasi dengan membangkitkan ulang seluruh rantainya.
        from xauusd.phase04.synthetic import BridgedSyntheticStream, verify_bridged
        if isinstance(units, BridgedSyntheticStream):
            return verify_bridged(units)
        raise PermissionError(
            "Mode sintetis hanya menerima aliran dari synthetic.make_units. Aliran ini tidak membawa "
            "bukti asal sintetis; data pasar tidak boleh diberi label SYNTHETIC.")
    if units_digest(units) != units.digest:
        raise PermissionError("Isi aliran sintetis sudah berubah dari yang dibangkitkan generator.")
    params = units.params
    if set(params) != set(DEFAULTS):
        raise PermissionError("Parameter generator sintetis tidak lengkap atau tidak dikenal.")
    if units_digest(_generate(**params)) != units.digest:
        raise PermissionError("Aliran tidak bisa dibangkitkan ulang dari parameter generatornya.")
    return units.provenance()
