"""Count generator quotes whose observation is later than their timestamp (DQA-R-01 exposure)."""
import os, sys
sys.path.insert(0, os.environ["ROOT"])
from datetime import datetime, timezone
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
from xauusd.research.synthetic import SCENARIOS
from xauusd.research.market import Quote
a = datetime(2022, 1, 1, tzinfo=timezone.utc)
late = tot = 0
for sc in SCENARIOS:
    for tf in (5, 15):
        for res in ("tick", "M1"):
            for r in scenario_inputs(a, tf, scenario=sc, resolution=res):
                if type(r.event) is Quote:
                    tot += 1
                    late += r.event.observed_at != r.event.timestamp
print("quotes", tot, "late", late)
