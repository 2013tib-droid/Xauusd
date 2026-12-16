"""Spesifikasi akun/instrumen broker dan skenario stress."""

from dataclasses import dataclass, asdict, replace
from datetime import date
import hashlib
import json
import math

from xauusd.kualifikasi.manifest import tolak_kunci_ganda

NUMERIC = ("contract_size", "min_lot", "lot_step", "max_lot", "leverage", "stop_out_level",
           "commission_per_lot_side", "slippage", "financing_per_lot_night")


@dataclass(frozen=True)
class BrokerSpec:
    contract_size: float          # oz per lot
    min_lot: float
    lot_step: float
    max_lot: float
    leverage: float               # 1:leverage
    stop_out_level: float         # margin level (%) yang memicu likuidasi paksa
    commission_per_lot_side: float  # USD per lot per sisi (masuk dan keluar)
    slippage: float               # USD/oz per fill yang dieksekusi
    financing_per_lot_night: float = 0.0  # USD per lot per malam (swap, tanda + = biaya)
    effective_date: str = ""
    source: str = ""
    qualified: bool = False       # True hanya dengan bukti broker yang sudah diverifikasi

    def __post_init__(self):
        for name in NUMERIC:
            v = getattr(self, name)
            if v is None:
                raise ValueError(f"{name} belum diketahui (None): lengkapi dari dokumen broker")
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f"{name} harus angka berhingga, bukan {v!r}")
        for name in ("contract_size", "min_lot", "lot_step", "max_lot", "leverage"):
            if not getattr(self, name) > 0:
                raise ValueError(f"{name} harus > 0")
        if self.max_lot < self.min_lot:
            # LOW-2: spec seperti ini tidak bisa membuka posisi apa pun; kalau diterima, semua
            # peluang tercatat MIN_LOT seolah modalnya yang kurang (menyesatkan pembacaan §3.2).
            raise ValueError("max_lot harus >= min_lot")
        steps = self.min_lot / self.lot_step
        if abs(steps - round(steps)) > 1e-9:
            raise ValueError("min_lot harus kelipatan lot_step")
        if not 0 <= self.stop_out_level < 100:
            raise ValueError("stop_out_level harus 0..100 (%)")
        if self.commission_per_lot_side < 0 or self.slippage < 0:
            raise ValueError("biaya tidak boleh negatif")

    def qualification_problems(self):
        """Alasan spec ini belum boleh dipakai sebagai input qualified (kosong = lengkap).

        `qualified: true` saja tidak cukup: spec harus menyebut sumber dan tanggal efektif,
        dan tetap harus diikat oleh manifest kualifikasi (lihat qualification.py).
        """
        out = []
        # LOW-A: hanya boolean True yang sah. String "false"/"no" atau angka bernilai benar di
        # Python, tetapi bukan pernyataan qualified.
        if self.qualified is not True:
            out.append("spec tidak berstatus qualified (harus boolean true)")
        if not self.source.strip():
            out.append("source spec kosong")
        try:
            date.fromisoformat(self.effective_date)
        except (TypeError, ValueError):
            out.append(f"effective_date spec bukan tanggal ISO: {self.effective_date!r}")
        return out

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            raw = json.load(f, object_pairs_hook=tolak_kunci_ganda)
        # Kunci berawalan "_" adalah anotasi (catatan, simbol, hasil cek export), bukan parameter spec;
        # tidak ikut digest. Kunci lain yang tak dikenal tetap ditolak dataclass (TypeError).
        raw = {k: v for k, v in raw.items() if not k.startswith("_")}
        if not isinstance(raw.get("qualified", False), bool):
            raise ValueError(f"qualified harus boolean true/false, bukan {raw['qualified']!r}")
        if "financing_per_lot_night" not in raw:
            raise ValueError("spec harus mengisi financing_per_lot_night secara eksplisit")
        spec = cls(**raw)
        if spec.qualified and spec.qualification_problems():
            raise ValueError("spec qualified: true tetapi tidak lengkap: " + "; ".join(spec.qualification_problems()))
        return spec

    def to_dict(self):
        return asdict(self)

    def digest(self):
        """SHA-256 kanonik isi spec; dipakai manifest kualifikasi."""
        d = {k: (float(v) if k in NUMERIC else v) for k, v in self.to_dict().items()}
        raw = json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(raw.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class Stress:
    name: str = "base"
    spread: float = 1.0
    slippage: float = 1.0
    commission: float = 1.0
    leverage: float = 1.0


def stress_set():
    """Skenario stress preregistrasi: masing-masing sendiri lalu gabungan."""
    base = Stress()
    single = [
        replace(base, name="spread_x1.5", spread=1.5),
        replace(base, name="slippage_x2", slippage=2.0),
        replace(base, name="commission_x1.5", commission=1.5),
        replace(base, name="leverage_x0.5", leverage=0.5),
    ]
    joint = Stress("joint", 1.5, 2.0, 1.5, 0.5)
    return [base, *single, joint]


def required_equity(spec, stop_per_oz, round_trip_cost_per_oz, rate):
    """Ekuitas minimum agar lot minimum muat di anggaran `rate` untuk stop tertentu."""
    return (stop_per_oz + round_trip_cost_per_oz) * spec.min_lot * spec.contract_size / rate


def max_stop_at_min_lot(spec, equity, rate, round_trip_cost_per_oz):
    """Jarak stop maksimum (USD/oz) yang masih bisa diambil dengan lot minimum."""
    budget = equity * rate
    return budget / (spec.min_lot * spec.contract_size) - round_trip_cost_per_oz
