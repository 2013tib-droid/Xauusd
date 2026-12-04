"""Independent QA adversarial probes for Phase 02B-HDR2 (synthetic only, no broker)."""

import csv
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import mt5_history_export as export
from scripts.validate_broker_history import validate

TICK_FIELDS = [("time", "i8"), ("bid", "f8"), ("ask", "f8"), ("last", "f8"),
               ("volume", "i8"), ("time_msc", "i8"), ("flags", "i8"), ("volume_real", "f8")]
CHART_FIELDS = [(f, "i8" if f not in {"open", "high", "low", "close"} else "f8")
                for f in ("time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume")]
IDENTITY = {"server": "XM-fixture"}
META = {"chart_price_basis_reported": "bid"}


def tick(ms, bid=2000.0, ask=2000.25):
    return ms // 1000, bid, ask, 0, 0, ms, 6, 0


def mkplan(start, end, chunk, kinds=("tick",)):
    return {"schema": export.SCHEMA, "action": "acquire", "kinds": list(kinds),
            "start": start.isoformat(), "end": end.isoformat(), "chunk_minutes": chunk,
            "identity": IDENTITY}


def runner_for(raw, shift_ms=0):
    """Fixture SDK: returns every raw row whose stamp lies in [start-shift, end-shift] (inclusive end)."""
    def run(call, _):
        kind = call["kind"]
        s = datetime.fromisoformat(call["start"]); e = datetime.fromisoformat(call["end"])
        lo, hi = export.epoch_ms(s) - shift_ms, export.epoch_ms(e) - shift_ms
        rows = raw[kind]
        key = "time_msc" if kind == "tick" else "time"
        scale = 1 if kind == "tick" else 1000
        sel = rows[(rows[key] * scale >= lo) & (rows[key] * scale <= hi)]
        return export.save_rows(sel, kind, s, e, Path(call["stage"]))
    return run


def replay(tmp, root, bucket, cutoff=None, source="mt5", reference=None):
    return validate(SimpleNamespace(input=root, output=tmp / bucket, source=source,
                                    cutoff=cutoff, reference=reference))


def random_ticks(start, minutes, seed):
    rng = random.Random(seed)
    base = export.epoch_ms(start)
    out, price = [], 2000.0
    for m in range(minutes):
        if rng.random() < 0.15:          # gaps
            continue
        stamps = sorted(base + m * 60_000 + rng.randrange(60_000) for _ in range(rng.randrange(1, 8)))
        if rng.random() < 0.3:           # exact-millisecond ties with distinct payloads
            stamps.append(stamps[-1])
        if rng.random() < 0.1:           # native out-of-order
            stamps.insert(0, stamps[-1])
        for st in stamps:
            price = round(price + rng.choice((-0.11, 0, 0.07, 0.13)), 2)
            out.append(tick(st, price, round(price + 0.25, 2)))
    # boundary stamps: exactly on minute / chunk edges
    out.append(tick(base + 60 * 60_000, price, price + 0.2))
    out.append(tick(base + 60 * 60_000 - 1, price, price + 0.2))
    out.sort(key=lambda r: r[5])
    return np.array(out, dtype=TICK_FIELDS)


def rows(path):
    with path.open() as s:
        return list(csv.DictReader(s))


START = datetime(2026, 11, 30, 10, tzinfo=UTC)


# ---------- P1: chunk-width invariance of derived bars ----------
def test_p1_chunk_width_invariance(tmp_path):
    end = START + timedelta(minutes=180)
    raw = {"tick": random_ticks(START, 180, 1)}
    out = {}
    for chunk in (7, 60, 180):
        root = tmp_path / f"c{chunk}"; root.mkdir()
        export.acquire(root, mkplan(START, end, chunk), {}, 5, 1, False, META, runner_for(raw))
        out[chunk] = replay(tmp_path, root, f"d{chunk}")
        for f in (1, 5, 15):
            out[(chunk, f)] = (tmp_path / f"d{chunk}/derived/m{f}.csv").read_bytes()
    total = sum(1 for r in raw["tick"] if START <= datetime.fromtimestamp(r[5] / 1000, UTC) < end)
    for chunk in (7, 60, 180):
        assert out[chunk]["ticks"]["raw_rows"] == total
    for f in (1, 5, 15):
        assert out[(7, f)] == out[(60, f)] == out[(180, f)]


