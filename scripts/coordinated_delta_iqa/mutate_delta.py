"""Focused mutation testing of the coordinated-remediation delta (research stops/selection, v2 writer).

    python mutate_delta.py --candidate <clean checkout of 98950e3> --python <venv python> \
        --group research|realtime --out <json> [--jobs 3]

Each mutant is one exact textual substitution (must match exactly once) applied to a private copy
of the candidate tree. KILLED = suite fails. Both the implementer's focused tests and the
independent delta QA tests are run against every mutant.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
RP, EX, WF, IN, MF, PR = ("xauusd/research/replay.py", "xauusd/research/phase03c/execution.py",
                          "xauusd/research/phase03c/walk_forward.py", "xauusd/research/phase03c/inputs.py",
                          "xauusd/research/phase03c/manifest.py", "xauusd/research/phase03c/protocol.py")
TV, PB, ST, AP = ("xauusd/realtime/timing_v2.py", "xauusd/realtime/publication_v2.py",
                  "xauusd/realtime/storage.py", "xauusd/realtime/api_v2.py")

RESEARCH = [
    ("S01 03B gap fill at SL instead of executable open", RP,
     "base = opening if side * (opening - plan.sl) < 0 else plan.sl", "base = plan.sl"),
    ("S02 03B suppresses stops without a verified opening quote", RP,
     "if side * (adverse - plan.sl) <= 0:", "if timely and side * (adverse - plan.sl) <= 0:"),
    ("S03 03B target credited on unverified (late) bar", RP,
     "            if not timely or position.covered_until != bar.opens_at:\n                continue\n", ""),
    ("S04 03C M1 gap fill at SL", EX,
     "stop_model = series.open if p.side * (series.open - p.plan.sl) < 0 else p.plan.sl",
     "stop_model = p.plan.sl"),
    ("S05 03C M1 target credited on late bar", EX,
     "        if not timely and not stop:\n            self._record(\"MINUTE_IGNORED\", reason=\"M1_COVERAGE_UNVERIFIED\", resolution=\"M1\")\n            return\n",
     ""),
    ("S06 03C M1 suppresses stops without a verified opening quote", EX,
     "        if not timely and not stop:", "        if not timely:"),
    ("S07 floor 30 -> 31 (>= becomes >)", WF,
     "\"INSUFFICIENT_CLOSED_TRADES\" if row[\"closed_trade_count\"] < minimum else",
     "\"INSUFFICIENT_CLOSED_TRADES\" if row[\"closed_trade_count\"] <= minimum else"),
    ("S08 floor removed", WF,
     "\"INSUFFICIENT_CLOSED_TRADES\" if row[\"closed_trade_count\"] < minimum else",
     "\"INSUFFICIENT_CLOSED_TRADES\" if row[\"closed_trade_count\"] < 1 else"),
    ("S09 fold-8 discard widened to any pre-cut candle", WF,
     "and event.opens_at < HOLDOUT_START == event.closes_at == row.available_at",
     "and event.opens_at < HOLDOUT_START"),
    ("S10 synthetic content check removed", WF,
     "        if inputs[tf] != expected:\n", "        if False:\n"),
    ("S11 news fixture identity not enforced", WF,
     "if type(news) is not NewsFixture or news != NewsFixture.for_fold(fold):",
     "if type(news) is not NewsFixture:"),
    ("S12 news known before publication (lookahead)", IN,
     "published <= now and start <= now < end", "start <= now < end"),
    ("S13 frozen family check removed", MF,
     "                raise ValueError(\"candidate outside frozen family\")", "                pass"),
    ("S14 tie-break descending ID", PR,
     "min(valid, key=lambda item: (-item[1], item[0]))[0]",
     "max(valid, key=lambda item: (item[1], item[0]))[0]"),
    ("S15 open position voids training score (03BC-02 regression)", WF,
     "        score = trade_metrics(account.trades)[\"expectancy_usd\"]",
     "        score = None if account.position is not None else trade_metrics(account.trades)[\"expectancy_usd\"]"),
    ("S16 bootstrap seed not consumed", WF,
     "seed=policy[\"seed\"]) if enough", "seed=1) if enough"),
    ("S17 duplicate identity check removed", WF,
     "        raise ValueError(\"duplicate event identity\")", "        pass"),
    ("S18 holdout gate on rows removed", WF,
     "            qualification_gate(\"synthetic\", holdout=True)", "            pass"),
    ("S19 03B stop coverage stalls", RP,
     "            position.stop_covered_until = bar.closes_at", "            pass"),
    ("S20 03C M1 stop coverage stalls", EX,
     "            p.stop_covered_until = bar.closes_at", "            pass"),
    ("S21 03B stop evidence stops at scheduled closures", RP,
     "not self.calendar.contiguous(position.stop_covered_until, bar.opens_at)",
     "position.stop_covered_until != bar.opens_at"),
    ("S22 03C M1 stop evidence stops at scheduled closures", EX,
     "not self.calendar.contiguous(p.stop_covered_until, bar.opens_at)",
     "p.stop_covered_until != bar.opens_at"),
]

REALTIME = [
    ("R01 expiry equality not expired", TV,
     "+ self.sync.uncertainty >= self.expires_at:", "+ self.sync.uncertainty > self.expires_at:"),
    ("R02 wall estimate ignored (monotonic only)", TV,
     "if max(estimated, utc(now.wall) - self.sync.offset)", "if max(estimated, estimated)"),
    ("R03 monotonic estimate ignored (wall only)", TV,
     "if max(estimated, utc(now.wall) - self.sync.offset)", "if max(utc(now.wall) - self.sync.offset, utc(now.wall) - self.sync.offset)"),
    ("R04 trusted flag ignored", TV, "if (self.failed or self.sync.trusted is not True", "if (self.failed"),
    ("R05 monotonic regression ignored", TV, "or now.monotonic_ns < self.last.monotonic_ns or elapsed", "or elapsed"),
    ("R06 sync max_age ignored", TV, "or elapsed >= self.max_age", ""),
    ("R07 wall/monotonic disagreement ignored", TV,
     "                or abs(plausible_adjustment) + self.sync.uncertainty > self.max_error):",
     "                ):"),
    ("R08 uncertainty not applied to expiry", TV,
     "- self.sync.offset) + self.sync.uncertainty >= self.expires_at", "- self.sync.offset) >= self.expires_at"),
    ("R09 processing-finish check skipped", PB, "                fence.check(finished)\n", ""),
    ("R10 post-commit check skipped", PB, "                committed = fence.check()", "                committed = fence.last"),
    ("R11 prior release not withdrawn at append", PB,
     "        self.connection.execute(\"DELETE FROM v2_release\")\n        if self.timing:\n            self.sync",
     "        if self.timing:\n            self.sync"),
    ("R12 restart does not withdraw release", PB,
     "            self.connection.execute(\"DELETE FROM v2_release\")\n\n    def verify_watermark", "\n    def verify_watermark"),
    ("R13 receipt not bound to checkpoint", PB,
     "    if (row[0], row[1]) != (current[0], encode(current)):", "    if False:"),
    ("R14 receipt session not checked", PB, "or timing is None or row[2] != timing.session:", "or timing is None:"),
    ("R15 read-time clock recheck skipped", PB,
     "        timing.deadline(current_sync, expiry).check(current)\n        fence.check(current)\n", ""),
    ("R16 API ignores receipt", AP, "if released(connection, row.signal_id, cutoff, writer_timing):", "if True:"),
    ("R17 API skips committed-transition binding", AP,
     "                    verify_committed_entry(connection, row, saved[\"market\"][\"entries\"][row.signal_id],\n                                           saved[\"event_id\"])\n", ""),
    ("R18 release not fenced on staged checkpoint", ST,
     "                if checkpoint(self.connection) != self.publication.staged:", "                if False:"),
    ("R19 writer epoch not verified", PB,
     "        if self.connection.execute(\"SELECT epoch FROM v2_writer\").fetchone() != (self.epoch,):",
     "        if False:"),
    ("R20 virtual/observed mode switch allowed", PB, "        elif row != (mode,):", "        elif False:"),
    ("R21 previously released entries never renewed nor pruned", PB,
     "or (entry.publication_order != offset and entry.signal_id not in self.previous)):",
     "):"),
]


def run(cmd, cwd, env):
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=1800)
    return p.returncode, (p.stdout + p.stderr)[-400:]


def suites(group, tree, py, dense=False):
    if group == "research":
        return {
            "implementer": ([py, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
                             "tests/test_phase_03bc_completion.py", "tests/test_phase_03bc_stop_remediation.py",
                             "tests/test_phase_03c_walk_forward.py"], tree, {}),
            "independent": ([py, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", str(HERE / "research"),
                             str(HERE.parent / "consolidated_release_iqa/test_dqa_r01_consecutive.py"),
                             str(HERE.parent / "consolidated_release_iqa/test_stop_coverage.py"),
                             str(HERE.parent / "dqa_r01_acceptance")]
                            + (["--dense"] if dense else []),
                            str(HERE / "research"), {"IQA_CANDIDATE_ROOT": tree}),
        }
    return {
        "implementer": ([py, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
                         "tests/realtime/test_phase_05a_writer_integration.py",
                         "tests/realtime/test_collector_v2_handoff.py",
                         "tests/independent/phase05a_v2/test_checkpoint_delta.py"], tree, {}),
        "independent": ([py, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
                         str(HERE / "test_dqa_realtime_writer.py")], tree, {}),
    }


def one(args, mutant):
    name, path, old, new = mutant
    with tempfile.TemporaryDirectory() as tmp:
        tree = os.path.join(tmp, "c")
        shutil.copytree(args.candidate, tree, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))
        f = Path(tree, path)
        text = f.read_text()
        if text.count(old) != 1:
            return dict(name=name, error=f"pattern matched {text.count(old)} times")
        f.write_text(text.replace(old, new))
        out = dict(name=name, file=path)
        for label, (cmd, cwd, extra) in suites(args.group, tree, args.python, args.dense).items():
            if label == "implementer" and args.independent_only:
                continue
            if label == "independent" and args.match:
                cmd += ["-k", args.match]
            env = dict(os.environ, PYTHONTZPATH="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1", **extra)
            t = time.time()
            code, tail = run(cmd, cwd, env)
            result = "SURVIVED" if code == 0 else "ERROR"
            if code == 1 and re.search(r"\b[1-9]\d* failed\b", tail):
                result = "KILLED"
            out[label] = result
            out[label + "_secs"] = round(time.time() - t, 1)
            out[label + "_tail"] = tail.strip().splitlines()[-1] if tail.strip() else ""
        return out


def main():
    ap = ArgumentParser()
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--python", required=True)
    ap.add_argument("--group", choices=("research", "realtime"), required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--dense", action="store_true", help="research only: include the dense walk-forward tests")
    ap.add_argument("--only", default="", help="comma-separated mutant id prefixes, e.g. S04,S05")
    ap.add_argument("--independent-only", action="store_true")
    ap.add_argument("--match", default="", help="pytest -k filter for the independent suite")
    args = ap.parse_args()
    mutants = RESEARCH if args.group == "research" else REALTIME
    if args.only:
        wanted = tuple(x.strip() + " " for x in args.only.split(","))
        mutants = [m for m in mutants if m[0].startswith(wanted)]
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda m: one(args, m), mutants))
    summary = {k: sum(r.get(k) == "KILLED" for r in results) for k in ("implementer", "independent")}
    summary["either"] = sum("KILLED" in (r.get("implementer"), r.get("independent")) for r in results)
    summary["total"] = len(results)
    Path(args.out).write_text(json.dumps(dict(summary=summary, results=results), indent=2) + "\n")
    print(json.dumps(summary))
    if summary["independent"] != summary["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
