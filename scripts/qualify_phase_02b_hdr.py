"""Acquire and replay private HistData pilots for Phase 02B-HDR."""

import argparse
import os
import tempfile
from datetime import timedelta
from pathlib import Path

import duckdb
import pandas as pd

from scripts.audit_phase_02b_ev_r2 import compare, sepaul
from scripts.download_phase_02b_alt2 import acquire, checksum
from scripts.qualify_histdata_pilots import audit, month_bounds
from scripts.qualify_histdata_tick_scan import publish, run_scan
from xauusd.data_pipeline import aggregate, config, normalize, validate
from xauusd.data_pipeline.calendar import Calendar
from xauusd.data_pipeline.cli import Run
from xauusd.data_pipeline.ingest import RateLimiter, RawStore, lock, partitions
from xauusd.data_pipeline.providers import histdata
from xauusd.data_pipeline.schema import utc
from xauusd.data_pipeline.storage import read_json, read_table, write_json

REPO = Path(__file__).resolve().parents[1]
MONTHS = ("2020-01", "2020-03", "2023-03", "2025-03", "2026-11")


def store_for(root, cfg, kind, month):
    layout = "yearly" if kind == "m1" and month < "2026" else "monthly"
    return RawStore(root, "histdata", "XAUUSD", kind, cfg, Calendar("histdata", cfg["calendar"]), layout)


def acquire_histdata(root, cfg, months):
    limiter = RateLimiter(cfg["download"]["requests_per_second"])
    done = set()
    for month in months:
        for kind in ("m1", "tick"):
            store = store_for(root, cfg, kind, month)
            for part in partitions("histdata", kind, *month_bounds(month), store.layout):
                if (kind, part) not in done:
                    result = store.run_one(part, limiter, resume=True)
                    print(kind, part, result["status"], flush=True)
                    done.add((kind, part))


def audit_ticks(root, cfg, output, month):
    store = store_for(root, cfg, "tick", month)
    start, end = month_bounds(month)
    inventory = list(store.inventory(partitions("histdata", "tick", start, end, store.layout)))
    if not any(item["status"] in {"downloaded", "imported"} for item in inventory):
        return
    # Run the approved columnar scanner with the explicit pilot inventory.
    # Missing archives stay in the manifest and their gaps remain UNKNOWN.
    with tempfile.TemporaryDirectory(dir=root, prefix="hdr-tick-") as folder:
        scratch = Path(folder)
        settings = {"threads": "1", "memory_limit": "1200MB",
                    "temp_directory": str(scratch / "spill"), "preserve_insertion_order": "true"}
        with duckdb.connect(str(scratch / "scratch.duckdb"), config=settings) as conn:
            details = run_scan(conn, store, inventory, start, end, scratch, cfg)
        publish(month, output, root, start, end, inventory, cfg, scratch, details)


def reference_entry():
    entries = read_json(REPO / "reports/phase_02b_alt2/raw_checksums.json")
    return next(entry for entry in entries if entry["file"] == "C.zip")


def check_extreme_close(root, cfg, hist, reference, comparison):
    stamp = pd.Timestamp(comparison["max_abs_ohlc_disagreement"]["close"]["utc"])
    start = stamp.to_pydatetime()
    end = start + timedelta(minutes=5)
    store = store_for(root, cfg, "tick", "2023-03")
    closes = []
    crossed = malformed = 0
    for entry in store.inventory(partitions("histdata", "tick", start, end, store.layout)):
        if entry["status"] not in {"downloaded", "imported"}:
            continue
        for sequence, row in enumerate(histdata.rows(store.verify(entry), "tick", (start, end))):
            if "error" in row:
                malformed += 1
            if "bid" not in row:
                continue
            if row["bid"] <= 0 or row["ask"] < row["bid"]:
                crossed += 1
                continue
            closes.append((row["timestamp_utc"], sequence, row["bid"]))
    tick_close = max(closes)[2] if closes else None
    return {
        "start_utc": start, "end_utc": end, "usable_quote_count": len(closes),
        "invalid_bid_or_crossed_quotes_in_window": crossed,
        "archive_rows_with_parse_errors": malformed,
        "histdata_tick_minus_histdata_m1_close_usd": float(tick_close) - float(hist.at[stamp, "close"])
            if tick_close is not None else None,
        "histdata_tick_minus_sepaul_close_usd": float(tick_close) - float(reference.at[stamp, "close"])
            if tick_close is not None else None,
        "attribution": "Same-publisher tick check only. Origin and correctness unresolved.",
    }