# ---------- P2: prefix invariance at many cutoffs, incl. non-aligned ----------
@pytest.mark.parametrize("seed", [2, 3])
def test_p2_prefix_invariance(tmp_path, seed):
    end = START + timedelta(minutes=120)
    raw = {"tick": random_ticks(START, 120, seed)}
    root = tmp_path / "cap"; root.mkdir()
    export.acquire(root, mkplan(START, end, 30), {}, 5, 1, False, META, runner_for(raw))
    replay(tmp_path, root, "full")
    for minutes in (1, 14, 15, 16, 29, 30, 31, 44, 59, 60, 61, 97, 119):
        cutoff = START + timedelta(minutes=minutes)
        replay(tmp_path, root, f"p{minutes}", cutoff)
        for f in (1, 5, 15):
            full = rows(tmp_path / f"full/derived/m{f}.csv")
            pref = rows(tmp_path / f"p{minutes}/derived/m{f}.csv")
            assert pref == [r for r in full if datetime.fromisoformat(r["available_at_utc"]) <= cutoff], (minutes, f)
            for r in pref:
                assert datetime.fromisoformat(r["available_at_utc"]) <= cutoff


# ---------- P3: fault injection at every write/rename point, then resume ----------
def test_p3_interruption_at_every_io_point(tmp_path, monkeypatch):
    end = START + timedelta(minutes=60)
    raw = {"tick": random_ticks(START, 60, 4)}
    plan = mkplan(START, end, 10)
    ref = tmp_path / "ref"; ref.mkdir()
    good = export.acquire(ref, plan, {}, 5, 1, False, META, runner_for(raw))
    ref_hashes = {p.name: export.sha256(p) for p in (ref / "raw").glob("*.csv")}
    real_replace, real_json = export.os.replace, export.atomic_json
    for k in range(1, 30):
        root = tmp_path / f"r{k}"; root.mkdir()
        counter = {"n": 0}

        def boom(*a, **kw):
            counter["n"] += 1
            if counter["n"] == k:
                raise KeyboardInterrupt
        def rep(a, b):
            boom(); return real_replace(a, b)
        def aj(p, v):
            boom(); return real_json(p, v)
        monkeypatch.setattr(export.os, "replace", rep)
        monkeypatch.setattr(export, "atomic_json", aj)
        try:
            export.acquire(root, plan, {}, 5, 1, False, META, runner_for(raw))
            interrupted = False
        except KeyboardInterrupt:
            interrupted = True
        monkeypatch.setattr(export.os, "replace", real_replace)
        monkeypatch.setattr(export, "atomic_json", real_json)
        resume = (root / "plan.json").exists()
        summary = export.acquire(root, plan, {}, 5, 1, resume, META, runner_for(raw))
        assert summary == good, k
        assert {p.name: export.sha256(p) for p in (root / "raw").glob("*.csv")} == ref_hashes
        assert not list(root.rglob("*.part")), k
        if not interrupted:
            break


# ---------- P4: half-open ownership through the real save_rows ----------
def test_p4_half_open_boundaries(tmp_path):
    s, e = START, START + timedelta(minutes=60)
    lo, hi = export.epoch_ms(s), export.epoch_ms(e)
    arr = np.array([tick(lo - 1), tick(lo), tick(lo), tick(hi - 1), tick(hi), tick(hi)], dtype=TICK_FIELDS)
    res = export.save_rows(arr, "tick", s, e, tmp_path / "x.csv")
    assert res["row_count"] == 3 and res["excluded_boundary_rows"] == 3
    body = (tmp_path / "x.csv").read_text().splitlines()
    assert body[1].endswith("2026-11-30T10:00:00.000+00:00")
    assert "np." not in (tmp_path / "x.csv").read_text()


