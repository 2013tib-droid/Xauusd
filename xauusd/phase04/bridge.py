"""Konversi akun replay Phase 03C yang sudah `finish()` menjadi unit `xauusd.smallcap`.

Satu peluang = satu sinyal yang sampai ke eksekusi (punya `entry_at`). Di akun 03C setiap
peluang berakhir tepat satu kali sebagai ENTRY atau REJECTED; jembatan ini memeriksa
identitas itu dan menolak akun yang tidak memenuhinya (fail-closed).

Aturan konversi (semua harga USD/oz):

* entry: quote pembuka posisi (`trade["opened"]`) dicari di aliran quote yang diumpankan.
  `entry_mid` dan `entry_spread` dari quote itu. Tanpa quote yang cocok -> ValueError.
* exit: harga sisi eksekusi mentah (sebelum slippage) diturunkan dari
  `executable_gross = side * (exit - entry_side) * lot * CONTRACT_SIZE`. Spread exit =
  spread quote sah terakhir pada atau sebelum `closed`. Slippage dan komisi diterapkan
  ulang oleh simulator dari spec broker, jadi tidak boleh ikut di harga unit.
* mark adverse/favorable: dari MAE/MFE 03C (USD pada lot 03C) dikembalikan ke harga sisi
  tutup, lalu ke mid dengan spread terlebar yang teramati selama posisi terbuka. Mark
  dibatasi agar membungkus entry dan exit; pembatasan hanya bisa membuat adverse lebih
  buruk, tidak pernah lebih baik (konservatif).
* `STOP` dan `STOP_GAP` menjadi `STOP`; alasan exit lain dipertahankan namanya.
* `censored = True` bila exit 03C memakai model/fallback (`fallback` terisi) atau ambigu
  (stop dan target di bar yang sama). Harganya tetap dipakai; simulator melaporkan batas.
* `nights`: jumlah rollover harian pada jam UTC yang diberikan dalam (opened, closed];
  hari `triple_weekday` dihitung 3. Keduanya parameter wajib karena jam rollover broker
  belum qualified.
* REJECTED dan posisi yang masih terbuka saat input habis (`INPUT_ENDED_OPEN`) dipetakan
  lewat peta skip hulu (lihat skipmap.py). Alasan yang tidak ada di peta -> ValueError.
"""

from bisect import bisect_right
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
import math

from xauusd.engine import CONTRACT_SIZE
from xauusd.smallcap.units import SKIPPED, Unit, validate_stream

from .skipmap import NOT_AN_OPPORTUNITY

STOP_REASONS = ("STOP", "STOP_GAP")
NAN = math.nan


@dataclass
class Ledger:
    """Pembukuan konversi satu akun: setiap peluang harus masuk tepat satu kategori."""

    opportunities: int = 0
    trades: int = 0
    censored: int = 0
    skips: dict = field(default_factory=dict)          # kategori UPSTREAM_SKIPS -> jumlah
    excluded: dict = field(default_factory=dict)       # alasan 03C -> jumlah (NOT_AN_OPPORTUNITY)
    source_reasons: dict = field(default_factory=dict)  # alasan 03C (exit/reject) -> jumlah

    sources: list = field(default_factory=list)  # satu baris per peluang, termasuk pengecualian

    def add(self, other):
        self.opportunities += other.opportunities
        self.trades += other.trades
        self.censored += other.censored
        for name in ("skips", "excluded", "source_reasons"):
            mine = getattr(self, name)
            for k, v in getattr(other, name).items():
                mine[k] = mine.get(k, 0) + v
        self.sources.extend(other.sources)
        return self

    def as_dict(self):
        return dict(opportunities=self.opportunities, trades=self.trades, censored=self.censored,
                    skips=dict(sorted(self.skips.items())), excluded=dict(sorted(self.excluded.items())),
                    source_reasons=dict(sorted(self.source_reasons.items())), sources=list(self.sources))


def _bump(d, k):
    d[k] = d.get(k, 0) + 1


def _iso(stamp):
    if stamp.utcoffset() is None:
        raise ValueError("stempel waktu harus timezone-aware (UTC)")
    return stamp.astimezone(timezone.utc).isoformat()


def count_nights(opened, closed, *, rollover_hour_utc, triple_weekday):
    """Rollover pada `rollover_hour_utc`:00 UTC dalam (opened, closed]; hari triple = 3."""
    if not (isinstance(rollover_hour_utc, int) and 0 <= rollover_hour_utc <= 23):
        raise ValueError("rollover_hour_utc harus bilangan bulat 0..23")
    if not (isinstance(triple_weekday, int) and 0 <= triple_weekday <= 6):
        raise ValueError("triple_weekday harus bilangan bulat 0..6 (Senin = 0)")
    opened, closed = opened.astimezone(timezone.utc), closed.astimezone(timezone.utc)
    roll = opened.replace(hour=rollover_hour_utc, minute=0, second=0, microsecond=0)
    if roll <= opened:
        roll += timedelta(days=1)
    nights = 0
    while roll <= closed:
        if roll.weekday() < 5:  # rollover akhir pekan tidak dikenakan; triple menggantikannya
            nights += 3 if roll.weekday() == triple_weekday else 1
        roll += timedelta(days=1)
    return nights


