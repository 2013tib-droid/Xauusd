"""Adaptor dataset ternormalisasi (`xauusd.data_pipeline`) -> `walk_forward.Input` bertipe.

Celah yang ditutup: walk-forward 03C hanya menerima `Input(Candle|Quote, outcome_end)`, dan
sebelum ini satu-satunya pembuatnya adalah generator sintetis. Tanpa adaptor, sel R1/R2
tidak bisa dimulai walaupun data sudah qualified. Adaptor ini murni (baris dict ->
Input) supaya bisa diuji penuh dengan fixture sintetis; pembacaan Parquet hanya
pembungkus tipis.

Aturan (semua fail-closed, ValueError kecuali disebut lain):

* Lilin mengikuti skema `CANDLE` pipeline: `bar_start_utc`, `bar_end_utc`,
  `available_at_utc`, `timeframe_minutes` (1, 5 atau 15), `bid_*`/`ask_*` OHLC,
  `is_complete`, `quality_flags`. Sisi ask wajib ada (eksekusi memakai bid/ask).
  `complete` hanya True bila `is_complete is True` dan tidak ada flag penghalang.
* Tick mengikuti skema `TICK`: `timestamp_utc`, `bid`, `ask`, `source_sequence`.
  `bid <= ask`, harga positif berhingga. Tick dengan stempel sama diurutkan menurut
  `source_sequence` lalu diberi `sequence` 0, 1, … (identitas ganda ditolak).
* Semua stempel wajib timezone-aware UTC. Market data tidak membawa hasil masa depan, jadi
  `outcome_end = available_at` (lilin) atau `timestamp` (tick).
* Baris pada atau sesudah HOLDOUT_START ditolak dengan `Blocked("FINAL_HOLDOUT_LOCKED")`,
  bukan disaring diam-diam: dataset campuran harus dipisah dulu (D-01).
* `jendela=(mulai, akhir)` membatasi keluaran ke [mulai, akhir) menurut waktu tersedia.

Digest kanonik dari keluaran (`digest_masukan`) dipakai untuk mengikat artefak sel ke
input yang benar-benar dipakai.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import math

from xauusd.research.market import OHLC, Candle, Quote
from xauusd.research.phase03c.protocol import HOLDOUT_START, Blocked
from xauusd.research.phase03c.walk_forward import Input

SISI = ("open", "high", "low", "close")
FLAG_PENGHALANG = frozenset({"calendar_unverified", "partial_candle", "partial_cutoff"})
TF_SAH = (1, 5, 15)


def _stempel(v, nama):
    if not isinstance(v, datetime) or v.tzinfo is None or v.utcoffset() != timedelta(0):
        raise ValueError(f"{nama} wajib datetime UTC eksplisit, bukan {v!r}")
    return v.astimezone(timezone.utc)


def _harga(v, nama):
    if isinstance(v, bool) or not isinstance(v, (int, float, Decimal)):
        raise ValueError(f"{nama} bukan angka: {v!r}")
    x = float(v)
    if not math.isfinite(x) or x <= 0:
        raise ValueError(f"{nama} harus positif berhingga: {v!r}")
    return x


def _ohlc(row, prefix):
    vals = [row.get(f"{prefix}_{s}") for s in SISI]
    if any(v is None for v in vals):
        raise ValueError(f"lilin {row.get('bar_start_utc')} tanpa sisi {prefix} lengkap")
    o = OHLC(*(_harga(v, f"{prefix}_{s}") for v, s in zip(vals, SISI)))
    if not o.valid():
        raise ValueError(f"OHLC {prefix} tidak konsisten pada {row.get('bar_start_utc')}")
    return o


def _tolak_holdout(stamp):
    if stamp >= HOLDOUT_START:
        raise Blocked("FINAL_HOLDOUT_LOCKED")


def lilin(row, timeframe):
    tf = row.get("timeframe_minutes")
    if type(tf) is not int or tf not in TF_SAH or tf not in (1, timeframe):
        raise ValueError(f"timeframe_minutes {tf!r} bukan M1 atau M{timeframe}")
    mulai = _stempel(row.get("bar_start_utc"), "bar_start_utc")
    akhir = _stempel(row.get("bar_end_utc"), "bar_end_utc")
    ada = _stempel(row.get("available_at_utc"), "available_at_utc")
    _tolak_holdout(max(akhir, ada))
    flags = row.get("quality_flags")
    if not isinstance(flags, (list, tuple)) or not all(isinstance(f, str) for f in flags):
        raise ValueError("quality_flags harus daftar string")
    lengkap = row.get("is_complete") is True and not (set(flags) & FLAG_PENGHALANG)
    bid, ask = _ohlc(row, "bid"), _ohlc(row, "ask")
    if any(getattr(ask, s) < getattr(bid, s) for s in SISI):
        raise ValueError(f"ask < bid pada lilin {mulai.isoformat()}")
    c = Candle(mulai, akhir, ada, bid, ask, lengkap)
    if not c.valid_interval(tf):
        raise ValueError(f"interval lilin {mulai.isoformat()} tidak sah untuk M{tf}")
    return Input(c, ada)


def tick_ke_input(rows):
    """Tick ternormalisasi -> Input(Quote). Urutan dalam stempel sama = source_sequence."""
    siap = []
    for r in rows:
        ts = _stempel(r.get("timestamp_utc"), "timestamp_utc")
        _tolak_holdout(ts)
        bid, ask = _harga(r.get("bid"), "bid"), _harga(r.get("ask"), "ask")
        if ask < bid:
            raise ValueError(f"bid > ask pada tick {ts.isoformat()}")
        seq = r.get("source_sequence")
        if type(seq) is not int or seq < 0:
            raise ValueError("source_sequence wajib int")
        if r.get("quality_flags", []) != []:
            raise ValueError("tick dengan quality_flags belum bersih")
        if "spread" in r and (type(r["spread"]) not in (int, float, Decimal)
                              or not math.isclose(float(r["spread"]), ask - bid, abs_tol=1e-10)):
            raise ValueError("spread tidak sesuai bid/ask")
        siap.append((ts, seq, bid, ask))
    siap.sort(key=lambda t: (t[0], t[1]))
    out, prev, n = [], None, 0
    for ts, seq, bid, ask in siap:
        if prev is not None and prev == (ts, seq):
            raise ValueError(f"tick ganda {ts.isoformat()} seq {seq}")
        n = n + 1 if prev is not None and prev[0] == ts else 0
        prev = (ts, seq)
        out.append(Input(Quote(ts, bid, ask), ts, n))
    return out


def ke_input(candles, ticks, timeframe, *, jendela=None):
    """Gabungkan lilin (M1 dan/atau M{timeframe}) dan tick menjadi Input terurut kausal."""
    if timeframe not in (5, 15):
        raise ValueError("timeframe riset harus 5 atau 15")
    rows = [lilin(r, timeframe) for r in candles] + tick_ke_input(ticks)
    if jendela is not None:
        a, b = (_stempel(x, "jendela") for x in jendela)
        if not a < b:
            raise ValueError("jendela kosong")
        _tolak_holdout(b - timedelta(microseconds=1))
        rows = [r for r in rows if a <= r.available_at < b]
    rows.sort(key=lambda r: r.order)
    if any(x.order == y.order for x, y in zip(rows, rows[1:])):
        raise ValueError("identitas event ganda")
    return rows


def _kanonik(r):
    e = r.event
    if type(e) is Quote:
        return ["Q", e.timestamp.isoformat(), repr(float(e.bid)), repr(float(e.ask)), r.sequence]
    return ["C", e.opens_at.isoformat(), e.closes_at.isoformat(), e.available_at.isoformat(),
            [repr(float(getattr(e.bid, s))) for s in SISI], [repr(float(getattr(e.ask, s))) for s in SISI], e.complete,
            r.outcome_end.isoformat()]


def digest_masukan(rows):
    h = hashlib.sha256()
    for r in rows:
        h.update(json.dumps(_kanonik(r), separators=(",", ":")).encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def baca_parquet(path_lilin, path_tick, timeframe, *, jendela=None):  # pragma: no cover - pembungkus I/O
    import pyarrow.parquet as pq

    return ke_input(pq.read_table(path_lilin).to_pylist(), pq.read_table(path_tick).to_pylist(),
                    timeframe, jendela=jendela)
