"""Probe review ulang B16 (MED-A, MED-B) — ditulis peninjau, independen dari tes penulis.

Oracle skalar di bawah ditulis ulang dari docstring simulate.py, bukan disalin dari kodenya.
"""
import math
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from xauusd.smallcap import run, units as U
from xauusd.smallcap.spec import stress_set
from xauusd.smallcap.synthetic import make_units

SPEC = run.ILLUSTRATIVE_SPEC
BASE = stress_set()[0]
T0 = datetime(2030, 1, 7, 8, tzinfo=timezone.utc)
NAN = math.nan


@pytest.fixture(autouse=True)
def _bypass_synthetic_gate(monkeypatch):
    # Probe ini menguji mekanika fold/skip pada aliran rakitan; gerbang asal diuji di tempat lain.
    monkeypatch.setattr(run, "verify_synthetic", lambda u: {"generator": "probe", "params": {}, "units_sha256": "0"*64})


def unit(i, *, fold, segment, win, dist=1.0, side=1, skip=""):
    opened = T0 + timedelta(hours=6 * i)
    if skip:
        return U.Unit(segment=segment, fold=fold, opened=opened.isoformat(), closed=opened.isoformat(),
                      side=side, entry_mid=NAN, entry_spread=NAN, stop=NAN, exit_mid=NAN, exit_spread=NAN,
                      exit_reason="SKIPPED", adverse_mid=NAN, adverse_spread=NAN, favorable_mid=NAN,
                      favorable_spread=NAN, skip_reason=skip)
    e = 2000.0
    stop = e - side * dist
    x = e + side * 1.5 * dist if win else stop
    return U.Unit(segment=segment, fold=fold, opened=opened.isoformat(),
                  closed=(opened + timedelta(hours=2)).isoformat(), side=side, entry_mid=e, entry_spread=0.0,
                  stop=stop, exit_mid=x, exit_spread=0.0, exit_reason="TARGET" if win else "STOP",
                  adverse_mid=min(e, x) if side == 1 else max(e, x), adverse_spread=0.0,
                  favorable_mid=max(e, x) if side == 1 else min(e, x), favorable_spread=0.0)


def oracle_fixed(us, rate, eq0=100.0):
    """Akun skalar, kebijakan fixed, stress base, tanpa komisi/financing."""
    eq, streak, best_streak, n = eq0, 0, 0, 0
    slip, cs, step = SPEC.slippage, SPEC.contract_size, SPEC.lot_step
    for u in us:
        if u.skip_reason:
            continue
        s = u.side
        entry = u.entry_mid + s * slip
        exitp = u.exit_mid - s * slip
        per_lot = (s * (entry - u.stop) + slip) * cs
        steps = min(math.floor(rate * eq / (per_lot * step) + 1e-9), math.floor(SPEC.max_lot / step + 1e-9))
        if steps < round(SPEC.min_lot / step):
            continue
        lots = steps * step
        pnl = s * (exitp - entry) * lots * cs
        eq += pnl
        n += 1
        streak = streak + 1 if pnl < 0 else 0
        best_streak = max(best_streak, streak)
    return eq, n, best_streak