class QuoteBook:
    """Quote tepat waktu dan sah (observed_at == timestamp, ask >= bid > 0), urut waktu."""

    def __init__(self, quotes):
        rows = sorted({(q.timestamp, q.bid, q.ask) for q in quotes
                       if q.observed_at == q.timestamp and q.valid()})
        self.stamps = [r[0] for r in rows]
        self.rows = rows
        if len(set(self.stamps)) != len(self.stamps):
            raise ValueError("dua quote sah berbeda pada stempel yang sama")

    def at(self, stamp):
        i = bisect_right(self.stamps, stamp) - 1
        if i < 0 or self.stamps[i] != stamp:
            raise ValueError(f"quote entry {stamp.isoformat()} tidak ada di aliran quote")
        return self.rows[i]

    def last(self, stamp):
        i = bisect_right(self.stamps, stamp) - 1
        if i < 0:
            raise ValueError(f"tidak ada quote sah pada atau sebelum {stamp.isoformat()}")
        return self.rows[i]

    def widest(self, start, end):
        lo, hi = bisect_right(self.stamps, start) - 1, bisect_right(self.stamps, end)
        spreads = [ask - bid for _, bid, ask in self.rows[max(lo, 0):hi]]
        if not spreads:
            raise ValueError("tidak ada quote selama posisi terbuka")
        return max(spreads)


def _extreme(side, values, worst):
    key = (lambda v: side * v)
    return min(values, key=key) if worst else max(values, key=key)


def _trade_unit(trade, entry, exit_event, book, *, segment, fold, rollover_hour_utc, triple_weekday):
    side = 1 if entry["direction"] == "LONG" else -1
    plan = entry["plan"]
    lot = plan["lot"]
    size = lot * CONTRACT_SIZE
    _, bid, ask = book.at(trade["opened"])
    entry_mid, entry_spread = (bid + ask) / 2, ask - bid
    entry_side = ask if side == 1 else bid
    exit_side = entry_side + side * trade["executable_gross"] / size
    _, xbid, xask = book.last(trade["closed"])
    exit_spread = xask - xbid
    exit_mid = exit_side + side * exit_spread / 2
    widest = max(book.widest(trade["opened"], trade["closed"]), entry_spread, exit_spread)
    reference = plan["reference_price"]
    adverse_side = reference + side * trade["mae"] / size
    favorable_side = reference + side * trade["mfe"] / size
    adverse_mid = _extreme(side, (adverse_side + side * widest / 2, entry_mid, exit_mid), worst=True)
    favorable_mid = _extreme(side, (favorable_side + side * widest / 2, entry_mid, exit_mid), worst=False)
    reason = exit_event["reason"]
    unit = Unit(
        segment=segment, opened=_iso(trade["opened"]), closed=_iso(trade["closed"]), side=side,
        entry_mid=entry_mid, entry_spread=entry_spread, stop=plan["sl"],
        exit_mid=exit_mid, exit_spread=exit_spread,
        exit_reason="STOP" if reason in STOP_REASONS else reason,
        adverse_mid=adverse_mid, adverse_spread=widest,
        favorable_mid=favorable_mid, favorable_spread=widest,
        nights=count_nights(trade["opened"], trade["closed"], rollover_hour_utc=rollover_hour_utc,
                            triple_weekday=triple_weekday),
        censored=bool(exit_event.get("fallback")) or bool(exit_event.get("ambiguous")),
        fold=fold,
    )
    unit.validate()
    return unit, reason


def _skip_unit(opened, direction, category, *, segment, fold):
    unit = Unit(segment=segment, opened=opened, closed=opened, side=1 if direction == "LONG" else -1,
                entry_mid=NAN, entry_spread=NAN, stop=NAN, exit_mid=NAN, exit_spread=NAN,
                exit_reason=SKIPPED, adverse_mid=NAN, adverse_spread=NAN, favorable_mid=NAN,
                favorable_spread=NAN, nights=0, censored=False, fold=fold, skip_reason=category)
    unit.validate()
    return unit


def _event_stamp(event, name="observed_at"):
    try:
        return _iso(datetime.fromisoformat(event[name]))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"stempel {name} event tidak sah") from exc


def _by_trade_id(rows):
    indexed = {}
    for row in rows:
        key = row.get("trade_id")
        if type(key) is not int or key <= 0 or key in indexed:
            raise ValueError(f"trade_id hilang, tidak sah atau duplikat: {key!r}")
        indexed[key] = row
    return indexed


