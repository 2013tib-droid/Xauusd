"""R0 development, khusus bar bid yang sudah dipetakan ke UTC. Tanpa I/O pasar."""

from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal

from xauusd.kualifikasi.bar import agregasi, periksa_m1
from xauusd.kualifikasi.manifest import digest
from .masukan import SISI, _stempel


def _bid(bar):
    prices = tuple(getattr(bar, side) for side in SISI)
    if not all(isinstance(v, Decimal) and v.is_finite() and v > 0 for v in prices):
        raise ValueError("harga bid harus Decimal positif berhingga")
    o, h, l, c = prices
    if not l <= min(o, c) <= max(o, c) <= h:
        raise ValueError("OHLC tidak konsisten")
    return tuple(format(v, "f") for v in prices)


def _reference(bars, start, end):
    index = {}
    for b in bars:
        t = _stempel(b.ts, "M15")
        if (not start <= t < end or t.minute % 15 or t.second or t.microsecond
                or t in index or (index and t < next(reversed(index)))):
            raise ValueError("stempel referensi M15 tidak sah")
        index[t] = _bid(b)
    return index


def normalisasi_dev(m1, mulai, akhir, *, m15=None, penutupan=()):
    """Kembalikan bar diagnostik dan manifest. Tidak mengarang ask atau mengisi gap."""
    a, b = _stempel(mulai, "mulai"), _stempel(akhir, "akhir")
    if (not datetime(2020, 1, 1, tzinfo=timezone.utc) <= a < b <= datetime(2023, 1, 1, tzinfo=timezone.utc)
            or any(t.second or t.microsecond for t in (a, b))):
        raise ValueError("jendela development tidak sah")
    bars = list(m1)
    for bar in bars:
        _stempel(bar.ts, "M1")
        _bid(bar)
    check = periksa_m1(bars, a, b, penutupan)
    errors = {x.kode for x in check.temuan} - {"GAP_TIDAK_TERKLASIFIKASI"}
    if errors:
        raise ValueError(sorted(errors))
    manifest = {"qualified": False, "partition": "development", "side": "BID",
                "window": [a.isoformat(), b.isoformat()], "missing_m1": check.menit_hilang,
                "m15_comparison": "PENDING",
                "m1_sha256": digest([(x.ts.isoformat(), _bid(x)) for x in bars])}
    frames = {}
    for tf in (5, 15):
        rows = agregasi(bars, tf, a, b, penutupan)
        frames[tf] = rows
        manifest[f"M{tf}"] = {
            "counts": dict(Counter(x.status for x in rows)),
            "sha256": digest([(x.ts.isoformat(), _bid(x), x.status, x.n_m1, x.n_diharapkan) for x in rows]),
        }
    if m15 is not None:
        ref = _reference(m15, a, b)
        full = {x.ts: _bid(x) for x in frames[15] if x.status == "LENGKAP"}
        common = ref.keys() & full.keys()
        manifest["m15_comparison"] = {
            "reference_sha256": digest([(t.isoformat(), v) for t, v in ref.items()]),
            "compared": len(common), "missing_reference": len(full.keys() - ref.keys()),
            "without_complete_m1": len(ref.keys() - full.keys()),
            "mismatch": sum(tuple(map(Decimal, full[t])) != tuple(map(Decimal, ref[t])) for t in common),
        }
    return frames, manifest
