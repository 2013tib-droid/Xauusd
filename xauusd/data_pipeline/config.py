from importlib import resources
from importlib.metadata import version
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

DEFAULT = Path("configs/historical_data.yaml")


def load(path):
    config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if config["schema_version"] != 1:
        raise ValueError("unsupported schema version")
    if version("tzdata") != config["timezone_database"]:
        raise ValueError("installed tzdata differs from configured version")
    if config["publication_latency_seconds"] < 0:
        raise ValueError("publication latency must be nonnegative")
    if not 0 <= config["max_missing_ratio"] <= 1 or config["investigate_gap_minutes"] < 1:
        raise ValueError("invalid coverage thresholds")
    download = config["download"]
    if not 1 <= download["attempts"] <= 8 or any(
        download[field] <= 0 for field in ("requests_per_second", "timeout_seconds", "max_bytes")
    ):
        raise ValueError("invalid download limits")
    if any(value <= 0 for value in config["diagnostics"].values()):
        raise ValueError("diagnostic thresholds must be positive")
    return config


def pinned_zone(key):
    with resources.files("tzdata.zoneinfo").joinpath(*key.split("/")).open("rb") as stream:
        return ZoneInfo.from_file(stream, key=key)
