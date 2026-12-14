"""Pemeriksaan integritas dan agregasi bar M1 -> M5/M15 (stdlib + Decimal).

Acuan jadwal: sesi emas gaya CME, Minggu 18:00 sampai Jumat 17:00 New York, jeda
harian 17:00-18:00 New York (Senin-Kamis). Libur pasar TIDAK diasumsikan: celah di
hari kerja yang tidak ditutup daftar penutupan eksplisit dilaporkan sebagai
GAP_TIDAK_TERKLASIFIKASI, bukan "libur".
"""
import codecs
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import re

from .waktu import server_ke_utc, utc_ke_ny

MT5_HEADER = "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>"
BOMS = ((codecs.BOM_UTF16_LE, "utf-16-le", "UTF-16LE-BOM"),
        (codecs.BOM_UTF16_BE, "utf-16-be", "UTF-16BE-BOM"),
        (codecs.BOM_UTF8, "utf-8", "UTF-8-BOM"))
_STAMP = re.compile(r"[0-9]{4}\.[0-9]{2}\.[0-9]{2}\t[0-9]{2}:[0-9]{2}(:[0-9]{2})?")
MENIT = timedelta(minutes=1)


class FormatTidakSah(ValueError):
    pass


def deteksi_encoding(raw_awal):
    for bom, codec, label in BOMS:
        if raw_awal.startswith(bom):
            return bom, codec, label
    if raw_awal[:2].count(b"\x00"):
        raise FormatTidakSah("UTF-16 tanpa BOM ditolak")
    return b"", "utf-8", "UTF-8"


def parse_stempel(date_s, time_s):
    if not _STAMP.fullmatch(date_s + "\t" + time_s):
        raise FormatTidakSah(f"stempel tidak kanonik: {date_s} {time_s}")
    fmt = "%Y.%m.%d %H:%M:%S" if time_s.count(":") == 2 else "%Y.%m.%d %H:%M"
    return datetime.strptime(date_s + " " + time_s, fmt)


def harga(s):
    try:
        v = Decimal(s)
    except InvalidOperation as exc:
        raise FormatTidakSah(f"angka rusak: {s!r}") from exc
    if not v.is_finite() or v <= 0:
        raise FormatTidakSah(f"harga tidak sah: {s!r}")
    return v


@dataclass(frozen=True)
class Bar:
    ts: datetime            # UTC, awal bar
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    ask_open: Decimal | None = None
    ask_high: Decimal | None = None
    ask_low: Decimal | None = None
    ask_close: Decimal | None = None


def baca_mt5(raw, zona):
    """Bytes ekspor MT5 (9 kolom TAB) -> (bars, ditolak). DST ambigu dibuang & dihitung."""
    bom, codec, _ = deteksi_encoding(raw[:4])
    teks = raw[len(bom):].decode(codec, errors="strict")
    baris = teks.splitlines()
    if not baris or baris[0] != MT5_HEADER:
        raise FormatTidakSah("header MT5 berubah atau hilang")
    bars, ditolak = [], {}
    for line in baris[1:]:
        if not line:
            continue
        f = line.split("\t")
        if len(f) != 9:
            raise FormatTidakSah(f"jumlah kolom {len(f)} != 9")
        utc, alasan = server_ke_utc(parse_stempel(f[0], f[1]), zona)
        if utc is None:
            ditolak[alasan] = ditolak.get(alasan, 0) + 1
            continue
        o, h, l, c = (harga(x) for x in f[2:6])
        bars.append(Bar(utc, o, h, l, c))
    return bars, ditolak


# ---------------------------------------------------------------- jadwal sesi
def dalam_sesi(ts_utc, penutupan=()):
    """True bila menit [ts, ts+1m) diharapkan diperdagangkan."""
    for mulai, akhir in penutupan:
        if mulai <= ts_utc < akhir:
            return False
    ny = utc_ke_ny(ts_utc)
    hari, jam = ny.weekday(), ny.hour  # Senin=0
    if hari == 5:
        return False
    if hari == 6:
        return jam >= 18
    if hari == 4:
        return jam < 17
    return jam != 17


# ---------------------------------------------------------------- integritas
@dataclass
class Temuan:
    kode: str
    ts: datetime | None
    detail: str = ""


@dataclass
class HasilIntegritas:
    temuan: list = field(default_factory=list)
    jumlah_bar: int = 0
    menit_diharapkan: int = 0
    menit_hilang: int = 0

    def kode(self):
        hitung = {}
        for t in self.temuan:
            hitung[t.kode] = hitung.get(t.kode, 0) + 1
        return hitung

    @property
    def lulus(self):
        return not self.temuan


def _ohlc_sah(o, h, l, c):
    return l <= min(o, c) and h >= max(o, c) and l <= h


