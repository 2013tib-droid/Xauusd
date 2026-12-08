from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta
from itertools import product

from xauusd.research.config import EXPERIMENTS, TIMEFRAMES, load_config as load_strategy
from xauusd.research.synthetic import SCENARIOS, INITIAL_EQUITY
from xauusd.research.phase03c.inputs import NewsFixture
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.protocol import folds, load_config, partition
from xauusd.research.phase03c.walk_forward import _inputs, _train
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs

cfg = load_config()
fold = next(folds(cfg))
ex = ExecutionConfig(INITIAL_EQUITY, **cfg["execution"])
sha = "136a66fb5dce9039e60f55f74d87115590dfccd6"
strategy = load_strategy()
manifest = CandidateManifest.freeze([
    Candidate.freeze(f"{s}-M{t}", s, t, strategy, ex, source_sha=sha)
    for s in EXPERIMENTS for t in TIMEFRAMES
], source_sha=sha)
news = NewsFixture.for_fold(fold)


def compare(pair):
    a, b = pair
    output = []
    for complete in (True, False):
        inputs = {tf: _inputs(
            scenario_inputs(fold.train_start, tf, scenario=a)
            + scenario_inputs(fold.train_start + timedelta(weeks=8), tf, scenario=b, complete=complete),
            tf, fold) for tf in TIMEFRAMES}
        training = {tf: partition(fold, rows, source="synthetic")[0] for tf, rows in inputs.items()}
        outcomes, winner, _ = _train(manifest, training, fold, news)
        output.append((winner, max(item["closed_trade_count"] for item in outcomes),
                       sum(item["censored_open_trade_count"] for item in outcomes),
                       sum(item["score"] is not None and item["censored_open_trade_count"] for item in outcomes)))
    return a, b, output


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=2) as pool:
        for result in pool.map(compare, product(SCENARIOS, repeat=2)):
            print(result, flush=True)
