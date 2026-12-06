"""Focused mutation testing of Phase 05A realtime v2 deadline, clock and fail-closed checks.

Usage (from anywhere):

    python mutate.py --candidate <clean checkout of 16fe479> --suite <test_iqa_realtime_v2.py> \
        --python <venv python> --out <json> [--jobs 3]

Each mutant is a single exact textual substitution applied to a private copy of the candidate
tree. The candidate checkout itself is never modified. A mutant is KILLED when the independent
suite fails, SURVIVED when it passes. Each substitution must match exactly once or the run aborts.
"""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

E2 = "xauusd/realtime/execution_v2.py"
P = "xauusd/realtime/processor.py"
A2 = "xauusd/realtime/api_v2.py"
M = "xauusd/realtime/models.py"
Q = "xauusd/research/market.py"

MUTANTS = [
    ("M01 expiry check > instead of >=", E2,
     "if self.clock >= entry.expires_at:", "if self.clock > entry.expires_at:"),
    ("M02 entry clocks never checked", E2,
     "        now = self.clock\n        self._check_entry_clocks(result)\n",
     "        now = self.clock\n"),
    ("M03 publication delay limit inclusive->exclusive widened (+1s)", E2,
     "if delay > timedelta(seconds=self.contract.max_candle_publication_delay_seconds):",
     "if delay > timedelta(seconds=self.contract.max_candle_publication_delay_seconds + 1):"),
    ("M04 publication at deadline not rejected", E2,
     "elif now >= entry_deadline:", "elif now > entry_deadline:"),
    ("M05 entry deadline from publication not close", E2,
     "entry_deadline = bar.closes_at + timedelta(seconds=self.contract.entry_window_seconds)",
     "entry_deadline = self.clock + timedelta(seconds=self.contract.entry_window_seconds)"),
    ("M06 transport limit > -> >= (stricter)", E2,
     "if now - event.market_at > timedelta(seconds=self.contract.max_quote_transport_delay_seconds):",
     "if now - event.market_at >= timedelta(seconds=self.contract.max_quote_transport_delay_seconds):"),
    ("M07 transport limit removed", E2,
     "            self._fault(result, \"QUOTE_TRANSPORT_DELAY\")\n            return\n",
     "            pass\n"),
    ("M08 pre-publication market time accepted", E2,
     "and event.market_at >= entry.published_at):", "):"),
    ("M09 pre-publication journal order accepted", E2,
     "if (entry.reason is None and self.event_order > entry.publication_order",
     "if (entry.reason is None and self.event_order >= entry.publication_order"),
    ("M10 price drift check removed", E2,
     "            elif price != entry.reference_price:\n                reason = \"ENTRY_PRICE_DRIFT\"\n", ""),
    ("M11 out-of-order check removed", E2,
     "            elif not ordered:\n                reason = \"QUOTE_OUT_OF_ORDER\"\n", ""),
    ("M12 spread check removed", E2,
     "            elif spread_width(quote.bid, quote.ask) / entry.atr > self.strategy.max_spread_atr:\n"
     "                reason = \"SPREAD_ATR_LIMIT\"\n", ""),
    ("M13 fault does not invalidate entries", E2,
     "        self._invalidate_all(result, reason)\n        super()._fault(result, reason)",
     "        super()._fault(result, reason)"),
    ("M14 reconnect does not invalidate", E2,
     "if event.kind in (\"CONNECTING\", \"CONNECTED\", \"STOPPED\"):\n                self._invalidate_all",
     "if event.kind in (\"STOPPED\",):\n                self._invalidate_all"),
    ("M15 QUOTE_AFTER_SEAL removed", E2,
     "        if minute < cursor:\n            self._fault(result, \"QUOTE_AFTER_SEAL\")\n            return\n", ""),
    ("M16 missing watermark on quote removed", E2,
     "        if minute > cursor + MINUTE:\n            self._fault(result, \"MISSING_HEARTBEAT_WATERMARK\")\n"
     "            return\n", ""),
    ("M17 missing watermark on heartbeat removed", E2,
     "        if self.next_minute and target > cursor + MINUTE:\n"
     "            self._fault(result, \"MISSING_HEARTBEAT_WATERMARK\")\n            return\n", ""),
    ("M18 unverified stream not invalidating at quote", E2,
     "        if not self.instrument.stream_verified:\n            self._invalidate_all(result, \"UNVERIFIED_MARKET_STREAM\")\n",
     ""),
    ("M19 synthetic-only guard removed", E2,
     "        if not instrument.synthetic:\n            raise ValueError(\"execution v2 requires a synthetic source\")\n", ""),
    ("M20 contract validation removed", E2,
     "            raise ValueError(\"unsupported execution v2 contract\")", "            pass"),
    ("M21 arrival clock regression ignored", P,
     "        if self.clock is not None and event.received_at < self.clock:",
     "        if False:"),
    ("M22 heartbeat timeout inclusive", P,
     "return self.pulse <= now < self.pulse + timedelta(seconds=self.policy.heartbeat_timeout_seconds)",
     "return self.pulse <= now <= self.pulse + timedelta(seconds=self.policy.heartbeat_timeout_seconds) + timedelta(seconds=60)"),
    ("M23 gates ignore news", P,
     "        if news is not NewsStatus.CLEAR:\n            reasons.append(", "        if False:\n            reasons.append("),
    ("M24 API expiry > instead of >=", A2,
     "    if now >= row.expires_at:", "    if now > row.expires_at:"),
    ("M25 API observation-clock-behind removed", A2,
     "    if now < row.published_at or \"OBSERVATION_CLOCK_BEHIND\" in status[\"blocking_reasons\"]:",
     "    if False:"),
    ("M26 API expiry check removed", A2,
     "    if now >= row.expires_at:\n        return \"EXPIRED\"", "    if False:\n        return \"EXPIRED\""),
    ("M27 API generation check removed", A2,
     "    if row.generation != status[\"generation\"]:", "    if False:"),
    ("M28 API gate recheck removed", A2,
     "    if entry.gate_recheck_at is None or now >= entry.gate_recheck_at:", "    if False:"),
    ("M29 API health/lock check removed", A2,
     "    if not status[\"ok\"] or account[\"missing_data_lock\"] or not account[\"warmup_ready\"]:", "    if False:"),
    ("M30 market-after-receipt allowed", Q,
     "            if arrival < self.timestamp:", "            if False:"),
    ("M31 naive timestamps accepted", Q,
     "    if not isinstance(stamp, datetime) or stamp.tzinfo is None or stamp.utcoffset() is None:\n"
     "        raise ValueError(\"market timestamps must be timezone-aware\")\n    return stamp.astimezone(UTC)",
     "    if not isinstance(stamp, datetime):\n        raise ValueError(\"x\")\n"
     "    return stamp.replace(tzinfo=UTC) if stamp.tzinfo is None else stamp.astimezone(UTC)"),
]


