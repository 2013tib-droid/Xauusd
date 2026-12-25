"""Sintetis saja: opsi -DelaySeconds pembungkus L8 dan path varian kontrol Helipod.

Tidak memanggil host, preflight, pytest native, MT5 atau jaringan. Pembungkus asli dijalankan di
repo git sementara dengan ``l8_proses.ps1`` tiruan dan ``USERPROFILE`` di tmp. Jeda yang diuji 1 detik.

Shell yang tidak terpasang dilewati, kecuali ``XAUUSD_REQUIRE_PS`` mewajibkannya (pola
``test_l8_log_powershell.py``).
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
OWNER = ROOT / "tools/owner"
WRAP_PATH = OWNER / "l8_tanpa_agen.ps1"
AB_PATH = ROOT / "reports/fase6_20261219/run_ab_helipod.ps1"
AB_12DES = ROOT / "reports/owner_evidence_20261212/dciqa_ab/run_ab.ps1"
WRAP = WRAP_PATH.read_text(encoding="utf8")
PACKAGE = (OWNER / "uji_l8_native.ps1").read_text(encoding="utf8")
CONTROL = (OWNER / "kontrol_helipod.ps1").read_text(encoding="utf8")
AB = AB_PATH.read_text(encoding="utf8")
RUNBOOK = (ROOT / "docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md").read_text(encoding="utf8")
KANDIDAT = "a7fea9020f2fbc3006cd9aa672c1330276ea4216"  # Jalur 1, keputusan owner 24 Des (#210)
K2_LAMA = "44b41c81c2172cb1db05a3d9117e4f86cee7ca30"
BASIS = "060ab84280490f020d7751f6d1f950d6d7136c4f"
# SHA-256 run_ab.ps1 bukti 12 Des (LF). Berubah = bukti diubah, bukan tes yang perlu diperbarui.
AB_12DES_SHA256 = "7d7ddab267980d71291954831198ec620fb8417d1574dcab4359aee678e2760c"

STUB_PROSES = """
function Get-L8ProsesTerlarang { param([object[]]$Proses = @(), [string[]]$AbaikanKategori = @()) return @() }
function Get-L8ProsesDikecualikan { param([object[]]$Proses = @()) return @() }
function Format-L8Temuan { param([object[]]$Temuan = @()) return @() }
"""


def shell(name):
    required = {s.strip() for s in os.environ.get("XAUUSD_REQUIRE_PS", "").split(",") if s.strip()}
    path = shutil.which(name)
    if path is None:
        if name in required:
            pytest.fail(f"{name} diwajibkan XAUUSD_REQUIRE_PS tetapi tidak ditemukan")
        pytest.skip(f"{name} tidak terpasang")
    return path


def runbook_block():
    section = RUNBOOK[RUNBOOK.index("## 5. Helipod"):]
    return section.split("~~~powershell\n", 1)[1].split("~~~", 1)[0]


def dciqa_id(text):
    return re.search(r"'(tests/realtime/test_phase_05c_r3_iqa_delta\.py::\w+)'", text).group(1)


# ---- statis: jalan di semua OS, tanpa shell -----------------------------------------------------

def test_bukti_12des_tidak_berubah():
    data = AB_12DES.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == AB_12DES_SHA256


def test_kontrol_helipod_sama_dengan_rancangan_12des():
    # Tes yang sama dengan run_ab.ps1 dan dengan run kandidat; 10 kontrol, kandidat tetap 30.
    assert dciqa_id(AB_12DES.read_text(encoding="utf8")) == dciqa_id(PACKAGE)
    assert "foreach ($i in 1..10)" in AB_12DES.read_text(encoding="utf8")
    assert "if ($KontrolHelipod -and $i -le 10)" in PACKAGE
    assert f"if ($Ulang -ne 30 -or $Sha -ne '{KANDIDAT}')" in PACKAGE
    assert f"$basis = '{BASIS}'" in CONTROL
    assert "$script:kontrolWt = 'C:\\QuantLab\\wt\\kontrol-060ab8428049'" in CONTROL
    assert "$script:kontrolPy = 'C:\\QuantLab\\venv\\kontrol-060ab8428049\\Scripts\\python.exe'" in CONTROL
    assert '$script:kontrolOut = "C:\\QuantLab\\evidence\\dciqa-ab-$stamp"' in CONTROL
    assert "(3,12,10)" in CONTROL
    # Varian Helipod memanggil pembungkus dari checkout alat, bukan salinan di worktree kandidat.
    assert '& "$PSScriptRoot\\..\\..\\tools\\owner\\l8_tanpa_agen.ps1"' in AB
    assert f"$sha = '{KANDIDAT}'" in AB


def test_semua_pin_pindah_ke_kandidat_baru():
    checklist = (ROOT / "deployment/vps/docs/ACCEPTANCE_CHECKLIST.md").read_text(encoding="utf8")
    for text in (PACKAGE, AB, CONTROL, WRAP, runbook_block()):
        assert K2_LAMA not in text and K2_LAMA[:12] not in text
    for text in (AB, runbook_block()):
        for folder in ("wt", "venv"):
            assert f"C:\\QuantLab\\{folder}\\{KANDIDAT[:12]}" in text
        # Tepat satu SHA kandidat; tidak ada parameter untuk menggantinya.
        assert set(re.findall(r"\b[0-9a-f]{40}\b", text)) - {BASIS} == {KANDIDAT}
    assert "$Sha" not in AB[AB.index("param("):AB.index("$ErrorActionPreference")]
    assert "Helipod dengan kandidat `a7fea90`: jangan pakai blok di atas." in checklist


def test_jeda_tidak_menyentuh_paket_dan_kriteria():
    param_block = PACKAGE[PACKAGE.index("param("):PACKAGE.index(")\n$ErrorActionPreference")]
    assert "DelaySeconds" not in param_block and "DelaySeconds" not in PACKAGE
    argv = WRAP[WRAP.index("$argv = @("):WRAP.index('Note "mulai_pengukuran')]
    assert "DelaySeconds" not in argv
    # Jeda opsional mendahului jeda tenang dan pemeriksaan ulang proses; default 0 tidak tidur.
    assert (WRAP.index('Note "mulai_jeda') < WRAP.index("jeda tenang $TungguTenang")
            < WRAP.index("Periksa-Larangan 'sesudah_jeda'") < WRAP.index('Note "mulai_pengukuran'))
    assert "if ($DelaySeconds -gt 0) { Start-Sleep -Seconds $DelaySeconds" in WRAP
    # Kriteria tetap: idle 0/30 dan deadline recovery 150 ms.
    assert "[int]$Ulang = 30" in WRAP and "[int]$Ulang = 30" in PACKAGE
    assert "RECOVERY_TIMEOUT = 0.15\n" in (ROOT / "xauusd/realtime/market_data/sdk_worker.py").read_text(encoding="utf8")
    assert "GATE_ULANG = 30\n" in (OWNER / "nilai_bukti_l8.py").read_text(encoding="utf8")


def test_runbook_satu_blok_lengkap():
    block = runbook_block()
    # Urutan: checkout alat, kontrol, preflight kandidat, lalu run berjeda.
    order = ["git status --porcelain", "kontrol-060ab8428049", BASIS, "preflight_native.ps1",
             "-File $ab", "-DelaySeconds 90"]
    pos = [block.index(s) for s in order]
    assert pos == sorted(pos)
    assert f"$sha = '{KANDIDAT}'" in block
    assert "C:\\QuantLab\\venv\\kontrol-060ab8428049\\Scripts\\python.exe" in block
    section = RUNBOOK[RUNBOOK.index("## 5. Helipod"):]
    assert "`mulai_jeda delay_seconds=90`" in section and "dalam 90 detik" in section
    assert "150 ms" in section and "0/30" in section and "NO-GO" in section


# ---- PowerShell asli -----------------------------------------------------------------------------

def _repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "tools/owner").mkdir(parents=True)
    for name in ("l8_tanpa_agen.ps1", "uji_l8_native.ps1"):
        shutil.copy(OWNER / name, repo / "tools/owner" / name)
    (repo / "tools/owner/l8_proses.ps1").write_text(STUB_PROSES, encoding="utf8")
    git = ["git", "-c", "user.email=t@t", "-c", "user.name=t", "-c", "core.autocrlf=false"]
    subprocess.run(git + ["init", "-q"], cwd=repo, check=True)
    subprocess.run(git + ["add", "-A"], cwd=repo, check=True)
    subprocess.run(git + ["commit", "-qm", "x"], cwd=repo, check=True)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True,
                         capture_output=True, text=True).stdout.strip()
    home = tmp_path / "home"
    home.mkdir()
    return repo, sha, home


def _notes(home):
    (meta,) = home.glob("xauusd_evidence/l8run_*/pembungkus.txt")
    rows = []
    for line in meta.read_text(encoding="utf-8-sig").splitlines():
        stamp, _, text = line.partition(" | ")
        rows.append((datetime.fromisoformat(stamp[:26].rstrip("Z")), text))
    return rows


def _find(rows, prefix):
    hits = [i for i, (_, text) in enumerate(rows) if text.startswith(prefix)]
    assert len(hits) == 1, (prefix, rows)
    return hits[0]


@pytest.mark.parametrize("name", ["powershell", "pwsh"])
@pytest.mark.parametrize("delay", [0, 1])
def test_uji_kering_mencatat_jeda(tmp_path, name, delay):
    exe = shell(name)
    repo, sha, home = _repo(tmp_path)
    env = dict(os.environ, USERPROFILE=str(home))
    r = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "tools/owner/l8_tanpa_agen.ps1",
                        "-Sha", sha, "-Venv", "x", "-ReviewRef", "r", "-EdrL8Ref", "e", "-TungguTenang", "0",
                        "-DelaySeconds", str(delay), "-UjiKering"],
                       cwd=repo, env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    rows = _notes(home)
    start = _find(rows, f"mulai_jeda delay_seconds={delay}")
    calm = _find(rows, "jeda tenang 0 dtk")
    assert start < calm
    gap = (rows[calm][0] - rows[start][0]).total_seconds()
    assert gap >= delay - 0.05
    if delay == 0:
        assert gap < 1
    # Uji kering tidak pernah mencapai pengukuran.
    assert not any(text.startswith("mulai_pengukuran") for _, text in rows)


@pytest.mark.skipif(sys.platform == "win32", reason="Start-Process memakai powershell.exe System32, tidak bisa ditiru")
def test_pengukuran_sesudah_jeda_dan_argumen_paket(tmp_path):
    exe = shell("pwsh")
    repo, sha, home = _repo(tmp_path)
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "powershell.exe").write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ARGV_OUT"\nexit 0\n')
    (fake / "powershell.exe").chmod(0o755)
    argv_out = tmp_path / "argv.txt"
    env = dict(os.environ, USERPROFILE=str(home), ARGV_OUT=str(argv_out),
               PATH=f"{fake}{os.pathsep}{os.environ['PATH']}")
    r = subprocess.run([exe, "-NoProfile", "-File", "tools/owner/l8_tanpa_agen.ps1", "-Sha", sha, "-Venv", "x",
                        "-ReviewRef", "r", "-EdrL8Ref", "e", "-TungguTenang", "0", "-DelaySeconds", "1",
                        "-KontrolHelipod"],
                       cwd=repo, env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    rows = _notes(home)
    start, measure = _find(rows, "mulai_jeda delay_seconds=1"), _find(rows, "mulai_pengukuran")
    assert start < _find(rows, "jeda tenang") < _find(rows, "proses_terlarang_sesudah_jeda") < measure
    assert (rows[measure][0] - rows[start][0]).total_seconds() >= 0.95
    assert measure < _find(rows, "paket_l8_exit=0")
    args = argv_out.read_text().split()
    assert args[args.index("-Sha") + 1] == sha and args[args.index("-Ulang") + 1] == "30"
    assert args[-1] == "-KontrolHelipod" and not any("Delay" in a for a in args)


@pytest.mark.parametrize("name", ["powershell", "pwsh"])
@pytest.mark.parametrize("bad", ["-1", "2147484", "abc"])
def test_delay_tidak_sah_ditolak_sebelum_apa_pun(tmp_path, name, bad):
    exe = shell(name)
    env = dict(os.environ, USERPROFILE=str(tmp_path))
    calls = [
        [str(WRAP_PATH), "-Sha", KANDIDAT, "-Venv", "x"],
        [str(AB_PATH), "-ReviewRef", "r", "-EdrL8Ref", "e", "-Node", "n"],
    ]
    for call in calls:
        r = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", *call, "-DelaySeconds", bad],
                           cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)
        assert r.returncode != 0
        assert "DelaySeconds" in r.stdout + r.stderr
    # PowerShell di Windows dapat membuat AppData di USERPROFILE meski memakai -NoProfile.
    unexpected = [
        entry for entry in tmp_path.iterdir()
        if not (os.name == "nt" and entry.name == "AppData" and entry.is_dir())
    ]
    assert unexpected == []


@pytest.mark.parametrize("name", ["powershell", "pwsh"])
@pytest.mark.parametrize("sha, ulang, diterima", [
    (KANDIDAT, 30, True),
    (KANDIDAT, 29, False),
    (KANDIDAT, 31, False),
    (K2_LAMA, 30, False),
    (BASIS, 30, False),
    (KANDIDAT[:-1] + "7", 30, False),
])
def test_penjaga_kontrol_hanya_menerima_kandidat(name, sha, ulang, diterima):
    # Baris penjaga asli dari paket; penolakan terjadi sebelum kontrol diinisialisasi.
    (guard,) = [line for line in PACKAGE.splitlines() if "$Ulang -ne 30" in line]
    assert PACKAGE.index(guard) < PACKAGE.index("Initialize-Kontrol")
    r = subprocess.run([shell(name), "-NoProfile", "-Command", f"$Sha = '{sha}'; $Ulang = {ulang}; {guard}; 'LANJUT'"],
                       capture_output=True, text=True, timeout=60)
    assert ("LANJUT" in r.stdout) is diterima, r.stdout + r.stderr
    assert (r.returncode == 0) is diterima


@pytest.mark.parametrize("name", ["powershell", "pwsh"])
def test_blok_runbook_terurai(name):
    exe = shell(name)
    code = ("$e = $null; $null = [System.Management.Automation.Language.Parser]::ParseInput($env:BLOK, [ref]$null, [ref]$e); "
            "if ($e.Count) { $e | ForEach-Object { $_.Message }; exit 1 }")
    r = subprocess.run([exe, "-NoProfile", "-Command", code], env=dict(os.environ, BLOK=runbook_block()),
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
