"""Run with the engineering baseline at the front of PYTHONPATH."""

from xauusd.research.config import load_config as load_strategy
from xauusd.research.phase03c.execution import Replay
from xauusd.research.phase03c.protocol import Observation, folds, load_config, run_fold


def main():
    fold = next(folds(load_config()))
    start = fold.test_start + fold.embargo
    rows = [Observation(fold.train_start, fold.train_start), Observation(start, start)]
    shared = Replay(load_strategy(), 5, "S01", initial_equity=10_000)

    def train(_):
        shared.balance -= 100
        return {"external": 1}

    def test(candidate_id, _):
        assert candidate_id == "external"
        return shared.equity()

    results = [run_fold(fold, rows, source="synthetic", train_score=train, test_score=test)
               for _ in range(2)]
    assert [result["winner"] for result in results] == ["external", "external"]
    assert [result["score"] for result in results] == [9900, 9800]
    for result in results:
        print(result)


if __name__ == "__main__":
    main()