def stream(fold0_wins, fold1_wins, n=35):
    out, i = [], 0
    for f, wins in ((0, fold0_wins), (1, fold1_wins)):
        for k in range(n):
            out.append(unit(i, fold=f, segment=f * 2 + (k >= n // 2), win=wins(k)))
            i += 1
    return out


def arm(rep, rate, policy):
    return next(a for a in rep["arms"] if a["base_rate"] == rate and a["policy"] == policy)


def strip(x):
    return {k: v for k, v in x.items() if k != "fold"}


# ---- MED-A ---------------------------------------------------------------------------------------

def test_fold_score_matches_scalar_oracle_with_fresh_account():
    us = stream(lambda k: k % 3 == 0, lambda k: k % 2 == 0)
    rep = run.evaluate(us, SPEC, paths=50, synthetic=True)
    for rate in (0.02, 0.07):
        a = arm(rep, rate, "fixed")
        for f in (0, 1):
            eq, n, st = oracle_fixed([u for u in us if u.fold == f], rate)
            c = a["fold_scoring"][f]["chronological"]
            assert c["terminal_equity"] == pytest.approx(eq, abs=1e-9)
            assert c["executed"] == n and c["longest_losing_streak"] == st
        eq, n, _ = oracle_fixed(us, rate)
        assert a["chronological"]["terminal_equity"] == pytest.approx(eq, abs=1e-9)  # kontinuitas


def test_fold1_independent_of_fold0_content_including_bootstrap():
    good = run.evaluate(stream(lambda k: True, lambda k: k % 2 == 0), SPEC, paths=200, synthetic=True)
    bad = run.evaluate(stream(lambda k: False, lambda k: k % 2 == 0), SPEC, paths=200, synthetic=True)
    for g, b in zip(good["arms"], bad["arms"]):
        assert strip(g["fold_scoring"][1]) == strip(b["fold_scoring"][1])
    # dan kontinuitas memang berbeda — kalau tidak, probe ini tidak membedakan apa-apa
    assert arm(good, 0.07, "fixed")["chronological"] != arm(bad, 0.07, "fixed")["chronological"]


def test_ruin_does_not_carry_into_next_fold_but_does_in_continuity():
    us = [unit(i, fold=0, segment=0, win=False, dist=0.2) for i in range(40)]
    us += [unit(40 + i, fold=1, segment=1, win=True, dist=0.2) for i in range(40)]
    rep = run.evaluate(us, SPEC, paths=20, synthetic=True)
    a = arm(rep, 0.07, "fixed")
    f1 = a["fold_scoring"][1]["chronological"]
    assert f1["skips"]["RUINED"] == 0 and f1["terminal_equity"] > 100
    if a["fold_scoring"][0]["chronological"]["ruin"]:
        assert a["chronological"]["skips"]["RUINED"] > 0


def test_fold_scoring_equals_evaluating_each_fold_alone():
    us = list(make_units(n=240, segments=6, folds=3, seed=11))
    rep = run.evaluate(us, SPEC, paths=100, synthetic=True)
    for f in rep["folds"]:
        alone = run.evaluate([u for u in us if u.fold == f], SPEC, paths=100, synthetic=True)
        for a, b in zip(rep["arms"], alone["arms"]):
            assert strip(a["fold_scoring"][rep["folds"].index(f)]) == strip(b["fold_scoring"][0])


# ---- MED-B ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("reason", U.UPSTREAM_SKIPS)
def test_upstream_skips_change_only_denominators(reason):
    base = stream(lambda k: k % 3 != 1, lambda k: k % 4 != 0)
    # sisipkan skip di tengah streak kalah dan di awal fold 1
    with_skip, i = [], 0
    for u in base:
        if u.fold == 1 and not any(x.fold == 1 for x in with_skip):
            with_skip.append(replace(unit(0, fold=1, segment=u.segment, win=True, skip=reason),
                                     opened=u.opened, closed=u.opened))
        with_skip.append(u)
        if u.exit_reason == "STOP":
            sk = unit(0, fold=u.fold, segment=u.segment, win=True, skip=reason)
            with_skip.append(replace(sk, opened=u.closed, closed=u.closed))
    n_sk = len(with_skip) - len(base)
    r0 = run.evaluate(base, SPEC, paths=100, synthetic=True)
    r1 = run.evaluate(with_skip, SPEC, paths=100, synthetic=True)
    for a, b in zip(r0["arms"], r1["arms"]):
        ca, cb = a["chronological"], b["chronological"]
        for k in ("terminal_equity", "executed", "longest_losing_streak", "skips", "max_drawdown_mtm"):
            assert ca[k] == cb[k], k
        assert cb["upstream_skips"][reason] == n_sk and cb["opportunities"] == ca["opportunities"] + n_sk
        assert cb["skip_rates"]["MIN_LOT"] == pytest.approx(ca["skips"]["MIN_LOT"] / cb["opportunities"])
        assert a.get("bootstrap") == b.get("bootstrap")
        assert sum(f["chronological"]["opportunities"] for f in b["fold_scoring"]) == cb["opportunities"]
        fs = b["fold_summary"]
        assert fs["opportunities"] == cb["opportunities"] and fs["upstream_skips"][reason] == n_sk
        assert fs["executed"] == sum(f["chronological"]["executed"] for f in b["fold_scoring"])


def test_fold_with_only_upstream_skips_is_not_evaluable_not_crash():
    us = [unit(i, fold=0, segment=0, win=i % 2 == 0) for i in range(35)]
    us += [unit(35 + i, fold=1, segment=1, win=True, skip="BLACKOUT") for i in range(5)]
    rep = run.evaluate(us, SPEC, paths=20, synthetic=True)
    f1 = rep["arms"][0]["fold_scoring"][1]["chronological"]
    assert f1["status"] == "NOT EVALUABLE" and f1["executed"] == 0 and f1["opportunities"] == 5
    run.to_markdown(rep)


def test_csv_roundtrip_with_empty_skip_cells(tmp_path):
    us = [unit(0, fold=0, segment=0, win=True), unit(1, fold=0, segment=0, win=True, skip="EXPOSURE_CAP")]
    p = tmp_path / "u.csv"
    U.write_csv(us, p)
    back = U.load_csv(p)
    assert U.units_digest(back) == U.units_digest(us)
    U.validate_stream(back)


@pytest.mark.parametrize("mut", [
    dict(fold=-1), dict(fold=True), dict(skip_reason="MIN_LOT"), dict(skip_reason="blackout"),
    dict(exit_mid=2000.0), dict(nights=1), dict(censored=True), dict(closed=(T0 + timedelta(hours=1)).isoformat()),
    dict(exit_reason="STOP"), dict(entry_mid=2000.0),
])
def test_malformed_skip_unit_rejected(mut):
    sk = unit(0, fold=0, segment=0, win=True, skip="BLACKOUT")
    with pytest.raises(ValueError):
        replace(sk, **mut).validate()


def test_stream_rejects_fold_regression_and_cross_fold_segment():
    a = unit(0, fold=1, segment=0, win=True)
    b = unit(1, fold=0, segment=1, win=True)
    with pytest.raises(ValueError):
        U.validate_stream([a, b])
    c = unit(1, fold=2, segment=0, win=True)
    with pytest.raises(ValueError):
        U.validate_stream([replace(a, fold=1), c])


def test_skip_unit_inside_open_position_allowed_but_executed_overlap_rejected():
    a = unit(0, fold=0, segment=0, win=True)
    inside = (datetime.fromisoformat(a.opened) + timedelta(hours=1)).isoformat()
    sk = replace(unit(0, fold=0, segment=0, win=True, skip="EXPOSURE_CAP"), opened=inside, closed=inside)
    U.validate_stream([a, sk])
    ex = replace(a, opened=inside, closed=(datetime.fromisoformat(inside) + timedelta(hours=2)).isoformat())
    with pytest.raises(ValueError):
        U.validate_stream([a, sk, ex])
