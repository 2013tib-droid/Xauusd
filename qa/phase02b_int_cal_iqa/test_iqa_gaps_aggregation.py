"""IQA-GAP/AGG: gap classification, M1->M5/M15 aggregation, look-ahead, fabrication."""
import json
from datetime import timedelta
from decimal import Decimal

import pandas as pd
import pytest

from iqa_support import (M, Cal, build, h, handoff, open_minutes, random_walk, schedule, t,
                         write_publication, flat_prices, iso)
from tools.phase02b_int_cal.calendar import CalendarError

T0 = t("2024-01-09 07:00")
PATTERN = [(60, "open", "session"), (60, "closed", "early_close"), (60, "open", "session")]


def code_of(fn):
    with pytest.raises(CalendarError) as err:
        fn()
    return err.value.code


# ----------------------------------------------------------- missing minutes
@pytest.mark.parametrize("missing", [
    T0,                       # first expected observation of the window
    T0 + 179 * M,             # last expected observation of the window
    T0 + 59 * M,              # last minute before a legitimate closure
    T0 + 120 * M,             # first minute after reopening
    T0 + 30 * M,              # hidden mid-session
    T0 + 150 * M,             # mid-session after a closure
])
@pytest.mark.parametrize("frame", [5, 15])
def test_any_missing_open_minute_is_unexpected(tmp_path, missing, frame):
    spans = schedule(T0, PATTERN)
    assert code_of(lambda: build(tmp_path, spans, skip=(missing,), frame=frame)) \
        == "unexpected_missing_market_data"


def test_missing_minutes_at_window_edges_with_unaligned_window(tmp_path):
    spans = schedule(T0, PATTERN)
    start, as_of = T0 + 7 * M, T0 + 173 * M
    for skip in (start, as_of - M):
        assert code_of(lambda: build(tmp_path / iso(skip)[11:16].replace(":", ""), spans,
                                     start=start, as_of=as_of, skip=(skip,))) \
            == "unexpected_missing_market_data"


@pytest.mark.parametrize("extra", [T0 + 60 * M, T0 + 119 * M, T0 + 90 * M])
def test_observation_inside_closure_rejected(tmp_path, extra):
    spans = schedule(T0, PATTERN)
    assert code_of(lambda: build(tmp_path, spans, add=(extra,))) == "ambiguous_calendar_evidence"


def test_window_starting_inside_closure_with_observation(tmp_path):
    spans = schedule(T0, PATTERN)
    start = T0 + 90 * M
    assert code_of(lambda: build(tmp_path, spans, start=start, add=(start,))) \
        == "ambiguous_calendar_evidence"


# --------------------------------------------- duplicates / order (INT level)
def test_identical_duplicate_source_row_rejected(tmp_path):
    spans = schedule(T0, PATTERN)
    mins = open_minutes(spans)
    pub = write_publication(tmp_path, mins, flat_prices(), T0, spans[-1][1],
                            extra_rows=())
    raw = (tmp_path / "m1.src").read_bytes().splitlines()
    raw.insert(5, raw[5])
    (tmp_path / "dup").mkdir()
    from iqa_support import Source_publish_raw
    pub2 = Source_publish_raw(tmp_path / "dup", b"\n".join(raw) + b"\n", T0, spans[-1][1])
    assert code_of(lambda: handoff(pub2, Cal(spans))) == "duplicate_timestamp"


def test_conflicting_duplicate_or_disorder_never_reaches_handoff(tmp_path):
    spans = schedule(T0, PATTERN)
    from iqa_support import Source_publish_raw
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), T0, spans[-1][1])
    raw = (tmp_path / "m1.src").read_bytes().splitlines()
    conflict = raw[:6] + [raw[5].replace(b"2000.50", b"2001.50")] + raw[6:]
    disorder = raw[:5] + [raw[6], raw[5]] + raw[7:]
    for i, rows in enumerate((conflict, disorder)):
        with pytest.raises(ValueError):
            Source_publish_raw(tmp_path / f"bad{i}", b"\n".join(rows) + b"\n", T0, spans[-1][1])


# ----------------------------------------- M1.jsonl tampering (re-pinned)
def repin(pub, rows):
    """Rewrite M1.jsonl and re-derive a self-consistent manifest + version."""
    from xauusd.data_pipeline.storage import digest, json_bytes
    data = b"\n".join(rows) + b"\n"
    (pub / "M1.jsonl").write_bytes(data)
    manifest = json.loads((pub / "manifest.json").read_bytes())
    manifest.pop("version")
    manifest["dataset"]["output_checksums"]["M1.jsonl"] = h(data)
    version = digest(manifest)
    (pub / "manifest.json").write_bytes(json_bytes({**manifest, "version": version}) + b"\n")
    return pub.rename(pub.with_name(version))


def _edit(row, **kw):
    obj = json.loads(row)
    obj.update(kw)
    return json.dumps(obj).encode()


