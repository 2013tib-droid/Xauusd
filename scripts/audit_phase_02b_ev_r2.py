"""Audit privately acquired EV files and the pinned Sepaul comparator."""
import argparse
import gzip
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np
import pandas as pd

from scripts.audit_phase_02b_alt2 import OHLC, resample
from xauusd.data_pipeline.validate import asof

REPO = Path(__file__).resolve().parents[1]
START = pd.Timestamp("2023-01-01", tz="UTC")
STOP = pd.Timestamp("2024-01-01", tz="UTC")
EV_FIELDS = ["ts", "o", "h", "l", "c", "ao", "ah", "al", "ac", "v"]
BID, ASK = EV_FIELDS[1:5], EV_FIELDS[5:9]
SEED = 20231202


def identity(path):
    with path.open("rb") as stream:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def ev_payload(path, timeframe):
    if timeframe == 5:
        return path.read_bytes(), path.name
    with zipfile.ZipFile(path) as archive:
        members = [
            item for item in archive.infolist()
            if re.search(r"(?:^|/)XAUUSD/(?:M1/)?2023\.json\.gz$", item.filename, re.I)
        ]
        if len(members) != 1:
            raise ValueError("Expected one XAUUSD M1 2023 gzip member in the ZIP")
        member = members[0]
        if ".." in PurePosixPath(member.filename).parts or member.file_size > 30_000_000:
            raise ValueError("Unsafe EV member path or size")
        return archive.read(member), member.filename


def ohlc_errors(prices):
    open_, high, low, close = prices.to_numpy(dtype=float).T
    return (prices.le(0).any(axis=1) | ~np.isfinite(prices).all(axis=1)
            | (low > np.minimum(open_, close)) | (high < np.maximum(open_, close)))


def monthly_counts(index):
    return index.to_series().groupby(index.strftime("%Y-%m")).size().to_dict()


def gaps(index, minutes):
    grid = pd.date_range(START, STOP, inclusive="left", freq=f"{minutes}min")
    absent = grid.difference(index).to_series()
    step = pd.Timedelta(minutes=minutes)
    spans = []
    for _, series in absent.groupby(absent.diff().ne(step).cumsum()):
        spans.append({"start_utc": series.iloc[0].isoformat(),
                      "end_exclusive_utc": (series.iloc[-1] + step).isoformat(),
                      "unobserved_slots": len(series), "classification": "UNKNOWN"})
    return spans


