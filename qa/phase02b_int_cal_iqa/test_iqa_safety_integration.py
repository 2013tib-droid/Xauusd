"""IQA-SAFE: standalone INT-CAL cannot qualify data, publish, or enable trading."""
import os
import re
import shutil
import subprocess
import sys

import pytest

from iqa_support import (ROOT, Cal, build, h, handoff, open_minutes, schedule, t,
                         write_publication, flat_prices)
from tools.phase02b_int_cal.calendar import CalendarError

T0 = t("2024-01-09 07:00")
PATTERN = [(60, "open", "session"), (60, "closed", "early_close"), (60, "open", "session")]


def cli(*args):
    return subprocess.run([sys.executable, "-m", "tools.phase02b_int_cal", *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True)


def files(tree):
    return {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in tree.rglob("*")}


def test_cli_offers_no_production_or_qualification_switch(tmp_path):
    spans = schedule(T0, PATTERN)
    pub, cal, _ = build(tmp_path, spans)
    ev, src = tmp_path / "c.json", tmp_path / "c.src"
    ev.write_bytes(cal.payload())
    src.write_bytes(cal.source)
    base = [pub, ev, src, "--dataset-version", pub.name, "--calendar-sha256", h(cal.payload())]
    for flag in (["--mode", "production"], ["--trusted-sha256", "0" * 64], ["--publish"]):
        res = cli(*base, *flag)
        assert res.returncode == 2 and res.stdout == "" and "unrecognized" in res.stderr
    usage = cli("--help").stdout
    assert not re.search(r"--(mode|trusted|qualif|publish|production|output|out)\b", usage)


@pytest.mark.parametrize("change", ["pin", "version", "source"])
def test_cli_fails_closed_with_empty_stdout(tmp_path, change):
    spans = schedule(T0, PATTERN)
    pub, cal, _ = build(tmp_path, spans)
    ev, src = tmp_path / "c.json", tmp_path / "c.src"
    ev.write_bytes(cal.payload())
    src.write_bytes(cal.source + (b"x" if change == "source" else b""))
    res = cli(pub, ev, src, "--dataset-version", "0" * 64 if change == "version" else pub.name,
              "--calendar-sha256", "f" * 64 if change == "pin" else h(cal.payload()))
    assert res.returncode == 1 and res.stdout == ""


def test_handoff_writes_nothing(tmp_path):
    spans = schedule(T0, PATTERN)
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), T0, spans[-1][1])
    before_tmp, before_root = files(tmp_path), files(ROOT / "tools")
    handoff(pub, Cal(spans))
    assert files(tmp_path) == before_tmp
    assert {k: v for k, v in files(ROOT / "tools").items() if "__pycache__" not in str(k)} == \
        {k: v for k, v in before_root.items() if "__pycache__" not in str(k)}


def test_publication_moved_into_production_namespace_is_rejected(tmp_path):
    from tools.phase02b_int.publication import PRODUCTION
    spans = schedule(T0, PATTERN)
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), T0, spans[-1][1])
    fake = tmp_path / "pub" / PRODUCTION / pub.name
    fake.parent.mkdir(parents=True)
    shutil.copytree(pub, fake)
    with pytest.raises(ValueError):
        handoff(fake, Cal(spans))


def test_qualification_evidence_injection_into_manifest_is_rejected(tmp_path):
    import json
    from xauusd.data_pipeline.storage import digest, json_bytes
    spans = schedule(T0, PATTERN)
    pub = write_publication(tmp_path, open_minutes(spans), flat_prices(), T0, spans[-1][1])
    manifest = json.loads((pub / "manifest.json").read_bytes())
    manifest.pop("version")
    manifest["qualification_evidence"] = {"decision": "QUALIFIED"}
    manifest["provider_qualification"] = "QUALIFIED"
    version = digest(manifest)
    (pub / "manifest.json").write_bytes(json_bytes({**manifest, "version": version}) + b"\n")
    pub = pub.rename(pub.with_name(version))
    with pytest.raises(ValueError):
        handoff(pub, Cal(spans))


def test_audit_labels_research_quarantine(tmp_path):
    spans = schedule(T0, PATTERN)
    _, _, ho = build(tmp_path, spans)
    a = ho.audit
    assert a["mode"] == "research" and a["calendar_status"] == "synthetic"
    assert all(c["classification"] == "synthetic_scheduled_closure" for c in a["closures"])
    assert not any("qualif" in k or "production" in k for k in a)


def test_csv_bytes_carry_no_quarantine_marker(tmp_path):
    """Characterization (finding IQA-F07): the engine CSV is indistinguishable from an
    ordinary loader CSV; quarantine status lives only in the JSON envelope/audit."""
    spans = schedule(T0, PATTERN)
    _, _, ho = build(tmp_path, spans)
    text = ho.csv_bytes.decode()
    assert text.splitlines()[0] == "Datetime,Open,High,Low,Close,Volume"
    assert "synthetic" not in text.lower() and "quarantine" not in text.lower()


def test_no_production_code_path_imports_int_cal():
    hits = []
    for top in ("xauusd", "web", "scripts", "tools/phase02b_int", ".github", ".claude"):
        base = ROOT / top
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.is_file() and p.suffix in {".py", ".js", ".mjs", ".yml", ".yaml", ".md", ".json"}:
                if "phase02b_int_cal" in p.read_text(errors="ignore") and p.name != "phase02b-int-cal.yml":
                    hits.append(str(p.relative_to(ROOT)))
    assert hits == []


def test_publication_gate_and_qualification_code_unchanged_vs_baseline():
    base = "3cc61372ad2097982098efc49cc8e47183faa08c"
    if subprocess.run(["git", "cat-file", "-e", base], cwd=ROOT).returncode:
        pytest.skip("baseline commit not present in this checkout")
    paths = ["tools/phase02b_int", "xauusd", "scripts", "web", ".github/workflows/pages.yml",
             "tests/phase02b_int", "tests/data_pipeline", "tests/test_engine.py",
             "requirements-data.txt", "docs"]
    out = subprocess.run(["git", "diff", "--stat", base, "HEAD", "--", *paths], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    assert out == ""
