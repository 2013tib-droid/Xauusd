"""LS-IQA-04: entry point CLI replay di bawah pin tzdata yang sama dengan konfigurasi."""
import importlib.metadata
import subprocess
import sys

import yaml

import lsiqa


def test_04_workflow_pin_matches_config():
    config = yaml.safe_load((lsiqa.CANDIDATE / "configs" / "historical_data.yaml").read_text())
    workflow = (lsiqa.CANDIDATE / ".github" / "workflows" / "phase-02b-low-storage.yml").read_text()
    assert f'"tzdata=={config["timezone_database"]}"' in workflow
    assert "tzdata==2025.2" not in workflow
    assert importlib.metadata.version("tzdata") == config["timezone_database"]


def test_04_partition_path_imports_without_posix_ingestion():
    """Simulasikan host tanpa `fcntl`: modul replay harus bisa diimpor dan jalur partisi tidak
    menarik modul ingest HistData."""
    code = ("import sys; sys.modules['fcntl'] = None\n"
            "import scripts.replay_historical_pilot as r\n"
            "assert 'xauusd.data_pipeline.ingest' not in sys.modules\n"
            "assert 'xauusd.data_pipeline.cli' not in sys.modules\n"
            "print('ok')\n")
    done = subprocess.run([sys.executable, "-c", code], cwd=lsiqa.CANDIDATE, capture_output=True, text=True)
    assert done.returncode == 0 and done.stdout.strip() == "ok", done.stderr[-2000:]