# ---------- P5 (finding): silent large exclusion under a clock-offset SDK ----------
def test_p5_clock_offset_is_silent(tmp_path):
    """Hypothesis B: SDK selects by true UTC but labels rows with server-time epoch (+3h).
    Exporter reports OBSERVED, silently drops ~half as 'boundary' rows, validator is OK."""
    end = START + timedelta(hours=6)
    true = random_ticks(START, 6 * 60, 5)
    def run(call, _):
        s = datetime.fromisoformat(call["start"]); e = datetime.fromisoformat(call["end"])
        sel = true[(true["time_msc"] >= export.epoch_ms(s)) & (true["time_msc"] <= export.epoch_ms(e))].copy()
        sel["time_msc"] += 3 * 3_600_000; sel["time"] += 3 * 3600
        return export.save_rows(sel, "tick", s, e, Path(call["stage"]))
    root = tmp_path / "cap"; root.mkdir()
    summary = export.acquire(root, mkplan(START, end, 360), {}, 5, 1, False, META, run)
    cp = export.read_json(next((root / "checkpoints").glob("*.json")))
    assert cp["status"] == "OBSERVED"
    assert cp["excluded_boundary_rows"] > 0.4 * cp["returned_rows"]
    result = replay(tmp_path, root, "diag")
    assert result["diagnostic_checks_ok"] is True
    print("P5-B returned", cp["returned_rows"], "excluded", cp["excluded_boundary_rows"],
          "first_utc", cp["first_utc"], summary["statuses"])


def test_p5a_server_epoch_is_indistinguishable(tmp_path):
    """Hypothesis A: SDK interprets request and labels output in server time. Output labelled
    timestamp_utc is shifted by the server offset; no control in the exporter can detect it."""
    end = START + timedelta(hours=1)
    true = random_ticks(START - timedelta(hours=3), 60, 8)   # real UTC 07:00-08:00
    def run(call, _):
        s = datetime.fromisoformat(call["start"]); e = datetime.fromisoformat(call["end"])
        sel = true.copy(); sel["time_msc"] += 3 * 3_600_000; sel["time"] += 3 * 3600
        sel = sel[(sel["time_msc"] >= export.epoch_ms(s)) & (sel["time_msc"] <= export.epoch_ms(e))]
        return export.save_rows(sel, "tick", s, e, Path(call["stage"]))
    root = tmp_path / "cap"; root.mkdir()
    export.acquire(root, mkplan(START, end, 60), {}, 5, 1, False, META, run)
    cp = export.read_json(next((root / "checkpoints").glob("*.json")))
    assert cp["status"] == "OBSERVED" and cp["excluded_boundary_rows"] <= 1  # only the planted inclusive-end tick
    assert replay(tmp_path, root, "diag")["diagnostic_checks_ok"] is True
    first = rows(tmp_path / "diag/derived/m1.csv")[0]["start_utc"]
    assert first.startswith("2026-11-30T10:")   # labelled 10:xx UTC, true time 07:xx UTC


# ---------- P6 (finding): structural exit code on any market closure ----------
def test_p6_full_plan_shape():
    plan = {"action": "acquire", "start": "2020-01-01T00:00:00+00:00",
            "end": "2026-12-01T00:00:00+00:00", "chunk_minutes": 360, "kinds": ["m1", "tick"]}
    wins = list(export.windows(plan))
    assert wins[0][0] == datetime(2020, 1, 1, tzinfo=UTC) and wins[-1][1] == datetime(2026, 12, 1, tzinfo=UTC)
    for (a, b), (c, _) in zip(wins, wins[1:]):
        assert b == c and a < b
    for a, b in wins:
        assert (a.year, a.month) == ((b - timedelta(milliseconds=1)).year, (b - timedelta(milliseconds=1)).month)
    weekend = sum(1 for a, b in wins if a.weekday() == 5 or (a.weekday() == 6 and b.hour <= 18 and b.weekday() == 6))
    print("P6 windows", len(wins), "jobs", 2 * len(wins), "fully-weekend windows", weekend)
    assert "EMPTY_UNCLASSIFIED" in export.RETRYABLE and "SDK_NO_HISTORY" in export.RETRYABLE


