"""Cakupan historis B7 tidak boleh dipindai selama D-01 terbuka."""
from pathlib import Path
import runpy

import pytest


def test_sealed_scope_stops_before_scan(tmp_path, monkeypatch):
    script = (Path(__file__).resolve().parents[1] / "reports" /
              "owner_evidence_20261212_r2" / "backup" / "manifest_rencana.py")
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    plan = runpy.run_path(str(script))
    target = tmp_path / "out.json"

    def forbidden(*args, **kwargs):
        pytest.fail("Pemindaian dimulai sebelum pemeriksaan D-01")

    monkeypatch.setattr(Path, "glob", forbidden)
    with pytest.raises(SystemExit, match="D-01: G1-SEALED"):
        plan["main"](target)
    assert not target.exists()
