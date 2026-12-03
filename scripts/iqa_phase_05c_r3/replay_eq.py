import sys, sqlite3, pathlib
from contextlib import closing
sys.path.insert(0, sys.argv[1])
from xauusd.realtime.market_data import tick_journal as storage
T = ["state", "clock_trust", "coverage_intervals", "ticks", "candles", "quality", "corrections", "coverage_reads"]
for src in sys.argv[2:]:
    src = pathlib.Path(src); out = src.with_name("replay.db")
    if out.exists(): out.unlink()
    storage.replay_ticks(src, out)
    with closing(sqlite3.connect(src)) as a, closing(sqlite3.connect(out)) as b:
        diffs = [t for t in T if sorted(a.execute(f"SELECT * FROM {t}").fetchall()) != sorted(b.execute(f"SELECT * FROM {t}").fetchall())]
    print(src.parent.name, "diff tables:", diffs)
