import numpy as np

from xauusd.smallcap.simulate import simulate
from xauusd.smallcap.spec import Stress
from xauusd.smallcap.units import Unit, to_arrays

BASE = Stress()


def U(side=1, entry=2000.0, stop=1997.0, exit_mid=2004.5, reason="TARGET", adverse=None, favorable=None,
      spread=0.2, segment=0, i=0, nights=0, censored=False, year=2030):
    if adverse is None:
        adverse = min(entry, exit_mid) if side == 1 else max(entry, exit_mid)
    if favorable is None:
        favorable = max(entry, exit_mid) if side == 1 else min(entry, exit_mid)
    day, hour = divmod(i, 20)
    return Unit(segment=segment, opened=f"{year}-01-{day + 1:02d}T{hour:02d}:00:00+00:00",
                closed=f"{year}-01-{day + 1:02d}T{hour:02d}:30:00+00:00", side=side, entry_mid=entry,
                entry_spread=spread, stop=stop, exit_mid=exit_mid, exit_spread=spread, exit_reason=reason,
                adverse_mid=adverse, adverse_spread=spread, favorable_mid=favorable, favorable_spread=spread,
                nights=nights, censored=censored)


def sim1(units, spec, rate, policy="fixed", stress=BASE, eq=100.0):
    return simulate(to_arrays(units), np.arange(len(units))[None, :], spec, rate, policy, stress, eq)
