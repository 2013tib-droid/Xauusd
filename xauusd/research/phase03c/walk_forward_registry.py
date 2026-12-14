"""Reproduce the integrated walk-forward registry on generated data only."""

from argparse import ArgumentParser
from dataclasses import replace
from datetime import timedelta
import json
from pathlib import Path

from ..config import EXPERIMENTS, TIMEFRAMES, load_config as load_strategy
from ..market import Quote
from ..synthetic import INITIAL_EQUITY, START, fixtures
from .inputs import NewsFixture, Scenario
from .manifest import Candidate, CandidateManifest, ExecutionConfig
from .protocol import folds, formal_qualification, load_config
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


def registry(source_sha):
    config = load_config()
    cfg = load_strategy(Path(__file__).resolve().parents[3] / "configs" / config["strategy_config"])
    execution = ExecutionConfig(INITIAL_EQUITY, **config["execution"])
    manifest = CandidateManifest.freeze(
        (Candidate.freeze(f"{strategy}-M{tf}", strategy, tf, cfg, execution, source_sha=source_sha)
         for strategy in EXPERIMENTS for tf in TIMEFRAMES), source_sha=source_sha,
    )
    records = []
    for fold in folds(config):
        test_start = fold.test_start + fold.embargo
        dataset = (Scenario(fold.train_start, resolution=execution.resolution),
                   Scenario(test_start + timedelta(weeks=1), resolution=execution.resolution))
        inputs = {tf: [row for recipe in dataset
                       for row in scenario_inputs(recipe.anchor, tf, scenario=recipe.name,
                                                  resolution=recipe.resolution, complete=recipe.complete)]
                  for tf in TIMEFRAMES}
        records.append(run_fold(fold, inputs, source="synthetic", manifest=manifest,
                                dataset=dataset, news=NewsFixture.for_fold(fold)))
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
    args = parser.parse_args()
    args.output.write_text(json.dumps(registry(args.source_sha), indent=2, sort_keys=True,
                                      allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
