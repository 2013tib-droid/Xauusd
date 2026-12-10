"""Aliran unit SINTETIS ujung-ke-ujung: fixture 03C -> replay 03C -> jembatan -> unit.

Berbeda dengan `xauusd.smallcap.synthetic.make_units` (unit dibangkitkan langsung), aliran
ini melewati sinyal, RiskGate dan eksekusi 03C yang sebenarnya pada skenario sintetis
terdaftar. Tujuannya menguji integrasi, bukan menilai strategi: harga dan jam fixture
dibangkitkan, dan sampelnya terlalu kecil untuk statistik apa pun.

Bukti asal mengikuti pola `SyntheticStream`: aliran membawa parameter dan SHA-256 isinya,
dan `verify_bridged` membangkitkan ulang dari parameter itu. Data pasar tidak bisa diberi
label SYNTHETIC hanya dengan membungkusnya di kelas ini.
"""

from datetime import timedelta
from pathlib import Path

from xauusd.research.config import load_config as load_strategy
from xauusd.research.market import Quote
from xauusd.research.phase03c.execution import Replay
from xauusd.research.phase03c.protocol import load_config, qualification_gate
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
from xauusd.research.synthetic import INITIAL_EQUITY, SCENARIOS, START, clear_synthetic_news
from xauusd.smallcap.units import units_digest, validate_stream

from .bridge import Ledger, units_from_account
from .skipmap import SkipMap

GENERATOR = "xauusd.phase04.synthetic.make_bridged_units/v1"
ROOT = Path(__file__).resolve().parents[2]
PROPOSAL_MAP = ROOT / "configs" / "phase04_skip_map.proposal.json"
# Skenario yang punya strategi target; satu skenario = satu fold sintetis.
FOLD_SCENARIOS = tuple(name for name, (strategy, _) in SCENARIOS.items() if strategy)
DEFAULTS = dict(timeframe=15, reps=6, rollover_hour_utc=22, triple_weekday=2)


class BridgedSyntheticStream(tuple):
    def __new__(cls, units, params, digest, ledger):
        obj = super().__new__(cls, units)
        obj.params = dict(params)
        obj.digest = digest
        obj.ledger = ledger
        return obj

    def provenance(self):
        return {"generator": GENERATOR, "params": dict(self.params), "units_sha256": self.digest,
                "skip_map": str(PROPOSAL_MAP.relative_to(ROOT)), "ledger": self.ledger}


def _replay(strategy_cfg, execution, timeframe, strategy, rows):
    run = Replay(strategy_cfg, timeframe, strategy, initial_equity=INITIAL_EQUITY,
                 news=clear_synthetic_news, resolution=execution["resolution"],
                 entry_wait=timedelta(seconds=execution["entry_wait_seconds"]),
                 tick_gap=timedelta(seconds=execution["tick_gap_seconds"]))
    for row in sorted(rows, key=lambda r: r.order):
        if row.kind == "minute":
            run.feed_minute(row.event)
        else:
            run.feed(row.event, sequence=row.sequence)
    run.finish(max(row.available_at for row in rows) + timedelta(minutes=1))
    return run


def _generate(timeframe, reps, rollover_hour_utc, triple_weekday):
    qualification_gate("synthetic")
    if timeframe not in (5, 15) or not isinstance(reps, int) or not 1 <= reps <= 50:
        raise ValueError("timeframe 5/15 dan reps 1..50")
    config = load_config()
    strategy_cfg = load_strategy(ROOT / "configs" / config["strategy_config"])
    skip_map = SkipMap.load(PROPOSAL_MAP).require_for(synthetic=True)
    units, ledger = [], Ledger()
    week = 0
    weeks_per_fold = timedelta(weeks=reps)
    for fold, scenario in enumerate(FOLD_SCENARIOS):
        strategy = SCENARIOS[scenario][0]
        fold_start = START + timedelta(weeks=week)
        for _ in range(reps):
            rows = scenario_inputs(START + timedelta(weeks=week), timeframe, scenario=scenario,
                                   resolution=config["execution"]["resolution"])
            week += 1
            run = _replay(strategy_cfg, config["execution"], timeframe, strategy, rows)
            quotes = [row.event for row in rows if type(row.event) is Quote]
            got, part = units_from_account(run, quotes, skip_map, segment=fold, fold=fold,
                                           rollover_hour_utc=rollover_hour_utc,
                                           triple_weekday=triple_weekday)
            units.extend(got)
            ledger.add(part)
    validate_stream(units)
    return units, ledger.as_dict()


def make_bridged_units(**kw):
    params = {**DEFAULTS, **kw}
    if set(params) != set(DEFAULTS):
        raise ValueError(f"parameter tidak dikenal: {sorted(set(params) - set(DEFAULTS))}")
    units, ledger = _generate(**params)
    return BridgedSyntheticStream(units, params, units_digest(units), ledger)


def verify_bridged(units):
    if not isinstance(units, BridgedSyntheticStream):
        raise PermissionError("bukan aliran jembatan sintetis")
    if units_digest(units) != units.digest:
        raise PermissionError("Isi aliran jembatan sintetis sudah berubah dari yang dibangkitkan.")
    if set(units.params) != set(DEFAULTS):
        raise PermissionError("Parameter generator jembatan tidak lengkap atau tidak dikenal.")
    again, ledger = _generate(**units.params)
    if units_digest(again) != units.digest or ledger != units.ledger:
        raise PermissionError("Aliran jembatan tidak bisa dibangkitkan ulang dari parameternya.")
    return units.provenance()