def audit_ev(path, minutes):
    compressed, member = ev_payload(path, minutes)
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        payload = stream.read(120_000_001)
    if len(payload) > 120_000_000:
        raise ValueError("EV gzip expansion exceeds audit bound")
    records = json.loads(payload)
    if not isinstance(records, list) or any(
        not isinstance(record, dict) or set(record) != set(EV_FIELDS) for record in records
    ):
        raise ValueError("Unexpected EV JSON schema")
    frame = pd.DataFrame.from_records(records, columns=EV_FIELDS)
    epoch_seconds = pd.Series(
        [record["ts"] if type(record["ts"]) is int else None for record in records], dtype=object
    )
    timestamps = pd.to_datetime(epoch_seconds, unit="s", utc=True, errors="coerce")
    bad_grid = timestamps.notna() & timestamps.ne(timestamps.dt.floor(f"{minutes}min"))
    outside = timestamps.notna() & ((timestamps < START) | (timestamps >= STOP))
    quote_fields = [*BID, *ASK, "v"]
    numeric = frame[quote_fields].apply(pd.to_numeric, errors="coerce")
    # Count JSON type violations separately from geometry and comparison.
    bad_type = pd.Series([
        any(type(record[field]) not in (int, float) for field in quote_fields) for record in records
    ], dtype=bool)
    bad_bid = ohlc_errors(numeric[BID])
    bad_ask = ohlc_errors(numeric[ASK])
    bad_volume = ~np.isfinite(numeric.v) | numeric.v.lt(0)
    crossed = (numeric[ASK].to_numpy() < numeric[BID].to_numpy()).any(axis=1)
    audit_rows = numeric.assign(timestamp=timestamps)
    duplicate_rows = audit_rows.loc[timestamps.notna() & timestamps.duplicated(keep=False), ["timestamp"]]
    duplicate_rows["record"] = [json.dumps(records[i], sort_keys=True) for i in duplicate_rows.index]
    versions = duplicate_rows.drop_duplicates()
    conflicts = versions.loc[versions.timestamp.duplicated(keep=False), "timestamp"].unique()
    clean_mask = ~(timestamps.isna() | bad_grid | outside | bad_type | bad_bid
                   | bad_ask | bad_volume | crossed | timestamps.isin(conflicts))
    clean = (audit_rows.loc[clean_mask].drop_duplicates("timestamp")
             .set_index("timestamp").sort_index())
    rejected = int((~clean_mask).sum())
    adjacent = clean.index.to_series().diff().eq(pd.Timedelta(minutes=minutes))
    flat_bid = clean[BID].eq(clean.o, axis=0).all(axis=1)
    flat_ask = clean[ASK].eq(clean.ao, axis=0).all(axis=1)
    carry = flat_bid & flat_ask & adjacent & clean.o.eq(clean.c.shift()) & clean.ao.eq(clean.ac.shift())
    spread = clean.ac - clean.c
    abs_log_return = np.log(clean.c).diff().abs()
    index = clean.index
    summary = {
        **identity(path), "member": member, "member_gzip_sha256": hashlib.sha256(compressed).hexdigest(),
        "rows": len(frame), "diagnostic_rows": len(clean), "excluded_rows": rejected,
        "bad_timestamp": int(timestamps.isna().sum()), "off_grid": int(bad_grid.sum()),
        "out_of_year": int(outside.sum()), "out_of_order": int(timestamps.dropna().diff().lt(pd.Timedelta(0)).sum()),
        "identical_duplicate_extras": len(duplicate_rows) - len(versions), "conflicting_timestamps": len(conflicts),
        "bad_quote_types": int(bad_type.sum()), "bad_bid_ohlc": int(bad_bid.sum()),
        "bad_ask_ohlc": int(bad_ask.sum()), "bad_volume": int(bad_volume.sum()),
        "zero_volume_diagnostic": int(clean.v.eq(0).sum()), "ask_below_corresponding_bid": int(crossed.sum()),
        "flat_bid": int(flat_bid.sum()), "flat_ask": int(flat_ask.sum()),
        "carry_candidates_both_sides": int(carry.sum()), "carry_candidates_zero_volume": int((carry & clean.v.eq(0)).sum()),
        "saturday_rows": int((index.day_of_week == 5).sum()),
        "adjacent_above_2pct_abs_log_return": int((abs_log_return.gt(.02) & adjacent).sum()),
        "nonadjacent_above_2pct_abs_log_return": int((abs_log_return.gt(.02) & ~adjacent).sum()),
        "first": index[0].isoformat() if len(index) else None,
        "last": index[-1].isoformat() if len(index) else None,
        "monthly_diagnostic_counts": monthly_counts(index),
        "close_spread_usd_quantiles": quantiles(spread),
    }
    if minutes == 1:
        session_labels = (index.tz_convert("America/New_York").tz_localize(None)
                          + pd.Timedelta(hours=6)).normalize()
        by_session = index.to_series().groupby(session_labels).agg(["min", "max"])
        rng = np.random.default_rng(SEED)
        summary["tick_sample_candidates"] = {
            "seed": SEED, "random": iso(index[np.sort(rng.choice(len(index), min(64, len(index)), replace=False))]),
            "carry_first_32": iso(index[carry][:32]), "largest_close_spread": iso(spread.nlargest(32).index),
            "observed_first_and_last_by_ny_session": [
                {"start_utc": start.isoformat(), "last_open_utc": last.isoformat()}
                for start, last in by_session.itertuples(index=False, name=None)
            ],
        }
    return summary, clean