@pytest.mark.parametrize("name,expect", [
    ("swap", "invalid_timestamp_ordering"),
    ("dup", "duplicate_timestamp"),
    ("dup_later", "duplicate_timestamp"),
    ("before_window", "invalid_m1_candle"),
    ("bar_end", "invalid_m1_candle"),
    ("latency", "invalid_m1_candle"),
    ("observed2", "invalid_m1_candle"),
    ("incomplete", "invalid_m1_candle"),
    ("numeric_price", "invalid_m1_candle"),
    ("high_below_close", "invalid_m1_candle"),
    ("zero_low", "invalid_m1_candle"),
    ("in_closure", "ambiguous_calendar_evidence"),
    ("drop_one", "unexpected_missing_market_data"),
])
def test_tampered_normalized_m1(tmp_path, name, expect):
    spans = schedule(T0, PATTERN)
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), T0, spans[-1][1])
    rows = (pub / "M1.jsonl").read_bytes().splitlines()
    first = json.loads(rows[0])
    if name == "swap":
        rows[3], rows[4] = rows[4], rows[3]
    elif name == "dup":
        rows.insert(4, rows[3])
    elif name == "dup_later":
        rows.insert(70, rows[3])
    elif name == "before_window":
        s = iso(T0 - M)
        rows.insert(0, _edit(rows[0], bar_start_utc=s, bar_end_utc=iso(T0), available_at_utc=iso(T0)))
    elif name == "bar_end":
        rows[2] = _edit(rows[2], bar_end_utc=iso(T0 + 4 * M))
    elif name == "latency":
        rows[2] = _edit(rows[2], available_at_utc=iso(T0 + 4 * M))
    elif name == "observed2":
        rows[2] = _edit(rows[2], observed_m1_count=2)
    elif name == "incomplete":
        rows[2] = _edit(rows[2], grid_complete=False)
    elif name == "numeric_price":
        rows[2] = _edit(rows[2], bid_open=2000.0)
    elif name == "high_below_close":
        rows[2] = _edit(rows[2], bid_high="1999.90000000")
    elif name == "zero_low":
        rows[2] = _edit(rows[2], bid_low="0", bid_open="0", bid_close="0")
    elif name == "in_closure":
        at = T0 + 75 * M
        rows.insert(60, _edit(rows[59], bar_start_utc=iso(at), bar_end_utc=iso(at + M),
                              available_at_utc=iso(at + M)))
    elif name == "drop_one":
        del rows[10]
    assert "bid_open" in first
    pub = repin(pub, rows)
    assert code_of(lambda: handoff(pub, Cal(spans))) == expect


# ------------------------------------------------------------- aggregation
def reference_bars(minutes, prices, spans, frame):
    """Independent pandas reference: per open span, UTC-aligned buckets, full only."""
    out = []
    for a, b, kind, _ in spans:
        if kind != "open":
            continue
        rows = [(m, *prices[m]) for m in minutes if a <= m < b]
        if not rows:
            continue
        df = pd.DataFrame(rows, columns=["ts", "o", "h", "l", "c"]).set_index("ts")
        g = df.resample(f"{frame}min", origin="epoch", label="left", closed="left")
        agg = g.agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
        counts = g.size()
        for ts, row in agg.iterrows():
            if counts[ts] == frame and ts >= a and ts + timedelta(minutes=frame) <= b:
                out.append((ts.to_pydatetime(), tuple(round(row[k], 2) for k in "ohlc")))
    return out


@pytest.mark.parametrize("frame", [5, 15])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_aggregation_matches_independent_reference(tmp_path, frame, seed):
    start = t("2024-01-09 06:00")
    spans = schedule(start, [(120, "open", "session"), (45, "closed", "early_close"),
                             (105, "open", "session"), (60 * 14, "closed", "scheduled"),
                             (90, "open", "session"), (15, "closed", "holiday"),
                             (75, "open", "session")])
    mins = open_minutes(spans)
    prices = random_walk(seed, start, mins)
    pub, cal, ho = build(tmp_path, spans, prices=lambda m: prices[m], frame=frame)
    ref = reference_bars(mins, prices, spans, frame)
    got = [(c.start, tuple(float(x) for x in c.ohlc)) for c in ho.candles]
    assert got == ref
    # CSV rows are exactly the candles; nothing else is emitted.
    lines = ho.csv_bytes.decode().splitlines()
    assert len(lines) - 1 == len(ho.candles) == ho.audit["exported_bars"]
    for line, c in zip(lines[1:], ho.candles):
        stamp, o, hi, lo, cl, vol = line.split(",")
        assert stamp == c.start.strftime("%Y-%m-%d %H:%M:%S") and vol == ""
        assert (Decimal(o), Decimal(hi), Decimal(lo), Decimal(cl)) == c.ohlc
    assert ho.audit["expected_open_m1"] == ho.audit["exported_bars"] * frame + ho.audit["omitted_open_m1"]


