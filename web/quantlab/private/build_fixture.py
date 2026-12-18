"""Run from repo root via python -m web.quantlab.private.build_fixture."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests/realtime"))
from test_phase_05a_latency_v2 import BUY, SELL, SOURCE, entry_quote, event_for, make_v2, warm_input


def snapshot(case):
    frame, scenario, direction = case
    events, boundary = warm_input(case)
    engine = make_v2()()
    bars = []
    for event in (*events, event_for(SOURCE, "HEARTBEAT", boundary.timestamp)):
        result = engine.apply(event)
        bars.extend([bar["opens_at"].isoformat(), bar["bid"]["close"]]
                    for bar in result.candles if bar["timeframe"] == frame)
    row, = (r for r in result.signals if (r["timeframe"], r["strategy_id"]) == (frame, "S01"))
    if row["published_direction"] != direction or row["source"]["synthetic"] is not True:
        raise ValueError("Unexpected fixture")
    engine.apply(entry_quote(case, boundary.timestamp))
    plan = engine.entries[frame, "S01"].plan
    return dict(frame=frame, scenario=scenario, direction=direction, bars=bars[-80:],
                at=boundary.timestamp.isoformat(), entry=plan.reference_price,
                sl=plan.sl, tp=plan.tp, risk=plan.planned_loss_usd)


if __name__ == "__main__":
    Path(__file__).with_name("fixture.json").write_text(
        json.dumps(list(map(snapshot, (BUY, SELL))), indent=2) + "\n", encoding="utf8")
