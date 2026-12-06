"""Independent R2 delta-audit driver for the JForex retained commitment.

Synthetic mocked history only. No JForex client, broker session, credential or market data.

Usage: python -m scripts.winprep_r2_iqa.run_r2_probes API_JAR_OR_STUB_CLASSES [REPO_ROOT]

1. Compiles the unmodified exporter with IndependentR2Probe, builds tampered exports ("tamper"),
   cross-checks every folder with the Python inventory (normal review and launcher recovery),
   then restarts each export ("resume") and checks history calls and byte preservation.
2. Builds a disposable copy of the exporter with interruption points around every durable
   publication (independently chosen anchors, including recovery-only publications), and runs the
   publication-cut sweep ("cuts") followed by the Python cross-check.

The implementation under test is never modified in place.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

POINTS = {
    # name: exact statement wrapped by cut("<name>-before") / cut("<name>-after")
    "scope": "publish(scope, binding);",
    "session": "publish(manifest, session);",
    "request": "publish(plan, requested);",
    "inprogress": 'publish(marker, receipt(from, to, 0, "", "", 0, "", "IN_PROGRESS", errors, 0, interruptions));',
    "prepared": "publish(intent, row);",
    "seal": "publish(seal, row);",
    "csvmove": "Files.move(temporary, csv);\n        publish(marker, row);",
    "receipt": "publish(marker, row);",
    "committed": "publish(committed, commitmentRecord(generation, key, head, checksum(seal)));\n        return status;",
    "reseal": "publish(seal, read(intent));",
    "recommit": "if (!Files.exists(committed)) publish(committed, commitmentRecord(generation, key, head, checksum(seal)));",
}
WRAP = {  # statement inside the anchor that is wrapped
    "csvmove": "Files.move(temporary, csv);",
    "committed": "publish(committed, commitmentRecord(generation, key, head, checksum(seal)));",
    "recommit": "publish(committed, commitmentRecord(generation, key, head, checksum(seal)));",
}
CUT_HELPER = '''
    private static final java.util.Map<String, Integer> IQA_CUTS = new java.util.HashMap<>();

    private static void cut(String point) {
        String spec = System.getProperty("iqa.cut");
        if (spec == null || !spec.split("#")[0].equals(point)) return;
        int seen = IQA_CUTS.merge(spec, 1, Integer::sum);
        if (seen == Integer.parseInt(spec.split("#")[1])) throw new AssertionError(point);
    }
'''


def instrument(source):
    for name, anchor in POINTS.items():
        count = source.count(anchor)
        if count != 1:
            raise SystemExit(f"cut anchor {name!r} occurs {count} times; refusing to guess")
        statement = WRAP.get(name, anchor.replace("if (!Files.exists(plan)) ", ""))
        wrapped = anchor.replace(statement, f'{{ cut("{name}-before"); {statement} cut("{name}-after"); }}', 1)
        source = source.replace(anchor, wrapped)
    marker = "public class JForexHistoryExport implements IStrategy {"
    return source.replace(marker, marker + CUT_HELPER, 1)


def run(command, **kwargs):
    print("$", " ".join(map(str, command)), flush=True)
    return subprocess.run(command, check=True, **kwargs)


def python_crosscheck(output, table, repo):
    sys.path.insert(0, str(repo))
    from scripts.windows import inventory as inv

    failures = 0
    files = output / "files"
    for line in (output / table).read_text(encoding="utf-8").splitlines():
        folder, normal, recovery = line.split("\t")
        root = (files / folder).resolve()
        for mode, expected in (("normal", normal), ("recovery", recovery)):
            try:
                inv.inventory(root, "jforex", audit=True, recovery=(mode == "recovery"))
                actual, detail = "ACCEPT", ""
            except (ValueError, OSError, KeyError) as error:
                actual, detail = "REFUSE", f"{type(error).__name__}: {error}"
            passed = actual == expected
            failures += not passed
            print(f"PY {folder} [{mode}] expected={expected} actual={actual} {detail} | {'PASS' if passed else 'FAIL'}")
    return failures


def main(jar, repo="."):
    repo = Path(repo).resolve()
    here = repo / "scripts" / "winprep_r2_iqa"
    exporter = repo / "scripts" / "JForexHistoryExport.java"
    failures = 0
    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        plain, cut = scratch / "plain", scratch / "cut"
        plain.mkdir()
        cut.mkdir()
        cp = jar + os.pathsep + str(plain)
        run(["javac", "--release", "11", "-cp", jar, "-d", plain, exporter, here / "IndependentR2Probe.java"])
        out = scratch / "tamper"
        run(["java", "-cp", cp, "IndependentR2Probe", out, "tamper"])
        failures += python_crosscheck(out, "expect.tsv", repo)
        run(["java", "-cp", cp, "IndependentR2Probe", out, "resume"])

        source = cut / "JForexHistoryExport.java"
        source.write_text(instrument(exporter.read_text(encoding="utf-8")), encoding="utf-8")
        run(["javac", "--release", "11", "-cp", jar, "-d", cut, source, here / "IndependentR2Probe.java"])
        out = scratch / "cuts"
        run(["java", "-cp", jar + os.pathsep + str(cut), "IndependentR2Probe", out, "cuts", *POINTS])
        failures += python_crosscheck(out, "expect-cuts.tsv", repo)
    print("IQA-R2 PYTHON CROSS-CHECK:", "all expectations met" if not failures else f"{failures} FAILED")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main(*sys.argv[1:])
