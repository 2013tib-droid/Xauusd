"""Download or import immutable local provider partitions with resumable state."""

import fcntl
import http.client
import lzma
import re
import shutil
import threading
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

from .providers import dukascopy, histdata
from .schema import DAY, HOUR, floor, intervals, utc
from .storage import atomic, read_json, sha256, write_json

GOOD = {"downloaded", "imported", "confirmed_market_closure"}
TRANSIENT = {408, 429, 500, 502, 503, 504}


@contextmanager
def lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


class RateLimiter:
    def __init__(self, rate):
        self.interval = 1 / rate
        self.next_call = 0
        self.lock = threading.Lock()

    def wait(self):
        with self.lock:
            time.sleep(max(0, self.next_call - time.monotonic()))
            self.next_call = time.monotonic() + self.interval


def partitions(provider, kind, start, end, layout="hourly"):
    if provider == "dukascopy":
        minutes, step = (60, HOUR) if layout == "hourly" else (1440, DAY)
        for stamp in intervals(floor(start, minutes), end, step):
            yield stamp.strftime("%Y-%m-%dT%H" if layout == "hourly" else "%Y-%m-%d")
        return
    # HistData names partitions in fixed EST, including dates that spill into UTC.
    shift = -5 * HOUR if provider == "histdata" else 0 * HOUR
    current = (start + shift).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    while current < end + shift:
        key = current.strftime("%Y-%m")
        yearly = provider == "histdata" and kind == "m1" and layout == "yearly"
        yield key[:4] if yearly else key
        if yearly:
            current = current.replace(year=current.year + 1, month=1)
        else:
            current = (current.replace(day=28) + 4 * DAY).replace(day=1)


def bounds(provider, partition):
    length = len(partition)
    fmt = {4: "%Y", 7: "%Y-%m", 10: "%Y-%m-%d", 13: "%Y-%m-%dT%H"}.get(length)
    if fmt is None:
        raise ValueError(f"invalid partition: {partition}")
    start = datetime.strptime(partition, fmt).replace(tzinfo=UTC)
    if start.strftime(fmt) != partition:
        raise ValueError(f"noncanonical partition: {partition}")
    if length == 4:
        end = start.replace(year=start.year + 1)
    elif length == 7:
        end = (start.replace(day=28) + 4 * DAY).replace(day=1)
    else:
        end = start + (HOUR if length == 13 else DAY)
    shift = 5 * HOUR if provider == "histdata" else 0 * HOUR
    return start + shift, end + shift


def retry_deadline(value):
    now = datetime.now(UTC)
    try:
        if value.isdecimal():
            return (now + timedelta(seconds=int(value))).isoformat()
        stamp = parsedate_to_datetime(value)
        if stamp.tzinfo is not None:
            return stamp.astimezone(UTC).isoformat()
    except (TypeError, ValueError, OverflowError):
        pass
    return (now + timedelta(minutes=1)).isoformat()