def units_from_account(account, quotes, skip_map, *, segment, fold, rollover_hour_utc, triple_weekday,
                       fold_window=None):
    """Konversi atomik. Akun yang gagal rekonsiliasi tidak menghasilkan unit."""
    if not getattr(account, "finished", False):
        raise ValueError("akun replay belum finish(): peluang yang masih pending tidak bisa dibukukan")
    events = account.events
    entries, exits, incomplete = (
        _by_trade_id(e for e in events if e["event"] == kind)
        for kind in ("ENTRY", "EXIT", "INCOMPLETE")
    )
    trades = _by_trade_id(account.trades)
    if exits.keys() != trades.keys() or exits.keys() & incomplete.keys() or (
        entries.keys() != exits.keys() | incomplete.keys() or len(incomplete) > 1
    ):
        raise ValueError("ENTRY, EXIT, INCOMPLETE dan daftar trade 03C tidak cocok")

    signals = {}
    for signal in account.signals:
        if signal.entry_at is None:
            continue
        identity = _iso(signal.timestamp)
        if identity in signals or signal.direction not in ("LONG", "SHORT"):
            raise ValueError(f"identitas atau arah sinyal tidak sah: {identity}")
        signals[identity] = signal

    ledger = Ledger(opportunities=len(signals))
    book = QuoteBook(quotes)
    out = []
    used = set()
    bounds = tuple(_iso(t) for t in fold_window) if fold_window is not None else None
    if bounds is not None and (len(bounds) != 2 or bounds[0] >= bounds[1]):
        raise ValueError("batas fold tidak sah")
    for event in events:
        kind = event["event"]
        if kind not in ("ENTRY", "REJECTED"):
            continue
        identity = _event_stamp(event, "signal_timestamp")
        opened = _event_stamp(event)
        signal = signals.get(identity)
        if (signal is None or identity in used or opened < identity
                or (kind == "ENTRY" and opened < _iso(signal.entry_at))):
            raise ValueError(f"{kind} tidak cocok dengan sinyal asal: {identity}")
        used.add(identity)
        trade_id = event.get("trade_id") if kind == "ENTRY" else None
        source = dict(segment=segment, fold=fold, signal_timestamp=identity, trade_id=trade_id,
                      opened=opened, direction=signal.direction)
        end = opened
        unit = None
        if kind == "ENTRY":
            if event.get("direction") != signal.direction:
                raise ValueError(f"arah ENTRY tidak cocok: {trade_id}")
            for attr, field in (("strategy_id", "strategy"), ("timeframe", "timeframe"),
                                ("config_hash", "config_hash")):
                if hasattr(signal, attr) and getattr(signal, attr) != event.get(field):
                    raise ValueError(f"{field} ENTRY tidak cocok: {trade_id}")
            if trade_id in trades:
                trade, exit_event = trades[trade_id], exits[trade_id]
                end = _event_stamp(exit_event)
                if (opened != _iso(trade["opened"]) or end != _iso(trade["closed"])
                        or end <= opened or trade.get("direction") != signal.direction):
                    raise ValueError(f"waktu atau arah trade tidak cocok: {trade_id}")
                unit, reason = _trade_unit(trade, event, exit_event, book, segment=segment, fold=fold,
                                           rollover_hour_utc=rollover_hour_utc, triple_weekday=triple_weekday)
                cfg = getattr(account, "cfg", None)
                if cfg is not None:
                    hold_limit = trade["opened"] + timedelta(minutes=cfg.max_hold_minutes)
                    allowance = count_nights(trade["opened"], hold_limit, rollover_hour_utc=rollover_hour_utc,
                                             triple_weekday=triple_weekday)
                    unit = replace(unit, carry_nights=allowance)
                ledger.trades += 1
                ledger.censored += unit.censored
                _bump(ledger.source_reasons, f"EXIT:{reason}")
                source["category"] = "TRADE"
            else:
                terminal = incomplete[trade_id]
                end = _event_stamp(terminal)
                reason = terminal.get("reason")
                if (end < opened or reason != "INPUT_ENDED_OPEN"
                        or _event_stamp(terminal, "signal_timestamp") != identity
                        or terminal.get("direction") != signal.direction):
                    raise ValueError(f"INCOMPLETE tidak cocok: {trade_id}")
        else:
            reason = event["reason"]

        if bounds is not None and not bounds[0] <= identity <= opened <= end < bounds[1]:
            raise ValueError(f"peluang di luar batas fold: {identity}")
        if unit is None:
            _bump(ledger.source_reasons, f"REJECTED:{reason}")
            category = skip_map.category(reason)
            source["category"] = category
            if category == NOT_AN_OPPORTUNITY:
                _bump(ledger.excluded, reason)
            else:
                _bump(ledger.skips, category)
                unit = _skip_unit(opened, signal.direction, category, segment=segment, fold=fold)
        ledger.sources.append(dict(source, reason=reason, observed_end=end, fold_window=bounds))
        if unit is not None:
            out.append(replace(unit, source_id=identity))
    if used != signals.keys():
        raise ValueError("pembukuan peluang: ada sinyal ber-entry_at tanpa ENTRY atau REJECTED")
    out.sort(key=lambda u: (datetime.fromisoformat(u.opened), bool(u.skip_reason)))
    if out:
        validate_stream(out)
    return out, ledger
