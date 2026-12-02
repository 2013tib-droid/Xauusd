"""Produce aggregate Sepaul M1 diagnostics from the pinned ALT2 snapshot."""
import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.audit_phase_02b_alt2 import OHLC, audit, parse, read_archive
from scripts.download_phase_02b_alt2 import checksum

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "reports/phase_02b_alt2/raw_checksums.json"


def run(archive, output):
    entry = next(row for row in json.loads(MANIFEST.read_text()) if row["file"] == "C.zip")
    if archive.stat().st_size != entry["bytes"] or checksum(archive) != entry["sha256"]:
        raise ValueError("Sepaul snapshot identity mismatch")
    member = "xauusd_m1.csv"
    members = read_archive(archive)
    contents = members[member]
    _, stamps, prices, _ = parse(member, contents)[0]
    metrics, bars = audit(stamps, prices, 1)
    for key in ("invalid_ohlc", "timestamp_invalid", "timestamp_misaligned", "out_of_order",
                "identical_duplicate_rows", "conflicting_timestamps"):
        if metrics[key]:
            raise ValueError(f"Structural failure: {key}")
    frame = pd.read_csv(io.BytesIO(contents), usecols=["tick_volume", "spread", "real_volume"])
    frame.index = bars.index
    elapsed = bars.index.to_series().diff().dt.total_seconds().div(60)
    flat = bars.eq(bars.open, axis=0).all(axis=1)
    carry = flat & bars.close.eq(bars.close.shift()) & elapsed.eq(1)
    repeated = carry & carry.shift(fill_value=False)
    bounds = np.flatnonzero(np.r_[~repeated.to_numpy(), True])
    simple = bars.close.pct_change(fill_method=None)
    log_return = np.log(bars.close).diff()
    extreme = simple.abs().gt(.02) | log_return.abs().gt(.02)
    gaps = pd.DataFrame({"previous_bar_open": bars.index.to_series().shift(),
                         "next_bar_open": bars.index,
                         "missing_minutes": elapsed - 1}).loc[elapsed.gt(1)]
    gaps["missing_minutes"] = gaps["missing_minutes"].astype(int)
    gaps["classification"] = "UNKNOWN"
    gaps["evidence_refs"] = "S1;S2;S3"
    gaps["timestamp_basis"] = "publisher-declared UTC"
    output.mkdir(parents=True, exist_ok=True)
    gaps.to_json(output / "gap_classification.jsonl", orient="records", lines=True,
                 date_format="iso", date_unit="s")
    returns = pd.DataFrame({"bar_open": bars.index, "elapsed_minutes": elapsed,
                            "simple_return": simple, "log_return": log_return,
                            "open_vs_previous_close_return": bars.open.div(bars.close.shift()).sub(1),
                            "close_vs_open_return": bars.close.div(bars.open).sub(1),
                            "tick_volume": frame.tick_volume}).loc[extreme]
    returns.to_json(output / "extreme_returns.json", orient="records", indent=2,
                    date_format="iso", date_unit="s", double_precision=12)
    m5_name = "xauusd_m5.csv"
    _, m5_stamps, m5_prices, _ = parse(m5_name, members[m5_name])[0]
    m5_prices.index = pd.DatetimeIndex(m5_stamps)
    m5_volume = pd.read_csv(io.BytesIO(members[m5_name]), usecols=["tick_volume"])
    m5_volume.index = m5_prices.index
    event_checks = []
    for stamp in bars.index[extreme]:
        bucket = stamp.floor("5min")
        subset = bars.loc[bucket:bucket + pd.Timedelta(minutes=4)]
        comparable = len(subset) == 5 and bucket in m5_prices.index
        ohlc_matches = None
        volume_matches = None
        if comparable:
            combined = [subset.open.iloc[0], subset.high.max(), subset.low.min(), subset.close.iloc[-1]]
            ohlc_matches = bool(np.array_equal(m5_prices.loc[bucket, OHLC], combined))
            volume_matches = bool(m5_volume.at[bucket, "tick_volume"]
                                  == frame.loc[subset.index, "tick_volume"].sum())
        event_checks.append({"event_bar_open": stamp.isoformat(), "m5_bar_open": bucket.isoformat(),
                             "ohlc_matches": ohlc_matches, "tick_volume_matches": volume_matches})
    for key in ("gap_examples", "unobserved_dates_inside_extent"):
        metrics.pop(key)
    metrics.update(
        archive_sha256=entry["sha256"], member_sha256=hashlib.sha256(contents).hexdigest(),
        monthly_observed_rows=bars.groupby(bars.index.strftime("%Y-%m")).size().to_dict(),
        flat_rows=int(flat.sum()), zero_tick_volume=int(frame.tick_volume.eq(0).sum()),
        nonpositive_tick_volume=int(frame.tick_volume.le(0).sum()),
        negative_spread=int(frame.spread.lt(0).sum()),
        nonzero_real_volume=int(frame.real_volume.ne(0).sum()),
        flat_equal_prior_close_consecutive_m1=int(carry.sum()),
        carry_candidates_with_zero_tick_volume=int((carry & frame.tick_volume.eq(0)).sum()),
        longest_consecutive_carry_candidate_run=int(np.diff(bounds).max() if carry.any() else 0),
        extreme_adjacent_m1=int((extreme & elapsed.eq(1)).sum()),
        extreme_across_gap=int((extreme & elapsed.gt(1)).sum()),
        extreme_simple_count=int(simple.abs().gt(.02).sum()),
        extreme_event_native_m5_checks=event_checks,
    )
    (output / "diagnostic_summary.json").write_text(
        json.dumps(metrics, indent=2, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("diagnostic_output", type=Path)
    args = parser.parse_args()
    if args.archive.resolve().is_relative_to(REPO):
        parser.error("Store raw archive outside the repository")
    run(args.archive, args.diagnostic_output)
