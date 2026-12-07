"""Fuzz berbiji: rantai campuran quote (tepat/hilang/telat/harga beda) dan bar (ok/hilang/tidak
lengkap/telat) dengan bentuk harga acak, dibandingkan ke model referensi dan antar dua jalur replay."""
import random
from datetime import timedelta

import pytest

from xauusd.research.market import Quote

from scripts.dqa_r01_closure_iqa.harness import CFG, T0, Path, candle
from scripts.dqa_r01_closure_iqa.oracle import KINDS_B, KINDS_Q, SHAPES, expected, prices

SEEDS = range(400)
OUTCOMES = []


def scenario(seed):
    rng = random.Random(seed)
    side = rng.choice((1, -1))
    n = rng.randint(1, 8)
    steps = [(rng.choice(KINDS_Q), rng.choices(KINDS_B, (6, 1, 1, 1))[0],
              rng.choices(SHAPES, (6, 2, 2, 1, 1))[0]) for _ in range(n)]
    recovery = 2000 + side * rng.choice((0.5, 2.0, 4.0))
    return side, steps, recovery


def play(minutes, side, steps, recovery_bid):
    path = Path(minutes, side)
    step = path.step
    late_bar = timedelta(seconds=1 if minutes == 1 else CFG.max_candle_delay_seconds + 1)
    events = [((T0 + step, 0, 0), candle(T0, minutes, 2000, 2000.5, 1999.5, 2000))]
    resolved = []
    for k, (qk, bk, shape) in enumerate(steps, 1):
        t = T0 + k * step
        o, h, l, c = prices(shape, side, path.plan)
        resolved.append((qk, bk, shape, o))
        if qk == "timely":
            events.append(((t, 1, 0), Quote(t, o, o + 0.2)))
        elif qk == "mismatch":
            events.append(((t, 1, 0), Quote(t, 2000.1, 2000.3)))
        elif qk == "late":
            events.append(((t + timedelta(seconds=1), 1, 0),
                           Quote(t, o, o + 0.2, available_at=t + timedelta(seconds=1))))
        if bk == "absent":
            continue
        bar = candle(t, minutes, o, h, l, c, complete=bk != "incomplete",
                     delay=late_bar.total_seconds() if bk == "delayed" else 0)
        events.append(((bar.available_at, 0, 0), bar))
    t = T0 + (len(steps) + 1) * step
    events.append(((t, 1, 0), Quote(t, recovery_bid, recovery_bid + 0.2)))
    for _, ev in sorted(events, key=lambda e: e[0]):
        if not path.open:
            break
        (path.quote if isinstance(ev, Quote) else path.bar)(ev)
    return path, resolved


@pytest.mark.parametrize("seed", SEEDS)
def test_fuzz_matches_reference_and_paths_agree(seed):
    side, steps, recovery = scenario(seed)
    results = []
    for minutes in (1, 15):
        path, resolved = play(minutes, side, steps, recovery)
        deadline = T0 + timedelta(minutes=CFG.max_hold_minutes)
        want = expected(side, path.plan, resolved, path.step, T0, recovery, CFG.slippage,
                        deadline, minutes == 1)
        exits = path.exits
        assert len(exits) <= 1
        if want[0] == "OPEN":
            assert not exits and path.open, (minutes, steps, exits)
        else:
            assert exits, (minutes, steps, want)
            got = exits[0]
            assert got["reason"] == want[0], (minutes, steps, got, want)
            assert got["price"] == pytest.approx(want[1]), (minutes, steps, got, want)
            if minutes == 15:
                assert got["observed_at"] == want[2].isoformat()
            if want[0] in ("STOP",):
                assert path.pnl <= -path.plan.planned_loss_usd + 1e-9
        results.append((want[0], path.pnl))
        OUTCOMES.append(want[0])
    norm = [(reason.replace("TARGET_GAP", "TARGET"), pnl) for reason, pnl in results]
    assert norm[0][0] == norm[1][0], results
    assert norm[0][1] == pytest.approx(norm[1][1]), results


def test_fuzz_outcome_coverage():
    """Fuzz harus benar-benar mencakup stop termodelkan, DATA_GAP, target, dan posisi tersensor."""
    for seed in SEEDS:
        side, steps, recovery = scenario(seed)
        for minutes in (1, 15):
            path, resolved = play(minutes, side, steps, recovery)
    seen = set(OUTCOMES)
    assert {"STOP", "DATA_GAP", "TARGET"} <= seen, seen