def compare_reference(root, cfg, output):
    entry = reference_entry()
    path = root / entry["file"]
    if path.stat().st_size != entry["bytes"] or checksum(path) != entry["sha256"]:
        raise ValueError("Sepaul snapshot identity mismatch")
    summary, reference = sepaul(path, 5)
    manifest = read_json(output / "2023-03-m1-manifests.json")
    paths = [str(root / item["path"]) for item in manifest["layers"]["processed"]["files"]
             if item["timeframe"] == 5]
    with duckdb.connect(config={"threads": "1"}) as conn:
        conn.read_parquet(paths, hive_partitioning=False).create_view("bars")
        hist = conn.execute("""
            SELECT bar_start_utc AS stamp, bid_open AS open, bid_high AS high,
                   bid_low AS low, bid_close AS close
            FROM bars WHERE observed_m1_count = 5 ORDER BY stamp
        """).df().set_index("stamp")
    hist.index = pd.to_datetime(hist.index, utc=True).as_unit("ns")
    reference.index = reference.index.as_unit("ns")
    start, end = month_bounds("2023-03")
    reference = reference.loc[(reference.index >= start) & (reference.index < end)]
    result = compare(hist, reference, 5)
    if not result["intersection"]:
        raise ValueError("No common M5 observations in reference window")
    write_json(output / "cross_source.json", {
        "candidate": "HistData bid M1 aggregated to M5, five observed validated M1 required",
        "reference": "Sepaul Research XAUUSD native bid M5, pinned public snapshot",
        "window_utc": [start, end], "reference_integrity": summary,
        "comparison": result, "comparison_key_convention": "ev means HistData in reused metric labels",
        "extreme_close_tick_check": check_extreme_close(root, cfg, hist, reference, result),
        "upstream_independence": "NOT VERIFIED",
        "spread_difference": None, "spread_limit": "HistData published M1 contains bid only",
    })



def check_november_prefix(root, cfg, output):
    month = "2026-11"
    start, _ = month_bounds(month)
    cutoff = utc("2026-11-13T21:53:00Z")
    store = store_for(root, cfg, "m1", month)
    inventory = list(store.inventory(partitions("histdata", "m1", start, cutoff, store.layout)))
    run = Run(store, start, cutoff, cfg, inventory)
    normalize.normalize(run, inventory)
    validate.validate(run)
    prefix = aggregate.aggregate(run)
    full = read_json(output / f"{month}-m1-manifests.json")["layers"]["processed"]
    comparable = {}
    for frame in (5, 15):
        rows = []
        for manifest in (prefix, full):
            closed = []
            for entry in manifest["files"]:
                if entry["timeframe"] != frame:
                    continue
                for row in read_table(root, entry).to_pylist():
                    if row["available_at_utc"] <= cutoff:
                        row.pop("dataset_version")
                        closed.append(row)
            rows.append(closed)
        if not rows[0] or rows[0] != rows[1]:
            raise ValueError(f"M{frame} closed prefix disagrees with the full replay")
        comparable[f"M{frame}"] = len(rows[0])
    write_json(output / "november_prefix.json", {
        "cutoff_utc": cutoff, "identical_closed_buckets": comparable,
        "scope": "Observed bid M1 diagnostic replay. Compared every field except dataset identity.",
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("acquire", "audit", "prefix-audit", "reference-acquire", "reference-audit"))
    parser.add_argument("private_root", type=Path)
    parser.add_argument("--month", choices=MONTHS, action="append")
    parser.add_argument("--kind", choices=("m1", "tick"), help="audit only this input kind")
    args = parser.parse_args()
    if args.kind and args.operation != "audit":
        parser.error("--kind applies only to audit")
    root = args.private_root.resolve()
    git_dirs = (parent / ".git" for parent in (root, *root.parents))
    if REPO.is_relative_to(root) or any(path.is_file() or (path / "HEAD").is_file()
                                       for path in git_dirs):
        parser.error("private root must be outside any Git checkout")
    os.umask(0o077)
    root.mkdir(exist_ok=True, parents=True, mode=0o700)
    if root.stat().st_mode & 0o077:
        parser.error("private root must have mode 0700")
    output = root / "hdr"
    cfg = config.load(REPO / "configs/historical_data.yaml")
    months = args.month or MONTHS
    if args.operation == "acquire":
        acquire_histdata(root, cfg, months)
    elif args.operation == "audit":
        for month in months:
            with lock(output / f".{month}.lock"):
                if args.kind != "tick":
                    audit(root, output, "m1", month, False)
                if args.kind != "m1":
                    audit_ticks(root, cfg, output, month)
    elif args.operation == "prefix-audit":
        check_november_prefix(root, cfg, output)
    elif args.operation == "reference-acquire":
        acquire(reference_entry(), root, 150 * 1024 * 1024)
    else:
        compare_reference(root, cfg, output)


if __name__ == "__main__":
    main()
