"""Reproduce the integrated walk-forward registry on generated data only."""

from argparse import ArgumentParser
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
import json
import platform
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from ..config import EXPERIMENTS, TIMEFRAMES, load_config as load_strategy
from ..market import Quote
from ..synthetic import INITIAL_EQUITY, START, fixtures
from .inputs import NewsFixture, Scenario
from .manifest import Candidate, CandidateManifest, ExecutionConfig
from .protocol import digest, folds, formal_qualification, guard_fold, load_config
from .synthetic_checkpoint import checkpoint
from .registry import generated_stream
from .walk_forward import Input, run_fold


def scenario_inputs(anchor, timeframe, *, scenario="bullish_reclaim", resolution="tick", complete=True):
    # Whole weeks preserve session weekdays. The clock and prices are generated.
    shift = timedelta(weeks=(anchor - START) // timedelta(weeks=1) + 1)
    bars = [replace(bar, opens_at=bar.opens_at + shift, closes_at=bar.closes_at + shift,
                    available_at=bar.available_at + shift) for bar in fixtures(scenario, timeframe)]
    rows = [Input(event, observed) for observed, _, event in generated_stream(bars, resolution)]
    if complete:
        last = bars[-1]
        stamp = last.closes_at + timedelta(minutes=2)
        # A fresh post-gap quote closes any leftover position through normal execution.
        rows.append(Input(Quote(stamp, last.bid.close, last.ask.close), stamp))
    return rows


def _checkpoint_scope(config, manifest):
    root = Path(__file__).resolve().parents[3]
    # Bind resume to actual package bytes (not merely caller-supplied source SHA).
    files = sorted((root / "xauusd").rglob("*.py"))
    files.extend(root / "configs" / name for name in ("phase_03b.v1.json", "phase_03c.v2.json"))
    hashes = {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest() for p in files}
    packages = {}
    for name in ("numpy", "pandas", "tzdata"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    return {"label": "SYNTHETIC", "manifest_hash": manifest.manifest_hash,
            "package_tree": digest(hashes), "protocol": digest(config),
            "python": platform.python_version(), "platform": platform.platform(),
            "dependency_versions": packages}


def _boundaries(fold):
    return dict(train_start=fold.train_start.isoformat(),
                train_end_exclusive=(fold.test_start - fold.embargo).isoformat(),
                test_boundary=fold.test_start.isoformat(),
                test_start=(fold.test_start + fold.embargo).isoformat(),
                test_end_exclusive=fold.test_end.isoformat(),
                warmup_start=(fold.test_start + fold.embargo - fold.warmup).isoformat())


def _validate_checkpoint(record, fold, manifest):
    boundaries = _boundaries(fold)
    ids = [entry.candidate_id for entry in manifest.candidates]
    if (not isinstance(record, dict)
            or record.get("source") != "synthetic"
            or record.get("purpose") != "SYNTHETIC_SOFTWARE_CORRECTNESS"
            or record.get("historical_validation") != "BLOCKED"
            or record.get("qualification") != formal_qualification()
            or record.get("manifest_hash") != manifest.manifest_hash
            or record.get("boundaries") != boundaries
            or record.get("fold_id") != digest(boundaries)
            or record.get("training_attempt_count") != len(ids)
            or not isinstance(record.get("training"), list)
            or any(not isinstance(row, dict) for row in record["training"])
            or [row.get("candidate_id") for row in record["training"]] != ids
            or record.get("winner") not in (None, *ids)
            or ((record.get("winner") is None) != (record.get("test") is None))
            or (record.get("test") is not None and (
                not isinstance(record["test"], dict)
                or record["test"].get("candidate_id") != record["winner"]))
            or not isinstance(record.get("run_manifest"), dict)
            or record.get("run_manifest_hash") != digest(record["run_manifest"])
            or record["run_manifest"].get("candidate_manifest") != manifest.manifest_hash):
        raise ValueError("invalid synthetic fold checkpoint")


def registry(source_sha, *, checkpoint_dir=None):
    config = load_config()
    cfg = load_strategy(Path(__file__).resolve().parents[3] / "configs" / config["strategy_config"])
    execution = ExecutionConfig(INITIAL_EQUITY, **config["execution"])
    manifest = CandidateManifest.freeze(
        (Candidate.freeze(f"{strategy}-M{tf}", strategy, tf, cfg, execution, source_sha=source_sha)
         for strategy in EXPERIMENTS for tf in TIMEFRAMES), source_sha=source_sha,
    )
    records = []
    scope = _checkpoint_scope(config, manifest) if checkpoint_dir is not None else None
    for idx, fold in enumerate(folds(config), start=1):
        guard_fold(fold, "synthetic")

        def compute():
            test_start = fold.test_start + fold.embargo
            dataset = (Scenario(fold.train_start, resolution=execution.resolution),
                       Scenario(test_start + timedelta(weeks=1), resolution=execution.resolution))
            inputs = {tf: [row for recipe in dataset
                           for row in scenario_inputs(recipe.anchor, tf, scenario=recipe.name,
                                                      resolution=recipe.resolution, complete=recipe.complete)]
                      for tf in TIMEFRAMES}
            return run_fold(fold, inputs, source="synthetic", manifest=manifest,
                            dataset=dataset, news=NewsFixture.for_fold(fold))

        if scope is None:
            records.append(compute())
        else:
            identity = dict(scope, fold_id=digest(_boundaries(fold)))
            records.append(checkpoint(Path(checkpoint_dir) / f"fold-{idx:02}.json", identity,
                                      compute, lambda row: _validate_checkpoint(row, fold, manifest)))
    return dict(purpose="SYNTHETIC_SOFTWARE_CORRECTNESS", fixture_version="2.0.0",
                manifest=manifest.as_dict(), folds=records,
                training_attempt_count=sum(row["training_attempt_count"] for row in records),
                test_attempt_count=sum(row["test"] is not None for row in records),
                historical_validation="BLOCKED", qualification=formal_qualification(),
                profitability="NOT VERIFIED")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkpoint-dir", type=Path,
                        help="local single-writer directory for synthetic fold resume")
    args = parser.parse_args()
    args.output.write_text(json.dumps(registry(args.source_sha, checkpoint_dir=args.checkpoint_dir), indent=2, sort_keys=True,
                                      allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
