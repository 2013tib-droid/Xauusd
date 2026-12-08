"""Uji mutasi: apakah tes penulis (tests/test_smallcap.py) dan probe ini menangkap bug yang disengaja?

Mutasi diterapkan pada SALINAN paket xauusd di direktori sementara; xauusd/ di repo tidak disentuh.

    python3 scripts/smallcap_qa/mutation_probe.py

Mutan "tertangkap" oleh sebuah suite jika suite itu punya kegagalan baru dibanding baseline (tanpa
mutasi). Probe yang sudah gagal di baseline (temuan terbuka) tidak dihitung sebagai penangkap.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[2]
QA = Path(__file__).resolve().parent

MUTANTS = [
    ("M01 lot dibulatkan ke atas", "simulate.py", "n_steps = np.floor(", "n_steps = np.ceil("),
    ("M02 urutan MIN_LOT/MARGIN dibalik", "simulate.py",
     "        min_skip = alive & (n_steps < min_steps)\n        margin = lots * cs * arr[\"entry_mid\"][u] / lev\n"
     "        margin_skip = alive & ~min_skip & (margin > eq)\n",
     "        margin = np.maximum(lots, min_steps * step) * cs * arr[\"entry_mid\"][u] / lev\n"
     "        margin_skip = alive & (margin > eq)\n        min_skip = alive & ~margin_skip & (n_steps < min_steps)\n"),
    ("M03 batas censored dibuang", "bootstrap.py", "upper = int(np.sum(hit | censored))",
     "upper = int(np.sum(hit & ~censored))"),
    ("M04 stop-out dinilai di harga exit", "simulate.py", "so_hit = go & ((worst <= 0) | (level <= so))",
     "so_hit = go & ((final <= 0) | (final / np.where(margin > 0, margin, 1) * 100 <= so))"),
    ("M05 ambang 50% tetap USD 50", "simulate.py", "(worst <= initial_equity * 0.5)", "(worst <= 50.0)"),
    ("M06 blok menyeberang segmen", "bootstrap.py", "idx = s0[..., None] + local % ln[..., None]",
     "idx = (first[..., None] + off) % n"),
    ("M07 spread dihitung dua kali di exit", "simulate.py",
     "exit_px = arr[\"exit_mid\"][u] - side * (half * arr[\"exit_spread\"][u] + slip)",
     "exit_px = arr[\"exit_mid\"][u] - side * (2 * half * arr[\"exit_spread\"][u] + slip)"),
    ("M08 komisi satu sisi", "simulate.py", "per_lot = per_oz * cs + 2 * comm", "per_lot = per_oz * cs + comm"),
    ("M09 seed bergeser", "bootstrap.py", "np.random.PCG64(seed)", "np.random.PCG64(seed + 1)"),
    ("M10 stress leverage diabaikan", "simulate.py", "lev = spec.leverage * stress.leverage", "lev = spec.leverage"),
    ("M11 Wilson z = 1,645", "bootstrap.py", "z=1.959963984540054", "z=1.6448536269514722"),
    # Gerbang lama `if not synthetic and not (spec.qualified and units_qualified):` diganti
    # perbaikan MED-5 menjadi daftar `problems`; mutan ini membuang gerbang yang baru.
    ("M12 gerbang sintetis dibuang", "run.py", "        if problems:\n", "        if False:\n"),
    ("M13 HWM tidak dinaikkan mark terbaik", "simulate.py",
     "hwm = np.where(go, np.maximum(hwm, best), hwm)", "pass"),
    ("M14 slippage keluar tak masuk risiko", "simulate.py", "per_oz = side * (entry_px - stop) + slip",
     "per_oz = side * (entry_px - stop)"),
    ("M15 bootstrap tidak dipangkas", "bootstrap.py", "return idx.reshape(paths, nblocks * block)[:, :n]",
     "return idx.reshape(paths, nblocks * block)"),
    # Mutan N membatalkan masing-masing perbaikan temuan QA (commit 7931602). Mutan dengan
    # beberapa suntingan ditulis sebagai (nama, [(berkas, lama, baru), ...]).
    ("N01 HIGH-1 bukti asal sintetis diabaikan", "synthetic.py",
     "    if not isinstance(units, SyntheticStream):\n",
     "    return {\"generator\": GENERATOR, \"params\": dict(getattr(units, \"params\", {})),\n"
     "            \"units_sha256\": units_digest(units)}\n    if not isinstance(units, SyntheticStream):\n"),
    ("N02 HIGH-1 CLI menerima --units dengan --synthetic", "run.py", "        if a.units or a.manifest:\n",
     "        if False:\n"),
    ("N03 MED-1 margin kembali ke harga entry", "simulate.py",
     "margin_mark = lots * cs * np.maximum(arr[\"entry_mid\"][u], adv_px) / lev", "margin_mark = margin"),
    ("N04 MED-2 stress kronologis dibuang", "run.py",
     "\"chronological_stress\": {st.name: chronological(arr, spec, rate, policy, st, initial_equity)[0]\n"
     "                                            for st in stresses[1:]}}",
     "\"chronological_stress\": {}}"),
    ("N05 MED-3 cek berhingga dibuang", [
        ("units.py", "if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):",
         "if isinstance(v, bool) or not isinstance(v, (int, float)):"),
        ("units.py", "    if not math.isfinite(x):\n", "    if False:\n"),
        ("spec.py", "if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):",
         "if isinstance(v, bool) or not isinstance(v, (int, float)):"),
    ]),
    ("N06 MED-4 jalur < floor tidak dihitung", "run.py",
     "under = int(np.sum(closed < MIN_CLOSED_TRADES))", "under = 0"),
    ("N07 MED-5 hash unit tidak dicek", "qualification.py",
     "if manifest[\"units_sha256\"] != units_digest(units):", "if False:"),
    ("N08 MED-5 manifest tidak diverifikasi", "run.py",
     "provenance = {\"qualification\": verify_manifest(manifest, units, spec)}",
     "provenance = {\"qualification\": dict(manifest or {})}"),
]


def edits(mutant):
    """Daftar (berkas, lama, baru) untuk satu mutan, dalam dua bentuk definisi."""
    return mutant[1] if len(mutant) == 2 else [mutant[1:]]


def failures(root, target):
    env = {**os.environ, "SMALLCAP_QA_ROOT": str(root), "PYTHONPATH": str(root)}
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rf", str(target)],
                       cwd=root, env=env, capture_output=True, text=True)
    return set(re.findall(r"^FAILED (\S+)", p.stdout, re.M)) | ({"<collection error>"} if p.returncode >= 2 else set())


def build(tmp, mutant=None):
    root = Path(tmp)
    shutil.copytree(REPO / "xauusd", root / "xauusd", ignore=shutil.ignore_patterns("__pycache__"))
    (root / "tests").mkdir()
    shutil.copy(REPO / "tests" / "test_smallcap.py", root / "tests" / "test_smallcap.py")
    for fname, old, new in (edits(mutant) if mutant else []):
        f = root / "xauusd" / "smallcap" / fname
        src = f.read_text(encoding="utf-8")
        if src.count(old) != 1:
            raise SystemExit(f"mutasi tidak bisa diterapkan: {mutant[0]} ({fname})")
        f.write_text(src.replace(old, new), encoding="utf-8")
    return root


def norm(s):
    return {x.split("::", 1)[-1] for x in s}


def main():
    with tempfile.TemporaryDirectory() as t:
        root = build(Path(t) / "base")
        base_a, base_q = norm(failures(root, root / "tests" / "test_smallcap.py")), norm(failures(root, QA))
    print(f"baseline: tes penulis gagal {len(base_a)}, probe QA gagal {len(base_q)}")
    print("| Mutan | Tes penulis | Probe QA |\n|---|---|---|")
    killed_a = killed_q = 0
    for m in MUTANTS:
        with tempfile.TemporaryDirectory() as t:
            root = build(Path(t) / "m", m)
            fa = norm(failures(root, root / "tests" / "test_smallcap.py")) - base_a
            fq = norm(failures(root, QA)) - base_q
        killed_a += bool(fa)
        killed_q += bool(fq)
        print(f"| {m[0]} | {'TERTANGKAP (%d)' % len(fa) if fa else 'lolos'} | "
              f"{'TERTANGKAP (%d)' % len(fq) if fq else 'lolos'} |")
    print(f"\nTertangkap: tes penulis {killed_a}/{len(MUTANTS)}, probe QA {killed_q}/{len(MUTANTS)}")


if __name__ == "__main__":
    main()
