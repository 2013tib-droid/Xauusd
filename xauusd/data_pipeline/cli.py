"""Provider-scoped historical data operations. Exit 0 success, 1 validation, 2 operational."""

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from . import aggregate, config, export, normalize, report, validate
from .calendar import Calendar
from .ingest import GOOD, RawStore, lock, partitions
from .schema import DAY, FRAMES, utc
from .storage import digest, json_bytes, logical_manifest_hash, pipeline_version, read_json, read_table, write_json

LAYOUTS = {
    ("dukascopy", "tick"): ("hourly", "daily"),
    ("histdata", "tick"): ("monthly",),
    ("histdata", "m1"): ("monthly", "yearly"),
    ("mt5", "tick"): ("monthly",),
    ("mt5", "m1"): ("monthly",),
}


class Run:
    def __init__(self, store, start, end, cfg, inventory):
        self.store, self.start, self.end, self.config = store, start, end, cfg
        self.inventory = inventory
        self.calendar = store.calendar
        self.latency = cfg["publication_latency_seconds"]
        # Stable identity is independent of download attempts and transport path.
        raw = [(e["partition"], e.get("sha256"), bool(e["status"] == "confirmed_market_closure"))
               for e in inventory]
        self.identity = {
            "provider": store.provider, "instrument": store.instrument, "kind": store.kind,
            "layout": store.layout, "start": start.isoformat(), "end": end.isoformat(),
            "raw_manifest_sha256": digest(raw), "schema_version": cfg["schema_version"],
            "pipeline_version": pipeline_version(), "configuration_sha256": digest(cfg),
            "calendar_version": cfg["calendar_version"],
        }
        self.version = f"{store.provider}-{store.instrument}-{digest(self.identity)}"

    def base(self, layer):
        return self.store.root / layer / self.store.provider / self.store.instrument / self.version

    def path(self, layer, day, filename, timeframe=None):
        base = self.base(layer)
        if timeframe:
            base /= f"timeframe={timeframe}"
        return base / f"year={day:%Y}/month={day:%m}" / filename

    def manifest_path(self, layer):
        return self.base("manifests") / f"{layer}.json"

    def save(self, layer, files, **details):
        manifest = {**self.identity, "dataset_version": self.version, "layer": layer,
                    "files": files, "logical_sha256": logical_manifest_hash(files), **details}
        if layer == "normalized":
            manifest["raw_inventory"] = self.inventory
        else:
            upstream = {"validated": "normalized", "processed": "validated"}[layer]
            manifest["upstream_logical_sha256"] = self.load(upstream)["logical_sha256"]
        write_json(self.manifest_path(layer), manifest)
        return manifest

    def load(self, layer):
        manifest = read_json(self.manifest_path(layer))
        if (manifest["layer"] != layer or manifest["dataset_version"] != self.version
                or any(manifest.get(key) != value for key, value in self.identity.items())
                or manifest["logical_sha256"] != logical_manifest_hash(manifest["files"])):
            raise ValueError(f"invalid dataset manifest: {layer}")
        upstream = {"validated": "normalized", "processed": "validated"}.get(layer)
        if upstream and manifest["upstream_logical_sha256"] != self.load(upstream)["logical_sha256"]:
            raise ValueError(f"upstream dataset manifest changed: {layer}")
        return manifest

    def verify(self):
        hashes = {}
        for layer in ("normalized", "validated", "processed"):
            manifest = self.load(layer)
            for entry in manifest["files"]:
                read_table(self.store.root, entry, deep=True)
            hashes[layer] = manifest["logical_sha256"]
        for frame in FRAMES:
            if (self.base("exports") / f"M{frame}.csv").exists():
                export.verify_export(self, frame)
        return hashes


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation", choices=("qualify", "ingest", "normalize", "validate",
                                         "aggregate", "export", "export-diagnostic",
                                         "preflight-export", "report", "verify"))
    p.add_argument("--provider", required=True, choices=("dukascopy", "histdata", "mt5"))
    p.add_argument("--instrument", default="XAUUSD", choices=("XAUUSD",))
    p.add_argument("--kind", default="tick", choices=("tick", "m1"))
    p.add_argument("--layout", choices=("hourly", "daily", "monthly", "yearly"))
    p.add_argument("--start", required=True, type=utc)
    p.add_argument("--end", required=True, type=utc, help="exclusive UTC cutoff, e.g. 2026-12-01T00:00:00Z")
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--config", type=Path, default=config.DEFAULT)
    p.add_argument("--timeframe", type=int, choices=FRAMES, default=15)
    p.add_argument("--maximum-workers", type=int, default=1)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--offline", action="store_true", help="replay or import local data without HTTP")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--input", type=Path, help="immutable import of an original provider partition")
    p.add_argument("--partition", help="partition key for --input")
    p.add_argument("--expected-sha256")
    p.add_argument("--reference-manifest", type=Path)
    return p


