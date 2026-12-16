"""R1 regressions adapted from independent QA probes P1–P9 at 7f3e05d.

The SDK, clock evidence and history used here are synthetic.
"""

import csv
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import mt5_history_export as export
from scripts.validate_broker_history import validate

from scripts.test_phase_02b_hdr2 import TICK_FIELDS, fixture_clock, tick

IDENTITY = {"server": "XM-fixture"}
META = {"chart_price_basis_reported": "bid"}


def mkplan(start, end, chunk, kinds=("tick",)):
    return {"schema": export.SCHEMA, "action": "acquire", "kinds": list(kinds),
            "start": start.isoformat(), "end": end.isoformat(), "chunk_minutes": chunk,
            "identity": IDENTITY, "evidence": fixture_clock()}


def runner_for(raw, shift_ms=0):
    """Fixture SDK: returns every raw row whose stamp lies in [start-shift, end-shift] (inclusive end)."""
    def run(call, _):
        kind = call["kind"]
        s, e = (datetime.fromisoformat(call[key]) for key in ("start", "end"))
        lo, hi = export.epoch_ms(s) - shift_ms, export.epoch_ms(e) - shift_ms
        rows = raw[kind]
        key = "time_msc" if kind == "tick" else "time"
        scale = 1 if kind == "tick" else 1000
        sel = rows[(rows[key] * scale >= lo) & (rows[key] * scale <= hi)]
        return export.save_rows(sel, kind, s, e, Path(call["stage"]), call.get("mapping"))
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
        root = tmp_path / f"c{chunk}"
        root.mkdir()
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
    root = tmp_path / "cap"
    root.mkdir()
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
    ref = tmp_path / "ref"
    ref.mkdir()
    good = export.acquire(ref, plan, {}, 5, 1, False, META, runner_for(raw))
    ref_hashes = {p.name: export.sha256(p) for p in (ref / "raw").glob("*.csv")}
    real_replace, real_json = export.os.replace, export.atomic_json
    for k in range(1, 55):
        root = tmp_path / f"r{k}"
        root.mkdir()
        counter = {"n": 0}

        def boom(*a, **kw):
            counter["n"] += 1
            if counter["n"] == k:
                raise KeyboardInterrupt
        def rep(a, b):
            boom()
            return real_replace(a, b)
        def aj(p, v):
            boom()
            return real_json(p, v)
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
    assert res["row_count"] == 3 and res["excluded_rows"] == 3
    assert res["inclusive_upper_bound_rows"] == 2 and res["unexpected_excluded_rows"] == 1
    assert res["status"] == "UNEXPECTED_OUT_OF_WINDOW_ROWS"
    body = rows(tmp_path / "x.csv")
    assert len(body) == 6
    assert body[1]["source_epoch_ms"] == str(lo)
    assert "timestamp_utc" not in body[1]


@pytest.mark.parametrize("shift_request", [False, True])
def test_p5_clock_ambiguity_preserves_raw(tmp_path, shift_request):
    """Exercise both original QA clock hypotheses without asserting either SDK behaviour."""
    end = START + timedelta(hours=6)
    shift = timedelta(hours=3)
    true_start = START - shift if shift_request else START
    source = random_ticks(true_start, 360, 5).copy()
    source["time_msc"] += 3 * 3_600_000
    source["time"] += 3 * 3600
    selected = mkplan(START, end, 360)
    selected.pop("evidence")
    root = tmp_path / "cap"
    root.mkdir()

    def run(call, _):
        return export.save_rows(source, "tick", START, end, Path(call["stage"]), call["mapping"])

    result = export.acquire(root, selected, {}, 5, 1, False, META, run)
    cp = export.read_json(next((root / "checkpoints").glob("*.json")))
    assert cp["clock_basis"] == "UNVERIFIED"
    expected = "CLOCK_UNVERIFIED" if shift_request else "UNEXPECTED_OUT_OF_WINDOW_ROWS"
    assert result["statuses"] == {expected: 1}
    assert len(rows(root / "raw" / cp["file"])) == len(source)
    diagnostic = replay(tmp_path, root, "diag")
    assert not diagnostic["diagnostic_checks_ok"]
    assert not rows(tmp_path / "diag/derived/m1.csv")
    if not shift_request:
        assert diagnostic["ticks"]["unexpected_excluded_rows"] > len(source) * 0.4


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
    assert len(wins) == 10_104 and weekend > 0


