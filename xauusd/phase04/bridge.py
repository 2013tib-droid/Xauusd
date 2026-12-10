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
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import math

from xauusd.engine import CONTRACT_SIZE
from xauusd.smallcap.units import SKIPPED, Unit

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

    def add(self, other):
        self.opportunities += other.opportunities
        self.trades += other.trades
        self.censored += other.censored
        for name in ("skips", "excluded", "source_reasons"):
            mine = getattr(self, name)
            for k, v in getattr(other, name).items():
                mine[k] = mine.get(k, 0) + v
        return self

    def as_dict(self):
        return dict(opportunities=self.opportunities, trades=self.trades, censored=self.censored,
                    skips=dict(sorted(self.skips.items())), excluded=dict(sorted(self.excluded.items())),
                    source_reasons=dict(sorted(self.source_reasons.items())))


def _bump(d, k):
    d[k] = d.get(k, 0) + 1


def _iso(stamp):
    if stamp.tzinfo is None:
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


def units_from_account(account, quotes, skip_map, *, segment, fold, rollover_hour_utc, triple_weekday):
    """Kembalikan (unit urut menurut opened, Ledger) untuk satu akun 03C yang sudah selesai."""
    if not getattr(account, "finished", False):
        raise ValueError("akun replay belum finish(): peluang yang masih pending tidak bisa dibukukan")
    book = QuoteBook(quotes)
    events = account.events
    entries = {e["trade_id"]: e for e in events if e["event"] == "ENTRY"}
    exits = {e["trade_id"]: e for e in events if e["event"] == "EXIT"}
    rejected = [e for e in events if e["event"] == "REJECTED"]
    incomplete = [e for e in events if e["event"] == "INCOMPLETE"]
    opportunities = sum(s.entry_at is not None for s in account.signals)
    if opportunities != len(entries) + len(rejected):
        raise ValueError(f"pembukuan peluang tidak cocok: {opportunities} sinyal ber-entry_at, "
                         f"{len(entries)} ENTRY + {len(rejected)} REJECTED")
    if set(exits) != {t["trade_id"] for t in account.trades} or len(exits) != len(account.trades):
        raise ValueError("EXIT dan daftar trade 03C tidak cocok")
    if len(entries) != len(exits) + len(incomplete) or len(incomplete) > 1:
        raise ValueError("ENTRY harus = EXIT + posisi terbuka saat input habis (maksimal satu)")
    signals = {}
    for s in account.signals:
        if s.entry_at is not None:
            signals.setdefault(s.timestamp.isoformat(), s)

    ledger = Ledger(opportunities=opportunities)
    out = []
    for trade in account.trades:
        unit, reason = _trade_unit(trade, entries[trade["trade_id"]], exits[trade["trade_id"]], book,
                                   segment=segment, fold=fold, rollover_hour_utc=rollover_hour_utc,
                                   triple_weekday=triple_weekday)
        out.append(unit)
        ledger.trades += 1
        ledger.censored += unit.censored
        _bump(ledger.source_reasons, f"EXIT:{reason}")
    pending_skips = []
    for e in rejected:
        signal = signals.get(e["signal_timestamp"])
        if signal is None:
            raise ValueError(f"REJECTED tanpa sinyal asal: {e['signal_timestamp']}")
        pending_skips.append((e["reason"], e["observed_at"], signal.direction))
    if incomplete:
        open_ids = sorted(set(entries) - set(exits))
        entry = entries[open_ids[0]]
        pending_skips.append(("INPUT_ENDED_OPEN", entry["observed_at"], entry["direction"]))
    for reason, opened, direction in pending_skips:
        _bump(ledger.source_reasons, f"REJECTED:{reason}")
        category = skip_map.category(reason)
        if category == NOT_AN_OPPORTUNITY:
            _bump(ledger.excluded, reason)
            continue
        _bump(ledger.skips, category)
        out.append(_skip_unit(opened, direction, category, segment=segment, fold=fold))
    out.sort(key=lambda u: (datetime.fromisoformat(u.opened), bool(u.skip_reason)))
    return out, ledger
