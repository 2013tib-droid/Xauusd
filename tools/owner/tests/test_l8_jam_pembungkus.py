"""Catatan boot dan offset di pembungkus L8 (syarat owner untuk V1b-MB). Sintetis: jam host tidak dibaca.

Fungsi aslinya dijalankan dengan ``w32tm``, ``Get-WinEvent`` dan ``Start-Sleep`` tiruan. Keluarannya lalu
dibaca penilai, supaya format kedua sisi tidak bisa berpisah diam-diam.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

WRAP = (Path(__file__).resolve().parents[1] / "l8_tanpa_agen.ps1").read_text(encoding="utf8")
FUNGSI = WRAP[WRAP.index("function Baca-JamSebelumPengukuran {"):WRAP.index("$temuanAwal = Periksa-Larangan 'awal'")]
MOCK = """
$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest
$global:panggil = 0
function Start-Sleep { param($Seconds) Write-Host "TIDUR $Seconds" }
function Get-WinEvent { [CmdletBinding()] param($FilterHashtable, $MaxEvents)
  if ($FilterHashtable.Id -ne 12 -or $FilterHashtable.ProviderName -ne 'Microsoft-Windows-Kernel-General' -or $MaxEvents -ne 1) { throw 'QUERY_SALAH' }
  if ('@EVENT@' -eq 'gagal') { throw 'tidak ada event' }
  [pscustomobject]@{ TimeCreated = [DateTime]::SpecifyKind([DateTime]'2026-12-28T01:00:00.1234567', 'Utc').ToLocalTime() } }
function w32tm {
  if ($args[0] -eq '/query' -and $args[1] -eq '/status') { $global:LASTEXITCODE = 0; return @('Leap Indicator: 0(no warning)', 'Source: @SOURCE@ ', 'Poll Interval: 6') }
  if ($args[0] -ne '/stripchart' -or $args -notcontains '/samples:1' -or $args -notcontains '/dataonly') { throw "PERINTAH_TIDAK_BOLEH $args" }
  Write-Host "PEER $($args[1])"
  $jawab = @(@STRIP@)[$global:panggil]; $global:panggil++
  $global:LASTEXITCODE = 0
  return @('Tracking x', 'The current time is x.', "09:00:00, $jawab")
}
"""


@pytest.mark.parametrize("name", ["powershell", "pwsh"])
@pytest.mark.parametrize("event, source, strip, harap, tidur", [
    ("ada", "time1.example.com,0x1", ["+00.0123456s"], "sumber=time1.example.com offset_s=+00.0123456 percobaan=1", 0),
    ("ada", "time1.example.com,0x1", ["-00,2500000s"], "sumber=time1.example.com offset_s=-00.2500000 percobaan=1", 0),
    # Hanya sampel kosong yang diulang. Nilai buruk yang terukur tidak pernah diganti sampel berikutnya.
    ("ada", "time1.example.com,0x1", ["error: 0x800705B4", "+00.5000000s", "+00.0000001s"], "sumber=time1.example.com offset_s=+00.5000000 percobaan=2", 1),
    ("ada", "time1.example.com,0x1", ["error: 0x800705B4"] * 3, "sumber=time1.example.com offset_s=TIDAK_TERUKUR percobaan=3", 2),
    ("gagal", "time1.example.com,0x1", ["+00.0100000s"], "sumber=time1.example.com offset_s=+00.0100000 percobaan=1", 0),
])
def test_catatan_jam(name, event, source, strip, harap, tidur):
    if not shutil.which(name):
        if name in os.environ.get("XAUUSD_REQUIRE_PS", "").split(","):
            pytest.fail(f"{name} wajib ada")
        pytest.skip(name)
    mock = (MOCK.replace("@EVENT@", event).replace("@SOURCE@", source)
            .replace("@STRIP@", ", ".join(f"'{s}'" for s in strip)))
    r = subprocess.run([shutil.which(name), "-NoProfile", "-Command", mock + FUNGSI + '\n"HASIL $(Baca-JamSebelumPengukuran)"'],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    boot = "TIDAK_TERUKUR" if event == "gagal" else "2026-12-28T01:00:00.1234567Z"
    assert f"HASIL event12_utc={boot} {harap}\n" in r.stdout.replace("\r\n", "\n"), r.stdout + r.stderr
    assert r.stdout.count("TIDUR 5") == tidur
    assert set(re.findall(r"PEER (\S+)", r.stdout)) == {"/computer:time1.example.com"}


def test_pencatatan_tidak_mengubah_jam_dan_kriteria():
    assert not re.search(r"/resync|/config|Set-Date|Set-Service|Restart-Service|sc\.exe config", WRAP)
    # Hanya dicatat: hasilnya tidak dipakai pembungkus untuk menolak, mengulang atau meluluskan run.
    assert WRAP.count("Baca-JamSebelumPengukuran") == 2
    assert "[int]$Ulang = 30" in WRAP