def iso(index):
    return [stamp.isoformat() for stamp in index]


def quantiles(series):
    return {str(q): float(series.quantile(q)) if len(series) else None
            for q in (0, .01, .05, .5, .95, .99, 1)}


def sepaul(path, minutes):
    manifest = json.loads((REPO / "reports/phase_02b_alt2/raw_checksums.json").read_text())
    expected = next(row for row in manifest if row["file"] == "C.zip")
    archive_identity = identity(path)
    if any(archive_identity[key] != expected[key] for key in archive_identity):
        raise ValueError("Sepaul snapshot identity mismatch")
    member = f"xauusd_m{minutes}.csv"
    with zipfile.ZipFile(path) as archive, archive.open(member) as stream:
        frame = pd.read_csv(stream, usecols=["time", *OHLC])
    frame = frame.loc[frame.time.str.startswith("2023-")].copy()
    timestamps = pd.to_datetime(frame.pop("time"), format="%Y-%m-%d %H:%M:%S", utc=True)
    if (not timestamps.is_monotonic_increasing or timestamps.duplicated().any()
            or timestamps.ne(timestamps.dt.floor(f"{minutes}min")).any() or ohlc_errors(frame).any()):
        raise ValueError(f"Sepaul {member} structural check failed in 2023")
    return archive_identity, frame.set_index(pd.DatetimeIndex(timestamps))


def compare(ev, sep, minutes):
    common = ev.index.intersection(sep.index)
    union = ev.index.union(sep.index)
    ev_common, sep_common = ev.loc[common], sep.loc[common]
    difference = ev_common - sep_common
    step = pd.Timedelta(minutes=minutes)
    adjacent = common.to_series().diff().eq(step)
    returns = np.log(ev_common.close).diff()[adjacent]
    reference = np.log(sep_common.close).diff()[adjacent]
    ranking = (returns - reference).abs().nlargest(10)
    correlation = returns.corr(reference) if len(returns) > 1 else np.nan
    return {
        "intersection": len(common), "union": len(union), "jaccard": len(common) / len(union) if len(union) else None,
        "only_ev": len(ev) - len(common), "only_sepaul": len(sep) - len(common),
        "signed_ohlc_usd_quantiles": {field: quantiles(difference[field]) for field in OHLC},
        "abs_ohlc_usd_quantiles": {field: quantiles(difference[field].abs()) for field in OHLC},
        "ohlc_mae_usd": {field: float(difference[field].abs().mean()) if len(common) else None for field in OHLC},
        "max_abs_ohlc_disagreement": {
            field: {"utc": difference[field].abs().idxmax().isoformat(),
                    "ev_minus_sepaul_usd": float(difference.at[difference[field].abs().idxmax(), field])}
            for field in OHLC
        } if len(common) else {},
        "adjacent_common_returns": len(returns),
        "return_correlation": float(correlation) if np.isfinite(correlation) else None,
        "realized_volatility_ev": float(np.sqrt(returns.pow(2).sum())) if len(returns) else None,
        "realized_volatility_sepaul": float(np.sqrt(reference.pow(2).sum())) if len(reference) else None,
        "extreme_abs_return_above_2pct_direction_disagreements": int(
            ((returns.abs().gt(.02) | reference.abs().gt(.02)) & np.sign(returns).ne(np.sign(reference))).sum()),
        "largest_return_disagreements": [
            {"utc": t.isoformat(), "ev_log_return": float(returns[t]), "sepaul_log_return": float(reference[t])}
            for t in ranking.index],
        "utc_day_boundaries": compare_boundaries(ev.index, sep.index, lambda index: index.normalize()),
        "ny_18_session_boundaries": compare_boundaries(
            ev.index, sep.index,
            lambda index: (index.tz_convert("America/New_York").tz_localize(None)
                           + pd.Timedelta(hours=6)).normalize()),
    }


