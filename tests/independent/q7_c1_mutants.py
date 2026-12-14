"""Q7 kontrol negatif: mutan sederhana terhadap integrasi C1 (R51-IQA-01/02/03).

Setiap mutan diterapkan ke salinan pohon kerja di direktori sementara (repo asli tidak
disentuh), lalu dua kelompok tes dijalankan di salinan itu:

* ``penulis`` — tes C1 milik penulis (``test_phase_05c_r5_1_publication.py`` dan
  ``test_r51_iqa_01_ack_failure_after_timely_commit_is_classified``);
* ``q7`` — ``tests/realtime/test_phase_05c_q7_c1_independent.py``.

Mutan dianggap tertangkap oleh kelompok tes bila ada minimal satu tes yang gagal.
Pemakaian::

    python3 tests/independent/q7_c1_mutants.py            # semua mutan
    python3 tests/independent/q7_c1_mutants.py M09 M10    # sebagian

Tidak dikumpulkan pytest (nama berkas bukan ``test_*``). Tidak menyentuh data pasar.
"""

from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
JOURNAL = "xauusd/realtime/market_data/tick_journal.py"
CAPTURE = "xauusd/realtime/market_data/tick_capture.py"
DENSITY = "xauusd/realtime/market_data/tick_density.py"

SUITES = {
    "penulis": [
        "tests/realtime/test_phase_05c_r5_1_publication.py",
        "tests/realtime/test_phase_05c_r5_3_density.py::test_r51_iqa_01_ack_failure_after_timely_commit_is_classified",
    ],
    "q7": ["tests/realtime/test_phase_05c_q7_c1_independent.py"],
}

# (id, berkas, teks lama, teks baru, keterangan)
MUTANTS = [
    ("M01", JOURNAL,
     'except sqlite3.Error as error:\n                    raise CaptureAckFailed',
     'except ImportError as error:\n                    raise CaptureAckFailed',
     "R51-IQA-01: klasifikasi ACK dihapus"),
    ("M02", JOURNAL,
     'except sqlite3.Error as error:\n                    raise CaptureAckFailed',
     'except sqlite3.OperationalError as error:\n                    raise CaptureAckFailed',
     "R51-IQA-01: klasifikasi ACK dipersempit ke OperationalError"),
    ("M03", JOURNAL,
     '                    self.db.execute("BEGIN IMMEDIATE")\n'
     '                    self.db.execute("DELETE FROM capture_publication_pending',
     '                    self.db.execute("DELETE FROM capture_publication_pending',
     "R51-IQA-01: ACK tanpa BEGIN IMMEDIATE sendiri (transaksi implisit)"),
    ("M04", JOURNAL,
     '                self.db.execute("UPDATE settings SET value=?", (self.pending_config,))\n'
     '                check_capture_deadline(deadline_ns, timer_ns)',
     '                check_capture_deadline(deadline_ns, timer_ns)',
     "R51-IQA-02: settings bergerbang tidak ditulis bersama marker"),
    ("M05", JOURNAL,
     '                    self.db.execute("UPDATE settings SET value=?", (self.config,))\n',
     '',
     "R51-IQA-02: ACK tidak mengembalikan settings polos"),
    ("M06", JOURNAL,
     'if stored is not None and stored[0] == self.config and _publication_pending(self.db):',
     'if False:',
     "R51-IQA-02: upgrade karantina lama saat reopen dihapus"),
    ("M07", JOURNAL,
     '                    self.db.execute("UPDATE settings SET value=?", (self.pending_config,))\n'
     '                self.db.execute("DROP INDEX',
     '                    self.db.execute("DELETE FROM capture_publication_pending")\n'
     '                self.db.execute("DROP INDEX',
     "R51-IQA-02: reopen membersihkan marker di tempat"),
    ("M08", JOURNAL,
     '}, expected=checkpoint, deadline_ns=deadline_ns, timer_ns=timer_ns)',
     '}, expected=checkpoint)',
     "R51-IQA-03: TickJournal.recover mengabaikan deadline"),
    ("M09", CAPTURE,
     'journal.recover(interval, pages, now, checkpoint,\n'
     '                                            deadline_ns=capture_deadline(), timer_ns=timer_ns)',
     'journal.recover(interval, pages, now, checkpoint)',
     "R51-IQA-03: collector tidak meneruskan deadline ke recovery"),
    ("M10", CAPTURE,
     'except (CaptureDeadlineExpired, CaptureAckFailed) as error:\n'
     '                        return stop_publication(error, now)',
     'except ImportError as error:\n'
     '                        return stop_publication(error, now)',
     "R51-IQA-01/03: collector tidak menangkap stop publikasi di jalur RECOVERY"),
    ("M11", CAPTURE,
     'except (CaptureDeadlineExpired, CaptureAckFailed) as error:\n                        staged',
     'except CaptureDeadlineExpired as error:\n                        staged',
     "R51-IQA-01: collector tidak menangkap CaptureAckFailed di jalur BATCH"),
    ("M12", CAPTURE,
     'return safe_stop(str(error), now, window=window, expected=expected)',
     'return False',
     "R51-IQA-01: stop_publication tidak menulis FAULT"),
    ("M13", JOURNAL,
     'if timer_ns() >= deadline_ns:\n                    raise CaptureDeadlineExpired(committed=True)',
     'if False:\n                    raise CaptureDeadlineExpired(committed=True)',
     "R5.1/R51-IQA-03: pemeriksaan deadline sesudah COMMIT dihapus"),
    ("M14", JOURNAL,
     '                check_capture_deadline(deadline_ns, timer_ns)\n                self.db.commit()',
     '                self.db.commit()',
     "R5.1/R51-IQA-03: pemeriksaan deadline sebelum COMMIT dihapus"),
    ("M15", JOURNAL,
     'if _publication_pending(db):\n                raise ValueError("CAPTURE_PUBLICATION_UNCONFIRMED")',
     'if False:\n                raise ValueError("CAPTURE_PUBLICATION_UNCONFIRMED")',
     "replay_ticks tidak memeriksa marker (gerbang skema jadi satu-satunya penahan)"),
    ("M16", DENSITY,
     'if _publication_pending(db):',
     'if False:',
     "tick_density tidak memeriksa marker"),
    ("M17", JOURNAL,
     '"DELETE FROM capture_publication_pending WHERE input_id=?", (input_id,))',
     '"DELETE FROM capture_publication_pending")',
     "ACK menghapus semua marker, bukan hanya miliknya"),
]


