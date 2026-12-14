"""Konversi jam server -> UTC yang tidak pernah menebak.

Zona wajib eksplisit. Tidak ada default `Europe/Athens`: keputusan D-TZ berlaku per
SHA dataset, jadi pemanggil harus membawa keputusan itu sendiri.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import zoneinfo
from pathlib import Path
import re

NY_CLOSE = "NY+7"
UTC = timezone.utc


class ZonaTidakSah(ValueError):
    pass


def tzdata_version(zona=NY_CLOSE):
    """Ikuti urutan pencarian ZoneInfo, termasuk fallback paket."""
    if zona.upper() == "UTC":
        return "UTC (offset tetap)"
    key = "America/New_York" if zona.upper() == NY_CLOSE else zona
    ZoneInfo(key)  # validasi kunci sebelum pencarian
    for root in zoneinfo.TZPATH:
        if (Path(root) / key).is_file():
            try:
                with (Path(root) / "tzdata.zi").open(encoding="ascii") as f:
                    match = re.fullmatch(r"# version ([0-9]{4}[a-z]+)", f.readline().strip())
            except OSError as exc:
                raise ZonaTidakSah("versi tzdata sistem tidak tersedia") from exc
            if not match:
                raise ZonaTidakSah("versi tzdata sistem tidak dikenal")
            return "system:" + match[1]
    import tzdata
    return "tzdata " + tzdata.__version__


def _zona(nama):
    if not nama or not isinstance(nama, str):
        raise ZonaTidakSah("zona sumber wajib diisi eksplisit (keputusan D-TZ per SHA)")
    if nama.upper() == "UTC":
        return UTC
    if nama.upper() == NY_CLOSE:
        return ZoneInfo("America/New_York")
    try:
        return ZoneInfo(nama)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ZonaTidakSah(f"zona tidak dikenal: {nama}") from exc


def server_ke_utc(naive, nama_zona):
    """Kembalikan (utc, alasan). utc None bila jam server tidak ada/ambigu karena DST."""
    if naive.tzinfo is not None:
        raise ValueError("stempel server harus naive (jam dinding server)")
    tz = _zona(nama_zona)
    lokal = naive - timedelta(hours=7) if nama_zona.upper() == NY_CLOSE else naive
    if tz is UTC:
        return lokal.replace(tzinfo=UTC), None
    a = lokal.replace(tzinfo=tz, fold=0)
    b = lokal.replace(tzinfo=tz, fold=1)
    if a.utcoffset() != b.utcoffset():
        # Jam yang ada dua kali (fold) atau tidak ada (gap). Bedakan lewat round-trip.
        ua, ub = a.astimezone(UTC), b.astimezone(UTC)
        ada_a = ua.astimezone(tz).replace(tzinfo=None) == lokal
        ada_b = ub.astimezone(tz).replace(tzinfo=None) == lokal
        return None, ("DST_AMBIGU" if ada_a and ada_b else "DST_TIDAK_ADA")
    return a.astimezone(UTC), None


def utc_ke_ny(ts):
    return ts.astimezone(ZoneInfo("America/New_York"))