def compare_boundaries(ev, sep, group_labels):
    boundary = {}
    for name, function in (("first", "min"), ("last", "max")):
        ev_times = ev.to_series().groupby(group_labels(ev)).agg(function)
        sep_times = sep.to_series().groupby(group_labels(sep)).agg(function)
        shared = ev_times.index.intersection(sep_times.index)
        offsets = (ev_times.loc[shared] - sep_times.loc[shared]).dt.total_seconds() / 60
        boundary[name] = {
            "shared_groups": len(offsets), "same_utc_minute": int(offsets.eq(0).sum()),
            "ev_minus_sepaul_minutes": quantiles(offsets),
        }
    return boundary


def verify_resampling(frame):
    return {side: verify_ohlc_resampling(frame[columns].set_axis(OHLC, axis=1))
            for side, columns in (("bid", BID), ("ask", ASK))}


def verify_ohlc_resampling(prices):
    if prices.empty:
        return {}
    result = {}
    for minutes in (5, 15, 60, 240):
        full = resample(prices, minutes, STOP)
        pd.testing.assert_frame_equal(full, resample(prices, minutes, STOP), check_exact=True)
        duration = pd.Timedelta(minutes=minutes)
        assert (full.index + duration == full.available_at).all()
        assert full.available_at.le(STOP).all()
        for month in pd.date_range(START, STOP, freq="MS"):
            for as_of in (month, month + duration - pd.Timedelta(minutes=1)):
                prefix = resample(prices.loc[prices.index < as_of], minutes, as_of)
                pd.testing.assert_frame_equal(prefix, full.loc[full.available_at <= as_of], check_exact=True)
        records = [{"start": stamp, "available_at_utc": bar.available_at, "is_complete": not bar.incomplete}
                   for stamp, bar in full.iterrows()]
        visible = None
        for record, item in zip(records, asof(records, full.available_at), strict=True):
            if record["is_complete"]:
                visible = record
            assert item == visible
        result[str(minutes)] = {"complete": int((~full.incomplete).sum()),
                                "incomplete_excluded_by_asof": int(full.incomplete.sum())}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ev-zip", type=Path)
    parser.add_argument("--ev-public-m5", type=Path)
    parser.add_argument("--sepaul", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    paths = [args.ev_zip, args.ev_public_m5, args.sepaul, args.output]
    if any(path and path.resolve().is_relative_to(REPO) for path in paths):
        parser.error("Use a private directory outside the repository for inputs and generated diagnostics")
    args.output.mkdir(parents=True, exist_ok=True)
    snapshot, sep = sepaul(args.sepaul, 1)
    report = {"sepaul_m1_2023": {**snapshot, "rows": len(sep), "first": sep.index[0].isoformat(),
                                "last": sep.index[-1].isoformat(), "monthly_counts": monthly_counts(sep.index),
                                "bid_resampling_control": verify_ohlc_resampling(sep)}}
    for path, minutes, label in ((args.ev_zip, 1, "ev_m1_pilot"), (args.ev_public_m5, 5, "ev_public_m5_control")):
        if path is None:
            report[label] = None
            continue
        structural, frame = audit_ev(path, minutes)
        if minutes == 5:
            _, sep = sepaul(args.sepaul, 5)
        bid = frame[BID].set_axis(OHLC, axis=1)
        report[label] = {"structural": structural, "cross_source": compare(bid, sep, minutes)}
        if minutes == 1:
            spans = gaps(frame.index, minutes)
            report[label]["unknown_utc_grid_gap_segments"] = len(spans)
            report[label]["resampling"] = verify_resampling(frame)
            (args.output / "ev_m1_gap_diagnostics.json").write_text(json.dumps(spans, indent=2) + "\n")
    (args.output / "diagnostics.json").write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
