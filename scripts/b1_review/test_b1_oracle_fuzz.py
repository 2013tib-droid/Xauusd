"""Fuzz B1: rantai missing/late/invalid/mismatch sembarang + bar tidak lengkap/terlambat/absen/tumpang tindih
kalender/OHLC rusak, dibandingkan dengan oracle prefiks milik peninjau (b1_harness.oracle).

Tiap skenario dijalankan di dua engine (03B 15 menit dan 03C M1). Yang diperiksa: alasan exit, harga fill,
waktu observasi, jumlah exit (tepat satu atau nol), P&L, dan censoring di akhir input.
"""
from collections import Counter

import pytest

import b1_harness as H

STATS = Counter()


def _check(sc, engine_cls):
    eng = H.run(sc, engine_cls)
    exp = H.oracle(sc, engine_cls, eng.plan)
    exits = eng.exits()
    ctx = (engine_cls.name, sc, exits, exp)
    if exp.reason is None:
        assert exits == [], ctx
        assert eng.open_positions() == 1, ctx
        if engine_cls is H.EngineM1:
            assert eng.r.events[-1]["event"] == "INCOMPLETE", ctx
            assert eng.r.trades == [], ctx
        return exp, eng
    assert len(exits) == 1, ctx
    e = exits[0]
    assert e["reason"] == exp.reason, ctx
    assert e["observed_at"] == exp.observed_at.isoformat(), ctx
    assert e["price"] == pytest.approx(exp.price, abs=1e-9), ctx
    assert eng.pnl() == pytest.approx(exp.pnl, abs=1e-6), ctx
    assert eng.open_positions() == 0, ctx
    if exp.reason in ("STOP", "STOP_GAP"):
        assert eng.pnl() <= -eng.plan.planned_loss_usd + 1e-6, ctx
    return exp, eng


@pytest.mark.parametrize("side", [1, -1], ids=["long", "short"])
def test_fuzz_against_prefix_oracle(scenario_seed, side):
    plan = H.Engine03B(side).plan
    sc = H.make_scenario(scenario_seed, side, plan)
    results = {}
    for engine_cls in H.ENGINES:
        exp, eng = _check(sc, engine_cls)
        results[engine_cls.name] = (exp, eng)
        STATS[(engine_cls.name, exp.reason)] += 1
        if exp.reason == "DATA_GAP" and eng.pnl() > -eng.plan.planned_loss_usd + 1e-9 and \
                H.breach_evidence_before(sc, engine_cls, eng.plan, exp.observed_at):
            STATS[(engine_cls.name, "FINDING_F1_PROFITABLE_OR_SHALLOW_DATA_GAP_AFTER_BREACH")] += 1
        if exp.reason == "DATA_GAP" and eng.pnl() > -eng.plan.planned_loss_usd + 1e-9 and \
                H.admissible_breach_seen_before(sc, engine_cls, eng.plan, exp.observed_at):
            STATS[(engine_cls.name, "FINDING_F1b_ADMISSIBLE_BAR_BREACH_KNOWN_BEFORE_DATA_GAP")] += 1
        if exp.reason == "DATA_GAP" and side * (exp.price - eng.plan.tp) > 1e-9:
            STATS[(engine_cls.name, "FINDING_F2_DATA_GAP_BEYOND_TP")] += 1
    # Tanpa bar terlambat-tapi-ditoleransi (03B saja), kedua engine harus sepakat 1:1.
    if not any(s.bar_kind == "late_small" for s in sc.slots):
        # STOP_GAP vs STOP_GAP, DATA_GAP vs DATA_GAP; satu-satunya beda nama: TARGET_GAP (03B) = TARGET (M1).
        (e3, g3), (em, gm) = results["03B"], results["M1"]
        same = {"TARGET_GAP": "TARGET"}
        assert same.get(e3.reason, e3.reason) == same.get(em.reason, em.reason) and g3.pnl() == pytest.approx(gm.pnl(), abs=1e-6), (sc, e3, em)


def test_zz_report_distribution(request):
    """Cetak distribusi hasil fuzz (dijalankan terakhir di file ini)."""
    for key in sorted(STATS, key=str):
        print(key, STATS[key])
    assert sum(v for k, v in STATS.items() if not k[1] or not str(k[1]).startswith("FINDING")) > 0
