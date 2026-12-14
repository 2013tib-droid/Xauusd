"""Mutasi milik peninjau B1: apakah probe scripts/b1_review membunuh mutan di dua engine eksekusi?

    python scripts/b1_review/mutate_b1.py --candidate <checkout 933cce5> --python <python 3.12> --out <json>

Tiap mutan = satu substitusi teks yang harus cocok tepat sekali, diterapkan ke salinan privat checkout.
KILLED = suite gagal karena assertion (bukan error koleksi). S19/S20 ditulis ulang secara independen dengan
substitusi yang sama seperti scripts/coordinated_delta_iqa/mutate_delta.py agar hasilnya bisa dibandingkan.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
RP, EX = "xauusd/research/replay.py", "xauusd/research/phase03c/execution.py"

MUTANTS = [
    ("S19 03B kursor bukti stop tidak maju", RP,
     "            position.stop_covered_until = bar.closes_at", "            pass"),
    ("S20 M1 kursor bukti stop tidak maju", EX,
     "            p.stop_covered_until = bar.closes_at", "            pass"),
    ("B01 03B sentuhan tepat SL bukan stop (<= jadi <)", RP,
     "if side * (adverse - plan.sl) <= 0:", "if side * (adverse - plan.sl) < 0:"),
    ("B02 03B TP menang atas SL bila open terkonfirmasi", RP,
     "if side * (adverse - plan.sl) <= 0:",
     "if side * (adverse - plan.sl) <= 0 and not (timely and side * (favorable - plan.tp) >= 0):"),
    ("B03 03B open yang menembus SL diisi di SL", RP,
     "base = opening if side * (opening - plan.sl) < 0 else plan.sl", "base = plan.sl"),
    ("B04 03B target tanpa cakupan penuh", RP,
     "if not timely or position.covered_until != bar.opens_at:", "if not timely:"),
    ("B05 03B pemulihan menerima bukti stop-saja", RP,
     "if position.covered_until != stamp and not scheduled:",
     "if position.stop_covered_until != stamp and not scheduled:"),
    ("B06 03B open tepat waktu tanpa cek harga", RP,
     "                  and (q.bid, q.ask) == (bar.bid.open, bar.ask.open))\n        for position",
     ")\n        for position"),
    ("B07 03B waktu observasi STOP = close bar, bukan ketersediaan", RP,
     "\"STOP\", bar.available_at, modeled=True)", "\"STOP\", bar.closes_at, modeled=True)"),
    ("B08 03B slippage stop hilang", RP,
     "self._exit(position, base - side * self.cfg.slippage, \"STOP\"", "self._exit(position, base, \"STOP\""),
    ("B09 M1 timely tanpa syarat cakupan penuh", EX,
     "                  and (q.bid, q.ask) == (bar.bid.open, bar.ask.open)\n                  and p.covered == bar.opens_at)",
     "                  and (q.bid, q.ask) == (bar.bid.open, bar.ask.open))"),
    ("B10 M1 TP menang atas SL bila tepat waktu", EX,
     "        stop = p.side * (adverse - p.plan.sl) <= 0\n",
     "        stop = p.side * (adverse - p.plan.sl) <= 0 and not (timely and p.side * (favorable - p.plan.tp) >= 0)\n"),
    ("B11 M1 sentuhan tepat SL bukan stop", EX,
     "        stop = p.side * (adverse - p.plan.sl) <= 0\n", "        stop = p.side * (adverse - p.plan.sl) < 0\n"),
    ("B12 M1 slippage stop hilang", EX,
     "slip=self.cfg.slippage if stop else 0,", "slip=0,"),
    ("B13 M1 DATA_GAP memakai kursor stop", EX,
     "            elapsed = now - p.covered\n", "            elapsed = now - p.stop_covered_until\n"),
    ("B14 M1 bar terlambat diterima", EX,
     "if (not bar.valid(1) or bar.available_at != bar.closes_at", "if (not bar.valid(1)"),
    ("B15 M1 akhir input dilikuidasi di valuasi (bukan censored)", EX,
     "            self._record(\"INCOMPLETE\", reason=\"INPUT_ENDED_OPEN\", resolution=self.resolution)",
     "            self._exit(self.valuation[0] if self.position.side == 1 else self.valuation[1], \"END\")"),
    ("B16 M1 open menembus SL diisi di SL", EX,
     "stop_model = series.open if p.side * (series.open - p.plan.sl) < 0 else p.plan.sl",
     "stop_model = p.plan.sl"),
    ("B17 03B bar tumpang tindih kalender diterima", RP,
     "                or self.calendar.overlaps(bar.opens_at, bar.closes_at, bar.available_at)):\n            return",
     "                ):\n            return"),
    ("B19 03B sisi adverse short memakai bid", RP,
     "adverse = bar.bid.low if side == 1 else bar.ask.high", "adverse = bar.bid.low if side == 1 else bar.bid.high"),
    ("B20 M1 seri harga selalu bid", EX,
     "series = bar.bid if p.side == 1 else bar.ask", "series = bar.bid"),
    ("B18 M1 bar tidak lengkap diterima (cek valid dilewati)", EX,
     "if (not bar.valid(1) or bar.available_at", "if (not bar.valid_interval(1) or bar.available_at"),
]


def one(args, mutant):
    name, path, old, new = mutant
    with tempfile.TemporaryDirectory() as tmp:
        tree = os.path.join(tmp, "c")
        shutil.copytree(args.candidate, tree,
                        ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", "web", "data"))
        f = Path(tree, path)
        text = f.read_text()
        if text.count(old) != 1:
            return dict(name=name, result="ERROR", detail=f"pola cocok {text.count(old)} kali")
        f.write_text(text.replace(old, new))
        env = dict(os.environ, IQA_CANDIDATE_ROOT=tree, PYTHONTZPATH="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
                   PYTHONDONTWRITEBYTECODE="1")
        cmd = [args.python, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", str(HERE)]
        p = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True, timeout=1800)
        tail = (p.stdout + p.stderr).strip().splitlines()
        last = tail[-1] if tail else ""
        result = "SURVIVED" if p.returncode == 0 else "ERROR"
        if p.returncode == 1 and re.search(r"\b[1-9]\d* failed\b", last):
            result = "KILLED"
        first = next((ln for ln in tail if ln.startswith("FAILED")), "")
        return dict(name=name, file=path, result=result, summary=last, first_failure=first)


def main():
    ap = ArgumentParser()
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--python", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", default="", help="prefiks id mutan dipisah koma, mis. B19,B20")
    args = ap.parse_args()
    mutants = MUTANTS
    if args.only:
        wanted = tuple(x.strip() + " " for x in args.only.split(","))
        mutants = [m for m in MUTANTS if m[0].startswith(wanted)]
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda m: one(args, m), mutants))
    summary = dict(total=len(results), killed=sum(r["result"] == "KILLED" for r in results),
                   survived=[r["name"] for r in results if r["result"] == "SURVIVED"],
                   errors=[r["name"] for r in results if r["result"] == "ERROR"])
    Path(args.out).write_text(json.dumps(dict(summary=summary, results=results), indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