class RawStore:
    def __init__(self, root, provider, instrument, kind, config, calendar, layout):
        self.root = root
        self.provider = provider
        self.instrument = instrument
        self.kind = kind
        self.config = config
        self.calendar = calendar
        self.layout = layout
        self.base = Path(provider) / instrument
        feed = config["providers"]["mt5"].get("feed_id") if provider == "mt5" else None
        if calendar.identity != (provider, instrument, feed):
            raise ValueError("calendar identity does not match raw store feed")
        if provider == "mt5":
            if not isinstance(feed, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", feed):
                raise ValueError("MT5 requires a broker/server feed_id")
            self.base /= feed
        self.base = self.base / kind / layout

    def paths(self, partition):
        start, _ = bounds(self.provider, partition)
        group = self.base / start.strftime("%Y/%m")
        ext = {"dukascopy": "bi5", "histdata": "zip", "mt5": "csv"}[self.provider]
        return (self.root / "raw" / group / f"{partition}.{ext}",
                self.root / "manifests" / "raw" / group / f"{partition}.json")

    def verify(self, entry):
        path = self.root / entry["path"]
        if not path.is_file() or sha256(path) != entry["sha256"] or path.stat().st_size != entry["bytes"]:
            raise ValueError(f"missing or modified raw blob: {path}")
        return path

    def inspect(self, path, start, end, partition):
        if path.stat().st_size == 0:
            return False
        if self.provider == "dukascopy":
            return sum(1 for _ in dukascopy.binary(path, end - start)) > 0
        if self.provider == "histdata":
            with zipfile.ZipFile(path) as archive:
                candidates = [m for m in archive.infolist()
                              if m.filename.lower().endswith(".csv")]
                if len(candidates) != 1 or candidates[0].file_size > 2_000_000_000:
                    raise ValueError("invalid HistData ZIP members")
                file_kind = "T" if self.kind == "tick" else "M1"
                file_month = partition.replace("-", "")
                expected = f"DAT_ASCII_{self.instrument}_{file_kind}_{file_month}.csv"
                if candidates[0].filename.upper() != expected.upper():
                    raise ValueError("HistData CSV instrument, timeframe or partition mismatch")
                if archive.testzip() is not None:
                    raise ValueError("ZIP CRC failed")
                return candidates[0].file_size > 0
        return True

    def transfer(self, request, target, limiter):
        download = self.config["download"]
        limiter.wait()
        with urllib.request.urlopen(request, timeout=download["timeout_seconds"]) as response:
            declared = response.headers.get("Content-Length")
            total = 0
            with target.open("wb") as stream:
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > download["max_bytes"]:
                        raise ValueError("response exceeds configured size limit")
                    stream.write(chunk)
            if declared is not None and total != int(declared):
                raise http.client.IncompleteRead(b"", int(declared) - total)
            return response.status

    def run_one(self, part, limiter, *, offline=False, resume=False, source=None, expected=None):
        path, manifest_path = self.paths(part)
        start, end = bounds(self.provider, part)
        result = {"provider": self.provider, "instrument": self.instrument, "kind": self.kind,
                  "partition": part, "start": start.isoformat(), "end": end.isoformat(),
                  "path": path.relative_to(self.root).as_posix()}
        if self.provider == "histdata":
            result["url"] = histdata.SITE + "/get.php"
            result["listing_url"] = histdata.listing_url(self.instrument, part, self.kind)
        elif self.provider == "dukascopy" and self.layout == "hourly":
            result["url"] = dukascopy.hourly_url(self.instrument, start)
        with lock(manifest_path.with_suffix(".lock")):
            previous = read_json(manifest_path) if manifest_path.exists() else None
            if previous and previous["status"] in {"downloaded", "imported"}:
                self.verify(previous)
                if source and sha256(source) != previous["sha256"]:
                    raise ValueError(f"conflicting raw import: {part}")
                if expected and expected != previous["sha256"]:
                    raise ValueError(f"raw checksum differs from expected: {part}")
                return previous
            if source is None and offline and not path.exists():
                if previous and previous["status"] != "confirmed_market_closure":
                    return previous
                status = "confirmed_market_closure" if self.calendar.closed(start, end) else "unknown_missing_data"
                return {**result, "status": status}
            if previous and source is None and not path.exists() and previous["status"] not in GOOD:
                retry_at = previous.get("retry_not_before_utc")
                if not resume or (retry_at and utc(retry_at) > datetime.now(UTC)):
                    return previous
            if source is None and not path.exists() and self.calendar.closed(start, end):
                result["status"] = "confirmed_market_closure"
                write_json(manifest_path, result)
                return result
            attempts = self.config["download"]["attempts"]
            history = [] if previous is None else previous.get("attempt_log", [])
            for attempt in range(attempts):
                status, http_status = "corrupt_response", None
                try:
                    with atomic(path, immutable=True) as temp:
                        if source is not None or path.exists():
                            shutil.copyfile(source or path, temp)
                            status = "imported"
                        else:
                            request = result["url"]
                            if self.provider == "histdata":
                                limiter.wait()
                                with urllib.request.urlopen(
                                    result["listing_url"], timeout=self.config["download"]["timeout_seconds"]
                                ) as page:
                                    request = histdata.download_request(
                                        result["listing_url"], page.read(1_000_001).decode("utf-8"),
                                        self.instrument, self.kind, part,
                                    )
                            http_status = self.transfer(request, temp, limiter)
                            status = "downloaded"
                        checksum = sha256(temp)
                        size = temp.stat().st_size
                        if expected and checksum != expected:
                            raise ValueError("checksum differs from supplied SHA-256")
                        if not self.inspect(temp, start, end, part):
                            status = "empty_response"
                            raise ValueError("source body contains no records")
                    result.update(status=status, sha256=checksum, bytes=size, http_status=http_status,
                                  observed_at_utc=datetime.now(UTC).isoformat(), attempt_log=history)
                    write_json(manifest_path, result)
                    return result
                except urllib.error.HTTPError as error:
                    http_status = error.code
                    status = "provider_unavailable" if error.code >= 500 else "http_failure"
                    message = str(error)
                    retry_after = error.headers.get("Retry-After", "")
                    if error.code not in TRANSIENT or retry_after:
                        # Leave provider-directed retries to the next run.
                        if retry_after:
                            result["retry_not_before_utc"] = retry_deadline(retry_after)
                        history.append({"status": status, "http_status": http_status,
                                        "message": message, "retry_after": retry_after or None})
                        break
                except (urllib.error.URLError, http.client.HTTPException, TimeoutError) as error:
                    status, message = "provider_unavailable", str(error)
                except (OSError, ValueError, lzma.LZMAError, EOFError, zipfile.BadZipFile) as error:
                    status = "empty_response" if status == "empty_response" else "corrupt_response"
                    message = str(error)
                history.append({"status": status, "http_status": http_status, "message": message})
                if source is not None or offline or attempt + 1 == attempts:
                    break
                time.sleep(2 ** attempt)
            result.update(status=status, http_status=http_status,
                          observed_at_utc=datetime.now(UTC).isoformat(), attempt_log=history)
            write_json(manifest_path, result)
            return result

    def inventory(self, parts):
        for part in parts:
            _, path = self.paths(part)
            start, end = bounds(self.provider, part)
            relevant = {"partition": part, "start": start.isoformat(), "end": end.isoformat()}
            if path.exists():
                entry = read_json(path)
                if entry["status"] in {"downloaded", "imported"}:
                    self.verify(entry)
                if entry["status"] != "confirmed_market_closure" or self.calendar.closed(start, end):
                    yield entry
                    continue
            status = "confirmed_market_closure" if self.calendar.closed(start, end) else "unknown_missing_data"
            yield {**relevant, "status": status}

    def ingest(self, parts, workers, **kwargs):
        limiter = RateLimiter(self.config["download"]["requests_per_second"])
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(lambda part: self.run_one(part, limiter, **kwargs), parts))