# ---------- P7: resume refuses changed plan / identity; lock excludes concurrency ----------
def test_p7_resume_guards_and_lock(tmp_path):
    end = START + timedelta(minutes=20)
    raw = {"tick": random_ticks(START, 20, 6)}
    root = tmp_path / "cap"; root.mkdir()
    export.acquire(root, mkplan(START, end, 10), {}, 5, 1, False, META, runner_for(raw))
    with pytest.raises(ValueError, match="differs"):
        export.acquire(root, mkplan(START, end, 5), {}, 5, 1, True, META, runner_for(raw))
    other = mkplan(START, end, 10); other["identity"] = {"server": "XM-other"}
    with pytest.raises(ValueError, match="differs"):
        export.acquire(root, other, {}, 5, 1, True, META, runner_for(raw))
    with pytest.raises(ValueError, match="initialized"):
        export.acquire(root, mkplan(START, end, 10), {}, 5, 1, False, META, runner_for(raw))
    # checkpoint tamper: shift window in a checkpoint
    cp = next((root / "checkpoints").glob("*.json"))
    d = export.read_json(cp); d["start"] = START.replace(minute=1).isoformat(); export.atomic_json(cp, d)
    with pytest.raises(ValueError, match="window mismatch"):
        export.acquire(root, mkplan(START, end, 10), {}, 5, 1, True, META, runner_for(raw))
    with export.writer_lock(root):
        import subprocess, sys
        code = ("import sys; sys.path.insert(0, %r); from pathlib import Path; "
                "from scripts.mt5_history_export import writer_lock\n"
                "try:\n with writer_lock(Path(%r)): print('ACQUIRED')\n"
                "except ValueError: print('BLOCKED')") % (str(Path(export.__file__).parents[1]), str(root))
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip()
        assert out == "BLOCKED"


# ---------- P8: validator rejects a deleted checkpoint's raw / count mismatch ----------
def test_p8_validator_tamper(tmp_path):
    end = START + timedelta(minutes=20)
    raw = {"tick": random_ticks(START, 20, 7)}
    root = tmp_path / "cap"; root.mkdir()
    export.acquire(root, mkplan(START, end, 10), {}, 5, 1, False, META, runner_for(raw))
    cp = sorted((root / "checkpoints").glob("*.json"))[0]
    d = export.read_json(cp); d["row_count"] += 1; export.atomic_json(cp, d)
    with pytest.raises(ValueError, match="count or extent"):
        replay(tmp_path, root, "t1")
    d["row_count"] -= 1; export.atomic_json(cp, d)
    cp2 = sorted((root / "checkpoints").glob("*.json"))[1]
    cp2.unlink()
    r = replay(tmp_path, root, "t2")
    assert r["ticks"]["unattempted_chunks"] == 1 and not r["diagnostic_checks_ok"]


# ---------- P9: tie ordering preserved in normalized output ----------
def test_p9_tie_order(tmp_path):
    s, e = START, START + timedelta(minutes=1)
    ms = export.epoch_ms(s) + 500
    arr = np.array([tick(ms, 2000.3, 2000.5), tick(ms, 2000.1, 2000.4), tick(ms - 100, 2000.2, 2000.6),
                    tick(ms, 2000.2, 2000.45)], dtype=TICK_FIELDS)
    root = tmp_path / "cap"; root.mkdir()
    # Native SDK order is returned verbatim (unsorted), so bypass the sorting fixture runner.
    export.acquire(root, mkplan(s, e, 1), {}, 5, 1, False, META,
                   lambda call, _: export.save_rows(arr, "tick", s, e, Path(call["stage"])))
    r = replay(tmp_path, root, "d")
    norm = rows(tmp_path / "d/normalized/ticks.csv")
    assert [x["bid"] for x in norm] == ["2000.2", "2000.3", "2000.1", "2000.2"]
    assert [x["source_row"] for x in norm] == ["3", "1", "2", "4"]
    m1 = rows(tmp_path / "d/derived/m1.csv")[0]
    assert (m1["bid_open"], m1["bid_close"]) == ("2000.2", "2000.2")
    assert r["ticks"]["timestamp_regressions"] == 1
