"""Peta alasan penolakan 03C -> kategori skip hulu simulator (keputusan owner D-B16-2).

Pemetaan ini adalah keputusan spesifikasi, bukan keputusan kode. Repo hanya membawa
USULAN (`configs/phase04_skip_map.proposal.json`, `approved: false`). Aturannya:

* Setiap alasan yang bisa dikeluarkan eksekusi 03C (REJECTION_REASONS) wajib dipetakan.
  Peta yang kurang lengkap ditolak saat dimuat; alasan baru yang tidak dikenal saat
  konversi juga ditolak. Tidak ada kategori bawaan diam-diam.
* Nilai yang sah: kategori UPSTREAM_SKIPS simulator, atau NOT_AN_OPPORTUNITY (peluang
  dikeluarkan dari penyebut dan dihitung terpisah di pembukuan).
* Peta yang belum `approved: true` hanya boleh dipakai untuk aliran sintetis.
"""

from datetime import date
import json

from xauusd.smallcap.units import UPSTREAM_SKIPS

NOT_AN_OPPORTUNITY = "NOT_AN_OPPORTUNITY"
CATEGORIES = UPSTREAM_SKIPS + (NOT_AN_OPPORTUNITY,)

# Semua alasan REJECTED yang dikeluarkan xauusd/research/phase03c/execution.py dan
# research/risk.py (RiskGate.plan), ditambah posisi yang masih terbuka saat input habis.
# tests/test_phase04_bridge.py mengunci daftar ini terhadap kode sumber 03C.
REJECTION_REASONS = (
    "ATR_UNAVAILABLE", "ENTRY_QUOTE_MISSING", "EQUITY_UNAVAILABLE", "INPUT_ENDED_OPEN",
    "INPUT_ENDED_PENDING", "INVALID_BRACKET", "INVALID_QUOTE", "MARKET_CLOSED_ENTRY",
    "NEWS_BLACKOUT", "NEWS_UNAVAILABLE", "POSITION_LIMIT", "POSITION_RESERVED_AT_QUOTE",
    "SESSION_EXPIRED", "SPREAD_ATR_LIMIT", "SUPERSEDED", "UNDERSIZED_OR_OVER_BUDGET",
)


class SkipMap:
    def __init__(self, mapping, *, approved, decision_ref="", source="(dalam memori)"):
        if not isinstance(mapping, dict):
            raise ValueError("mapping harus objek")
        missing = sorted(set(REJECTION_REASONS) - set(mapping))
        unknown = sorted(set(mapping) - set(REJECTION_REASONS))
        bad = sorted(k for k, v in mapping.items() if v not in CATEGORIES)
        if missing or unknown or bad:
            raise ValueError(f"peta skip tidak sah: hilang={missing} tidak dikenal={unknown} "
                             f"kategori salah={bad} (yang sah: {CATEGORIES})")
        if approved is not True and approved is not False:
            raise ValueError("approved harus boolean")
        if approved and not (isinstance(decision_ref, str) and decision_ref.strip()):
            raise ValueError("peta approved wajib menyebut decision_ref (rujukan keputusan owner)")
        self.mapping = dict(mapping)
        self.approved = approved
        self.decision_ref = decision_ref
        self.source = source

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        if raw.get("version") != 1:
            raise ValueError("versi peta skip tidak dikenal")
        if raw.get("approved") is True:
            try:
                date.fromisoformat(raw.get("approved_at"))
            except (TypeError, ValueError):
                raise ValueError("peta approved wajib punya approved_at tanggal ISO") from None
        return cls(raw.get("mapping"), approved=raw.get("approved"),
                   decision_ref=raw.get("decision_ref", ""), source=str(path))

    def require_for(self, *, synthetic):
        if not synthetic and not self.approved:
            raise PermissionError(f"peta skip {self.source} belum disetujui owner (D-B16-2); "
                                  "hanya boleh dipakai untuk aliran sintetis")
        return self

    def category(self, reason):
        try:
            return self.mapping[reason]
        except KeyError:
            raise ValueError(f"alasan penolakan 03C tidak dikenal oleh peta skip: {reason!r}") from None

    def as_dict(self):
        return dict(source=self.source, approved=self.approved, decision_ref=self.decision_ref,
                    mapping=dict(sorted(self.mapping.items())))