def emit(value):
    print(json_bytes(value).decode())


def execute(args):
    cfg = config.load(args.config)
    end, start = args.end, args.start
    if not start < end <= datetime.now(UTC) or not 1 <= args.maximum_workers <= 16:
        raise ValueError("invalid UTC coverage or worker limit")
    layouts = LAYOUTS.get((args.provider, args.kind), ())
    layout = args.layout or (layouts[0] if layouts else None)
    if layout not in layouts:
        raise ValueError("unsupported provider/input layout")
    feed = cfg["providers"]["mt5"].get("feed_id") if args.provider == "mt5" else None
    calendar = Calendar(args.provider, cfg["calendar"], instrument=args.instrument, feed_id=feed)
    store = RawStore(args.data_root.resolve(), args.provider, args.instrument, args.kind, cfg, calendar, layout)
    parts = list(partitions(args.provider, args.kind, start, end, layout))
    if args.expected_sha256 and (not args.input or len(args.expected_sha256) != 64
                                 or any(c not in "0123456789abcdef" for c in args.expected_sha256)):
        raise ValueError("--expected-sha256 requires --input and a lowercase SHA-256")
    if args.input or args.partition:
        if args.operation != "ingest" or not args.input or args.partition not in parts:
            raise ValueError("--input and matching --partition require ingest")
        parts = [args.partition]
    if args.dry_run:
        emit({"operation": args.operation, "provider": args.provider,
              "layout": layout, "partitions": parts, "partition_count": len(parts)})
        return 0
    if args.operation in {"ingest", "qualify"}:
        source = cfg["providers"][args.provider]
        offline = args.offline or bool(args.input)
        if not offline:
            if args.provider == "mt5" or (args.provider == "dukascopy"
                    and (layout != "hourly" or not source["hourly_http_authorized"])):
                raise ValueError("this provider path requires authorized local acquisition then offline import")
            if end - start > 31 * DAY and (
                args.operation == "qualify" or not source["full_ingestion_qualified"]
            ):
                raise ValueError("network range exceeds pilot limit or source is not qualified")
        results = store.ingest(parts, args.maximum_workers, offline=offline, resume=args.resume,
                               source=args.input, expected=args.expected_sha256)
        emit({"partitions": results, "failure_count": sum(r["status"] not in GOOD for r in results)})
        if any(r["status"] in {"http_failure", "provider_unavailable"} for r in results):
            return 2
        return int(any(r["status"] not in GOOD for r in results))
    inventory = list(store.inventory(parts))
    run = Run(store, start, end, cfg, inventory)
    with lock(run.manifest_path("run").with_suffix(".lock")):
        if args.operation == "normalize":
            result = normalize.normalize(run, inventory)
            emit(result)
            return int(bool(result["counts"].get("invalid")
                            or result["counts"].get("m1_rows_out_of_order_across_utc_days")
                            or not result["files"]))
        if args.operation == "validate":
            result = validate.validate(run)
            emit(result)
            return int(bool(result["counts"].get("quarantine") or not result["files"]))
        if args.operation == "aggregate":
            result = aggregate.aggregate(run)
            emit(result)
            return int(not result["files"])
        if args.operation == "verify":
            emit({"dataset_version": run.version, "verified_logical_hashes": run.verify()})
            return 0
        if args.operation == "preflight-export":
            emit(export.verify_export(run, args.timeframe))
            return 0
        reference = read_json(args.reference_manifest) if args.reference_manifest else None
        quality = report.summarize(run, reference)
        report.write_reports(run.base("reports"), quality)
        if args.operation in {"export", "export-diagnostic"}:
            operation = export.export if args.operation == "export" else export.export_diagnostic
            _, metadata = operation(run, args.timeframe, quality)
            emit(metadata)
            return 0
        emit(quality)
        return int(quality["acceptance_verdict"] != "ACCEPTED")


def main(argv=None):
    try:
        return execute(parser().parse_args(argv))
    except (ValueError, KeyError) as error:
        print(f"validation failure: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"operational failure: {error}", file=sys.stderr)
        return 2
