"""L8-ANL-01 ujung-ke-ujung: pytest ``log_cli`` asli → redireksi ``*> $log`` PowerShell asli →
``analisis_l8_log.py``.

Tes unit di ``tests/test_analisis_l8_log.py`` menulis UTF-16 sendiri. Tes ini memakai jalur yang
sama dengan ``uji_l8_native.ps1``: format log_cli paket, ``*>`` (stdout + stderr) dan shell asli,
sehingga encoding, CRLF dan pembungkusan baris oleh PowerShell ikut teruji.

Shell yang tidak terpasang dilewati, kecuali ``XAUUSD_REQUIRE_PS=powershell,pwsh`` (CI Windows)
mewajibkannya: di situ ketiadaan shell adalah kegagalan, bukan skip.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("analisis_l8_log", ROOT / "tools/owner/analisis_l8_log.py")
analisis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analisis)

FORMAT = "%(relativeCreated).0f %(name)s %(message)s"  # identik dengan uji_l8_native.ps1:82
EMITTER = '''
import logging
import sys

W = logging.getLogger("xauusd.realtime.market_data.sdk_worker")


def test_emit():
    W.debug("sdk_startup outcome=READY elapsed_ns=1500000000 budget_ns=10000000000")
    for _ in range(7):
        W.debug("sdk_latency operation=pages recovery=True dispatch_ns=700000 execution_ns=130300000 "
                "serialization_ns=60000 ipc_ns=200000 scheduling_ns=300000 total_ns=131560000")
    W.debug("sdk_latency operation=connect recovery=False dispatch_ns=1 execution_ns=1 "
            "serialization_ns=1 ipc_ns=1 scheduling_ns=1 total_ns=5")
    W.debug("sdk_deadline operation=pages recovery=True phase=execution deadline_ns=150000000 "
            "elapsed_ns=158800000 worker_started_ns=27800000 worker_finished_ns=158100000 "
            "worker_serialized_ns=None generation=1 request=8")
    print("noise on stderr " + "x" * 300, file=sys.stderr)
'''


def shell(name):
    required = {s.strip() for s in os.environ.get("XAUUSD_REQUIRE_PS", "").split(",") if s.strip()}
    path = shutil.which(name)
    if path is None:
        if name in required:
            pytest.fail(f"{name} diwajibkan XAUUSD_REQUIRE_PS tetapi tidak ditemukan")
        pytest.skip(f"{name} tidak terpasang")
    return path


@pytest.mark.parametrize("name", ["powershell", "pwsh"])
def test_real_powershell_redirect_is_analysed(tmp_path, name):
    exe = shell(name)
    (tmp_path / "test_emit_l8.py").write_text(EMITTER, encoding="utf-8")
    log = tmp_path / "bukti" / "idle-dciqa-1.log"
    log.parent.mkdir()
    command = (f"& '{sys.executable}' -m pytest '{tmp_path / 'test_emit_l8.py'}' -q -p no:cacheprovider "
               f"-o log_cli=true --log-cli-level=DEBUG '--log-cli-format={FORMAT}' *> '{log}'; exit $LASTEXITCODE")
    run = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", command], cwd=tmp_path,
                         capture_output=True, text=True, timeout=300,
                         env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"})
    assert run.returncode == 0, run.stdout + run.stderr
    raw = log.read_bytes()
    if name == "powershell":
        # PS 5.1: ``*>`` = Out-File default = UTF-16 LE ber-BOM. Inilah format bukti 15 Des.
        assert raw.startswith(b"\xff\xfe"), raw[:16]
    result = analisis.analyse(log.parent)
    group = result["groups"]["idle"]
    assert group["runs"] == 1
    assert group["admission_ms"]["n"] == 7, analisis.render(result)
    [timeout] = result["timeouts"]
    assert timeout["generation"] == 1 and timeout["recovery_index"] == 8
    assert timeout["verdict"].startswith("ADMISSION")
