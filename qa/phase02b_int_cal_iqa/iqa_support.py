"""Independent fixture builders and dual-engine replay for the INT-CAL IQA.

These helpers are written for the audit; they do not import or reuse the
candidate's test module. They drive the candidate only through its public
entry points: ``tools.phase02b_int.publication.publish`` to create a synthetic
quarantined INT publication, ``tools.phase02b_int_cal.adapter.prepare`` (and the
module CLI) for the handoff, ``xauusd.data.load_csv`` + ``xauusd.engine.Backtest``
for Python and ``web/js`` (through ``js_replay.mjs``) for JavaScript.

The candidate checkout is located through ``INTCAL_CANDIDATE_ROOT``.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(os.environ.get("INTCAL_CANDIDATE_ROOT", "")).resolve()
if not (ROOT / "tools" / "phase02b_int_cal" / "adapter.py").is_file():
    raise RuntimeError("set INTCAL_CANDIDATE_ROOT to a checkout of the INT-CAL candidate")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HERE = Path(__file__).resolve().parent
UTC = timezone.utc
M = timedelta(minutes=1)
CODE_COMMIT = "3cc61372ad2097982098efc49cc8e47183faa08c"
CAL_SOURCE = b"IQA synthetic calendar source; not a provider schedule.\n"
PROVIDER, FEED = "iqa-synthetic", "iqa/int-cal-feed"


def h(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def t(text: str) -> datetime:
    """'2024-01-09 07:00' -> aware UTC datetime."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=UTC)


def iso(at: datetime) -> str:
    return at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:00Z")


# ---------------------------------------------------------------- calendar
class Cal:
    """Calendar evidence document built field-by-field (no candidate helpers)."""

    def __init__(self, spans, *, key="UTC", transitions=(), available_at=None,
                 status="synthetic", provider=PROVIDER, feed=FEED, instrument="XAUUSD",
                 coverage=None, source=CAL_SOURCE, tzif_sha256=None, extra=None):
        self.source = source
        first, last = spans[0][0], spans[-1][1]
        tz_bytes = tzif_bytes(key) if tzif_sha256 is None else None
        self.doc = {
            "contract": "phase02b-int-cal/v1", "provider": provider, "feed": feed,
            "instrument": instrument, "version": "iqa-1", "status": status,
            "source": {"locator": "iqa:synthetic", "sha256": h(source),
                       "available_at": iso(available_at or first - timedelta(days=1))},
            "timezone": {"key": key, "tzif_sha256": tzif_sha256 or h(tz_bytes)},
            "coverage": {"start": iso((coverage or (first, last))[0]),
                         "end": iso((coverage or (first, last))[1])},
            "spans": [{"start": iso(a), "end": iso(b), "kind": k, "reason": r}
                      for a, b, k, r in spans],
            "transitions": [{"at": iso(a), "before_seconds": b, "after_seconds": c}
                            for a, b, c in transitions],
        }
        if extra:
            self.doc.update(extra)

    def payload(self) -> bytes:
        # Deliberately a different encoding from the candidate's json_bytes.
        return json.dumps(self.doc, indent=1).encode()


def tzif_bytes(key):
    from importlib.resources import files
    return files("tzdata.zoneinfo").joinpath(*key.split("/")).read_bytes()


def schedule(start, pattern):
    """pattern: list of (minutes, kind, reason) laid out contiguously from start."""
    spans, cursor = [], start
    for minutes, kind, reason in pattern:
        spans.append((cursor, cursor + minutes * M, kind, reason))
        cursor += minutes * M
    return spans


def open_minutes(spans, lo=None, hi=None):
    out = []
    for a, b, kind, _ in spans:
        if kind != "open":
            continue
        c = a
        while c < b:
            if (lo is None or c >= lo) and (hi is None or c < hi):
                out.append(c)
            c += M
    return out


# --------------------------------------------------------------- INT dataset
def fmt(x):
    return f"{x:.2f}"


def flat_prices(level=2000.0):
    return lambda at: (level, level + 0.5, level - 0.5, level)