# ---------- P7: resume refuses changed plan / identity; lock excludes concurrency ----------
def test_p7_resume_guards_and_lock(tmp_path):
    end = START + timedelta(minutes=20)
    raw = {"tick": random_ticks(START, 20, 6)}
    root = tmp_path / "cap"
    root.mkdir()
    export.acquire(root, mkplan(START, end, 10), {}, 5, 1, False, META, runner_for(raw))
    with pytest.raises(ValueError, match="differs"):
        export.acquire(root, mkplan(START, end, 5), {}, 5, 1, True, META, runner_for(raw))
    other = mkplan(START, end, 10)
    other["identity"] = {"server": "XM-other"}
    with pytest.raises(ValueError, match="differs"):
        export.acquire(root, other, {}, 5, 1, True, META, runner_for(raw))
    with pytest.raises(ValueError, match="initialized"):
        export.acquire(root, mkplan(START, end, 10), {}, 5, 1, False, META, runner_for(raw))
    # checkpoint tamper: shift window in a checkpoint
    cp = next((root / "checkpoints").glob("*.json"))
    d = export.read_json(cp)
    d["start"] = START.replace(minute=1).isoformat()
    export.atomic_json(cp, d)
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
    root = tmp_path / "cap"
    root.mkdir()
    export.acquire(root, mkplan(START, end, 10), {}, 5, 1, False, META, runner_for(raw))
    cp = sorted((root / "checkpoints").glob("*.json"))[0]
    d = export.read_json(cp)
    d["row_count"] += 1
    export.atomic_json(cp, d)
    with pytest.raises(ValueError, match="commitment"):
        replay(tmp_path, root, "seal-tamper")
    export.atomic_json(cp.with_suffix(".chain"), {"sha256": export.plan_digest(d)})
    with pytest.raises(ValueError, match="commitment"):
        replay(tmp_path, root, "t1")
    d["row_count"] -= 1
    export.atomic_json(cp, d)
    export.atomic_json(cp.with_suffix(".chain"), {"sha256": export.plan_digest(d)})
    cp2 = sorted((root / "checkpoints").glob("*.json"))[1]
    cp2.unlink()
    with pytest.raises(ValueError, match="Snapshot chain"):
        replay(tmp_path, root, "t2")


# ---------- P9: tie ordering preserved in normalized output ----------
def test_p9_tie_order(tmp_path):
    s, e = START, START + timedelta(minutes=1)
    ms = export.epoch_ms(s) + 500
    arr = np.array([tick(ms, 2000.3, 2000.5), tick(ms, 2000.1, 2000.4), tick(ms - 100, 2000.2, 2000.6),
                    tick(ms, 2000.2, 2000.45)], dtype=TICK_FIELDS)
    root = tmp_path / "cap"
    root.mkdir()
    # Native SDK order is returned verbatim (unsorted), so bypass the sorting fixture runner.
    export.acquire(root, mkplan(s, e, 1), {}, 5, 1, False, META,
                   lambda call, _: export.save_rows(arr, "tick", s, e, Path(call["stage"]), call["mapping"]))
    r = replay(tmp_path, root, "d")
    norm = rows(tmp_path / "d/normalized/ticks.csv")
    assert [x["bid"] for x in norm] == ["2000.2", "2000.3", "2000.1", "2000.2"]
    assert [x["source_row"] for x in norm] == ["3", "1", "2", "4"]
    m1 = rows(tmp_path / "d/derived/m1.csv")[0]
    assert (m1["bid_open"], m1["bid_close"]) == ("2000.2", "2000.2")
    assert r["ticks"]["timestamp_regressions"] == 1


def test_versioned_mapping_and_transition_month_boundary(tmp_path):
    from scripts.hdr2_evidence import clock_for, load_evidence

    selected = mkplan(datetime(2026, 6, 30, 23, 55, tzinfo=UTC),
                      datetime(2026, 7, 1, 0, 10, tzinfo=UTC), 60)
    evidence = selected["evidence"]
    artifact = tmp_path / "synthetic.txt"
    artifact.write_text("Synthetic winter and summer anchors\n")
    digest = export.sha256(artifact)
    for entry, offset in zip(evidence["clock"], (120, 180)):
        entry.update(source_offset_minutes=offset, request_offset_minutes=offset, evidence=digest)
    evidence.update(schema=1, revision="fixture-v1", identity=IDENTITY, artifacts={digest: artifact.name})
    config = tmp_path / "evidence.json"
    export.atomic_json(config, evidence)
    loaded = load_evidence(config, IDENTITY)
    left, right = list(export.windows(selected))
    assert left[1] == right[0] == datetime(2026, 7, 1, tzinfo=UTC)
    assert clock_for(loaded, *left) is None  # Inclusive endpoint crosses the transition.
    assert clock_for(loaded, *right)["source_offset_minutes"] == 180
    assert clock_for(loaded, left[0], right[1]) is None
    winter = datetime(2026, 6, 30, 21, tzinfo=UTC)
    assert clock_for(loaded, winter, winter + timedelta(minutes=5))["source_offset_minutes"] == 120

    artifact.write_text("modified")
    with pytest.raises(ValueError, match="artifact fingerprint"):
        load_evidence(config, IDENTITY)
    artifact.write_text("Synthetic winter and summer anchors\n")
    export.atomic_json(config, {**evidence, "clock": evidence["clock"][:1]})
    with pytest.raises(ValueError, match="summer and winter"):
        load_evidence(config, IDENTITY)
    loaded["clock"][0]["source_offset_minutes"] = 240
    assert clock_for(loaded, *right) is None  # A fall-back overlap is ambiguous.


