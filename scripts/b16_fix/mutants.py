"""Mutan untuk kode perbaikan B16 (MED-A, MED-B, LOW-A/B/C, LOW-1b, LOW-2) terhadap tes penulis.

Ditulis sesi engineering, jadi BUKAN bukti independen: mutan dan tesnya dari penulis yang sama.
Memakai `build`, `failures` dan `edits` dari scripts/smallcap_qa/mutation_probe.py apa adanya.

    python3 scripts/b16_fix/mutants.py
"""
import importlib.util
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[2]

F_MUTANTS = [
    ("F01 MED-A fold tidak direset (sampel fold = seluruh aliran)", "run.py",
     "    return {k: v[mask] for k, v in arr.items()}", "    return arr"),
    ("F02 MED-B penyebut skip rate tanpa skip hulu", "run.py",
     "\"skip_rates\": {k: v / n for k, v in", "\"skip_rates\": {k: v / max(len(exe), 1) for k, v in"),
    ("F03 MED-B skip hulu tidak dihitung", "run.py",
     "upstream = {k: int(np.sum(arr[\"skip_reason\"] == k)) for k in UPSTREAM_SKIPS}",
     "upstream = {k: 0 for k in UPSTREAM_SKIPS}"),
    ("F04 MED-A segmen boleh menyeberang fold", "units.py",
     "if seg_fold.setdefault(u.segment, u.fold) != u.fold:", "if False:"),
    ("F05 MED-B unit skip boleh membawa harga eksekusi", "units.py",
     "            if not (isinstance(v, float) and math.isnan(v)):\n", "            if False:\n"),
    ("F06 MED-B alasan skip tak dikenal diterima", "units.py",
     "(self.skip_reason and self.skip_reason not in UPSTREAM_SKIPS)", "False"),
    ("F07 MED-B simulate menerima unit skip", "simulate.py",
     "if \"upstream_skip\" in arr and np.any(arr[\"upstream_skip\"][idx]):", "if False:"),
    ("F08 MED-A CSV tanpa kolom fold diterima", "units.py", "        if missing:\n", "        if False:\n"),
    ("F09 LOW-1b STOP tanpa sentuhan stop diterima", "units.py",
     "if self.exit_reason == \"STOP\" and s * (", "if False and s * ("),
    ("F10 LOW-2 max_lot < min_lot diterima", "spec.py", "if self.max_lot < self.min_lot:", "if False:"),
    ("F11 LOW-A qualified truthy", "spec.py", "if self.qualified is not True:", "if not self.qualified:"),
    ("F12 LOW-B initial_equity tidak dicek", "simulate.py",
     "    if isinstance(x, bool) or not isinstance(x, (int, float, np.floating, np.integer)) \\\n"
     "            or not math.isfinite(x) or not x > 0:\n",
     "    if False:\n"),
    ("F13 LOW-C penanda cens dibuang", "run.py",
     "f\"{' / cens' if c['censored'] else ''}\")", "\"\")"),
    ("F14 LOW-1b generator kembali membulatkan biasa", "synthetic.py",
     "exit_mid = (round(stop * 100) + side * math.floor(50 * spread + 1e-9)) / 100",
     "exit_mid = round(stop + side * 0.5 * spread, 2)"),
]


def main():
    spec = importlib.util.spec_from_file_location("mutation_probe", ROOT / "scripts/smallcap_qa/mutation_probe.py")
    mp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mp)
    with tempfile.TemporaryDirectory() as t:
        root = mp.build(Path(t) / "base")
        base = mp.norm(mp.failures(root, root / "tests" / "test_smallcap.py"))
    print(f"baseline: tes penulis gagal {len(base)}")
    print("| Mutan | Tes penulis |\n|---|---|")
    killed = 0
    for m in F_MUTANTS:
        with tempfile.TemporaryDirectory() as t:
            root = mp.build(Path(t) / "m", m)
            f = mp.norm(mp.failures(root, root / "tests" / "test_smallcap.py")) - base
        killed += bool(f)
        print(f"| {m[0]} | {'DIBUNUH (%d)' % len(f) if f else 'lolos'} |", flush=True)
    print(f"\nDibunuh tes penulis: {killed}/{len(F_MUTANTS)}")


if __name__ == "__main__":
    main()
