"""(7) Gerbang mode sintetis dan input tak-qualified; validasi input; cakupan stress kronologis."""
from dataclasses import replace
import json
import math
import os

import numpy as np
import pytest

from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, SYNTHETIC_LABEL, evaluate, main
from xauusd.smallcap.spec import Stress
from xauusd.smallcap.synthetic import make_units
from xauusd.smallcap.units import write_csv, validate_stream

from _helpers import U, sim1


def _market_like_units(n=60):
    """Aliran yang TIDAK berasal dari generator sintetis: tanggal 2024 (rentang histori nyata), tanpa label."""
    out = []
    for i in range(n):
        win = i % 3 != 0
        out.append(U(side=1 if i % 2 else -1, entry=2300.0, stop=2300.0 - (1 if i % 2 else -1) * 3.0,
                     exit_mid=2300.0 + (1 if i % 2 else -1) * (4.5 if win else -3.0),
                     reason="TARGET" if win else "STOP", i=i, year=2024, segment=i // 20))
    return out


# --- gerbang -----------------------------------------------------------------------------------

def test_unqualified_refused_without_synthetic():
    with pytest.raises(PermissionError):
        evaluate(make_units(n=60), ILLUSTRATIVE_SPEC, paths=10)
    with pytest.raises(PermissionError):
        evaluate(make_units(n=60), replace(ILLUSTRATIVE_SPEC, qualified=True), paths=10, units_qualified=False)
    with pytest.raises(PermissionError):
        evaluate(make_units(n=60), ILLUSTRATIVE_SPEC, paths=10, units_qualified=True)


def test_synthetic_label_in_json_and_markdown(tmp_path):
    main(["--synthetic", "--paths", "20", "--out", str(tmp_path)])
    rep = json.loads((tmp_path / "smallcap.json").read_text(encoding="utf-8"))
    assert rep["label"] == SYNTHETIC_LABEL
    assert SYNTHETIC_LABEL in (tmp_path / "smallcap.md").read_text(encoding="utf-8")


def test_synthetic_mode_refuses_unlabeled_units_api():
    # Mode sintetis harus menolak aliran yang tidak berasal (atau tidak berlabel) dari generator sintetis.
    with pytest.raises((PermissionError, ValueError)):
        evaluate(_market_like_units(), ILLUSTRATIVE_SPEC, paths=10, synthetic=True)


def test_synthetic_mode_refuses_unlabeled_units_cli(tmp_path):
    csv = tmp_path / "units_2024.csv"
    write_csv(_market_like_units(), csv)
    out = tmp_path / "out"
    with pytest.raises((SystemExit, PermissionError, ValueError)):
        main(["--synthetic", "--units", str(csv), "--paths", "10", "--out", str(out)])
    assert not (out / "smallcap.json").exists(), "data tak berlabel diproses dan dicap SYNTHETIC"


def test_qualified_path_is_self_declared(tmp_path):
    # Karakterisasi (bukan syarat): jalur non-sintetis hanya butuh flag JSON + flag CLI, tanpa manifest/hash.
    spec = dict(ILLUSTRATIVE_SPEC.to_dict(), qualified=True)
    (tmp_path / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    write_csv(_market_like_units(), tmp_path / "u.csv")
    main(["--units", str(tmp_path / "u.csv"), "--units-qualified", "--spec", str(tmp_path / "spec.json"),
          "--paths", "10", "--out", str(tmp_path / "o")])
    assert json.loads((tmp_path / "o" / "smallcap.json").read_text())["label"] == "QUALIFIED INPUT"


# --- validasi input ----------------------------------------------------------------------------

@pytest.mark.parametrize("field", ["entry_mid", "stop", "exit_mid", "adverse_mid", "favorable_mid", "entry_spread"])
@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_non_finite_prices_rejected(field, bad):
    u = replace(U(), **{field: bad})
    with pytest.raises(ValueError):
        validate_stream([u])


def test_stop_inside_entry_spread_rejected():
    # Long: stop adalah level BID. Bid entry = 2000 - 0,10 = 1999,90. Stop 1999,95 sudah tersentuh saat entry.
    with pytest.raises(ValueError):
        U(stop=1999.95, exit_mid=2004.5).validate()


def test_stop_exit_requires_adverse_reaching_stop():
    # exit_reason STOP tetapi bid terburuk tidak pernah menyentuh stop: data tidak konsisten.
    with pytest.raises(ValueError):
        U(stop=1990.0, exit_mid=1995.0, reason="STOP", adverse=1995.0).validate()


def test_negative_nights_rejected():
    with pytest.raises(ValueError):
        U(nights=-3).validate()


def test_nan_does_not_silently_poison_results():
    # Kalau NaN lolos validasi, ekuitas menjadi NaN tanpa ruin dan tanpa error.
    u = replace(U(), exit_mid=math.nan)
    try:
        validate_stream([u])
    except ValueError:
        return
    r = sim1([u, U(i=1)], ILLUSTRATIVE_SPEC, 0.07)
    assert np.isfinite(r["terminal"][0]), "terminal NaN, ruin=%s" % r["ruin"][0]


# --- cakupan preregistrasi ---------------------------------------------------------------------

def test_chronological_stream_is_stressed():
    # Preregistrasi: "Stress the qualified chronological streams and the same sampled blocks ...".
    rep = evaluate(make_units(), ILLUSTRATIVE_SPEC, paths=20, synthetic=True)
    arm = next(a for a in rep["arms"] if a["base_rate"] == 0.05)
    chrono_keys = set(arm) - {"base_rate", "policy", "bootstrap", "bootstrap_note"}
    stressed = [k for k in chrono_keys if "stress" in k] + [k for k in arm["chronological"] if "stress" in k]
    assert stressed, f"hanya {sorted(chrono_keys)}; stress kronologis tidak dilaporkan"


def test_no_lookahead_in_sizing():
    # Sizing trade ke-t tidak boleh bergantung pada hasil trade ke-t atau sesudahnya.
    units = make_units(n=80, seed=5)
    base = sim1(units, ILLUSTRATIVE_SPEC, 0.05, "adaptive")
    alt = list(units)
    alt[40] = replace(units[40], exit_mid=units[40].stop - units[40].side * 0.1, exit_reason="STOP",
                      adverse_mid=min(units[40].adverse_mid, units[40].stop - 0.1, key=lambda p: units[40].side * p))
    r = sim1(alt, ILLUSTRATIVE_SPEC, 0.05, "adaptive")
    assert np.array_equal(base["lots"][0, :41], r["lots"][0, :41])
