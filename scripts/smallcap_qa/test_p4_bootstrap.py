"""(4) Circular moving-block bootstrap per segmen: PCG64 seed 20261207, blok 5, reprodusibel."""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

import xauusd.smallcap.run as run_mod
from xauusd.smallcap import BLOCK, PATHS, SEED
from xauusd.smallcap.bootstrap import block_indices
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate
from xauusd.smallcap.synthetic import make_units

import xauusd

ROOT = Path(xauusd.__file__).resolve().parents[1]  # checkout yang sedang diuji


def reference_blocks(segments, paths, block, seed):
    """Implementasi ulang dari teks preregistrasi, dengan loop Python biasa."""
    segments = list(segments)
    n = len(segments)
    rng = np.random.Generator(np.random.PCG64(seed))
    nb = -(-n // block)
    first = rng.integers(0, n, size=(paths, nb))
    out = []
    for p in range(paths):
        row = []
        for b in range(nb):
            st = int(first[p, b])
            seg = segments[st]
            members = [i for i, s in enumerate(segments) if s == seg]
            k = members.index(st)
            row += [members[(k + j) % len(members)] for j in range(block)]
        out.append(row[:n])
    return np.array(out)


def test_constants_match_preregistration():
    assert (SEED, BLOCK, PATHS) == (20261207, 5, 10_000)


@pytest.mark.parametrize("seg", [[0] * 23, [0] * 7 + [1] * 4 + [2] * 9, [3] * 2 + [5] * 11 + [9] * 1 + [10] * 6])
def test_matches_independent_reimplementation(seg):
    assert np.array_equal(block_indices(np.array(seg), 300, 5, SEED), reference_blocks(seg, 300, 5, SEED))


def test_prefix_stable_and_seed_sensitive():
    seg = np.array([0] * 40 + [1] * 25)
    a = block_indices(seg, 100, 5, SEED)
    b = block_indices(seg, 1000, 5, SEED)
    assert np.array_equal(a, b[:100])
    assert not np.array_equal(a, block_indices(seg, 100, 5, SEED + 1))


def test_short_segment_wraps_inside_itself():
    # INFO: segmen < 5 unit -> blok melingkar mengulang unit yang sama di dalam satu blok.
    seg = np.array([0] * 3 + [1] * 20)
    idx = block_indices(seg, 2000, 5, SEED).reshape(-1)[: 2000 * 20]
    blocks = block_indices(seg, 2000, 5, SEED)[:, :20].reshape(-1, 5)
    in_short = blocks[seg[blocks[:, 0]] == 0]
    assert len(in_short) > 0
    assert all(len(set(b)) == 3 for b in in_short)  # 5 posisi, hanya 3 unit unik


def test_bootstrap_draws_only_executed_trades_and_common_draws_across_stress(monkeypatch):
    captured = []
    real = run_mod.simulate

    def spy(arr, idx, spec, rate, policy, stress, initial_equity=100.0):
        captured.append((rate, policy, stress.name, idx.copy()))
        return real(arr, idx, spec, rate, policy, stress, initial_equity)

    monkeypatch.setattr(run_mod, "simulate", spy)
    units = make_units()
    rep = evaluate(units, ILLUSTRATIVE_SPEC, paths=50, synthetic=True)
    segs = np.array([u.segment for u in units])
    for arm in rep["arms"]:
        if "bootstrap" not in arm:
            continue
        key = (arm["base_rate"], arm["policy"])
        calls = [c for c in captured if c[:2] == key]
        chrono = calls[0]
        boots = calls[1:]
        assert [c[2] for c in boots] == ["base", "spread_x1.5", "slippage_x2", "commission_x1.5",
                                         "leverage_x0.5", "joint"]
        first = boots[0][3]
        assert all(np.array_equal(first, c[3]) for c in boots)  # common random draws
        assert first.shape == (50, arm["chronological"]["executed"])  # dipangkas ke jumlah trade tertutup
        # semua indeks adalah trade yang dieksekusi di urutan kronologis arm ini
        r = real(run_mod.to_arrays(units), chrono[3], ILLUSTRATIVE_SPEC, key[0], key[1], run_mod.stress_set()[0])
        executed = set(np.flatnonzero(r["lots"][0] > 0).tolist())
        assert set(np.unique(first).tolist()) <= executed
        blocks = first[:, : (first.shape[1] // 5) * 5].reshape(50, -1, 5)
        assert np.all(segs[blocks] == segs[blocks[..., :1]])  # tidak menyeberang segmen


_SNIPPET = """
import hashlib, json, sys
sys.path.insert(0, sys.argv[1])
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate
from xauusd.smallcap.synthetic import make_units
rep = evaluate(make_units(), ILLUSTRATIVE_SPEC, paths=300, synthetic=True)
print(hashlib.sha256(json.dumps(rep, sort_keys=True, default=float).encode()).hexdigest())
"""


def test_full_report_reproducible_across_processes():
    env = {**os.environ, "PYTHONHASHSEED": "random"}
    h = [subprocess.run([sys.executable, "-c", _SNIPPET, str(ROOT)], capture_output=True, text=True, env=env,
                        check=True).stdout.strip() for _ in range(2)]
    assert h[0] == h[1] and len(h[0]) == 64
    print("SHA256 laporan sintetis paths=300:", h[0])


def test_bootstrap_reports_under_floor_paths():
    # Jalur bootstrap mengulang sizing/skip, sehingga trade tertutup per jalur bisa < 30 (floor preregistrasi).
    # Pada data sintetis, arm 2% punya ~31% jalur < 30 trade tertutup. Laporan harus memperlihatkannya.
    rep = evaluate(make_units(), ILLUSTRATIVE_SPEC, paths=500, synthetic=True)
    arm = next(a for a in rep["arms"] if a["base_rate"] == 0.02 and a["policy"] == "fixed")
    base = arm["bootstrap"]["base"]
    keys = [k for k in base if "closed" in k or "floor" in k or "executed" in k]
    assert keys, f"kunci bootstrap: {sorted(base)}"