def test_no_fabricated_or_forward_filled_rows(tmp_path):
    start = t("2024-01-05 19:00")  # Friday -> weekend -> Monday
    spans = schedule(start, [(120, "open", "session"), (60 * 47, "closed", "weekend"),
                             (120, "open", "session")])
    mins = open_minutes(spans)
    prices = random_walk(9, start, mins)
    pub, cal, ho = build(tmp_path, spans, prices=lambda m: prices[m])
    opens = {a: b for a, b, k, _ in spans if k == "open"}
    for c in ho.candles:
        assert any(a <= c.start and c.start + 15 * M <= b for a, b in opens.items())
        assert float(c.ohlc[0]) == prices[c.start][0]
        assert float(c.ohlc[3]) == prices[c.start + 14 * M][3]
    gaps = [b.start - a.start for a, b in zip(ho.candles, ho.candles[1:])]
    assert sorted(set(gaps)) == [15 * M, 60 * 47 * M + 15 * M]


@pytest.mark.parametrize("close_at,reopen_at,ok5,ok15", [
    (65, 120, True, False),   # close not M15 aligned, M5 aligned
    (60, 125, True, False),   # reopen not M15 aligned
    (63, 120, False, False),  # not aligned to either
    (60, 120, True, True),
])
def test_internal_non_aligned_boundaries(tmp_path, close_at, reopen_at, ok5, ok15):
    spans = schedule(T0, [(close_at, "open", "session"), (reopen_at - close_at, "closed", "early_close"),
                          (180 - reopen_at, "open", "session")])
    for frame, ok in ((5, ok5), (15, ok15)):
        d = tmp_path / f"f{frame}"
        if ok:
            build(d, spans, frame=frame)
        else:
            assert code_of(lambda: build(d, spans, frame=frame)) == "partial_session_boundary"


def test_adjacent_open_sessions_never_share_a_candle(tmp_path):
    spans = [(T0, T0 + 52 * M, "open", "session"), (T0 + 52 * M, T0 + 120 * M, "open", "session")]
    assert code_of(lambda: build(tmp_path, spans)) == "partial_session_boundary"
    spans = [(T0, T0 + 45 * M, "open", "session"), (T0 + 45 * M, T0 + 120 * M, "open", "session")]
    _, _, ho = build(tmp_path / "aligned", spans)
    assert len(ho.candles) == 8


@pytest.mark.parametrize("frame", [5, 15])
def test_partial_edge_candles_dropped_not_emitted(tmp_path, frame):
    spans = schedule(T0, PATTERN)
    start, as_of = T0 + 7 * M, T0 + 173 * M
    _, _, ho = build(tmp_path, spans, start=start, as_of=as_of, frame=frame)
    assert ho.candles[0].start >= start and ho.candles[-1].available_at <= as_of
    assert all(c.start.minute % frame == 0 for c in ho.candles)
    a = ho.audit
    assert a["expected_open_m1"] == a["exported_bars"] * frame + a["omitted_open_m1"]
    assert a["omitted_open_m1"] == (-7 % frame) + (173 - 120) % frame


def test_entire_short_leading_session_is_silently_an_edge_omission(tmp_path):
    """Characterization (finding IQA-F06): a whole sub-frame session at the window edge,
    separated from the first exported candle by a closure, is dropped as an edge."""
    spans = schedule(T0, [(10, "open", "session"), (50, "closed", "scheduled"), (60, "open", "session")])
    _, _, ho = build(tmp_path, spans)
    assert ho.audit["omitted_open_m1"] == 10 and ho.candles[0].start == T0 + 60 * M


# ---------------------------------------------------------------- look-ahead
def test_future_minutes_cannot_change_completed_candles(tmp_path):
    start = t("2024-01-09 07:00")
    spans = schedule(start, [(90, "open", "session"), (30, "closed", "early_close"), (90, "open", "session")])
    mins = open_minutes(spans)
    base = random_walk(4, start, mins)
    cut = start + 135 * M  # 15 minutes after the reopening
    alt = dict(base)
    for m in mins:
        if m >= cut:
            o, hi, lo, c = base[m]
            alt[m] = (o + 50, hi + 60, lo + 40, c + 50)
    _, _, a = build(tmp_path / "a", spans, prices=lambda m: base[m])
    _, _, b = build(tmp_path / "b", spans, prices=lambda m: alt[m])
    done_a = [c for c in a.candles if c.available_at <= cut]
    done_b = [c for c in b.candles if c.available_at <= cut]
    assert done_a == done_b and len(done_a) == 7
    assert a.candles[len(done_a):] != b.candles[len(done_b):]


@pytest.mark.parametrize("cut_min", [44, 45, 59, 90, 121, 134, 135, 209, 210])
def test_cutoff_prefix_is_exact_and_never_partial(tmp_path, cut_min):
    start = t("2024-01-09 07:00")
    spans = schedule(start, [(90, "open", "session"), (30, "closed", "early_close"), (90, "open", "session")])
    mins = open_minutes(spans)
    p = random_walk(5, start, mins)
    _, _, full = build(tmp_path / "full", spans, prices=lambda m: p[m])
    cut = start + cut_min * M
    try:
        _, _, part = build(tmp_path / "part", spans, prices=lambda m: p[m], as_of=cut)
    except CalendarError as err:
        assert err.code == "no_engine_bars" and cut_min < 15
        return
    assert part.candles == full.candles[:len(part.candles)]
    assert all(c.available_at <= cut for c in part.candles)
    assert len(part.candles) == sum(c.available_at <= cut for c in full.candles)