def _copy_tree(destination):
    ignore = shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".pytest_cache", "data")
    shutil.copytree(ROOT, destination, ignore=ignore, symlinks=True)


def _run(tree, suite):
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header",
               "-x", *SUITES[suite]]
    done = subprocess.run(command, cwd=tree, capture_output=True, text=True, timeout=900)
    tail = done.stdout.strip().splitlines()[-1:] or [done.stderr.strip()[-200:]]
    return done.returncode, tail[0]


def _apply(tree, mutant):
    _, name, old, new, _ = mutant
    path = Path(tree) / name
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"{mutant[0]}: pola tidak unik/tidak ditemukan di {name} ({text.count(old)}x)")
    path.write_text(text.replace(old, new), encoding="utf-8")


def main(selected):
    chosen = [m for m in MUTANTS if not selected or m[0] in selected]
    rows = []
    with tempfile.TemporaryDirectory(prefix="q7-mutants-") as base:
        clean = Path(base) / "clean"
        _copy_tree(clean)
        baseline = {suite: _run(clean, suite) for suite in SUITES}
        print("baseline", {s: r[1] for s, r in baseline.items()}, flush=True)
        if any(code != 0 for code, _ in baseline.values()):
            raise SystemExit("baseline tidak hijau; mutan tidak bermakna")
        for mutant in chosen:
            tree = Path(base) / mutant[0]
            shutil.copytree(clean, tree, symlinks=True)
            _apply(tree, mutant)
            result = {suite: _run(tree, suite) for suite in SUITES}
            caught = {suite: code != 0 for suite, (code, _) in result.items()}
            rows.append((mutant, caught, result))
            print(f"{mutant[0]} penulis={'TERTANGKAP' if caught['penulis'] else 'LOLOS'} "
                  f"q7={'TERTANGKAP' if caught['q7'] else 'LOLOS'} :: {mutant[4]}", flush=True)
            shutil.rmtree(tree)
    print()
    print("| Mutan | Keterangan | Tes penulis | Tes Q7 |")
    print("|---|---|---|---|")
    for mutant, caught, result in rows:
        cells = [("tertangkap" if caught[s] else "**lolos**") + f" ({re.sub(r'[|]', '/', result[s][1])})"
                 for s in ("penulis", "q7")]
        print(f"| {mutant[0]} | {mutant[4]} | {cells[0]} | {cells[1]} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(set(sys.argv[1:])))
