"""Track D — partition replay vs independent monolithic replay; Windows separator investigation."""
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

import lsiqa
from lsiqa import GB, Probe

from scripts.low_storage.partition import convert, ordered_ticks
from scripts.low_storage.replay import replay
from scripts.low_storage.storage import Admission
from xauusd.data_pipeline.aggregate import aggregate_day
from xauusd.data_pipeline.calendar import ACTIVE

JAVA = pytest.mark.skipif(not shutil.which("javac"), reason="JDK required")
DAYS = ("2020-01-15", "2020-01-16", "2020-01-17")
ORIGIN = datetime(1970, 1, 1, tzinfo=UTC)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class StripedCalendar:
    """Deterministic calendar: closures, unknown minutes and active minutes interleaved."""

    def state(self, minute):
        k = minute.hour * 60 + minute.minute
        if minute.hour == 22:
            return "daily_maintenance"
        if 300 <= k < 310:
            return "unknown_schedule"
        if minute.weekday() == 4 and minute.hour == 23:
            return "early_close"
        return "active"


def day_ticks(day):
    rows = lsiqa.adversarial_day(day)
    base = lsiqa.ms(f"{day}T00:00:00+00:00")
    # a dense hour with several same-millisecond bursts
    rows += [(base + 9 * lsiqa.HOUR_MS + (i // 3) * 997, 1935 + (i % 7) / 8, 1935.25 + (i % 7) / 8 + (i % 5) / 8,
              1.0, 1.0)
             for i in range(900)]
    # observed tick during a scheduled closure minute (unexpected_observed)
    rows += [(base + 22 * lsiqa.HOUR_MS + 30_000, 1936.0, 1936.5, 1.0, 1.0)]
    return sorted(rows, key=lambda r: r[0])        # stable: preserves same-ms order


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    if not shutil.which("javac"):
        pytest.skip("JDK required")
    base = tmp_path_factory.mktemp("replay")
    for name in ("sys", "root", "vcache", "cache"):
        (base / name).mkdir()
    entries, raws = [], []
    admission = Admission(base / "sys", base / "cache", base / "vcache", 10**9, 10**8,
                          Probe({base: ("v", 500 * GB)}))
    for day in DAYS:
        folder = "d" + day.replace("-", "")
        lsiqa.run_bounded(base / "root", folder, day, base / "sys", base / "vcache", 10**8, 10**7, 10**6,
                          day_ticks(day))
        raw = base / "root" / folder
        raws.append(raw)
        convert(raw, base / "cache", admission, 10**8)
        entries.append({"path": f"{day}.json", "sha256": sha(base / "cache" / f"{day}.json")})
    catalog = {"schema": 1, "purpose": "diagnostic-only", "version": "iqa-synthetic",
               "start_utc": f"{DAYS[0]}T00:00:00+00:00", "end_exclusive_utc": "2020-01-18T00:00:00+00:00",
               "partitions": entries}
    policy = Admission(base / "sys", base / "cache", base / "cache", 0, 10**9, Probe({base: ("v", 500 * GB)}))
    return SimpleNamespace(base=base, cache=base / "cache", raws=raws, entries=entries, catalog=catalog,
                           policy=policy)


def run_partitioned(built, calendar, catalog=None, max_rows=10**6):
    bars, gaps = {1: [], 5: [], 15: []}, Counter()
    for frames, block in replay(built.cache, catalog or built.catalog, calendar, max_rows_15m=max_rows,
                                admission=built.policy):
        for frame, values in frames.items():
            bars[frame].extend(values)
        gaps.update(block)
    return bars, gaps


def raw_records(built):
    out = []
    for raw in built.raws:
        for stamp, bid, ask, _bv, _av in lsiqa.raw_ticks(raw):
            b, a = Decimal(bid), Decimal(ask)
            out.append({"timestamp_utc": ORIGIN + timedelta(milliseconds=int(stamp)), "bid": b, "ask": a,
                        "spread": a - b, "quality_flags": []})
    return out


@JAVA
def test_partitioned_equals_independent_oracle(built):
    bars, _ = run_partitioned(built, StripedCalendar())
    rows = [r for raw in built.raws for r in lsiqa.raw_ticks(raw)]
    for frame in (1, 5, 15):
        assert [lsiqa.project(b) for b in bars[frame]] == lsiqa.oracle_bars(rows, frame), frame
    # multiplicity: every raw row is counted exactly once at every timeframe
    assert sum(b["tick_count"] for b in bars[1]) == sum(b["tick_count"] for b in bars[15]) == len(rows)


@JAVA
def test_partitioned_equals_monolithic_from_raw(built):
    """Monolithic replay built from raw CSVs (not from Parquet) over the whole three-day window."""
    calendar = StripedCalendar()
    start = datetime.fromisoformat(built.catalog["start_utc"])
    end = datetime.fromisoformat(built.catalog["end_exclusive_utc"])
    run = SimpleNamespace(start=start, end=end, latency=0, calendar=calendar, version="iqa-synthetic",
                          store=SimpleNamespace(kind="tick", provider="jforex", instrument="XAUUSD"))
    mono = dict(aggregate_day(run, raw_records(built), frames=(1, 5, 15)))
    bars, _ = run_partitioned(built, calendar)
    assert bars == mono


@JAVA
def test_gap_accounting_matches_independent_count(built):
    calendar = StripedCalendar()
    _, gaps = run_partitioned(built, calendar)
    rows = [r for raw in built.raws for r in lsiqa.raw_ticks(raw)]
    observed = {int(r[0]) - int(r[0]) % 60_000 for r in rows}
    expect = Counter()
    t = datetime.fromisoformat(built.catalog["start_utc"])
    end = datetime.fromisoformat(built.catalog["end_exclusive_utc"])
    while t < end:
        key = int((t - ORIGIN) / timedelta(milliseconds=1))
        state = calendar.state(t)
        if key in observed:
            expect["observed"] += 1
            if state not in ACTIVE and state != "unknown_schedule":
                expect["unexpected_observed"] += 1
        elif state in ACTIVE:
            expect["active_missing"] += 1
        elif state == "unknown_schedule":
            expect["unknown_missing"] += 1
        else:
            expect["scheduled_closed_missing"] += 1
        t += timedelta(minutes=1)
    assert gaps == expect
    assert expect["unexpected_observed"] == 4 and sum(gaps.values()) - gaps["unexpected_observed"] == 3 * 1440


@JAVA
def test_cross_midnight_bars_are_separate(built):
    bars, _ = run_partitioned(built, StripedCalendar())
    midnight = datetime(2020, 1, 16, tzinfo=UTC)
    for frame in (1, 5, 15):
        before = [b for b in bars[frame] if b["bar_start_utc"] == midnight - timedelta(minutes=frame)]
        after = [b for b in bars[frame] if b["bar_start_utc"] == midnight]
        assert before and after
        assert before[0]["bid_close"] == Decimal("1950.5") and after[0]["bid_open"] == Decimal("1930.01")


@JAVA
def test_iterator_preserves_order_and_duplicates(built):
    ticks = list(ordered_ticks(built.cache, built.entries, lsiqa.ms(f"{DAYS[0]}T00:00:00+00:00"),
                               lsiqa.ms("2020-01-18T00:00:00+00:00"), admission=built.policy))
    rows = [r for raw in built.raws for r in lsiqa.raw_ticks(raw)]
    assert [(str(t["source"]["epoch_ms"]), t["source"]["bid"], t["source"]["ask"], t["source"]["bid_volume"],
             t["source"]["ask_volume"]) for t in ticks] == rows


@JAVA
@pytest.mark.parametrize("variant", ["missing", "duplicate", "reordered", "extra", "hash", "window"])
def test_catalog_partition_errors_refused(built, variant):
    e = built.entries
    catalog = dict(built.catalog)
    if variant == "missing":
        catalog["partitions"] = [e[0], e[2]]
    elif variant == "duplicate":
        catalog["partitions"] = [e[0], e[0], e[2]]
    elif variant == "reordered":
        catalog["partitions"] = [e[1], e[0], e[2]]
    elif variant == "extra":
        catalog["partitions"] = e + [e[2]]
    elif variant == "hash":
        catalog["partitions"] = [e[0], {**e[1], "sha256": "f" * 64}, e[2]]
    elif variant == "window":
        catalog["end_exclusive_utc"] = "2020-01-17T00:00:00+00:00"
    with pytest.raises(ValueError):
        run_partitioned(built, StripedCalendar(), catalog)


@JAVA
def test_row_bound_is_exact(built):
    bars, _ = run_partitioned(built, StripedCalendar())
    peak = max(b["tick_count"] for b in bars[15])
    run_partitioned(built, StripedCalendar(), max_rows=peak)
    with pytest.raises(ValueError, match="row limit"):
        run_partitioned(built, StripedCalendar(), max_rows=peak - 1)


@JAVA
def test_unsorted_vendor_hour_is_converted_but_replay_refuses(tmp_path):
    for name in ("sys", "root", "vcache", "cache"):
        (tmp_path / name).mkdir()
    base = lsiqa.ms("2020-01-15T02:00:00+00:00")
    ticks = [(base + 5, 1930.0, 1930.5, 1.0, 1.0), (base + 1, 1930.1, 1930.6, 1.0, 1.0)]

    lsiqa.run_bounded(tmp_path / "root", "u", "2020-01-15", tmp_path / "sys", tmp_path / "vcache", 10**8, 10**7,
                      4096, ticks)
    admission = Admission(tmp_path / "sys", tmp_path / "cache", tmp_path / "vcache", 10**9, 10**8,
                          Probe({tmp_path: ("v", 500 * GB)}))
    outcome = "converted"
    try:
        convert(tmp_path / "root" / "u", tmp_path / "cache", admission, 10**8)
    except ValueError:
        outcome = "refused-at-conversion"
    if outcome == "converted":
        entry = {"path": "2020-01-15.json", "sha256": sha(tmp_path / "cache" / "2020-01-15.json")}
        policy = Admission(tmp_path / "sys", tmp_path / "cache", tmp_path / "cache", 0, 10**9,
                           Probe({tmp_path: ("v", 500 * GB)}))
        with pytest.raises(ValueError, match="Unordered"):
            list(ordered_ticks(tmp_path / "cache", [entry], lsiqa.ms("2020-01-15T00:00:00+00:00"),
                               lsiqa.ms("2020-01-16T00:00:00+00:00"), admission=policy))
    (tmp_path / "outcome.txt").write_text(outcome)
    assert outcome in {"converted", "refused-at-conversion"}


@JAVA
def test_crossed_quote_blocks_whole_replay(tmp_path):
    for name in ("sys", "root", "vcache", "cache"):
        (tmp_path / name).mkdir()
    base = lsiqa.ms("2020-01-15T02:00:00+00:00")
    lsiqa.run_bounded(tmp_path / "root", "x", "2020-01-15", tmp_path / "sys", tmp_path / "vcache", 10**8, 10**7,
                      4096, [(base, 1931.0, 1930.5, 1.0, 1.0)])
    admission = Admission(tmp_path / "sys", tmp_path / "cache", tmp_path / "vcache", 10**9, 10**8,
                          Probe({tmp_path: ("v", 500 * GB)}))
    convert(tmp_path / "root" / "x", tmp_path / "cache", admission, 10**8)
    entry = {"path": "2020-01-15.json", "sha256": sha(tmp_path / "cache" / "2020-01-15.json")}
    policy = Admission(tmp_path / "sys", tmp_path / "cache", tmp_path / "cache", 0, 10**9,
                       Probe({tmp_path: ("v", 500 * GB)}))
    with pytest.raises(ValueError, match="Quarantined"):
        list(ordered_ticks(tmp_path / "cache", [entry], lsiqa.ms("2020-01-15T00:00:00+00:00"),
                           lsiqa.ms("2020-01-16T00:00:00+00:00"), admission=policy))


@JAVA
def test_cli_partition_diagnostic_end_to_end(built):
    catalog = built.base / "catalog.json"
    catalog.write_text(json.dumps(built.catalog))
    command = [sys.executable, "-m", "scripts.replay_historical_pilot", "--data-root", str(built.cache),
               "--partition-catalog", str(catalog), "--partition-catalog-sha256", sha(catalog),
               "--cache-bytes", str(10**9), "--system-volume", str(built.base / "sys")]
    done = subprocess.run(command, cwd=lsiqa.CANDIDATE, capture_output=True, text=True)
    import importlib.metadata
    import yaml
    configured = yaml.safe_load((lsiqa.CANDIDATE / "configs" / "historical_data.yaml").read_text())
    if importlib.metadata.version("tzdata") != configured["timezone_database"]:
        # LS-IQA-04: the candidate CI pins tzdata 2025.2, the config requires another release.
        assert done.returncode != 0 and "tzdata differs" in done.stderr
        pytest.xfail("LS-IQA-04: replay CLI refuses under the candidate CI tzdata pin")
    assert done.returncode == 0, done.stderr[-2000:]
    summary = json.loads(done.stdout)
    rows = [r for raw in built.raws for r in lsiqa.raw_ticks(raw)]
    assert summary["diagnostic_only"] is True
    assert summary["bars"] == {str(f): len(lsiqa.oracle_bars(rows, f)) for f in (1, 5, 15)} or \
        summary["bars"] == {f: len(lsiqa.oracle_bars(rows, f)) for f in (1, 5, 15)}
    assert sum(summary["gaps"].values()) - summary["gaps"].get("unexpected_observed", 0) == 3 * 1440
    wrong = subprocess.run([*command[:-6], "--partition-catalog-sha256", "0" * 64, *command[-4:]],
                           cwd=lsiqa.CANDIDATE, capture_output=True, text=True)
    assert wrong.returncode != 0
    mixed = subprocess.run([*command, "--baseline-root", str(built.base)], cwd=lsiqa.CANDIDATE,
                           capture_output=True, text=True)
    assert mixed.returncode == 2 and "separate invocation" in mixed.stderr


# ---------------------------------------------------------------- Windows path-separator investigation

def test_legacy_writer_key_depends_on_os_separator():
    """validate_broker_history writes str(relative_to) keys but looks up POSIX literals."""
    source = (lsiqa.CANDIDATE / "scripts" / "validate_broker_history.py").read_text()
    assert 'fingerprints = {str(path.relative_to(out)): sha256(path) for path in files}' in source
    assert 'relative = f"derived/m{frame}.csv"' in source
    assert str(PureWindowsPath("out/derived/m5.csv").relative_to("out")) == "derived\\m5.csv"


def test_legacy_reference_with_windows_keys_fails_closed(tmp_path):
    """Re-create the Windows reference summary on Linux: the comparison refuses, it does not mis-compare."""
    legacy = pytest.importorskip("scripts.test_phase_02b_hdr2")
    import numpy as np
    root = tmp_path / "capture"
    root.mkdir()
    selected = legacy.plan(("tick", "m1"))
    epoch = legacy.export.epoch_ms(legacy.START)
    ticks = np.array([legacy.tick(epoch + i * 60_000, 2000 + i, 2000.25 + i) for i in range(10)],
                     dtype=legacy.TICK_FIELDS)
    chart = np.array([(epoch // 1000 + i * 60, 2000 + i, 2000 + i, 2000 + i, 2000 + i, 1, 25, 0)
                      for i in range(10)], dtype=legacy.CHART_FIELDS)
    legacy.export.acquire(root, selected, {}, 5, 1, False, legacy.META,
                          legacy.fixture_capture({"tick": ticks, "m1": chart}))
    legacy.replay(tmp_path, root, "full")
    cutoff = legacy.START + timedelta(minutes=5)
    legacy.replay(tmp_path, root, "posix", cutoff, reference=tmp_path / "full")      # Linux: works
    summary_path = tmp_path / "full" / "diagnostic_summary.json"
    summary = json.loads(summary_path.read_text())
    summary["fingerprints"] = {k.replace("/", "\\"): v for k, v in summary["fingerprints"].items()}
    summary_path.write_text(json.dumps(summary))
    with pytest.raises(ValueError, match="Reference fingerprint mismatch"):
        legacy.replay(tmp_path, root, "windows", cutoff, reference=tmp_path / "full")


def test_new_pipeline_does_not_use_legacy_fingerprints():
    root = lsiqa.CANDIDATE / "scripts" / "low_storage"
    for path in root.glob("*.py"):
        text = path.read_text()
        assert "validate_broker_history" not in text, path.name
        assert "str(path.relative_to" not in text and "os.sep" not in text, path.name
    partition = (root / "partition.py").read_text()
    assert 'relative_to(root).as_posix()' in partition
    pilot = (lsiqa.CANDIDATE / "scripts" / "replay_historical_pilot.py").read_text()
    branch = pilot.index("if args.partition_catalog:")
    assert pilot.index("return", branch) < pilot.index("manifest = json.loads(MANIFEST.read_text())", branch)


@JAVA
def test_new_artifacts_are_separator_neutral(built):
    for path in built.cache.glob("*.json"):
        manifest = json.loads(path.read_bytes())
        for item in manifest["custody"]:
            assert "\\" not in item["path"] and item["path"].count("/") >= 1
        for hour in manifest["hours"]:
            assert "/" not in hour.get("file", "") and "\\" not in hour.get("file", "")
        assert "\\" not in manifest["partition"]["path"]


# ---------------------------------------------------------------- self-consistent forgeries (hash chain intact)

def _forge(built, tmp_path, edit_table=None, edit_manifest=None):
    """Copy day 1, rewrite its Parquet/manifest, and re-hash everything so only replay's own checks remain."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    from scripts.low_storage.partition import SCHEMA
    cache = tmp_path / "forged"
    cache.mkdir()
    day = DAYS[0]
    table = pq.read_table(built.cache / f"{day}.parquet")
    rows = table.to_pylist()
    if edit_table:
        rows = edit_table(rows)
    pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA), cache / f"{day}.parquet")
    manifest = json.loads((built.cache / f"{day}.json").read_bytes())
    manifest["partition"] = {"path": f"{day}.parquet", "bytes": (cache / f"{day}.parquet").stat().st_size,
                             "sha256": sha(cache / f"{day}.parquet")}
    if edit_manifest:
        edit_manifest(manifest)
    (cache / f"{day}.json").write_text(json.dumps(manifest))
    entry = {"path": f"{day}.json", "sha256": sha(cache / f"{day}.json")}
    policy = Admission(built.base / "sys", cache, cache, 0, 10**9,
                       Probe({built.base: ("v", 500 * GB), tmp_path: ("v", 500 * GB)}))
    start = lsiqa.ms(f"{day}T00:00:00+00:00")
    return lambda: list(ordered_ticks(cache, [entry], start, start + lsiqa.DAY_MS, admission=policy))


@JAVA
def test_forged_partition_control_replays(built, tmp_path):
    assert len(_forge(built, tmp_path)()) == len(lsiqa.raw_ticks(built.raws[0]))


@JAVA
def test_forged_source_ordinal_refused(built, tmp_path):
    """D2: a skipped source ordinal inside an hour (a silently dropped row) is refused."""
    def drop_second(rows):
        return rows[:1] + rows[2:]
    with pytest.raises(ValueError):
        _forge(built, tmp_path, drop_second, lambda m: m.update(rows=m["rows"] - 1))()


@JAVA
def test_forged_row_count_refused(built, tmp_path):
    """D3: the manifest row count must match the partition."""
    with pytest.raises(ValueError, match="row count"):
        _forge(built, tmp_path, None, lambda m: m.update(rows=m["rows"] + 1))()


@JAVA
def test_forged_day_identity_refused(built, tmp_path):
    """D4: a manifest claiming another UTC day is refused even when ticks fit the slot."""
    with pytest.raises(ValueError, match="day"):
        _forge(built, tmp_path, None, lambda m: m.update(start_ms=m["start_ms"] + lsiqa.DAY_MS,
                                                         end_ms=m["end_ms"] + lsiqa.DAY_MS))()
