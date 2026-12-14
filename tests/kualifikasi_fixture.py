"""Fixture sintetis Paket 2. Harga deterministik tanpa makna pasar."""
import codecs
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from xauusd.kualifikasi.bar import MT5_HEADER, Bar, dalam_sesi

UTC = timezone.utc


def m1_bars(mulai, akhir, *, lewati=(), duplikat=(), ask=False):
    """Bar M1 tiap menit sesi di [mulai, akhir). Harga naik 0.01 per bar."""
    bars, t, i = [], mulai, 0
    while t < akhir:
        if dalam_sesi(t) and t not in lewati:
            o = Decimal("1800.00") + Decimal(i) / 100
            kw = {}
            if ask:
                kw = dict(ask_open=o + Decimal("0.20"), ask_high=o + Decimal("0.70"),
                          ask_low=o + Decimal("0.10"), ask_close=o + Decimal("0.21"))
            b = Bar(t, o, o + Decimal("0.50"), o - Decimal("0.10"), o + Decimal("0.01"), **kw)
            bars.append(b)
            if t in duplikat:
                bars.append(b)
            i += 1
        t += timedelta(minutes=1)
    return bars


def server_naif(ts_utc, zona):
    if zona == "NY+7":
        from zoneinfo import ZoneInfo
        return ts_utc.astimezone(ZoneInfo("America/New_York")).replace(tzinfo=None) + timedelta(hours=7)
    from zoneinfo import ZoneInfo
    return ts_utc.astimezone(ZoneInfo(zona)).replace(tzinfo=None)


def mt5_bytes(stempel_server, encoding="UTF-16LE-BOM", ekor=""):
    baris = [MT5_HEADER]
    for k, s in enumerate(stempel_server):
        o = 1800 + k / 100
        baris.append(f"{s:%Y.%m.%d}\t{s:%H:%M:%S}\t{o:.2f}\t{o + 0.5:.2f}\t{o - 0.1:.2f}\t{o + 0.01:.2f}\t{10 + k}\t0\t25")
    teks = "\r\n".join(baris) + "\r\n" + ekor
    if encoding == "UTF-16LE-BOM":
        return codecs.BOM_UTF16_LE + teks.encode("utf-16-le")
    if encoding == "UTF-8":
        return teks.encode("utf-8")
    raise ValueError(encoding)