def write_publication(tmp: Path, minutes, prices, start, as_of, *, synthetic=True,
                      provider=PROVIDER, feed=FEED, extra_rows=(), name="m1.src"):
    """Publish a synthetic INT M1 dataset via the baseline public API."""
    from tools.phase02b_int.adapters import Source
    from tools.phase02b_int.publication import publish
    lines = ["timestamp,open,high,low,close"]
    for at in minutes:
        o, hi, lo, c = prices(at)
        lines.append(f"{iso(at)},{fmt(o)},{fmt(hi)},{fmt(lo)},{fmt(c)}")
    lines.extend(extra_rows)
    raw = ("\n".join(lines) + "\n").encode()
    tmp.mkdir(parents=True, exist_ok=True)
    src = tmp / name
    src.write_bytes(raw)
    receipt = Source(provider, feed, "XAUUSD.iqa", "m1-csv", "m1", h(raw), precision=2,
                     tick_size="0.01", timestamp_evidence="IQA synthetic UTC clock",
                     timezone="UTC", stamp="open", synthetic=synthetic)
    return publish(tmp / "pub", [(src, receipt)], start, as_of, CODE_COMMIT)


def handoff(pub, cal: Cal, *, frame=15, mode="research", pin=None, source=None,
            dataset_version=None):
    from tools.phase02b_int_cal.adapter import prepare
    payload = cal.payload()
    return prepare(pub, expected_dataset_version=dataset_version or pub.name,
                   evidence=payload, source=cal.source if source is None else source,
                   expected_calendar_sha256=pin or h(payload), frame=frame, mode=mode)


def build(tmp, spans, prices=None, *, start=None, as_of=None, skip=(), add=(), cal=None,
          frame=15, cal_kwargs=None):
    """Publish data that follows `spans` (minus `skip`, plus `add`) and hand it off."""
    start = start or spans[0][0]
    as_of = as_of or spans[-1][1]
    mins = sorted((set(open_minutes(spans, start, as_of)) - set(skip)) | set(add))
    pub = write_publication(tmp, mins, prices or flat_prices(), start, as_of)
    cal = cal or Cal(spans, **(cal_kwargs or {}))
    return pub, cal, handoff(pub, cal, frame=frame)


def random_walk(seed, start, minutes, base=2000.0, vol=0.35):
    rng = random.Random(seed)
    level, out = base, {}
    for at in minutes:
        o = round(level, 2)
        c = round(o + rng.gauss(0, vol), 2)
        hi = round(max(o, c) + abs(rng.gauss(0, vol * 0.6)), 2)
        lo = round(min(o, c) - abs(rng.gauss(0, vol * 0.6)), 2)
        out[at] = (o, hi, lo, c)
        # occasional reopen gap after a closure is produced by the caller
        level = c
    return out


# ------------------------------------------------------------------ engines
def py_replay(csv_bytes: bytes, tmp: Path, *, signals=None, strategy=None, config=None):
    from xauusd.data import load_csv
    from xauusd.engine import Backtest, Config
    from xauusd.strategies import REGISTRY
    from xauusd.strategies.base import Strategy

    class Scripted(Strategy):
        name = "iqa_scripted"

        def generate(self, df):
            out = self.empty_signals(df)
            for index, side, sl, tp in signals:
                if index < len(df):
                    out.loc[df.index[index], ["side", "sl", "tp"]] = [side, sl, tp]
            return out

    path = tmp / f"replay-{h(csv_bytes)[:12]}.csv"
    path.write_bytes(csv_bytes)
    df = load_csv(path)
    strat = Scripted() if signals is not None else REGISTRY[strategy]()
    bt = Backtest(df, strat, Config(**(config or {}))).run()
    ms = lambda ts: int(ts.timestamp() * 1000)  # noqa: E731
    return {
        "timestamps": [ms(x) for x in df.index],
        "balance": [float(x) for x in bt.balance_curve],
        "equity": [float(x) for x in bt.equity_curve],
        "skipped_undersized": bt.skipped_undersized, "partial_blocked": bt.partial_blocked,
        "trades": [{
            "entry_time": ms(tr.entry_time), "exit_time": ms(tr.exit_time), "side": tr.side,
            "entry": tr.entry, "exit": tr.exit, "sl": tr.sl, "tp": tr.tp,
            "risk_dist": tr.risk_dist, "lot": tr.lot, "risk_usd": tr.risk_usd, "pnl": tr.pnl,
            "gross_pnl": tr.gross_pnl, "commission": tr.commission, "r": tr.r,
            "equity_after": tr.equity_after, "bars_held": tr.bars_held,
            "exit_reason": tr.exit_reason, "session": tr.session,
            "fills": [{"time": ms(f["time"]), "price": f["price"], "lot": f["lot"],
                       "reason": f["reason"], "gross_pnl": f["gross_pnl"],
                       "commission": f["commission"], "pnl": f["pnl"]} for f in tr.fills],
        } for tr in bt.trades],
    }


