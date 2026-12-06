"""Independent Track B probe: F11 malformed-row handling beyond the single '[]' case.

Each structurally invalid M1 line is fed to adapter.ordered_m1. The CLI catches only
ValueError (CalendarError subclasses it), KeyError and OSError; anything else becomes
an uncaught traceback (still fail-closed: no output). Usage:
    python -I <this file> <int-cal-candidate-checkout>
"""
import json
import sys
from datetime import datetime, timedelta

sys.path.insert(0, sys.argv[1])
from tools.phase02b_int_cal.adapter import ordered_m1  # noqa: E402
from tools.phase02b_int_cal.calendar import CalendarError  # noqa: E402

START = datetime.fromisoformat("2024-01-05T08:00:00+00:00")
END = START + timedelta(minutes=5)
good = {"bar_start_utc": "2024-01-05T08:00:00Z", "bar_end_utc": "2024-01-05T08:01:00Z",
        "available_at_utc": "2024-01-05T08:01:00Z", "timeframe_minutes": 1,
        "observed_m1_count": 1, "expected_m1_count": 1, "grid_complete": True,
        "interval_closed": True, "bid_open": "2000.00", "bid_high": "2001.00",
        "bid_low": "1999.00", "bid_close": "2000.50"}
cases = {
    "list row []": b"[]",
    "string row": b'"x"',
    "number row": b"1",
    "null row": b"null",
    "missing key": json.dumps({k: v for k, v in good.items() if k != "bid_close"}).encode(),
    "bar_start_utc int": json.dumps({**good, "bar_start_utc": 1704441600}).encode(),
    "bar_start_utc null": json.dumps({**good, "bar_start_utc": None}).encode(),
    "bar_start_utc list": json.dumps({**good, "bar_start_utc": []}).encode(),
    "price as number": json.dumps({**good, "bid_open": 2000.0}).encode(),
    "price garbage": json.dumps({**good, "bid_open": "abc"}).encode(),
    "invalid json": b"{not json",
    "non-utf8": b"\xff\xfe",
    "valid row (control)": json.dumps(good).encode(),
}
caught = (ValueError, KeyError, OSError)
bad = 0
for name, line in cases.items():
    try:
        out = list(ordered_m1(line, START, END))
        verdict = f"accepted ({len(out)} row)"
        if name != "valid row (control)":
            verdict += "  <-- FINDING"
            bad += 1
    except CalendarError as exc:
        verdict = f"CalendarError {exc.code}"
    except caught as exc:
        verdict = f"{type(exc).__name__} (CLI-caught, unclassified)"
    except Exception as exc:  # noqa: BLE001
        verdict = f"{type(exc).__name__} (UNCAUGHT by CLI -> traceback, fail-closed)"
    print(f"{name:<22} {verdict}")
sys.exit(1 if bad else 0)
