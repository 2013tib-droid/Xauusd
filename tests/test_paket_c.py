import json
import os
from dataclasses import replace

import pytest

from xauusd.riset import paket_c
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, chronological
from xauusd.smallcap.spec import Stress
from xauusd.smallcap.synthetic import make_units
from xauusd.smallcap.units import to_arrays


def test_readiness(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        pytest.fail("bootstrap tidak boleh berjalan")

    monkeypatch.setattr("xauusd.smallcap.run.monte_carlo", forbidden)
    result = paket_c.report(checkpoint_dir=tmp_path)
    assert len(list(tmp_path.glob("fold-*.json"))) == 8
    assert all(c["status"] == "BLOCKED" for c in result["cells"])
    payload = json.dumps(result, allow_nan=False)
    evidence = result["evidence"]
    assert len(evidence) == 11 and set(evidence) == {c["id"] for c in result["cells"]}
    assert evidence["R4-HOLDOUT"]["denied"] == "FINAL_HOLDOUT_LOCKED"
    assert result["development"]["m15_comparison"]["mismatch"] == 0
    for source in ("R1-M5", "R1-M15"):
        ladder = evidence[source]["synthetic_ladder"]
        assert set(ladder) == {k for k in evidence if k.startswith("R3-")}
        for rung, profiles in ladder.items():
            assert profiles.keys() == evidence[rung].keys()
            for rows in profiles.values():
                assert len({(r["stress"], r["risk"], r["policy"]) for r in rows}) == 72
                assert all(r["assessment"] == "NOT_EVALUABLE" for r in rows)
    r2 = evidence["R2"]
    assert r2["training_attempts"] == 80 and len(r2["windows"]) == 8
    assert r2["windows"][-1]["test_end_exclusive"] == "2025-01-01T00:00:00+00:00"
    assert {c["candidate_id"] for c in r2["manifest"]["candidates"]} == {
        f"S0{i}-M{tf}" for i in range(1, 6) for tf in (5, 15)}
    for capital in (100, 250, 500, 1000, 2000):
        for profile in evidence[f"R3-{capital}"].values():
            assert not profile["spec"]["qualified"]
            pairs = profile["pairs"]
            assert len({(p["stress"], p["risk"]) for p in pairs}) == 36
            for pair in pairs:
                for policy in ("fixed", "adaptive"):
                    stats = pair[policy]
                    if stats["executed"] < 30:
                        assert stats["status"] == "NOT EVALUABLE"
                        assert not {"win_rate", "profit_factor", "expectancy_usd", "target_only"} & stats.keys()
                    if stats["censored"]:
                        assert "target_only" not in stats
    micro = evidence["R3-100"]["micro"]["pairs"]
    assert any(p["fixed"]["deployed_lots"] != p["adaptive"]["deployed_lots"] for p in micro)
    assert evidence["R3-100"]["standard"]["pairs"][0]["fixed"]["skips"]["MIN_LOT"] > 0

    # Reuse this checked synthetic report in the Node dashboard step.
    if output := os.environ.get("PAKET_C_TEST_OUTPUT"):
        with open(output, "x", encoding="utf-8") as stream:
            stream.write(payload)


def test_net_profit_factor_and_swap():
    # 0.01 lot = 1 oz, gain 4.50 or loss 3 before costs.
    spec = replace(ILLUSTRATIVE_SPEC, commission_per_lot_side=5, financing_per_lot_night=10,
                   max_lot=0.01)
    units = [replace(u, nights=1, carry_nights=1) for u in
             make_units(n=40, spread=0.2, stop_sd=0, price=2000)]
    stats, _ = chronological(to_arrays(units), spec, 0.07, "fixed", Stress(), 1000)
    wins = sum(u.exit_reason == "TARGET" for u in units)
    # STOP exit mid is 0.10 inside stop. Net gain 4.00, net loss 3.40.
    assert stats["profit_factor"] == pytest.approx(wins * 4 / ((40 - wins) * 3.4))
    assert stats["expectancy_usd"] == pytest.approx((wins * 4 - (40 - wins) * 3.4) / 40)


def test_no_loss_has_json_safe_factor():
    stats, _ = chronological(to_arrays(make_units(n=30, win_rate=1)), ILLUSTRATIVE_SPEC,
                             0.07, "fixed", Stress(), 1000)
    assert stats["profit_factor"] is None and stats["profit_factor_status"] == "UNBOUNDED"


@pytest.mark.parametrize("win,net,met", [(0.60, 1, False), (0.61, 0, False), (0.61, 1, True)])
def test_strict_target(win, net, met):
    assert paket_c._target({"win_rate": win, "expectancy_usd": net}) is met


@pytest.mark.parametrize("censored,target,expected", [
    (True, False, "INSUFFICIENT_EVIDENCE"),
    (False, True, "INSUFFICIENT_EVIDENCE"),
    (False, False, "FAILED_TARGET"),
])
def test_fixture_assessment(censored, target, expected):
    stats = dict(status="EVALUATED", censored=censored, target_only=target)
    assert paket_c._assessment(stats) == expected
