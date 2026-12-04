import csv
import io
import re
import urllib.parse
import urllib.request
import zipfile
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser

from ..schema import SIDES, price

SITE = "https://www.histdata.com"
LISTING = SITE + "/download-free-forex-historical-data/"
EST = timezone(-timedelta(hours=5))
STAMPS = {"m1": re.compile(r"\d{8} \d{6}"), "tick": re.compile(r"\d{8} \d{9}")}


class DownloadForm(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside = False
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.inside = attrs.get("id") == "file_down" and attrs.get("action") == "/get.php"
        if tag == "input" and self.inside and attrs.get("type") == "hidden":
            self.fields[attrs["name"]] = attrs["value"]

    def handle_endtag(self, tag):
        if tag == "form":
            self.inside = False


def listing_url(instrument, period, kind):
    label = "tick-data-quotes" if kind == "tick" else "1-minute-bar-quotes"
    return f"{LISTING}?/ascii/{label}/{instrument.lower()}/{period.replace('-', '/')}"


def download_request(url, html, instrument, kind, period):
    form = DownloadForm()
    form.feed(html)
    expected = {"platform": "ASCII", "timeframe": {"tick": "T", "m1": "M1"}[kind],
                "fxpair": instrument}
    expected_period = period.replace("-", "")
    # The site currently zero-pads datemonth, alongside a separate date field.
    if (not form.fields.get("tk") or any(form.fields.get(k) != v for k, v in expected.items())
            or form.fields.get("datemonth") != expected_period):
        raise ValueError(f"HistData form missing or instrument/partition mismatch: {url}")
    return urllib.request.Request(
        SITE + "/get.php", data=urllib.parse.urlencode(form.fields).encode(),
        headers={"Referer": url},
    )


def rows(path, kind, window=None):
    pattern = STAMPS[kind]
    with zipfile.ZipFile(path) as archive:
        members = [m for m in archive.infolist() if m.filename.lower().endswith(".csv")]
        if len(members) != 1 or members[0].file_size > 2_000_000_000:
            raise ValueError("expected one bounded HistData CSV member")
        with archive.open(members[0]) as member:
            reader = csv.reader(io.TextIOWrapper(member, encoding="ascii"),
                                delimiter="," if kind == "tick" else ";", strict=True)
            for values in reader:
                try:
                    stamp, *payload = values
                    if not pattern.fullmatch(stamp):
                        raise ValueError("invalid HistData timestamp")
                    timestamp = datetime(
                        int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8]),
                        int(stamp[9:11]), int(stamp[11:13]), int(stamp[13:15]),
                        int(stamp[15:]) * 1000 if kind == "tick" else 0, tzinfo=EST,
                    ).astimezone(UTC)
                    if window is not None and not window[0] <= timestamp < window[1]:
                        yield {"timestamp_utc": timestamp}
                        continue
                    if len(payload) != (3 if kind == "tick" else 5):
                        raise ValueError("unexpected HistData column count")
                    volume = Decimal(payload[-1])
                    if not volume.is_finite() or volume != 0:
                        raise ValueError("invalid or undocumented HistData volume placeholder")
                    if kind == "tick":
                        yield {"timestamp_utc": timestamp, "bid": price(payload[0]),
                               "ask": price(payload[1]), "bid_size": None, "ask_size": None}
                    else:
                        yield {"timestamp_utc": timestamp,
                               **{f"bid_{side}": price(v) for side, v in zip(SIDES, payload)}}
                except (ValueError, InvalidOperation) as error:
                    yield {"error": str(error), "payload": values}
