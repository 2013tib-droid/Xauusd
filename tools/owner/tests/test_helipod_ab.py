"""Sintetis saja. Tidak memanggil host, preflight, sleep atau pytest native."""
import shutil
import subprocess
from pathlib import Path

import pytest

OWNER = Path(__file__).resolve().parents[1]
WRAP = (OWNER / "l8_tanpa_agen.ps1").read_text(encoding="utf8")
PACKAGE = (OWNER / "uji_l8_native.ps1").read_text(encoding="utf8")
CONTROL = (OWNER / "kontrol_helipod.ps1").read_text(encoding="utf8")
AB = (OWNER.parents[1] / "reports/fase6_20261219/run_ab_helipod.ps1").read_text(encoding="utf8")


def test_paths_and_forwarding():
    for folder in ("wt", "venv"):
        assert rf"C:\QuantLab\{folder}\kontrol-060ab8428049" in CONTROL
        assert rf"C:\QuantLab\{folder}\a7fea9020f2f" in AB
    assert r"C:\QuantLab\evidence\dciqa-ab-" in CONTROL
    assert "060ab84280490f020d7751f6d1f950d6d7136c4f" in CONTROL
    assert "-DelaySeconds $DelaySeconds -KontrolHelipod" in AB
    for script in (AB, WRAP):
        assert "[ValidateRange(0,2147483)][int]$DelaySeconds = 0" in script
    assert WRAP.index("mulai_jeda") < WRAP.index("mulai_pengukuran") < WRAP.index("Start-Process -FilePath")


@pytest.mark.parametrize("shell", ["powershell", "pwsh"])
def test_delay_and_schedule(shell):
    if not shutil.which(shell):
        pytest.skip(shell)
    delay = WRAP[WRAP.index('Note "mulai_jeda'):WRAP.index('Note "jeda tenang')]
    loop = PACKAGE[PACKAGE.index("$fails = 0"):PACKAGE.index("$step1 =")]
    code = """
    $ErrorActionPreference = 'Stop'
    function Note($m) {}
    function Say($m) {}
    function Start-Sleep($Seconds) { "delay $Seconds" }
    foreach ($DelaySeconds in 0, 37) {
    """ + delay + """
    }
    $KontrolHelipod = $true
    $Ulang = 30
    $kontrolFails = 0
    $summary = New-Object System.Collections.Generic.List[string]
    function Invoke-Kontrol($i) { Write-Host "K$i"; return 1 }
    function Invoke-Run($tag, $targets) { Write-Host $tag; return @{Code=0; Orphans=0} }
    """ + loop + """
    if ($kontrolFails -ne 10 -or $fails -ne 0) { throw 'skor tercampur' }
    """
    result = subprocess.run([shell, "-NoProfile", "-Command", code], check=True,
                            capture_output=True, text=True)
    expected = ["delay 37"]
    for i in range(1, 31):
        if i <= 10:
            expected.append(f"K{i}")
        expected.append(f"idle-dciqa-{i}")
    assert result.stdout.splitlines() == expected