def test_mapped_boundary_retains_valid_observations(tmp_path):
    from scripts.test_phase_02b_hdr2 import fixture_capture, fixture_coverage

    end = START + timedelta(hours=1)
    selected = mkplan(START, end, 30)
    selected["evidence"]["clock"][1]["source_offset_minutes"] = 180
    middle = export.epoch_ms(START + timedelta(minutes=30))
    offset = 180 * 60_000
    raw = np.array([tick(middle + offset - 1, 2000.1), tick(middle + offset, 2000.2),
                    tick(middle + offset + 1, 2000.3, 2000.4)], dtype=TICK_FIELDS)
    run = fixture_capture({"tick": raw})
    fixture_coverage(selected, run, tmp_path)
    root = tmp_path / "capture"
    root.mkdir()
    summary = export.acquire(root, selected, {}, 5, 2, False, META, run)
    assert summary["products"]["tick"]["inclusive_upper_bound_rows"] == 1
    assert summary["products"]["tick"]["unexpected_excluded_rows"] == 0
    result = replay(tmp_path, root, "diag")
    assert result["diagnostic_checks_ok"]
    observations = rows(tmp_path / "diag/normalized/ticks.csv")
    assert [row["bid"] for row in observations] == ["2000.1", "2000.2", "2000.3"]
    assert observations[1]["timestamp_utc"] == export.utc_iso(middle)


def test_stability_compares_same_count_payloads_and_resume_is_not_final(tmp_path):
    selected = mkplan(START, START + timedelta(minutes=5), 5)
    calls = []

    def run(call, _):
        calls.append(call)
        current_bid = 2000.0 if len(calls) == 1 else 2000.1
        data = np.array([tick(export.epoch_ms(START), current_bid)], dtype=TICK_FIELDS)
        return export.save_rows(data, "tick", START, START + timedelta(minutes=5),
                                Path(call["stage"]), call["mapping"])

    unstable = export.acquire(tmp_path, selected, {}, 5, 2, False, META, run)
    assert unstable["statuses"] == {"HISTORY_UNSTABLE": 1}
    marker = next((tmp_path / "checkpoints").glob("*.json"))
    assert export.read_json(marker)["history_sync"] == "UNSTABLE"
    stable = export.acquire(tmp_path, selected, {}, 5, 2, True, META, run)
    assert stable["statuses"] == {"STABLE_COVERAGE_UNKNOWN": 1}
    assert not stable["coverage_verified"]
    assert export.read_json(marker)["history_sync"] == "VERIFIED_STABLE"
    export.acquire(tmp_path, selected, {}, 5, 2, True, META, run)
    assert len(calls) == 6
    assert len(list((tmp_path / "raw").glob("*.csv"))) == 2


def test_calendar_requires_exact_dated_coverage_and_caps_empty_on_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(export.time, "sleep", lambda _: None)
    start = START - timedelta(days=2)  # Saturday fixture.
    end = start + timedelta(minutes=10)
    selected = mkplan(start, end, 5)
    selected["evidence"]["closures"] = [
        {"start": start.isoformat(), "end": (start + timedelta(minutes=5)).isoformat(),
         "evidence": "synthetic-dated-notice"}]
    calls = []

    def run(call, _):
        calls.append(call)
        return {"status": "SDK_NO_HISTORY"}

    first = export.acquire(tmp_path, selected, {}, 5, 6, False, META, run)
    second = export.acquire(tmp_path, selected, {}, 5, 6, True, META, run)
    assert len(calls) == 2
    assert first == second
    assert first["statuses"] == {"CALENDAR_CLOSED": 1, "SDK_NO_HISTORY": 1}
    assert export.outcome(first["statuses"]) == ("UNCLASSIFIED_MISSING_DATA", 3)


