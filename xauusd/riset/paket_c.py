"""Gladi tanpa input pasar, pemilihan modal, bootstrap atau akses holdout."""

import argparse
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from xauusd.kualifikasi.bar import Bar
from xauusd.phase04.synthetic import make_bridged_units
from xauusd.research.phase03c import protocol
from xauusd.research.phase03c.walk_forward_registry import registry
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, chronological
from xauusd.smallcap.spec import stress_set
from xauusd.smallcap.synthetic import make_units
from xauusd.smallcap.units import to_arrays, units_digest, validate_stream

from . import matriks
from .normalisasi import normalisasi_dev
from .sintetis import _git_head


def _development():
    start = datetime(2022, 3, 9, 14, tzinfo=timezone.utc)
    bars = [Bar(start + timedelta(minutes=i), *map(Decimal, [10, 12, 9, 11]))
            for i in range(15)]
    _, evidence = normalisasi_dev(bars, start, start + timedelta(minutes=15), m15=bars[:1])
    return evidence


def _walk_forward(sha, checkpoint_dir):
    result = registry(sha, checkpoint_dir=checkpoint_dir)
    cfg = protocol.load_config()
    size = cfg["selection"]["family_size"]
    if len(result["manifest"]["candidates"]) != size:
        raise ValueError("keluarga tidak lengkap")
    windows = []
    for fold, row in zip(protocol.folds(cfg), result["folds"], strict=True):
        cutoff = fold.test_start - fold.embargo
        begin = fold.test_start + fold.embargo
        # Uji label yang baru diketahui tepat di batas eksklusif pada setiap fold.
        early = protocol.Observation(fold.train_start, cutoff - timedelta(seconds=1))
        late = protocol.Observation(fold.train_start, cutoff)
        valid = protocol.Observation(begin, fold.test_end - timedelta(seconds=1))
        train, test, _ = protocol.partition(fold, [early, late, valid], source="synthetic")
        if (train != [early] or test != [valid] or fold.test_end > protocol.HOLDOUT_START
                or row["training_attempt_count"] != size):
            raise ValueError("partisi atau jumlah kandidat tidak sah")
        windows.append(row["boundaries"])
    # Satu konfigurasi tetap per identitas. Tidak ada grid tambahan di luar 10 trial.
    entries = result["manifest"]["candidates"]
    space = {"candidate_ids": [entry["candidate_id"] for entry in entries],
             "fixed_strategy": json.loads(entries[0]["strategy_config_json"]),
             "fixed_execution": json.loads(entries[0]["execution_config_json"])}
    return {"manifest": result["manifest"], "windows": windows, "parameter_space": space,
            "training_attempts": result["training_attempt_count"],
            "selection": cfg["selection"], "acceptance": cfg["acceptance"],
            "statistics": cfg["statistics"], "walk_forward": cfg["walk_forward"]}


def _fixture():
    # Jam buka 02/08/14/20 UTC. Rollover fiktif 21 UTC diketahui sebelum sizing.
    units = []
    for unit in make_units(n=40, segments=1, seed=7, win_rate=0.4):
        nights = int(datetime.fromisoformat(unit.opened).hour == 20)
        units.append(replace(unit, nights=nights, carry_nights=nights))
    validate_stream(units)
    return units


def _target(stats):
    return stats["win_rate"] > 0.60 and stats["expectancy_usd"] > 0


def _assessment(stats):
    if stats["status"] == "NOT EVALUABLE":
        return "NOT_EVALUABLE"
    if stats["censored"] or stats["target_only"]:
        return "INSUFFICIENT_EVIDENCE"
    return "FAILED_TARGET"


def _pairs(arr, spec, capital, account):
    pairs = []
    for stress in stress_set():
        for rate in account["risiko"]:
            pair = {"stress": stress.name, "risk": rate}
            for policy in account["kebijakan"]:
                stats, _ = chronological(arr, spec, rate, policy, stress, capital)
                if stats["status"] == "EVALUATED" and not stats["censored"]:
                    stats["target_only"] = _target(stats)
                stats["assessment"] = _assessment(stats)
                pair[policy] = stats
            pairs.append(pair)
    return {"spec": spec.to_dict(), "pairs": pairs}


def report(*, checkpoint_dir=None):
    doc, sha = matriks.muat()
    errors = matriks.validasi(doc)
    if errors:
        raise matriks.MatriksTidakSah("; ".join(errors))
    cells = matriks.evaluasi(doc, matriks.kumpulkan_gate(matriks_sha=sha))
    head = _git_head()
    dev = _development()
    units = _fixture()
    arr = to_arrays(units)
    standard = replace(ILLUSTRATIVE_SPEC, commission_per_lot_side=3, financing_per_lot_night=5,
                       source="SYNTHETIC standard 100 oz")
    micro = replace(standard, contract_size=1, commission_per_lot_side=0.03,
                    financing_per_lot_night=0.05, source="SYNTHETIC micro 1 oz")
    evidence = {}
    streams = {}
    rungs = {}
    for cell in doc["sel"]:
        stage, tf, key = cell["tahap"], cell["tf"], cell["id"]
        if stage == "R0":
            evidence[key] = dev[f"M{tf}"]
        elif stage == "R1":
            stream = make_bridged_units(timeframe=tf, reps=1)
            streams[key] = to_arrays(stream)
            evidence[key] = {"units_sha256": stream.digest, "ledger": stream.ledger}
        elif stage == "R2":
            evidence[key] = _walk_forward(head, checkpoint_dir)
        elif stage == "R3":
            capital = cell["modal_awal_usd"]
            profiles = {"standard": standard}
            if capital == doc["akun"]["modal_awal_usd"]:
                profiles["micro"] = micro
            rungs[key] = capital, profiles
            evidence[key] = {name: _pairs(arr, spec, capital, doc["akun"])
                             for name, spec in profiles.items()}
        elif stage == "R4":
            try:
                protocol.qualification_gate("synthetic", holdout=True)
            except protocol.Blocked as exc:
                evidence[key] = {"denied": str(exc)}
            else:
                raise RuntimeError("holdout tidak terkunci")
        else:
            raise ValueError(key)
    # Same costs and account constraints as the independent R3 fixture.
    # Preserve the source cell, without pooling folds for strategy selection.
    for source, data in streams.items():
        ladder = {}
        for rung, (capital, profiles) in rungs.items():
            ladder[rung] = {}
            for name, spec in profiles.items():
                rows = _pairs(data, spec, capital, doc["akun"])["pairs"]
                ladder[rung][name] = [
                    {**{k: pair[k] for k in ("stress", "risk")}, "policy": policy,
                     **{k: pair[policy][k] for k in ("executed", "censored", "assessment",
                                                     "max_drawdown_mtm", "terminal_equity")}}
                    for pair in rows for policy in doc["akun"]["kebijakan"]]
        evidence[source]["synthetic_ladder"] = ladder
    return {"label": "SYNTHETIC", "historical_execution": "BLOCKED", "git_head": head,
            "matrix_sha256": sha, "account_plan": doc["akun"], "pins": doc["pin"], "cells": cells,
            "root_blockers": matriks.akar_per_sel(cells), "development": dev,
            "account_fixture": {"independent_of_R2": True, "sha256": units_digest(units),
                                "rollover_utc": 21, "bootstrap": "NOT RUN"},
            "evidence": evidence, "digest": protocol.digest(evidence)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint-dir", help="Direktori lokal fold R2 sintetis")
    args = parser.parse_args()
    print(json.dumps(report(checkpoint_dir=args.checkpoint_dir), sort_keys=True, allow_nan=False))
