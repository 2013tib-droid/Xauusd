"""Q8: kontrol negatif (mutasi) untuk C4 ``journal_rebuild``.

Jalankan dari root repo: ``python3 qa/q8_c4/mutants.py <folder-kerja-kosong-di-luar-repo>``.
Skrip mengekstrak ``git archive HEAD`` ke folder kerja, menyalin tes review dari working tree,
lalu menerapkan tiap mutan pada salinan itu saja. Working tree tidak pernah diubah.
"""
import os
import pathlib
import re
import subprocess
import sys

M = os.path.abspath(sys.argv[1])
os.makedirs(M, exist_ok=False)
REPO = pathlib.Path(__file__).resolve().parents[2]
archive = subprocess.run(["git", "archive", "HEAD"], cwd=REPO, check=True, capture_output=True).stdout
subprocess.run(["tar", "-x", "-C", M], input=archive, check=True)
for name in ("test_q8_c4_independent.py", "test_phase_05c_c4_rebuild.py"):
    pathlib.Path(M, "tests/realtime", name).write_bytes((REPO / "tests/realtime" / name).read_bytes())
F = f"{M}/xauusd/realtime/market_data/journal_rebuild.py"
orig = open(F).read()
MUTANTS = {
 "A1 prefix < -> <= (penulis)": [('_rows(db, "WHERE id < ?", (cutoff,))', '_rows(db, "WHERE id <= ?", (cutoff,))'),
                                ('_rows(db, "WHERE id >= ?", (cutoff,))', '_rows(db, "WHERE id > ?", (cutoff,))')],
 "A2 cek digest dihapus (penulis)": [('if inputs_digest(_rows(db)) != kept_digest:', 'if False:')],
 "A3 deteksi MUNGKIN_AKTIF dihapus (penulis)": [('if Path(f"{path}-journal").exists() or (wal.exists() and wal.stat().st_size > 0):', 'if False:')],
 "R1 cutoff = marker terakhir": [('cutoff = pending[0]', 'cutoff = pending[-1]')],
 "R2 marker diurutkan menurut rowid, bukan id": [('"SELECT input_id FROM capture_publication_pending ORDER BY input_id"', '"SELECT input_id FROM capture_publication_pending ORDER BY rowid DESC"')],
 "R3 cek marker-tanpa-input dihapus": [('if not excluded or excluded[0][0] != cutoff:', 'if False:')],
 "R4 cek prefix kosong dihapus": [('if not kept:\n        raise RebuildError("TIDAK_ADA_INPUT_SAH"', 'if False:\n        raise RebuildError("TIDAK_ADA_INPUT_SAH"')],
 "R5 cek marker sisa replay dihapus": [('if _publication_pending(db):\n                raise RebuildError("REPLAY_MENINGGALKAN_MARKER")', 'if False:\n                raise RebuildError("REPLAY_MENINGGALKAN_MARKER")')],
 "R6 integrity_check dihapus": [('            _integrity(db)\n', '')],
 "R7 pra-cek output ada dihapus": [('if output.exists():\n        raise RebuildError("OUTPUT_SUDAH_ADA"', 'if False:\n        raise RebuildError("OUTPUT_SUDAH_ADA"')],
 "R8 sumber dibuka read-write": [('with closing(open_readonly(source)) as db:', 'with closing(sqlite3.connect(source)) as db:')],
 "R9 inventaris mode=ro (bukan immutable)": [('"?mode=ro&immutable=1"', '"?mode=ro"')],
 "R10 sumber TIDAK_DIKARANTINA tidak ditolak": [('if not _publication_pending(db):\n            raise RebuildError("TIDAK_DIKARANTINA"', 'if False:\n            raise RebuildError("TIDAK_DIKARANTINA"')],
 "R11 fsync staged dihapus": [('        fsync_file(staged)\n', '')],
}
tests = ["tests/realtime/test_phase_05c_c4_rebuild.py", "tests/realtime/test_q8_c4_independent.py"]
def run(t):
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", t], cwd=M, capture_output=True, text=True, timeout=900)
    line = [l for l in r.stdout.splitlines() if re.search(r"passed|failed|error", l)][-1:]
    return line[0] if line else r.stdout[-200:]
try:
    print("BASELINE |", " || ".join(run(t) for t in tests))
    for name, subs in MUTANTS.items():
        src = orig
        for a, b in subs:
            assert src.count(a) == 1, (name, a)
            src = src.replace(a, b)
        open(F, "w").write(src)
        print(name, "|", " || ".join(run(t) for t in tests), flush=True)
finally:
    open(F, "w").write(orig)