def periksa_m1(bars, mulai, akhir, penutupan=()):
    """Periksa urutan, duplikat, OHLC, bid/ask, bar di luar sesi, dan celah dalam sesi.

    `mulai`/`akhir` adalah jendela UTC [mulai, akhir) yang diklaim sumber.
    """
    h = HasilIntegritas(jumlah_bar=len(bars))
    if not bars:
        h.temuan.append(Temuan("DATA_KOSONG", mulai))
    sebelum = None
    ada = set()
    for b in bars:
        if b.ts.second or b.ts.microsecond:
            h.temuan.append(Temuan("STEMPEL_BUKAN_MENIT", b.ts))
        if sebelum is not None and b.ts == sebelum:
            h.temuan.append(Temuan("DUPLIKAT", b.ts))
        elif sebelum is not None and b.ts < sebelum:
            h.temuan.append(Temuan("URUTAN_MUNDUR", b.ts))
        sebelum = b.ts if sebelum is None else max(sebelum, b.ts)
        ada.add(b.ts)
        if not (mulai <= b.ts < akhir):
            h.temuan.append(Temuan("DI_LUAR_JENDELA", b.ts))
        if not _ohlc_sah(b.open, b.high, b.low, b.close):
            h.temuan.append(Temuan("OHLC_TIDAK_KONSISTEN", b.ts))
        ask = (b.ask_open, b.ask_high, b.ask_low, b.ask_close)
        if any(x is not None for x in ask):
            if any(x is None for x in ask):
                h.temuan.append(Temuan("ASK_TIDAK_LENGKAP", b.ts))
            else:
                if not _ohlc_sah(*ask):
                    h.temuan.append(Temuan("OHLC_ASK_TIDAK_KONSISTEN", b.ts))
                if b.ask_open < b.open or b.ask_close < b.close:
                    h.temuan.append(Temuan("ASK_DI_BAWAH_BID", b.ts))
        if not dalam_sesi(b.ts, penutupan):
            h.temuan.append(Temuan("BAR_DI_LUAR_SESI", b.ts, "jeda harian/akhir pekan/penutupan"))
    t, celah_mulai = mulai, None
    while t < akhir:
        if dalam_sesi(t, penutupan):
            h.menit_diharapkan += 1
            if t not in ada:
                h.menit_hilang += 1
                celah_mulai = celah_mulai or t
            elif celah_mulai is not None:
                h.temuan.append(Temuan("GAP_TIDAK_TERKLASIFIKASI", celah_mulai,
                                       f"{int((t - celah_mulai) / MENIT)} menit"))
                celah_mulai = None
        elif celah_mulai is not None:
            h.temuan.append(Temuan("GAP_TIDAK_TERKLASIFIKASI", celah_mulai,
                                   f"{int((t - celah_mulai) / MENIT)} menit"))
            celah_mulai = None
        t += MENIT
    if celah_mulai is not None:
        h.temuan.append(Temuan("GAP_TIDAK_TERKLASIFIKASI", celah_mulai,
                               f"{int((akhir - celah_mulai) / MENIT)} menit"))
    return h


# ---------------------------------------------------------------- agregasi
@dataclass(frozen=True)
class BarAgregat:
    ts: datetime
    menit: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    n_m1: int
    n_diharapkan: int
    status: str   # LENGKAP | PARSIAL | TERPOTONG


def agregasi(bars, menit, mulai, akhir, penutupan=()):
    """M1 -> M{menit}. Bucket di-floor pada UTC (offset server kelipatan jam).

    LENGKAP  = semua menit sesi dalam bucket ada.
    PARSIAL  = ada menit sesi yang hilang di dalam jendela data.
    TERPOTONG= bucket melewati batas jendela [mulai, akhir) — tidak boleh dipakai.
    Bucket tanpa satu pun M1 tidak diterbitkan (tidak ada bar rekaan).
    """
    if menit not in (5, 15) or 60 % menit:
        raise ValueError("hanya M5 atau M15")
    urut = sorted(bars, key=lambda b: b.ts)
    for a, b in zip(urut, urut[1:]):
        if a.ts == b.ts:
            raise ValueError(f"duplikat {a.ts} — bersihkan dulu, agregasi tidak memilih")
    lebar = timedelta(minutes=menit)
    keranjang = {}
    for b in urut:
        if not (mulai <= b.ts < akhir):
            continue
        awal = b.ts.replace(minute=b.ts.minute - b.ts.minute % menit, second=0, microsecond=0)
        keranjang.setdefault(awal, []).append(b)
    hasil = []
    for awal in sorted(keranjang):
        isi = keranjang[awal]
        sesi = {awal + i * MENIT for i in range(menit)
                if dalam_sesi(awal + i * MENIT, penutupan)}
        harap = len(sesi)
        if awal < mulai or awal + lebar > akhir:
            status = "TERPOTONG"
        elif {b.ts for b in isi} != sesi:
            status = "PARSIAL"
        else:
            status = "LENGKAP"
        hasil.append(BarAgregat(awal, menit, isi[0].open, max(x.high for x in isi),
                                min(x.low for x in isi), isi[-1].close, len(isi), harap, status))
    return hasil
