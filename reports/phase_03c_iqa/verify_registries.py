import collections
import hashlib
import json
import pathlib
import sys

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def canonical(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())

root = pathlib.Path.cwd()
expected_config = canonical(json.loads((root / "configs/phase_03c.v1.json").read_text()))
expected_strategy = canonical(json.loads((root / "configs/phase_03b.v1.json").read_text()))
identity_names = ("strategy", "timeframe", "resolution", "scenario", "dataset_hash")
original, revised = (json.loads(pathlib.Path(file).read_text()) for file in sys.argv[1:])
for report in (original, revised):
    assert (report["config_hash"], report["strategy_config_hash"]) == (expected_config, expected_strategy)
    assert report["historical_acceptance"] == "NO QUALIFIED STRATEGY"
    assert report["historical_validation"] == "BLOCKED" and report["profitability"] == "NOT VERIFIED"
    rows = report["experiments"]
    assert len(rows) == len({r["experiment_id"] for r in rows}) == 210
    assert collections.Counter(r["resolution"] for r in rows) == {"M1": 70, "tick": 70, "legacy": 70}
    by_stream = collections.defaultdict(set)
    for row in rows:
        key = {field: row[field] for field in identity_names}
        assert len(bytes.fromhex(key["dataset_hash"])) == 32
        assert row["experiment_id"] == canonical(dict(key, config=expected_config,
                                                        strategy_config=expected_strategy,
                                                        source=report["source_sha"]))
        by_stream[row["scenario"], row["timeframe"], row["resolution"]].add(row["dataset_hash"])
    assert len(by_stream) == 42 and all(len(hashes) == 1 for hashes in by_stream.values())

for old, new in zip(original["experiments"], revised["experiments"], strict=True):
    assert all(old[field] == new[field] for field in identity_names)
    assert old["experiment_id"] != new["experiment_id"]
    for field in ("events", "fallbacks", "ambiguous_fills", "reasons", "breakdown", "cost_stress"):
        assert old[field] == new[field], (field, old["experiment_id"])
    metrics = new["metrics"].copy()
    if new["resolution"] != "legacy":
        assert metrics.pop("drawdown_scope") == "DAILY_UTC"
        assert metrics.pop("observed_intraday_drawdown") >= 0
    assert metrics == old["metrics"], old["experiment_id"]
assert revised["cost_stress_method"] == "FIXED_FILL_SENSITIVITY"
print("Research config SHA-256:", expected_config)
print("Strategy config SHA-256:", expected_strategy)
for filename in sys.argv[1:]:
    print(filename, sha(pathlib.Path(filename).read_bytes()))
print("210/210 rows per registry; 42 dataset identities unchanged; all preexisting outcomes identical.")
