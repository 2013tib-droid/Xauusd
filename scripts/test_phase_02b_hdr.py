"""Synthetic regression tests for the HDR pilot wiring and commit protection."""
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from scripts import qualify_phase_02b_hdr as hdr
from scripts.audit_phase_02b_ev_r2 import compare_boundaries
from xauusd.data_pipeline import config
from xauusd.data_pipeline.ingest import partitions


def test_acquisition_deduplicates_archives_and_includes_fixed_est_boundaries(tmp_path, monkeypatch):
    calls = []

    def capture(self, part, limiter, *, resume):
        calls.append((self.kind, self.layout, part, limiter, resume))
        return {"status": "synthetic"}

    monkeypatch.setattr(hdr.RawStore, "run_one", capture)
    hdr.acquire_histdata(tmp_path, config.load(config.DEFAULT), ("2020-01", "2020-03"))
    assert [(kind, layout, part) for kind, layout, part, _, _ in calls] == [
        ("m1", "yearly", "2019"), ("m1", "yearly", "2020"),
        ("tick", "monthly", "2019-12"), ("tick", "monthly", "2020-01"),
        ("tick", "monthly", "2020-02"), ("tick", "monthly", "2020-03"),
    ]
    assert len({limiter for _, _, _, limiter, _ in calls}) == 1
    assert all(resume for _, _, _, _, resume in calls)


def test_november_cutoff_and_fixed_est_input_partitions(tmp_path):
    store = hdr.store_for(tmp_path, config.load(config.DEFAULT), "m1", "2026-11")
    assert list(partitions("histdata", "m1", *hdr.month_bounds("2026-11"), store.layout)) == [
        "2026-10", "2026-11",
    ]


def test_pinned_reference_rejects_corruption(tmp_path):
    (tmp_path / hdr.reference_entry()["file"]).write_bytes(b"broken gzip")
    with pytest.raises(ValueError, match="snapshot identity mismatch"):
        hdr.compare_reference(tmp_path, config.load(config.DEFAULT), tmp_path)


def test_dataset_guard_rejects_staged_archive(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "market.zip").write_bytes(b"dummy")
    subprocess.run(["git", "add", "market.zip"], cwd=tmp_path, check=True)
    guard = Path(__file__).with_name("check_dataset_commit.py").resolve()
    env = {key: value for key, value in os.environ.items() if key not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    result = subprocess.run([sys.executable, str(guard)], cwd=tmp_path, env=env,
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert "market.zip" in result.stderr


def test_boundary_diagnostics_intersect_dates_before_subtracting():
    left = pd.to_datetime(["2023-03-01T00:00:00Z", "2023-03-03T00:00:00Z"])
    right = pd.to_datetime(["2023-03-01T00:05:00Z", "2023-03-02T00:00:00Z"])
    result = compare_boundaries(left, right, lambda index: index.normalize())
    assert result["first"]["shared_groups"] == 1
    assert result["first"]["ev_minus_sepaul_minutes"]["0.5"] == -5


def test_cli_refuses_private_root_inside_another_checkout(tmp_path, monkeypatch, capsys):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.setattr(sys, "argv", ["qualify_phase_02b_hdr", "acquire", str(tmp_path / "raw")])
    with pytest.raises(SystemExit) as exit_info:
        hdr.main()
    assert exit_info.value.code == 2
    assert "outside any Git checkout" in capsys.readouterr().err
    assert not (tmp_path / "raw").exists()
