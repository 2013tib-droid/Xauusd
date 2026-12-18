"""Offline microbenchmark. All files are generated inside a temporary directory."""
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import process_time_ns
import tracemalloc

from .drive import cache_bytes
from .offline_stage import stage_gzip
from .storage import digest


def baseline(root):
    entries = list(root.iterdir())
    if any(p.is_symlink() or not p.is_file() for p in entries):
        raise ValueError
    return sum(p.stat().st_size for p in entries)


def main():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        cache = root / "cache"
        cache.mkdir()
        for i in range(4096):
            (cache / str(i)).write_bytes(b"x")
        for scan in (baseline, cache_bytes):
            samples = []
            for _ in range(7):
                start = process_time_ns()
                size = scan(cache)
                samples.append(process_time_ns() - start)
                assert size == 4096
            tracemalloc.start()
            scan(cache)
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            print(scan.__name__, median(samples), "CPU ns,", peak, "peak Python bytes")
        source, target = root / "synthetic.csv", root / "derived.gz"
        with source.open("w", encoding="ascii", newline="") as stream:
            for i in range(100000):
                stream.write(f"{i},1930.{i % 100:02},1931.09\n")
        expected = digest(source)
        start = process_time_ns()
        stage_gzip(source, target, expected)
        print(source.stat().st_size, target.stat().st_size, "bytes,", process_time_ns() - start, "CPU ns")


if __name__ == "__main__":
    main()
