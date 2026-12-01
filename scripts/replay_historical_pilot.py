"""Retrieve or replay the private HistData archives referenced by the QA evidence."""

import argparse
import json
from pathlib import Path

from xauusd.data_pipeline import aggregate, config, normalize, report, validate
from xauusd.data_pipeline.calendar import Calendar
from xauusd.data_pipeline.cli import Run
from xauusd.data_pipeline.ingest import RateLimiter, RawStore, partitions
from xauusd.data_pipeline.schema import utc
from xauusd.data_pipeline.storage import json_bytes

MANIFEST = Path("reports/PHASE_02B_PILOT_MANIFEST.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--raw-directory", type=Path, help="private ZIPs named as in the pilot manifest")
    parser.add_argument("--retrieve", action="store_true", help="use HistData public download form")
    parser.add_argument("--sample", help="sample label from pilot manifest, defaults to replaying all")
    parser.add_argument("--config", type=Path, default=config.DEFAULT)
    args = parser.parse_args()
    if bool(args.raw_directory) == args.retrieve:
        parser.error("choose --raw-directory or --retrieve")
    manifest = json.loads(MANIFEST.read_text())
    samples = [entry for entry in manifest["samples"] if not args.sample or entry["label"] == args.sample]
    if not samples:
        parser.error("unknown sample")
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
        normalize.normalize(run, inventory)
        validate.validate(run)
        aggregate.aggregate(run)
        quality = report.summarize(run)
        report.write_reports(run.base("reports"), quality)
        hashes = run.verify()
        if hashes != sample["verified_logical_hashes"]:
            raise SystemExit(f"{sample['label']}: logical hashes differ from evidence")
        print(json_bytes({"sample": sample["label"], "verified_logical_hashes": hashes,
                          "acceptance_verdict": quality["acceptance_verdict"]}).decode())


if __name__ == "__main__":
    main()
