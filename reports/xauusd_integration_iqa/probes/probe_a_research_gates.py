"""Independent Track A probe: research freeze, holdout and source gates.

Run from a checkout of the synthetic integration candidate:
    python -I <this file> <candidate-checkout>
Only synthetic, in-memory values are used. No market data is read.
"""
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone

sys.path.insert(0, sys.argv[1])
from xauusd.research.phase03c import protocol as P  # noqa: E402

UTC = timezone.utc
results = []


def expect_blocked(name, fn, code):
    try:
        fn()
    except P.Blocked as exc:
        results.append((name, "PASS" if str(exc) == code else f"FAIL wrong code {exc}"))
    except Exception as exc:  # noqa: BLE001
        results.append((name, f"FAIL unexpected {type(exc).__name__}: {exc}"))
    else:
        results.append((name, "FAIL accepted"))


class Sneaky(str):
    def __eq__(self, other):
        return True
    __hash__ = str.__hash__


cfg = P.load_config()
approved = list(P.folds(cfg))
fold = approved[0]
expect_blocked("source=historical", lambda: P.qualification_gate("historical"), "HISTORICAL_QUALIFICATION_UNAVAILABLE")
expect_blocked("source=Synthetic (case)", lambda: P.qualification_gate("Synthetic"), "HISTORICAL_QUALIFICATION_UNAVAILABLE")
expect_blocked("source=str-subclass eq-always-true", lambda: P.qualification_gate(Sneaky("historical")), "HISTORICAL_QUALIFICATION_UNAVAILABLE")
expect_blocked("source=None", lambda: P.qualification_gate(None), "HISTORICAL_QUALIFICATION_UNAVAILABLE")
expect_blocked("holdout=True synthetic", lambda: P.qualification_gate("synthetic", holdout=True), "FINAL_HOLDOUT_LOCKED")
expect_blocked("holdout start moved to 2025-02-01", lambda: list(P.folds({**cfg, "holdout": ["2025-02-01", "2026-12-01"]})), "FINAL_HOLDOUT_LOCKED")
expect_blocked("unapproved fold (shifted 1 day)", lambda: P.guard_fold(replace(fold, test_end=fold.test_end + timedelta(days=1)), "synthetic"), "UNAPPROVED_FOLD")
expect_blocked("partition historical source", lambda: P.partition(fold, [], source="historical"), "HISTORICAL_QUALIFICATION_UNAVAILABLE")
last = approved[-1]
results.append(("last approved fold ends <= HOLDOUT_START", "PASS" if last.test_end <= P.HOLDOUT_START else f"FAIL {last.test_end}"))
results.append(("approved fold count", f"INFO {len(approved)} folds {approved[0].test_start.date()}..{last.test_end.date()}"))

# Label-only provenance: a row of any origin labelled "synthetic" before 2025 is admitted.
obs = P.Observation(available_at=fold.train_start + timedelta(days=1), outcome_end=fold.train_start + timedelta(days=1, minutes=15))
train, test, warm = P.partition(fold, [obs], source="synthetic")
results.append(("label-only provenance (pre-2025 row labelled synthetic)", "INFO admitted" if train == [obs] else "INFO rejected"))

from xauusd.research.phase03c import walk_forward as W  # noqa: E402
from xauusd.research.market import Candle, OHLC  # noqa: E402
o = OHLC(*(2000.0,) * 4) if len(OHLC.__dataclass_fields__) == 4 else None
if o is not None:
    t0 = datetime(2024, 12, 31, 23, 45, tzinfo=UTC)
    try:
        c = Candle(opens_at=t0, closes_at=t0 + timedelta(minutes=15), available_at=t0 + timedelta(minutes=15), bid=o, ask=OHLC(*(2000.3,) * 4))
        row = W.Input(c, outcome_end=t0 + timedelta(minutes=30))
        expect_blocked("walk_forward input crossing 2025-01-01", lambda: W._inputs([row], 15), "FINAL_HOLDOUT_LOCKED")
    except TypeError as exc:
        results.append(("walk_forward input crossing 2025-01-01", f"SKIP constructor {exc}"))

width = max(len(n) for n, _ in results)
for n, r in results:
    print(f"{n:<{width}}  {r}")
sys.exit(1 if any(r.startswith("FAIL") for _, r in results) else 0)