def test_futures_preflight_fails_closed():
    from scripts.test_phase_02b_hdr2 import Terminal

    terminal = Terminal()
    spec = terminal.symbol_info("GOLD.test")
    terminal.symbol_info = lambda _: spec
    for overrides in ({"trade_calc_mode": 1}, {"expiration_time": 42}, {"currency_base": "GOLD"},
                      {"trade_calc_mode": None}):
        original = vars(spec).copy()
        vars(spec).update(overrides)
        with pytest.raises(export.CaptureError, match="UNEXPECTED_INSTRUMENT"):
            export.preflight(terminal, "terminal64.exe", "XM-fixture", "GOLD.test")
        vars(spec).update(original)


def test_live_clock_sample_only_queries_with_active_evidence():
    now = datetime.now(UTC).replace(second=0, microsecond=0)
    calls = []

    def quote(symbol):
        calls.append(symbol)
        return SimpleNamespace(time_msc=export.epoch_ms(datetime.now(UTC)))

    terminal = SimpleNamespace(symbol_info_tick=quote)
    request = {"symbol": "GOLD.test", "evidence": {}}
    assert export.clock_sample(terminal, request, META)["status"] == "ACTIVE_SESSION_UNVERIFIED"
    assert not calls
    request["evidence"]["active_sessions"] = [
        {"start": (now - timedelta(minutes=1)).isoformat(),
         "end": (now + timedelta(minutes=5)).isoformat(), "evidence": "synthetic-open-notice"}]
    result = export.clock_sample(terminal, request, META)
    assert calls == ["GOLD.test"]
    assert result["status"] == "CLOCK_SAMPLE_ONLY"
    assert result["clock_basis"] == "UNVERIFIED"


def test_legacy_mt5_export_is_refused(tmp_path):
    root = tmp_path / "legacy"
    root.mkdir()
    export.atomic_json(root / "plan.json", {"schema": 1})
    with pytest.raises(ValueError, match="preserve legacy"):
        replay(tmp_path, root, "diag")


def test_worker_keeps_request_offset_separate_from_source_offset(tmp_path, monkeypatch):
    from scripts.test_phase_02b_hdr2 import Terminal, request

    terminal = Terminal()
    monkeypatch.setattr(export.sys, "platform", "win32")
    monkeypatch.setattr(export.importlib, "import_module", lambda _: terminal)
    lower = datetime(2020, 3, 9, 14, tzinfo=UTC)
    start = export.epoch_ms(lower)
    end = lower + timedelta(minutes=5)
    mapping = fixture_clock()["clock"][1]
    mapping.update(start="2020-03-01T00:00:00Z", end="2020-04-01T00:00:00Z",
                   source_offset_minutes=180, request_offset_minutes=120)
    source_tick = start + 180 * 60_000

    def response(symbol, lower, upper, flags):
        assert (symbol, lower, upper, flags) == (
            "GOLD.test", start // 1000 + 120 * 60, export.epoch_ms(end) // 1000 + 120 * 60,
            terminal.COPY_TICKS_ALL)
        return np.array([tick(source_tick - 1), tick(source_tick), tick(export.epoch_ms(end) + 180 * 60_000)],
                        dtype=TICK_FIELDS)

    terminal.copy_ticks_range = response
    meta = export.worker(request())["preflight"]
    stage = tmp_path / "raw" / f"{lower:%Y%m%dT%H%MZ}_{end:%Y%m%dT%H%MZ}_tick.csv.part"
    stage.parent.mkdir()
    result = export.worker(request("capture", identity=export.stable_identity(meta), kind="tick",
                                   start=lower.isoformat(), end=end.isoformat(), stage=str(stage), mapping=mapping,
                                   approval=export.APPROVALS["Probe"],
                                   approved_plan={"stage": "Probe", "start": lower.isoformat(),
                                                  "end": end.isoformat(), "kinds": ["tick"],
                                                  "identity": export.stable_identity(meta), "chunk_minutes": 5,
                                                  "terminal": "terminal64.exe", "destination": str(tmp_path),
                                                  "evidence": {"clock": [mapping]}}))
    assert result["status"] == "UNEXPECTED_OUT_OF_WINDOW_ROWS"
    assert result["row_count"] == result["inclusive_upper_bound_rows"] == result["unexpected_excluded_rows"] == 1
    assert result["sdk_request_start_epoch_ms"] == start + 120 * 60_000
    assert result["first_source_epoch_ms"] == source_tick
    assert len(rows(stage)) == 3
