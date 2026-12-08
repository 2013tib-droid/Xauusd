"""Unit, spec dan manifest buatan peninjau B16. Tanggal 2031 (fiktif), bukan data pasar."""
from dataclasses import replace
import json

from xauusd.smallcap.run import ILLUSTRATIVE_SPEC
from xauusd.smallcap.units import Unit, units_digest

# Spec "qualified" khayalan untuk menguji gerbang. Isinya tetap ilustratif; ini bukan spec broker.
QSPEC = replace(ILLUSTRATIVE_SPEC, qualified=True, source="B16-REVIEW-FIKTIF", effective_date="2031-01-01")


def mk(i=0, side=1, entry=2000.0, stop=1997.0, exit_mid=2004.5, reason="TARGET", adverse=None,
       favorable=None, spread=0.2, segment=0, nights=0, censored=False):
    if adverse is None:
        adverse = min(entry, exit_mid) if side == 1 else max(entry, exit_mid)
    if favorable is None:
        favorable = max(entry, exit_mid) if side == 1 else min(entry, exit_mid)
    day, hour = divmod(i, 20)
    month, day = divmod(day, 28)
    return Unit(segment=segment, opened=f"2031-{month + 1:02d}-{day + 1:02d}T{hour:02d}:00:00+00:00",
                closed=f"2031-{month + 1:02d}-{day + 1:02d}T{hour:02d}:30:00+00:00", side=side,
                entry_mid=float(entry), entry_spread=float(spread), stop=float(stop), exit_mid=float(exit_mid),
                exit_spread=float(spread), exit_reason=reason, adverse_mid=float(adverse),
                adverse_spread=float(spread), favorable_mid=float(favorable), favorable_spread=float(spread),
                nights=nights, censored=censored)


def stream(n=40):
    """Aliran non-sintetis kecil yang valid (selang-seling menang/kalah, long/short)."""
    out = []
    for i in range(n):
        side = 1 if i % 2 else -1
        win = i % 3 != 0
        stop = 2000.0 - side * 3.0
        exit_mid = 2000.0 + side * 4.5 if win else stop - side * 0.1  # stop: bid/ask di stop - 0,0
        out.append(mk(i=i, side=side, stop=stop, exit_mid=exit_mid, reason="TARGET" if win else "STOP",
                      segment=i // 20))
    return out


def manifest(units, spec, **over):
    m = {
        "units_sha256": units_digest(units),
        "spec_sha256": spec.digest(),
        "data_source": "B16 review fixture (fiktif)",
        "reviewer": "B16 review",
        "reviewer_independent": True,
        "reviewed_at": "2031-01-02",
        "effective_date": "2031-01-01",
        "phase04_authorization": "TIDAK ADA - fixture uji gerbang",
    }
    m.update(over)
    return m


def write_spec(spec, path):
    path.write_text(json.dumps(spec.to_dict()), encoding="utf-8")