def run(spec, candidate, suite, python):
    name, rel, old, new = spec
    work = Path(tempfile.mkdtemp(prefix="mut-"))
    tree = work / "c"
    shutil.copytree(candidate, tree, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules"))
    target = tree / rel
    text = target.read_text(encoding="utf-8")
    if text.count(old) != 1:
        shutil.rmtree(work)
        return {"mutant": name, "file": rel, "status": "INVALID", "matches": text.count(old)}
    target.write_text(text.replace(old, new), encoding="utf-8")
    env = {**os.environ, "PYTHONTZPATH": "", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    start = time.time()
    proc = subprocess.run([python, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "-W", "ignore",
                           str(suite)], cwd=tree, env=env, capture_output=True, text=True, timeout=1800)
    lines = [line for line in proc.stdout.splitlines() if line.startswith("FAILED") or line.startswith("ERROR")]
    tail = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else proc.stderr[-300:]
    shutil.rmtree(work)
    return {"mutant": name, "file": rel, "status": "KILLED" if proc.returncode != 0 else "SURVIVED",
            "first_failure": lines[0] if lines else None, "summary": tail, "seconds": round(time.time() - start, 1)}


def main():
    parser = ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    specs = [spec for spec in MUTANTS if not args.only or spec[0].split()[0] in args.only.split(",")]
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda spec: run(spec, args.candidate.resolve(), args.suite.resolve(), args.python),
                                specs))
    for row in results:
        print(f"{row['status']:9} {row['mutant']} :: {row.get('first_failure') or row.get('summary')}")
    killed = sum(row["status"] == "KILLED" for row in results)
    valid = sum(row["status"] != "INVALID" for row in results)
    args.out.write_text(json.dumps({"killed": killed, "valid": valid, "total": len(results),
                                    "results": results}, indent=2) + "\n")
    print(f"killed {killed}/{valid} valid mutants")


if __name__ == "__main__":
    main()
