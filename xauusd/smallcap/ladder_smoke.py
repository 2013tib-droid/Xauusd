"""Synthetic-only end-to-end bootstrap rehearsal across the frozen capital ladder.

This composes the existing evaluator; it does not change account or qualification
rules. It cannot ingest files, select capital, qualify a broker, or recommend an
arm. Its deliberately small path count is a software smoke test, not preregistered
inference.
"""

import argparse
import hashlib
import json
from dataclasses import replace

from .kelayakan import CAPITAL_LADDER
from .run import ILLUSTRATIVE_SPEC, SYNTHETIC_LABEL, evaluate
from .synthetic import make_units

SMOKE_PATHS = 64
FIXTURE = {"n": 64, "segments": 4, "seed": 7, "win_rate": 0.4}


def canonical_json(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))


def report():
    """Generate the same artificial stream for each rung; never accept data input."""
    units = make_units(**FIXTURE)
    standard = replace(ILLUSTRATIVE_SPEC, commission_per_lot_side=3.0,
                       source="SYNTHETIC standard, 100 oz")
    micro = replace(standard, contract_size=1, commission_per_lot_side=0.03,
                    source="SYNTHETIC micro, 1 oz")
    cases = [{"profile": "micro", "capital_usd": CAPITAL_LADDER[0],
              "result": evaluate(units, micro, paths=SMOKE_PATHS, synthetic=True,
                                 initial_equity=CAPITAL_LADDER[0])}]
    for capital in CAPITAL_LADDER:
        cases.append({"profile": "standard", "capital_usd": capital,
                      "result": evaluate(units, standard, paths=SMOKE_PATHS,
                                         synthetic=True, initial_equity=capital)})
    body = {
        "schema": "smallcap-ladder-smoke/v1",
        "label": SYNTHETIC_LABEL,
        "historical_execution": "BLOCKED",
        "qualified": False,
        "capital_selection": None,
        "paths_per_bootstrap": SMOKE_PATHS,
        "purpose": "SMOKE ONLY — bukan bootstrap 10.000 jalur yang dipreregistrasi",
        "sampling_note": ("Fixture peluang sama untuk semua akun; bootstrap bersyarat "
                          "pada trade yang dapat dieksekusi arm masing-masing. "
                          "Tidak ada ranking atau agregasi probabilitas antar-akun."),
        "fixture": units.provenance(),
        "cases": cases,
    }
    return {**body, "sha256": hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)  # no data, paths, budget or broker-profile arguments
    print(canonical_json(report()))


if __name__ == "__main__":
    main()
