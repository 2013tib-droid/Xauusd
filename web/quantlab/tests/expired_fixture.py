"""Build an isolated directional mock journal for real-clock expiry checks."""

from argparse import ArgumentParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "realtime"))

from test_phase_05a_latency_v2 import BUY, SOURCE, entry_quote, make_v2, warm_input
from xauusd.realtime.adapters import event_for
from xauusd.realtime.adapters_v2 import replay_synthetic
from xauusd.realtime.storage import Journal


def seed(path):
    if path.exists():
        raise FileExistsError(path)
    prefix, boundary = warm_input(BUY)
    at = boundary.timestamp
    with Journal(path, make_v2()) as journal:
        replay_synthetic(journal, (*prefix, event_for(SOURCE, "HEARTBEAT", at)))
        journal.append(entry_quote(BUY, at))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    args = parser.parse_args()
    seed(args.journal)
