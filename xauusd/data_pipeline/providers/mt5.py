import csv
from datetime import UTC, datetime, timedelta
from decimal import InvalidOperation

from ..calendar import local_to_utc
from ..schema import SIDES, price, utc

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def rows(path, kind, config):
    """Import an explicit broker snapshot with verified clock semantics."""
    timezone = config["timezone"]
    if not timezone or not config["timestamp_evidence"] or not config.get("feed_id"):
        raise ValueError("MT5 requires broker/server feed_id and evidence-backed clock semantics")
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError("empty MT5 CSV")
        for row in reader:
            try:
                if "time_msc" in row:
                    if timezone != "UTC":
                        raise ValueError("epoch input requires verified UTC semantics")
                    timestamp = EPOCH + timedelta(milliseconds=int(row["time_msc"]))
                else:
                    stamp = row["timestamp"]
                    timestamp = utc(stamp) if timezone == "UTC" else local_to_utc(
                        datetime.fromisoformat(stamp), timezone,
                    )
                if kind == "tick":
                    yield {"timestamp_utc": timestamp, "bid": price(row["bid"]),
                           "ask": price(row["ask"]), "bid_size": None, "ask_size": None}
                else:
                    yield {"timestamp_utc": timestamp,
                           **{f"bid_{side}": price(row[side]) for side in SIDES}}
            except (KeyError, ValueError, InvalidOperation, OverflowError) as error:
                yield {"error": str(error), "payload": row}