def camel(config):
    out = {}
    for k, v in (config or {}).items():
        if k == "news_blackout":  # JS engine takes {stamp: epoch ms, before, after}
            out["newsBlackout"] = [{"stamp": int(datetime.strptime(s, "%Y-%m-%d %H:%M")
                                                 .replace(tzinfo=UTC).timestamp() * 1000),
                                    "before": b, "after": a} for s, b, a in v]
            continue
        parts = k.split("_")
        out[parts[0] + "".join(p.title() for p in parts[1:])] = list(v) if isinstance(v, tuple) else v
    return out


def js_replay(csv_bytes: bytes, *, signals=None, strategy=None, config=None):
    request = {"root": str(ROOT), "csv": csv_bytes.decode("ascii"), "signals": signals,
               "strategy": strategy, "config": camel(config)}
    out = subprocess.run(["node", str(HERE / "js_replay.mjs")], input=json.dumps(request),
                         capture_output=True, text=True, check=False)
    if out.returncode:
        raise RuntimeError(out.stderr)
    return json.loads(out.stdout)


def compare(py, js, tol=0.0):
    """Return a list of differences (empty == identical within tol)."""
    diffs = []

    def walk(a, b, path):
        if isinstance(a, dict) and isinstance(b, dict):
            if set(a) != set(b):
                diffs.append(f"{path}: keys {sorted(set(a) ^ set(b))}")
            for k in set(a) & set(b):
                walk(a[k], b[k], f"{path}.{k}")
        elif isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                diffs.append(f"{path}: len {len(a)} vs {len(b)}")
            for i, (x, y) in enumerate(zip(a, b)):
                walk(x, y, f"{path}[{i}]")
        elif isinstance(a, (int, float)) and isinstance(b, (int, float)) \
                and not isinstance(a, bool) and not isinstance(b, bool):
            if math.isnan(a) and math.isnan(b):
                return
            if abs(a - b) > tol:
                diffs.append(f"{path}: {a!r} vs {b!r}")
        elif a != b:
            diffs.append(f"{path}: {a!r} vs {b!r}")

    walk(py, js, "$")
    return diffs


def both(csv_bytes, tmp, *, tol=0.0, **kw):
    py = py_replay(csv_bytes, tmp, **kw)
    js = js_replay(csv_bytes, **kw)
    diffs = compare(py, js, tol)
    assert not diffs, diffs[:20]
    return py


BASE_CFG = dict(initial_equity=10000.0, spread=0.0, commission_per_lot=0.0, partial_at_r=None,
                breakeven_at_r=None, trail_at_r=None, time_stop_bars=None,
                daily_loss_limit_r=None, weekly_loss_limit_r=None)


def ms(at: datetime) -> int:
    return int(at.timestamp() * 1000)


def Source_publish_raw(tmp: Path, raw: bytes, start, as_of, *, synthetic=True):
    """Publish exact raw M1 CSV bytes (used to inject duplicates / disorder)."""
    from tools.phase02b_int.adapters import Source
    from tools.phase02b_int.publication import publish
    tmp.mkdir(parents=True, exist_ok=True)
    src = tmp / "raw.src"
    src.write_bytes(raw)
    receipt = Source(PROVIDER, FEED, "XAUUSD.iqa", "m1-csv", "m1", h(raw), precision=2,
                     tick_size="0.01", timestamp_evidence="IQA synthetic UTC clock",
                     timezone="UTC", stamp="open", synthetic=synthetic)
    return publish(tmp / "pub", [(src, receipt)], start, as_of, CODE_COMMIT)
