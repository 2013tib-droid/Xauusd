"""Retrieve or replay the private HistData archives referenced by the QA evidence."""

import argparse
import json
from pathlib import Path

from xauusd.data_pipeline import config
from xauusd.data_pipeline.calendar import Calendar
from xauusd.data_pipeline.schema import utc
from xauusd.data_pipeline.storage import json_bytes, logical_manifest_hash, read_json, read_table, sha256

MANIFEST = Path("reports/PHASE_02B_PILOT_MANIFEST.json")
DATASETS = Path("reports/PHASE_02B_PILOT_DATASET_MANIFESTS.json")
LAYERS = ("normalized", "validated", "processed")


def compare_clean_rebuild(run, baseline_root, recorded):
    """Verify recorded baseline and revised content with release IDs accounted for."""
    old_version = recorded["dataset_version"]
    old_manifest_dir = baseline_root / "manifests" / "histdata" / "XAUUSD" / old_version
    old_layers = {**recorded["upstream_manifests"], "processed": recorded}
    verified = {}
    previous = {}
    for layer in LAYERS:
        expected = old_layers[layer]
        baseline = read_json(old_manifest_dir / f"{layer}.json")
        revised = run.load(layer)
        if (baseline["logical_sha256"] != expected["logical_sha256"]
                or logical_manifest_hash(baseline["files"]) != expected["logical_sha256"]
                or baseline.get("counts") != expected.get("counts")
                or revised.get("counts") != baseline.get("counts")):
            raise ValueError(f"{layer}: raw accounting or recorded baseline hash mismatch")
        if layer == "normalized":
            for item in baseline["raw_inventory"]:
                if item.get("sha256") and sha256(baseline_root / item["path"]) != item["sha256"]:
                    raise ValueError("baseline raw archive checksum mismatch")
            if (revised["raw_manifest_sha256"] != baseline["raw_manifest_sha256"]
                    or revised["raw_observations"] != baseline["raw_observations"]):
                raise ValueError("raw manifest or raw accounting differs")
        rows, matching_bytes, recorded_bytes = 0, 0, 0
        for original, before, after in zip(expected["files"], baseline["files"], revised["files"], strict=True):
            if (before["path"].replace(old_version, run.version, 1) != after["path"]
                    or before["rows"] != after["rows"]):
                raise ValueError(f"{layer}: partition order or row counts differ")
            left, right = read_table(baseline_root, before), read_table(run.store.root, after)
            if left.num_rows != before["rows"] or right.num_rows != after["rows"]:
                raise ValueError(f"{layer}: manifest row count mismatch")
            if layer == "processed":
                frame = after["timeframe"]
                for stamp in right["bar_start_utc"].to_pylist():
                    if frame in previous and stamp <= previous[frame]:
                        raise ValueError(f"M{frame}: candle ordering mismatch")
                    previous[frame] = stamp
                if set(left["dataset_version"].unique().to_pylist()) != {old_version} or (
                    set(right["dataset_version"].unique().to_pylist()) != {run.version}
                ):
                    raise ValueError("processed candle dataset identity mismatch")
                left, right = left.drop_columns(["dataset_version"]), right.drop_columns(["dataset_version"])
            if not left.equals(right):
                raise ValueError(f"{layer}: ordered content differs: {after['path']}")
            matching_bytes += before["sha256"] == after["sha256"]
            recorded_bytes += original["sha256"] == before["sha256"]
            rows += after["rows"]
        verified[layer] = {"rows": rows, "physical_matches": matching_bytes,
                           "baseline_recorded_physical_matches": recorded_bytes, "files": len(revised["files"]),
                           "baseline_logical_sha256": baseline["logical_sha256"],
                           "revised_logical_sha256": revised["logical_sha256"]}
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--raw-directory", type=Path, help="private ZIPs named as in the pilot manifest")
    parser.add_argument("--retrieve", action="store_true", help="use HistData public download form")
    parser.add_argument("--sample", help="sample label from pilot manifest, defaults to replaying all")
    parser.add_argument("--baseline-root", type=Path,
                        help="clean rebuild from the original handoff for cross-revision comparison")
    parser.add_argument("--config", type=Path, default=config.DEFAULT)
    parser.add_argument("--partition-catalog", type=Path, help="verified JForex diagnostic catalog")
    parser.add_argument("--partition-catalog-sha256")
    parser.add_argument("--cache-bytes", type=int)
    parser.add_argument("--system-volume", type=Path)
    parser.add_argument("--max-rows-15m", type=int, default=100_000)
    args = parser.parse_args()
    if args.partition_catalog:
        if args.raw_directory or args.retrieve or args.sample or args.baseline_root:
            parser.error("partition diagnostic mode requires a separate invocation")
        from scripts.low_storage.replay import diagnostic

        calendar = Calendar("jforex", config.load(args.config)["calendar"])
        print(json_bytes(diagnostic(args, calendar)).decode(), flush=True)
        return
    if bool(args.raw_directory) == args.retrieve:
        parser.error("choose --raw-directory or --retrieve")
    # HistData ingestion uses POSIX file locking. Partition diagnostics need
    # neither the ingestion modules nor their platform-specific dependencies.
    from xauusd.data_pipeline import aggregate, normalize, report, validate
    from xauusd.data_pipeline.cli import Run
    from xauusd.data_pipeline.ingest import RateLimiter, RawStore, partitions

    manifest = json.loads(MANIFEST.read_text())
    samples = [entry for entry in manifest["samples"] if not args.sample or entry["label"] == args.sample]
    if not samples:
        parser.error("unknown sample")
    recorded = {entry["sample"]: entry for entry in json.loads(DATASETS.read_text())["datasets"]}
    cfg = config.load(args.config)
    calendar = Calendar("histdata", cfg["calendar"])
    limiter = RateLimiter(cfg["download"]["requests_per_second"])
    for sample in samples:
        source = sample["acquisition"]
        raw = RawStore(args.data_root.resolve(), "histdata", "XAUUSD",
                       sample["kind"], cfg, calendar, sample["layout"])
        acquired = raw.run_one(sample["partition"], limiter, resume=True,
                               source=args.raw_directory / source["filename"] if args.raw_directory else None,
                               expected=source["sha256"])
        if acquired["status"] not in {"imported", "downloaded"}:
            raise SystemExit(f"{sample['label']}: {acquired['status']}")
        start, end = map(utc, sample["requested_coverage"])
        keys = partitions("histdata", sample["kind"], start, end, sample["layout"])
        inventory = list(raw.inventory(keys))
        run = Run(raw, start, end, cfg, inventory)
        if run.version != sample["dataset_version"] and args.baseline_root is None:
            raise SystemExit("pipeline version differs from the pilot evidence; provide --baseline-root")
        normalize.normalize(run, inventory)
        validate.validate(run)
        aggregate.aggregate(run)
        quality = report.summarize(run)
        report.write_reports(run.base("reports"), quality)
        hashes = run.verify()
        results = {"sample": sample["label"], "verified_logical_hashes": hashes,
                   "raw_sha256": acquired["sha256"], "acceptance_verdict": quality["acceptance_verdict"]}
        if args.baseline_root:
            results["baseline_comparison"] = compare_clean_rebuild(
                run, args.baseline_root, recorded[sample["label"]],
            )
        elif hashes != sample["verified_logical_hashes"]:
            raise SystemExit(f"{sample['label']}: logical hashes differ from evidence")
        print(json_bytes(results).decode(), flush=True)


if __name__ == "__main__":
    main()
