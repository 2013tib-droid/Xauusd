"""Insert process interruption points in a disposable exporter source file."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main(jar, repo):
    scripts = Path(repo).resolve() / "scripts"
    source = (scripts / "JForexHistoryExport.java").read_text(encoding="utf-8")
    # Each marker identifies one durable publication rather than a filesystem
    # implementation detail. The normal exporter contains no test-only hooks.
    points = {
        "scope": "publish(scope, binding);",
        "session": "publish(manifest, session);",
        "request": "if (!Files.exists(plan)) publish(plan, requested);",
        "prepared": "publish(intent, row);",
        "seal": "publish(seal, row);",
        "receipt": "publish(marker, row);",
        "committed": "publish(committed, commitmentRecord(generation, key, head, checksum(seal)));\n        return status;",
    }
    for name, anchor in points.items():
        assert source.count(anchor) == 1, name
        statement, _, tail = anchor.partition("\n")
        source = source.replace(anchor, f'cut("{name}-before"); {statement} cut("{name}-after");\n{tail}')
    source = source.replace("    private static Path commitmentDirectory", '''
    private static void cut(String point) {
        if (point.equals(System.getProperty("hdr2.cut"))) throw new AssertionError(point);
    }

    private static Path commitmentDirectory''')
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder)
        exporter = scratch / "JForexHistoryExport.java"
        exporter.write_text(source, encoding="utf-8")
        subprocess.run(["javac", "--release", "11", "-cp", jar, "-d", folder, str(exporter),
                        str(scripts / "winprep_r1_iqa/IndependentDesktopProbe.java")], check=True)
        subprocess.run(["java", "-cp", jar + os.pathsep + folder, "IndependentDesktopProbe",
                        str(scratch / "output"), *points], check=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
