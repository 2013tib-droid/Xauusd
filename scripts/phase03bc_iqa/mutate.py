"""Focused mutation testing for the 03B/03C independent QA.

Each mutant plants one material defect in an exported copy of the audited pin
and runs (a) this independent suite and (b) the implementer's 03B/03C suites.
The candidate checkout itself is never modified.

    python3 scripts/phase03bc_iqa/mutate.py --repo . --sha d8bccd57... --out results.json
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

R = "xauusd/research/"
C = R + "phase03c/"
MUTANTS = [
    # id, file, old, new, defect class
    ("M01", R + "features.py",
     "        if len(self.channel) == cfg.donchian_period:\n            values.update(donchian_high=max(b.high for b in self.channel),\n"
     "                          donchian_low=min(b.low for b in self.channel))\n        self.channel.append(bar.bid)",
     "        self.channel.append(bar.bid)\n        if len(self.channel) == cfg.donchian_period:\n"
     "            values.update(donchian_high=max(b.high for b in self.channel),\n"
     "                          donchian_low=min(b.low for b in self.channel))", "lookahead: Donchian includes current bar"),
    ("M02", R + "features.py", "        if len(self.hour) == 60 // self.timeframe:", "        if len(self.hour) >= 1:",
     "H1 built from a partial hour"),
    ("M03", R + "features.py", 'values[f"prev_{key}"] = self.previous.get(key)', 'values[f"prev_{key}"] = values.get(key)',
     "previous-bar context replaced by current bar"),
    ("M04", R + "features.py", "        if bar.available_at - bar.closes_at > timedelta(seconds=self.cfg.max_candle_delay_seconds):",
     "        if False:", "stale candle accepted"),
    ("M05", R + "signals.py", "            if bar.available_at != bar.closes_at:", "            if False:",
     "entry on a delayed close"),
    ("M06", R + "replay.py",
     '            if side * (adverse - plan.sl) <= 0:\n                self._exit(position, plan.sl - side * self.cfg.slippage, "STOP", bar.available_at)\n'
     '            elif side * (favorable - plan.tp) >= 0:\n                self._exit(position, plan.tp, "TARGET", bar.available_at)',
     '            if side * (favorable - plan.tp) >= 0:\n                self._exit(position, plan.tp, "TARGET", bar.available_at)\n'
     '            elif side * (adverse - plan.sl) <= 0:\n                self._exit(position, plan.sl - side * self.cfg.slippage, "STOP", bar.available_at)',
     "optimistic TP-before-SL on ambiguous bar"),
    ("M07", R + "risk.py", "lot = min(budget / loss_per_lot, Fraction(str(cfg.max_lot))) // step * step",
     "lot = -(-min(budget / loss_per_lot, Fraction(str(cfg.max_lot))) // step) * step", "lot rounded up over budget"),
    ("M08", R + "risk.py", "loss_per_lot = ((Fraction(str(distance)) + Fraction(str(cfg.slippage))) * int(CONTRACT_SIZE)",
     "loss_per_lot = ((Fraction(str(distance))) * int(CONTRACT_SIZE)", "slippage omitted from sizing"),
    ("M09", R + "risk.py", "        if status is not NewsStatus.CLEAR:", "        if status is NewsStatus.BLOCKED:",
     "news gate fails open on UNKNOWN"),
    ("M10", R + "config.py", " or self.ema_fast >= self.ema_slow:", ":", "config accepts fast >= slow EMA"),
    ("M11", C + "protocol.py", "if fold.train_start <= start <= end < fold.test_start - fold.embargo:",
     "if fold.train_start <= start <= end < fold.test_start:", "training embargo removed"),
    ("M12", C + "walk_forward.py", "and start - fold.warmup <= row.available_at < start]",
     "and start - fold.warmup <= row.available_at < fold.test_end]", "test-period candles leak into warmup"),
    ("M13", C + "walk_forward.py", "{tf: parts[0] for tf, parts in partitions.items()}", "{tf: inputs[tf] for tf in inputs}",
     "training sees full input (test leakage)"),
    ("M14", C + "protocol.py", "key=lambda item: (-item[1], item[0])", "key=lambda item: (-item[1], [-ord(c) for c in item[0]])",
     "tie-break reversed"),
    ("M15", C + "protocol.py", '    if type(source) is not str or source != "synthetic":', '    if source == "historical":',
     "quarantine label check weakened"),
    ("M16", C + "walk_forward.py", "        if max(row.available_at, end) >= HOLDOUT_START:", "        if False:",
     "holdout rows admitted"),
    ("M17", C + "manifest.py", "                or digest(strategy) != self.strategy_config_hash\n", "",
     "candidate config hash not verified"),
    ("M18", C + "manifest.py", "        if len(set(ids)) != len(ids):", "        if False:", "duplicate candidate IDs admitted"),
    ("M19", C + "metrics.py", "sharpe = mean(returns) * sqrt(periods_per_year)", "sharpe = mean(returns) * sqrt(252)",
     "Sharpe annualization hard-coded"),
    ("M20", C + "statistics.py", "    rng = Random(seed)", "    rng = Random()", "bootstrap ignores seed"),
    ("M21", C + "portfolio.py", "equity <= baseline * (1 - limit)", "equity < baseline * (1 - limit)",
     "loss lockout boundary off by one"),
    ("M22", C + "execution.py", 'self._exit(p.plan.sl if stop else p.plan.tp, "STOP" if stop else "TARGET",',
     'self._exit(p.plan.tp if target else p.plan.sl, "TARGET" if target else "STOP",', "M1 ambiguity resolved to target"),
    ("M23", C + "execution.py", "        if self.pending and key[0] >= self._expiry():", "        if self.pending and key[0] > self._expiry():",
     "entry wait boundary inclusive"),
    ("M24", C + "execution.py", "            gap = elapsed > (", "            gap = False and elapsed > (",
     "tick coverage gap ignored"),
    ("M25", C + "execution.py", "        self.trades = []\n", "        self.trades = _SHARED_TRADES\n",
     "closed trades shared across accounts (state reuse)"),
    ("M26", R + "replay.py", "            if event.observed_at == event.timestamp:\n                self.execution.on_quote",
     "            if True:\n                self.execution.on_quote", "late quote forwarded (03B outer guard)"),
    ("M27", R + "signals.py", 'object.__setattr__(self, "feature_snapshot", MappingProxyType(dict(self.feature_snapshot)))',
     'object.__setattr__(self, "feature_snapshot", dict(self.feature_snapshot))', "mutable signal snapshot"),
    ("M28", C + "protocol.py", "    if type(fold) is not Fold or fold not in folds(load_config()):", "    if type(fold) is not Fold:",
     "unapproved folds admitted"),
    ("M29", R + "features.py", "        if self.last_bar is not None and bar.opens_at != self.last_bar + self.step:",
     "        if False:", "missing candle not detected"),
    ("M30", C + "walk_forward.py", "    if any(a.order == b.order for a, b in zip(ordered, ordered[1:])):", "    if False:",
     "duplicate event identity admitted"),
]
EXTRA = {"M25": ("MINUTE = timedelta(minutes=1)\n", "MINUTE = timedelta(minutes=1)\n_SHARED_TRADES = []\n")}
IMPLEMENTER = ["tests/test_phase_03b.py", "tests/test_phase_03b_iqa.py", "tests/test_phase_03c.py",
               "tests/test_phase_03c_iqa.py", "tests/test_phase_03c_walk_forward.py"]


def export(repo, sha, dest):
    data = subprocess.run(["git", "-C", repo, "archive", sha], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", dest], input=data, check=True)


def apply(root, mid, path, old, new):
    p = Path(root) / path
    s = p.read_text()
    if mid == "M21":
        assert s.count(old) == 2, (mid, s.count(old))
        s = s.replace(old, new)
    else:
        assert s.count(old) == 1, (mid, s.count(old))
        s = s.replace(old, new)
    if mid in EXTRA:
        a, b = EXTRA[mid]
        assert s.count(a) == 1
        s = s.replace(a, b)
    p.write_text(s)


def pytest(args, root, cwd, timeout=900):
    env = dict(os.environ, IQA_CANDIDATE_ROOT=str(root), PYTHONDONTWRITEBYTECODE="1")
    t = time.time()
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *args], cwd=cwd,
                           env=env, capture_output=True, text=True, timeout=timeout)
        tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]
        return dict(killed=r.returncode != 0, rc=r.returncode, summary=tail, seconds=round(time.time() - t, 1))
    except subprocess.TimeoutExpired:
        return dict(killed=True, rc="timeout", summary="timeout", seconds=timeout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--skip-implementer", action="store_true")
    a = ap.parse_args()
    here = Path(__file__).resolve().parent
    results = []
    for mid, path, old, new, what in MUTANTS:
        if a.only and mid not in a.only:
            continue
        with tempfile.TemporaryDirectory(prefix=f"iqa-{mid}-") as tmp:
            export(a.repo, a.sha, tmp)
            apply(tmp, mid, path, old, new)
            row = dict(id=mid, file=path, defect=what, independent=pytest([str(here)], tmp, str(here)))
            if not a.skip_implementer:
                row["implementer"] = pytest(IMPLEMENTER, tmp, tmp)
        results.append(row)
        print(mid, "IQA", "KILLED" if row["independent"]["killed"] else "SURVIVED",
              "| impl", ("KILLED" if row["implementer"]["killed"] else "SURVIVED") if "implementer" in row else "-",
              "|", what, flush=True)
    Path(a.out).write_text(json.dumps(dict(sha=a.sha, mutants=results), indent=2) + "\n")


if __name__ == "__main__":
    main()
