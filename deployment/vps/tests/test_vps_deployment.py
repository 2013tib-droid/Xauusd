"""Uji sintetis paket deployment Windows VPS (Paket C).

Tidak menyentuh sistem: skrip PowerShell dijalankan dalam mode simulasi (QUANTLAB_VPS_FACTS) atau
dry-run, kecuali rotasi log dan manifest yang memakai folder sementara. Tes yang butuh `pwsh` dilewati
bila PowerShell tidak terpasang; tes statis selalu jalan.

    python3 -m pytest deployment/vps/tests -q
"""

from datetime import datetime, timedelta, timezone

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
VPS = ROOT / "deployment" / "vps"
SCRIPTS = VPS / "scripts"
PWSH = shutil.which("pwsh")
needs_pwsh = pytest.mark.skipif(PWSH is None, reason="pwsh tidak terpasang")
SHA = "963f084573564c11e21d97a2a9579061353c1d53"

sys.path.insert(0, str(ROOT))
from scripts.check_secrets_tracked import COMPILED, EXTRA_NAMES  # noqa: E402
from scripts.low_storage.scan_drive_secrets import SECRET_NAME  # noqa: E402


# ----------------------------------------------------------------------------- helper

def write_config(tmp, template="vps.config.example.psd1", **over):
    paths = {k: str(tmp / k.lower()) for k in
             ("Root", "Repo", "Worktrees", "Venvs", "Python", "Downloads", "State", "Logs", "Evidence", "Data")}
    for p in paths.values():
        Path(p).mkdir(parents=True, exist_ok=True)
    text = (VPS / "config" / template).read_text(encoding="utf-8")
    for key, value in paths.items():
        text = re.sub(rf"(\n\s+{key}\s+= )'[^']*'", lambda m: f"{m.group(1)}'{value}'", text, count=1)
    text = text.replace("Sha    = ''", f"Sha    = '{over.pop('sha', SHA)}'")
    for needle, repl in over.pop("replace", []):
        assert needle in text, needle
        text = text.replace(needle, repl, 1)
    cfg = tmp / "vps.config.psd1"
    cfg.write_text(text, encoding="utf-8")
    return cfg, {k: Path(v) for k, v in paths.items()}


def compliant_facts():
    f = {
        "UtcNow": "2026-12-16T03:00:00Z", "OsBuild": 20348, "OsArch": "AMD64", "OsProductType": 3,
        "LogicalCpu": 4, "RamGiB": 7.8, "SystemFreeGiB": 90, "DataFreeGiB": 180, "DataFileSystem": "NTFS",
        "DataOnSystemVolume": False,
        "ServiceUserExists": True, "ServiceUserIsAdmin": False, "ServiceUserHasBatchLogonRight": True,
        "StandbyTimeoutAcMin": 0, "HibernateEnabled": False, "W32TimeStartType": "Automatic",
        "W32TimeDelayedStart": False, "W32TimeNtpServer": "time.windows.com,0x9 pool.ntp.org,0x9",
        "W32TimeType": "NTP", "W32TimeSpecialPollInterval": 900, "VmIcTimeProviderEnabled": False,
        "WuAUOptions": 3, "WuNoAutoReboot": 1, "RdpNla": 1, "InboundDashboardRules": [],
        "PythonVersion": "3.12.10 AMD64", "NodeVersion": "v22.24.0", "GitVersion": "2.47.1", "WorktreeHead": SHA, "WorktreeDirty": False,
        "VenvState": "ok", "CurrentPointerSha": SHA, "Mt5Signature": "Valid|CN=MetaQuotes Ltd., O=MetaQuotes Ltd.",
        "Mt5FileVersion": "5.0.0.6380", "Task_Health": "enabled", "Task_LogRotate": "enabled",
        "Task_Collector": "disabled", "Task_MT5Terminal": "disabled",
        # jam, collector, health
        "W32TimeStatus": "Leap Indicator: 0(no warning)\nStratum: 3\nSource: time.windows.com,0x9\n",
        "ClockOffsetS": 0.012, "LastBootUtc": "2026-12-15T20:00:00Z", "Mt5Running": True,
        "DataFreeMiB": 180000, "JournalClockTrust": "OK", "JournalMiB": 100, "CollectorMemoryMiB": -1,
        "CollectorLogAgeMinutes": 1, "RebootPending": False, "CollectorAlive": False, "PreflightExit": 0,
    }
    for k in ("Root", "Repo", "Worktrees", "Venvs", "Python", "Downloads", "State", "Logs", "Evidence", "Data"):
        f[f"Dir_{k}"] = "private"
    return f


def fresh_facts():
    f = compliant_facts()
    f.update({"ServiceUserExists": False, "ServiceUserHasBatchLogonRight": False, "StandbyTimeoutAcMin": 30, "HibernateEnabled": True,
              "W32TimeStartType": "Manual", "W32TimeType": "NT5DS", "W32TimeNtpServer": "time.windows.com,0x9",
              "W32TimeSpecialPollInterval": 604800, "WuAUOptions": None, "WuNoAutoReboot": None,
              "PythonVersion": "", "NodeVersion": "", "WorktreeHead": "", "VenvState": "missing", "CurrentPointerSha": "",
              "Mt5Signature": "missing", "Mt5FileVersion": "", "Task_Health": "missing", "Task_LogRotate": "missing",
              "Task_Collector": "missing", "Task_MT5Terminal": "missing"})
    for k in ("Root", "Repo", "Worktrees", "Venvs", "Python", "Downloads", "State", "Logs", "Evidence", "Data"):
        f[f"Dir_{k}"] = "missing"
    return f


def run_ps(tmp, script, *args, facts=None, engine=PWSH):
    env = dict(os.environ)
    if engine and Path(engine).name.lower() == "powershell.exe":
        # CI starts Python from pwsh 7. Let Windows PowerShell 5.1 find its own modules.
        env = {k: v for k, v in env.items() if k.lower() != "psmodulepath"}
    env.pop("QUANTLAB_VPS_FACTS", None)
    if facts is not None:
        fp = tmp / f"facts-{time.monotonic_ns()}.json"
        fp.write_text(json.dumps(facts), encoding="utf-8")
        env["QUANTLAB_VPS_FACTS"] = str(fp)
    proc = subprocess.run([engine, "-NoProfile", "-NonInteractive", "-File", str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True, env=env, cwd=tmp, timeout=180)
    return proc.returncode, proc.stdout + proc.stderr


def tags(out, tag):
    return [line for line in out.splitlines() if line.startswith(f"[{tag}]")]


# ----------------------------------------------------------------------------- statis

PS_FILES = sorted(SCRIPTS.glob("*.ps*1"))


def test_inventory_lengkap():
    names = {p.name for p in PS_FILES}
    assert {"QuantLabVps.psm1", "Deploy-QuantLabVps.ps1", "Start-QuantLabCollector.ps1", "Stop-QuantLabServices.ps1",
            "Watch-QuantLabHealth.ps1", "Invoke-QuantLabLogRotation.ps1", "New-QuantLabManifest.ps1",
            "Test-QuantLabManifest.ps1", "Measure-QuantLabClock.ps1", "Test-QuantLabVpsAcceptance.ps1",
            "Remove-QuantLabVps.ps1"} <= names


def test_tanpa_kredensial_tertanam():
    for path in sorted(VPS.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        rel = path.relative_to(ROOT).as_posix()
        assert not SECRET_NAME.search(rel.encode()) and not EXTRA_NAMES.search(rel), rel
        if path.suffix == ".py":
            continue  # berkas uji memuat pola sebagai fixture penolakan
        data = path.read_bytes()
        assert not any(p.search(data) for p in COMPILED), rel
        text = data.decode("utf-8")
        assert "ConvertTo-SecureString" not in text, rel
        assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}", text), rel


def test_skrip_pengubah_dry_run_default():
    for name in ("Deploy-QuantLabVps.ps1", "Start-QuantLabCollector.ps1", "Stop-QuantLabServices.ps1",
                 "Invoke-QuantLabLogRotation.ps1", "Remove-QuantLabVps.ps1"):
        text = (SCRIPTS / name).read_text(encoding="utf-8")
        assert re.search(r"\[switch\]\$Apply\b", text), name
        assert not re.search(r"\$Apply\s*=\s*\$true", text, re.I), name


def test_lock_python_terpatok_dan_ber_hash():
    lock = (VPS / "pins" / "requirements-vps-win-py312.lock.txt").read_text(encoding="utf-8")
    entries = re.findall(r"^([A-Za-z0-9._-]+)==(\S+) \\\n    --hash=sha256:([0-9a-f]{64})$", lock, re.M)
    body = [line for line in lock.splitlines() if line and not line.startswith("#")]
    assert len(entries) * 2 == len(body) == 88
    names = {n.lower().replace("_", "-") for n, _, _ in entries}
    assert len(names) == len(entries), "nama paket duplikat"
    for req in ("requirements-data.txt", "requirements-realtime.txt", "requirements-drive-oauth.txt",
                "requirements-low-storage-backup.txt"):
        for line in (ROOT / req).read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].split(";")[0].strip()
            if not line:
                continue
            name, version = line.split("==")
            assert (name.lower().replace("_", "-"), version) in {(n.lower().replace("_", "-"), v) for n, v, _ in entries}, line
    versions = {n.lower().replace("_", "-"): v for n, v, _ in entries}
    assert {name: versions.get(name) for name in ("metatrader5", "pywin32", "colorama", "google-auth")} == {
        "metatrader5": "5.0.6231", "pywin32": "311", "colorama": "0.4.6", "google-auth": "2.63.6",
    }


def test_backup_receipt_dependencies_and_synthetic_signature():
    """Uji impor malas verifier B7, bukan hanya import modul yang tidak memuat crypto."""
    from importlib.metadata import version
    import google.auth
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from nacl.bindings import crypto_core_ed25519_is_valid_point
    from scripts.low_storage.backup import BackupTrust, verify_receipt
    from scripts.low_storage.storage import canonical

    assert version("cryptography") == "50.0.0"
    assert version("PyNaCl") == "1.6.2"
    assert version("google-auth") == "2.63.6"
    assert google.auth.__version__ == "2.63.6"
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes_raw()
    assert crypto_core_ed25519_is_valid_point(public)
    trust = BackupTrust("arn:aws:s3:::synthetic-vault", "123456789012", "aws-s3", public)
    now = int(time.time())
    records = [{"id": "synthetic", "bytes": 3, "sha256": hashlib.sha256(b"abc").hexdigest()}]
    receipt = {"schema": 2, "source_provider": "google-drive", "source_account_id": "primary-test",
               "source_destination_id": "folder-test", "destination_id": trust.destination_id,
               "account_id": trust.account_id, "failure_domain": trust.failure_domain,
               "primary_access_disabled": True, "provenance_ref": "synthetic-only", "restore_run_id": "test-1",
               "restored_at": now, "expires_at": now + 60,
               "restored": {"synthetic": {"bytes": 3, "sha256": records[0]["sha256"]}}}
    signed = {"receipt": receipt, "ed25519": key.sign(canonical(receipt)).hex()}
    assert verify_receipt(signed, trust, "primary-test", "folder-test", records) is not None
    signed["ed25519"] = "00" * 64
    assert verify_receipt(signed, trust, "primary-test", "folder-test", records) is None


def test_config_python_hash_sama_dengan_laporan():
    cfg = (VPS / "config" / "vps.config.example.psd1").read_text(encoding="utf-8")
    report = (ROOT / "reports" / "DELIVERY_C_VPS_20261216.md").read_text(encoding="utf-8")
    sha = re.search(r"Sha256\s+= '([0-9a-f]{64})'", cfg).group(1)
    assert sha == "0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8"
    assert sha in report


# ----------------------------------------------------------------------------- pwsh: sintaks

@needs_pwsh
def test_sintaks_dan_kompatibilitas_ps51(tmp_path):
    checker = tmp_path / "check.ps1"
    checker.write_text(r'''
param([string[]]$Files)
$bad = 0
foreach ($f in $Files) {
  $tok = $null; $err = $null
  $ast = [System.Management.Automation.Language.Parser]::ParseFile($f, [ref]$tok, [ref]$err)
  foreach ($e in $err) { Write-Output "PARSE $f $($e.Message)"; $bad++ }
  $seven = $ast.FindAll({ param($n)
      $n.GetType().Name -in @('TernaryExpressionAst', 'PipelineChainAst') -or
      ($n -is [System.Management.Automation.Language.BinaryExpressionAst] -and $n.Operator.ToString() -eq 'QuestionQuestion') -or
      ($n -is [System.Management.Automation.Language.AssignmentStatementAst] -and $n.Operator.ToString() -eq 'QuestionQuestionEquals') -or
      ($n -is [System.Management.Automation.Language.MemberExpressionAst] -and $n.NullConditional)
  }, $true)
  foreach ($n in $seven) { Write-Output "PS7ONLY $f $($n.Extent.StartLineNumber)"; $bad++ }
  foreach ($t in $tok) { if ($t.Text -match '^-(Parallel|AsHashtable)$') { Write-Output "PS7PARAM $f $($t.Text)"; $bad++ } }
}
exit $bad
''', encoding="utf-8")
    proc = subprocess.run([PWSH, "-NoProfile", "-File", str(checker), *map(str, PS_FILES)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout


# ----------------------------------------------------------------------------- pwsh: deploy

@needs_pwsh
def test_deploy_host_baru_hanya_rencana(tmp_path):
    cfg, _ = write_config(tmp_path)
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=fresh_facts())
    assert code == 1, out  # MT5 belum dipasang owner = gate S14 GAGAL
    assert not tags(out, "UBAH")
    assert len(tags(out, "RENCANA")) == 25, out  # 23 + S10b Node (build dist suite penuh V3) + S04c hak batch
    assert any(" S10b " in line for line in tags(out, "RENCANA")), out
    assert [l for l in tags(out, "GAGAL")] == [l for l in tags(out, "GAGAL") if " S14 " in l] and len(tags(out, "GAGAL")) == 1


@needs_pwsh
def test_deploy_idempotent_pada_host_sesuai(tmp_path):
    cfg, _ = write_config(tmp_path)
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=compliant_facts())
    assert code == 0, out
    assert not tags(out, "RENCANA") and not tags(out, "GAGAL") and not tags(out, "UBAH")
    assert "sesuai=33 rencana=0 diubah=0 gagal=0" in out  # 31 + S10b + S04c


@needs_pwsh
def test_deploy_dry_run_dengan_rencana_exit_10(tmp_path):
    cfg, _ = write_config(tmp_path)
    facts = compliant_facts()
    facts["W32TimeStartType"] = "Manual"
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 10, out
    assert len(tags(out, "RENCANA")) == 1 and " S07 " in tags(out, "RENCANA")[0]


@needs_pwsh
@pytest.mark.parametrize("change,step", [
    ({"RamGiB": 5.8}, "S02"), ({"LogicalCpu": 1}, "S02"), ({"DataFileSystem": "FAT32"}, "S03"),
    ({"OsProductType": 1}, "S01"), ({"OsBuild": 19045}, "S01"), ({"ServiceUserIsAdmin": True}, "S04b"),
    ({"InboundDashboardRules": ["dashboard 3000"]}, "S09b"), ({"GitVersion": ""}, "S11"),
    ({"Mt5Signature": "NotSigned|"}, "S14"), ({"Mt5Signature": "Valid|CN=Other Corp"}, "S14"),
])
def test_deploy_gate_menolak(tmp_path, change, step):
    cfg, _ = write_config(tmp_path)
    facts = compliant_facts()
    facts.update(change)
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 1, out
    assert any(f" {step} " in line for line in tags(out, "GAGAL")), out


@needs_pwsh
def test_deploy_tanpa_sha_tidak_membuat_worktree_atau_tugas(tmp_path):
    cfg, _ = write_config(tmp_path, sha="")
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=compliant_facts())
    assert code == 1
    assert any(" S12 " in l for l in tags(out, "GAGAL"))
    assert " S13 " not in out and " S15 " not in out


@needs_pwsh
def test_simulasi_menolak_apply(tmp_path):
    cfg, _ = write_config(tmp_path)
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, "-Apply", facts=compliant_facts())
    assert code != 0 and "SIMULATION_REFUSES_APPLY" in out


@needs_pwsh
@pytest.mark.parametrize("needle,repl", [
    ("ServiceUser = 'quantlab'", "ServiceUser = 'quantlab'\n        Password = 'Rahasia123'"),
    ("FetchRef = 'main'", "FetchRef = 'main'\n        Owner = 'seseorang@contoh.co.id'"),
    # Dirangkai saat runtime agar berkas uji sendiri tidak memicu check_secrets_tracked.
    ("FetchRef = 'main'", "FetchRef = 'main'\n        Token = '" + "ya29" + ".abcdefghijklmnopqrstuvwxyz'"),
])
def test_config_berisi_rahasia_ditolak(tmp_path, needle, repl):
    cfg, _ = write_config(tmp_path, replace=[(needle, repl)])
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=compliant_facts())
    assert code != 0 and "CONFIG_REFUSED_SECRET_PATTERN" in out


def _drop_node_block(cfg):
    text = cfg.read_text(encoding="utf-8")
    new, n = re.subn(r"\n    Node = @\{.*?\n    \}\n", "\n", text, count=1, flags=re.S)
    assert n == 1
    cfg.write_text(new, encoding="utf-8")


@needs_pwsh
def test_config_tanpa_blok_node_ditolak_sebelum_langkah_apa_pun(tmp_path):
    # VPS-CFG-01: config produksi dari template lama (tanpa S10b) dulu baru gagal di S10b dengan
    # "Cannot bind argument to parameter 'Path'". Sekarang ditolak di awal dan menyebut kunci yang hilang.
    cfg, _ = write_config(tmp_path)
    _drop_node_block(cfg)
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=compliant_facts())
    flat = re.sub(r"\s+", " ", out)  # pwsh membungkus pesan exception
    assert code != 0 and "CONFIG_MISSING_KEYS Node (salin blok yang hilang dari" in flat
    assert "vps.config.example.psd1" in flat
    assert not tags(out, "SESUAI") and not tags(out, "RENCANA") and "Cannot bind argument" not in out


@needs_pwsh
def test_config_kunci_bersarang_hilang_ditolak_kunci_tambahan_dibiarkan(tmp_path):
    cfg, _ = write_config(tmp_path, replace=[("FetchRef = 'main'", "FetchRef = 'main'\n        Catatan = 'lokal'")])
    text = cfg.read_text(encoding="utf-8")
    cfg.write_text(re.sub(r"\n\s+Sha256\s+= '4263b6f7[0-9a-f]+'", "", text, count=1), encoding="utf-8")
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=compliant_facts())
    assert code != 0 and "CONFIG_MISSING_KEYS Node.Sha256 (" in re.sub(r"\s+", " ", out)
    cfg2, _ = write_config(tmp_path / "b", replace=[("FetchRef = 'main'", "FetchRef = 'main'\n        Catatan = 'lokal'")])
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg2, facts=compliant_facts())
    assert code == 0 and "CONFIG_MISSING_KEYS" not in out


# ----------------------------------------------------------------------------- S02/S03 dilonggarkan owner (19 Des 2026)

VOLUME_TUNGGAL = "vps.config.volume-tunggal.example.psd1"


def helipod_facts():
    """Fakta Helipod dari laporan VPS 18 Des: 2 vCPU, RAM 8 GB, satu disk 80 GB, C: bebas 49,9 GiB, tanpa D:."""
    f = compliant_facts()
    f.update({"LogicalCpu": 2, "RamGiB": 7.99, "SystemFreeGiB": 49.9, "DataOnSystemVolume": True,
              "DataFreeGiB": 49.9, "DataFileSystem": "NTFS"})
    return f


def _psd1_values(text):
    """Pasangan (blok, kunci, nilai) tanpa komentar, untuk membandingkan dua config."""
    out, stack = [], []
    for raw in text.splitlines():
        line = raw
        for i, ch in enumerate(raw):  # potong komentar '#' yang tidak berada di dalam string '...'
            if ch == "#" and raw[:i].count("'") % 2 == 0:
                line = raw[:i]
                break
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^(\w+)\s*=\s*@\{$", s)
        if m:
            stack.append(m.group(1))
            continue
        if s == "}":
            if stack:
                stack.pop()
            continue
        m = re.match(r"^(\w+)\s*=\s*(.+)$", s)
        if m:
            out.append((".".join(stack), m.group(1), m.group(2).strip()))
    return out


def test_volume_tunggal_config_hanya_beda_ambang_yang_diputuskan():
    base = _psd1_values((VPS / "config" / "vps.config.example.psd1").read_text(encoding="utf-8"))
    tunggal = _psd1_values((VPS / "config" / VOLUME_TUNGGAL).read_text(encoding="utf-8"))
    assert [(b, k) for b, k, _ in base] == [(b, k) for b, k, _ in tunggal], "kunci/urutan config menyimpang"
    beda = {(b, k): (vb, vt) for (b, k, vb), (_, _, vt) in zip(base, tunggal) if vb != vt}
    assert beda == {
        ("Paths", "Data"): ("'D:\\QuantLabData'", "'C:\\QuantLab\\data'"),
        ("Requirements", "MinDataFreeGiB"): ("100", "42"),
        ("Health", "WarnDataFreeGiB"): ("60", "35"),
    }
    values = {(b, k): v for b, k, v in base}
    assert values[("Requirements", "MinLogicalCpu")] == "2"
    assert values[("Requirements", "MinSystemFreeGiB")] == "40"   # preflight L8 C: >= 40 GiB tidak diubah
    assert values[("Collector", "MinFreeMiB")] == "20480" and values[("Health", "CritDataFreeGiB")] == "25"
    assert values[("Health", "CritSystemFreeGiB")] == "20"


def test_volume_tunggal_angka_sesuai_model_kapasitas():
    # reports/RESOURCE_OPTIMIZATION.md: M = 21,1 + 2,42n. Keputusan owner 19 Des 2026 (log v2.05): ambang data
    # 46 -> 42 GiB, sehingga n yang dijamin turun dari 10 (lokal 3 + Drive 7 = 45,30) ke 8 hari kumulatif.
    report = (ROOT / "reports" / "RESOURCE_OPTIMIZATION.md").read_text(encoding="utf-8")
    assert "M = 21,1 + 2,42n" in report and "| 3 | 28,36 / 100 | 35,62 / 100 | 45,30 / 100 |" in report

    def model(n):
        return 21.1 + 2.42 * n

    assert abs(model(3 + 7) - 45.30) < 1e-9
    min_data, warn, crit, stop = 42, 35, 25, 20480 / 1024
    n = int((min_data - 21.1) // 2.42)
    assert n == 8 and abs(model(8) - 40.46) < 1e-9
    assert model(n) <= min_data < model(n + 1)   # 42 menjamin tepat 8 hari penuh, tidak 9
    assert stop >= 20 and crit > stop and warn > crit and warn < min_data
    harian = 2.42   # GiB/hari pada laju perencanaan 1,1 (mentah + staging + temp 10 %)
    assert round((warn - crit) / harian, 1) == 4.1 and round((warn - stop) / harian, 1) == 6.2
    assert round((min_data - warn) / harian, 1) == 2.9   # WARN menyala sekitar 2,9 hari sesudah start di ambang


@needs_pwsh
def test_s02_dua_cpu_lulus_dan_menyerahkan_kelayakan_ke_l8(tmp_path):
    cfg, _ = write_config(tmp_path)
    facts = compliant_facts()
    facts["LogicalCpu"] = 2
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 0, out
    assert any(" S02 " in l and "2 CPU logis (lantai 2; kelayakan CPU diputuskan L8" in l for l in tags(out, "SESUAI")), out
    assert "[INFO]    S02 jumlah CPU bukan bukti kelayakan: L8/DC-IQA-01 (V3: deadline 150 ms, idle 0/30)" in out


@needs_pwsh
def test_s02_lantai_dua_tidak_bisa_diturunkan_lewat_config(tmp_path):
    cfg, _ = write_config(tmp_path, replace=[("MinLogicalCpu   = 2", "MinLogicalCpu   = 1")])
    facts = compliant_facts()
    facts["LogicalCpu"] = 1
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 1, out
    assert any(" S02 " in l and "(lantai 2;" in l for l in tags(out, "GAGAL")), out


@needs_pwsh
@pytest.mark.parametrize("free", [49.9, 42 + 9 / 1024, 42.0])
def test_volume_tunggal_helipod_lulus_s02_s03(tmp_path, free):
    cfg, _ = write_config(tmp_path, template=VOLUME_TUNGGAL)
    facts = helipod_facts()
    facts.update(SystemFreeGiB=free, DataFreeGiB=free)
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 0, out
    sesuai = tags(out, "SESUAI")
    assert any(" S03 " in l and "ruang volume tunggal" in l and "tidak dijumlahkan" in l for l in sesuai), out
    assert any(" S03b " in l for l in sesuai), out
    assert "sesuai=34 rencana=0 diubah=0 gagal=0" in out  # 32 + S03b + S04c


@needs_pwsh
@pytest.mark.parametrize("change,replace,step", [
    ({"SystemFreeGiB": 42 - 1 / 1024, "DataFreeGiB": 42 - 1 / 1024}, [], "S03"),
    ({"SystemFreeGiB": 41.9}, [], "S03"),                                   # di bawah ambang n = 8 hari
    ({"SystemFreeGiB": 45.9, "DataFreeGiB": 45.9},
     [("MinDataFreeGiB  = 42", "MinDataFreeGiB  = 46")], "S03"),           # profil lama 46 tetap bisa ditegakkan
    ({"SystemFreeGiB": 39.5}, [("MinDataFreeGiB  = 42", "MinDataFreeGiB  = 30")], "S03"),  # preflight L8 40 tetap
    ({"DataFileSystem": "FAT32"}, [], "S03"),
    ({}, [("WarnDataFreeGiB   = 35", "WarnDataFreeGiB   = 42")], "S03b"),   # WARN = ambang: menyala sejak awal
    ({}, [("CritDataFreeGiB   = 25", "CritDataFreeGiB   = 20")], "S03b"),   # CRIT tidak mendahului henti collector
    ({}, [("CritDataFreeGiB   = 25", "CritDataFreeGiB   = 35")], "S03b"),   # CRIT tidak di bawah WARN
    ({}, [("MinFreeMiB       = 20480", "MinFreeMiB       = 10240")], "S03b"),  # collector berhenti di bawah CRIT sistem
])
def test_volume_tunggal_menolak(tmp_path, change, replace, step):
    cfg, _ = write_config(tmp_path, template=VOLUME_TUNGGAL, replace=replace)
    facts = helipod_facts()
    facts.update(change)
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 1, out
    assert any(f" {step} " in line for line in tags(out, "GAGAL")), out


@needs_pwsh
def test_volume_tunggal_dengan_ambang_d_tidak_lolos_diam_diam(tmp_path):
    # Config standar (data 100 GiB) di volume sistem tetap ditolak: ambang tidak dijumlahkan, tetapi tidak dibuang.
    cfg, _ = write_config(tmp_path)
    facts = helipod_facts()
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 1, out
    assert any(" S03 " in l and "min data 100" in l for l in tags(out, "GAGAL")), out


@needs_pwsh
@pytest.mark.parametrize("free,level,exit_code", [(42, "OK", 0), (34.9, "WARN", 1), (24.9, "CRIT", 2)])
def test_volume_tunggal_health_warn_crit_bekerja(tmp_path, free, level, exit_code):
    cfg, paths = write_config(tmp_path, template=VOLUME_TUNGGAL)
    facts = helipod_facts()
    facts.update({"SystemFreeGiB": free, "DataFreeGiB": free})
    code, out = run_ps(tmp_path, "Watch-QuantLabHealth.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == exit_code, out
    latest = json.loads((paths["State"] / "health-latest.json").read_text())
    assert {c["check"]: c["level"] for c in latest["checks"]}["disk_data"] == level


# ----------------------------------------------------------------------------- pwsh: collector wrapper

def collector_setup(tmp_path, mandate=True, enabled=True, **mandate_over):
    cfg, paths = write_config(tmp_path, replace=[("        Enabled          = $false", f"        Enabled          = ${str(enabled).lower()}")])
    (paths["State"] / "current.json").write_text(json.dumps(
        {"sha": SHA, "worktree": str(paths["Worktrees"] / SHA[:12]), "venv": str(paths["Venvs"] / SHA[:12])}))
    if mandate:
        m = {"mandat_id": "OWN-20261220-01", "sha": SHA, "berlaku_mulai_utc": "2026-12-15T00:00:00Z",
             "berlaku_sampai_utc": "2026-12-17T00:00:00Z", "symbol": "GOLD", "environment": "DEMO LIVE",
             "restart_sesudah_reboot": True}
        m.update(mandate_over)
        (paths["State"] / "mandat-collector.json").write_text(json.dumps(m))
    return cfg, paths


def last_decision(paths):
    lines = (paths["Logs"] / "collector" / "wrapper.jsonl").read_text().splitlines()
    return json.loads(lines[-1])["code"]


@needs_pwsh
def test_collector_siap_hanya_mencetak_perintah(tmp_path):
    cfg, paths = collector_setup(tmp_path)
    code, out = run_ps(tmp_path, "Start-QuantLabCollector.ps1", "-ConfigPath", cfg, facts=compliant_facts())
    assert code == 0, out
    assert last_decision(paths) == "WOULD_START"
    assert "xauusd.realtime.market_data.tick_capture mt5-batch" in out
    assert "--environment \"DEMO LIVE\"" in out and "--min-free-mib 20480" in out and "--journal-budget-mib 61440" in out


@needs_pwsh
@pytest.mark.parametrize("setup,facts_change,expected", [
    ({"enabled": False}, {}, "COLLECTOR_DISABLED"),
    ({"mandate": False}, {}, "NO_MANDATE"),
    ({"berlaku_sampai_utc": "2026-12-16T02:00:00Z"}, {}, "MANDATE_NOT_ACTIVE"),
    ({"berlaku_mulai_utc": "2026-12-16T04:00:00Z"}, {}, "MANDATE_NOT_ACTIVE"),
    ({"sha": "0" * 40}, {}, "MANDATE_SHA_MISMATCH"),
    ({"environment": "LIVE"}, {}, "MANDATE_SCOPE_MISMATCH"),
    ({"restart_sesudah_reboot": False}, {"LastBootUtc": "2026-12-15T22:00:00Z"}, "REBOOT_REQUIRES_MANDATE_RENEWAL"),
    ({}, {"WorktreeHead": "1" * 40}, "WORKTREE_MISMATCH"),
    ({}, {"WorktreeDirty": True}, "WORKTREE_MISMATCH"),
    ({}, {"Mt5Running": False}, "MT5_NOT_RUNNING"),
    ({}, {"W32TimeStatus": "Source: Local CMOS Clock\n"}, "CLOCK_NOT_READY"),
    ({"restart_sesudah_reboot": "false"}, {}, "REBOOT_REQUIRES_MANDATE_RENEWAL"),
    ({}, {"JournalClockTrust": "ERROR"}, "JOURNAL_CHECK_FAILED"),
    ({}, {"W32TimeStatus": "Source: VM IC Time Synchronization Provider"}, "CLOCK_NOT_READY"),
    ({}, {"ClockOffsetS": -0.62}, "CLOCK_NOT_READY"),
    ({}, {"ClockOffsetS": None}, "CLOCK_NOT_READY"),
    ({}, {"DataFreeMiB": 1000}, "DISK_LOW"),
    ({}, {"JournalClockTrust": "UNTRUSTED"}, "HALT_LATCHED"),
])
def test_collector_gate_menolak_dengan_exit_0(tmp_path, setup, facts_change, expected):
    mandate = setup.pop("mandate", True)
    enabled = setup.pop("enabled", True)
    cfg, paths = collector_setup(tmp_path, mandate=mandate, enabled=enabled, **setup)
    facts = compliant_facts()
    facts.update(facts_change)
    code, out = run_ps(tmp_path, "Start-QuantLabCollector.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 0, out  # exit 0: Task Scheduler tidak mengulang penolakan
    assert last_decision(paths) == expected, out
    assert "WOULD_START" not in out
    assert not (paths["State"] / "HALT").exists()  # simulasi tidak menulis latch


@needs_pwsh
def test_collector_reboot_diizinkan_mandat(tmp_path):
    cfg, paths = collector_setup(tmp_path, restart_sesudah_reboot=True)
    facts = compliant_facts()
    facts["LastBootUtc"] = "2026-12-15T22:00:00Z"
    code, out = run_ps(tmp_path, "Start-QuantLabCollector.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 0 and last_decision(paths) == "WOULD_START", out


@needs_pwsh
def test_collector_halt_latch_menang(tmp_path):
    cfg, paths = collector_setup(tmp_path)
    (paths["State"] / "HALT").write_text('{"reason":"uji"}')
    code, out = run_ps(tmp_path, "Start-QuantLabCollector.ps1", "-ConfigPath", cfg, facts=compliant_facts())
    assert code == 0 and last_decision(paths) == "HALT_PRESENT"


# ----------------------------------------------------------------------------- pwsh: health

@needs_pwsh
def test_health_ok(tmp_path):
    cfg, paths = write_config(tmp_path)
    code, out = run_ps(tmp_path, "Watch-QuantLabHealth.ps1", "-ConfigPath", cfg, facts=compliant_facts())
    assert code == 0, out
    latest = json.loads((paths["State"] / "health-latest.json").read_text())
    assert latest["status"] == "OK"
    assert (paths["Logs"] / "health" / "health-20261216.jsonl").exists()


@needs_pwsh
@pytest.mark.parametrize("change,check,level,exit_code", [
    ({"DataFreeGiB": 20}, "disk_data", "CRIT", 2),
    ({"DataFreeGiB": 50}, "disk_data", "WARN", 1),
    ({"SystemFreeGiB": 10}, "disk_system", "CRIT", 2),
    ({"W32TimeStatus": "Source: Free-running System Clock\n"}, "clock", "CRIT", 2),
    ({"ClockOffsetS": 0.4}, "clock", "WARN", 1),
    ({"JournalMiB": 60000}, "journal", "CRIT", 2),
    ({"RebootPending": True}, "reboot_pending", "WARN", 1),
])
def test_health_temuan(tmp_path, change, check, level, exit_code):
    cfg, paths = write_config(tmp_path)
    facts = compliant_facts()
    facts.update(change)
    code, out = run_ps(tmp_path, "Watch-QuantLabHealth.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == exit_code, out
    latest = json.loads((paths["State"] / "health-latest.json").read_text())
    assert {c["check"]: c["level"] for c in latest["checks"]}[check] == level


@needs_pwsh
def test_health_collector_diharapkan_tetapi_mati(tmp_path):
    cfg, paths = collector_setup(tmp_path)
    facts = compliant_facts()
    facts["Task_Collector"] = "enabled"
    code, out = run_ps(tmp_path, "Watch-QuantLabHealth.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 2 and "[CRIT] collector" in out


@needs_pwsh
def test_health_proyeksi_hari_penuh(tmp_path):
    cfg, paths = write_config(tmp_path)
    (paths["State"] / "health-disk-history.json").write_text(json.dumps(
        [{"utc": "2026-12-15T15:00:00Z", "data_free_gib": 190.0}]))
    facts = compliant_facts()
    facts["DataFreeGiB"] = 70.0   # 120 GiB terpakai dalam 12 jam -> < 1 hari
    code, out = run_ps(tmp_path, "Watch-QuantLabHealth.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 1 and "hari sampai penuh" in out


# ----------------------------------------------------------------------------- pwsh: rotasi log (folder sementara)

@needs_pwsh
def test_rotasi_log(tmp_path):
    cfg, paths = write_config(tmp_path)
    logs = paths["Logs"] / "collector"
    logs.mkdir(parents=True)
    big = logs / "collector-20261216T000000Z.err.log"
    big.write_bytes(b"x" * (21 * 1024 * 1024))
    old = logs / "wrapper.jsonl"
    old.write_text('{"a":1}\n')
    two_days = time.time() - 2 * 86400
    os.utime(old, (two_days, two_days))
    fresh = logs / "today.log"
    fresh.write_text("hari ini\n")
    stale_zip = logs / "wrapper.jsonl.20261101T000000Z.zip"
    stale_zip.write_bytes(b"PK")
    os.utime(stale_zip, (time.time() - 40 * 86400,) * 2)
    evidence = paths["Evidence"] / "bukti.log"
    evidence.write_bytes(b"y" * (25 * 1024 * 1024))
    os.utime(evidence, (two_days, two_days))

    code, out = run_ps(tmp_path, "Invoke-QuantLabLogRotation.ps1", "-ConfigPath", cfg)
    assert code == 10 and big.exists() and old.exists() and stale_zip.exists(), out

    code, out = run_ps(tmp_path, "Invoke-QuantLabLogRotation.ps1", "-ConfigPath", cfg, "-Apply")
    assert code == 0, out
    assert not big.exists() and not old.exists() and fresh.exists() and not stale_zip.exists()
    zips = sorted(p.name for p in logs.glob("*.zip"))
    assert len(zips) == 2 and all(re.search(r"\.\d{8}T\d{6}Z\.zip$", z) for z in zips)
    assert evidence.exists() and evidence.stat().st_size == 25 * 1024 * 1024

    code, out = run_ps(tmp_path, "Invoke-QuantLabLogRotation.ps1", "-ConfigPath", cfg, "-Apply")
    assert code == 0 and "rencana=0 diubah=0 gagal=0" in out  # idempotent


# ----------------------------------------------------------------------------- pwsh: manifest

def make_tree(root):
    (root / "a" / "b").mkdir(parents=True)
    (root / "a" / "b" / "x.parquet").write_bytes(os.urandom(4096))
    (root / "a" / "y.csv").write_text("t,bid\n1,2\n")
    (root / "z.txt").write_text("z")
    (root / "state.dpapi").write_bytes(b"secret")
    (root / "client.oauth.json").write_text("{}")
    (root / "ticks.sqlite3-wal").write_bytes(b"wal")


@needs_pwsh
def test_manifest_roundtrip_dan_kompatibel_sha256sum(tmp_path):
    src = tmp_path / "src"
    make_tree(src)
    man = tmp_path / "m.SHA256SUMS"
    code, out = run_ps(tmp_path, "New-QuantLabManifest.ps1", "-Root", src, "-Output", man)
    assert code == 0 and "files=3 excluded=3" in out, out
    text = man.read_text()
    assert "dpapi" not in text and "client" not in text and "-wal" not in text and "\r" not in text
    rels = [line.split("  ", 1)[1] for line in text.splitlines()]
    assert rels == sorted(rels) == ["a/b/x.parquet", "a/y.csv", "z.txt"]
    if shutil.which("sha256sum"):
        assert subprocess.run(["sha256sum", "-c", str(man)], cwd=src, capture_output=True).returncode == 0
    mhash = hashlib.sha256(man.read_bytes()).hexdigest()
    assert mhash in out

    dst = tmp_path / "dst"
    dst.mkdir()
    for rel in rels:
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, dst / rel)
    code, out = run_ps(tmp_path, "Test-QuantLabManifest.ps1", "-Root", dst, "-Manifest", man, "-ExpectedManifestSha256", mhash)
    assert code == 0 and "RESTORE_MANIFEST_VERIFIED files=3 extra=0" in out, out

    code, out = run_ps(tmp_path, "Test-QuantLabManifest.ps1", "-Root", dst, "-Manifest", man, "-ExpectedManifestSha256", "0" * 64)
    assert code == 2 and "MANIFEST_REFUSED" in out

    (dst / "a" / "y.csv").write_text("t,bid\n1,3\n")
    (dst / "extra.bin").write_bytes(b"e")
    code, out = run_ps(tmp_path, "Test-QuantLabManifest.ps1", "-Root", dst, "-Manifest", man)
    assert code == 1 and "MISMATCH a/y.csv" in out and "EXTRA    extra.bin" in out

    shutil.copy2(src / "a" / "y.csv", dst / "a" / "y.csv")
    code, out = run_ps(tmp_path, "Test-QuantLabManifest.ps1", "-Root", dst, "-Manifest", man, "-AllowExtra")
    assert code == 0, out
    (dst / "z.txt").unlink()
    code, out = run_ps(tmp_path, "Test-QuantLabManifest.ps1", "-Root", dst, "-Manifest", man, "-AllowExtra")
    assert code == 1 and "MISSING  z.txt" in out


@needs_pwsh
@pytest.mark.parametrize("content", [
    "abc  x\n",
    f"{'a' * 64}  ../luar.txt\n",
    f"{'a' * 64}  /etc/passwd\n",
    f"{'a' * 64}  x\r\n",
    f"{'a' * 64}  x\n{'b' * 64}  x\n",
])
def test_manifest_tidak_sah_ditolak(tmp_path, content):
    man = tmp_path / "m.txt"
    man.write_bytes(content.encode())
    (tmp_path / "root").mkdir()
    code, out = run_ps(tmp_path, "Test-QuantLabManifest.ps1", "-Root", tmp_path / "root", "-Manifest", man)
    assert code == 2 and "MANIFEST_REFUSED" in out


@needs_pwsh
def test_manifest_tidak_menimpa_dan_tidak_di_dalam_root(tmp_path):
    src = tmp_path / "src"
    make_tree(src)
    code, out = run_ps(tmp_path, "New-QuantLabManifest.ps1", "-Root", src, "-Output", src / "m.txt")
    assert code != 0 and "MANIFEST_INSIDE_ROOT" in out
    existing = tmp_path / "ada.txt"
    existing.write_text("lama")
    code, out = run_ps(tmp_path, "New-QuantLabManifest.ps1", "-Root", src, "-Output", existing)
    assert code != 0 and existing.read_text() == "lama"


# ----------------------------------------------------------------------------- pwsh: stop, remove, acceptance

@needs_pwsh
def test_stop_dry_run(tmp_path):
    cfg, paths = write_config(tmp_path)
    (paths["State"] / "collector.pid.json").write_text('{"pid": 4242}')
    facts = compliant_facts()
    facts.update({"Task_Collector": "enabled", "CollectorAlive": True})
    code, out = run_ps(tmp_path, "Stop-QuantLabServices.ps1", "-ConfigPath", cfg, "-Latch", facts=facts)
    assert code == 10, out
    plan = "\n".join(tags(out, "RENCANA"))
    assert "T01" in plan and "pid 4242" in plan and "T04" in plan
    assert not (paths["State"] / "HALT").exists()


@needs_pwsh
def test_rollback_dry_run_menolak_bila_collector_hidup(tmp_path):
    cfg, paths = write_config(tmp_path)
    (paths["State"] / "collector.pid.json").write_text('{"pid": 4242}')
    facts = compliant_facts()
    facts.update({"CollectorAlive": True, "RollbackWorktreeHead": "a" * 40, "RollbackWorktreeDirty": False,
                  "RollbackVenvExists": True})
    code, out = run_ps(tmp_path, "Remove-QuantLabVps.ps1", "-ConfigPath", cfg, "-Mode", "Rollback", "-ToSha", "a" * 40, facts=facts)
    assert code == 1 and any(" B01 " in l for l in tags(out, "GAGAL")) and " B04 " not in out
    facts["CollectorAlive"] = False
    code, out = run_ps(tmp_path, "Remove-QuantLabVps.ps1", "-ConfigPath", cfg, "-Mode", "Rollback", "-ToSha", "a" * 40, facts=facts)
    assert code == 10 and any(" B04 " in l for l in tags(out, "RENCANA")), out


@needs_pwsh
def test_revert_system_membaca_nilai_lama(tmp_path):
    cfg, paths = write_config(tmp_path)
    hist = [{"utc": "2026-12-20T00:00:00Z", "event": "previous-value", "id": "S07", "start_type": "Manual", "delayed": True},
            {"utc": "2026-12-20T00:01:00Z", "event": "previous-value", "id": "S07", "start_type": "Automatic", "delayed": False},
            {"utc": "2026-12-20T00:02:00Z", "event": "previous-value", "id": "S09", "rdp_nla": 0}]
    (paths["State"] / "deploy-history.jsonl").write_text("".join(json.dumps(h) + "\n" for h in hist))
    code, out = run_ps(tmp_path, "Remove-QuantLabVps.ps1", "-ConfigPath", cfg, "-Mode", "RevertSystem", facts=compliant_facts())
    assert code == 10, out
    plan = tags(out, "RENCANA")
    assert len(plan) == 2 and "StartType Manual, delayed True" in plan[0] and "NLA '0'" in plan[1]


@needs_pwsh
@pytest.mark.parametrize("fault", ["", "unsynced", "missing", "sparse", "duplicate", "reversed",
                                   "bad_boot", "future_boot", "bad_source", "nan", "edge", "malformed", "unmeasured",
                                   "no_reboot", "short", "future_sample",
                                   # Kontrol mutasi penerimaan 17 Des: batas keras 0,1 s walau config
                                   # longgar, gap >600 s di tengah seri, boot di depan sampel pertama.
                                   "loose_target", "gap_900", "gap_600", "boot_ahead"])
def test_acceptance_otomatis(tmp_path, fault):
    check_acceptance(tmp_path, fault, "vps.config.example.psd1", compliant_facts())


@needs_pwsh
@pytest.mark.parametrize("fault", ["", "edge", "gap_900", "no_reboot"])
def test_acceptance_volume_tunggal(tmp_path, fault):
    check_acceptance(tmp_path, fault, VOLUME_TUNGGAL, helipod_facts())


def check_acceptance(tmp_path, fault, template, facts):
    loose = [("TargetOffsetS     = 0.1", "TargetOffsetS     = 0.5")] if fault == "loose_target" else []
    cfg, paths = write_config(tmp_path, template=template, replace=loose)
    (paths["State"] / "current.json").write_text(json.dumps(
        {"sha": SHA, "worktree": str(paths["Worktrees"] / SHA[:12]), "venv": str(paths["Venvs"] / SHA[:12])}))
    csv = paths["Evidence"] / "series.csv"
    rows = ["utc,boot_utc,source,synced,offset_s"]
    start = datetime(2026, 12, 15, tzinfo=timezone.utc)
    for i in range(289):
        at = start + timedelta(minutes=5*i)
        boot = start if i < 144 else start + timedelta(minutes=5*144-1)
        rows.append(f'{at.isoformat()},{boot.isoformat()},"time.windows.com,0x9",True,0.01')
    if fault == "unsynced":
        rows[2] = rows[2].replace("True", "False")
    elif fault == "missing":
        rows[2] = rows[2].rsplit(",", 1)[0] + ","
    elif fault == "sparse":
        rows = [rows[0], rows[1], rows[-1]]
    elif fault == "duplicate":
        rows[3] = rows[2]
    elif fault == "reversed":
        rows[2], rows[3] = rows[3], rows[2]
    elif fault == "bad_boot":
        rows[145] = rows[145].replace("2026-12-15T11:59:00", "2026-12-15T11:00:00")
    elif fault == "future_boot":
        rows[2] = rows[2].replace("2026-12-15T00:00:00", "2026-12-15T01:00:00")
    elif fault == "bad_source":
        rows[2] = rows[2].replace("time.windows.com", "Local CMOS Clock")
    elif fault == "nan":
        rows[2] = rows[2].replace("0.01", "NaN")
    elif fault == "edge":
        rows[2] = rows[2].replace("0.01", "0.1")
    elif fault == "unmeasured":
        rows[2] = rows[2].replace("0.01", "OFFSET_UNMEASURED")
    elif fault == "malformed":
        rows[2] = rows[2].replace("0.01", "invalid")
    elif fault == "no_reboot":
        rows = [r.replace("2026-12-15T11:59:00", "2026-12-15T00:00:00") for r in rows]
    elif fault == "short":
        rows.pop()
    elif fault == "future_sample":
        rows[-1] = rows[-1].replace("2026-12-16T00:00:00", "2026-12-16T04:00:00")
    elif fault == "loose_target":
        rows[2] = rows[2].replace("0.01", "0.2")
    elif fault == "gap_900":
        del rows[100:102]
    elif fault == "gap_600":
        del rows[100]
    elif fault == "boot_ahead":
        rows[1:145] = [r.replace(",2026-12-15T00:00:00+00:00,", ",2026-12-15T00:30:00+00:00,") for r in rows[1:145]]
        assert all(",2026-12-15T00:30:00+00:00," in r for r in rows[1:145])
    csv.write_text("\n".join(rows) + "\n")
    code, out = run_ps(tmp_path, "Test-QuantLabVpsAcceptance.ps1", "-ConfigPath", cfg, "-ClockCsv", csv, facts=facts)
    if fault not in ("", "gap_600"):
        assert code == 1 and re.search(r"^V1b\s+AUTO-FAIL", out, re.M), out
        return
    assert code == 0, out
    for item in ("V0a", "V0b", "V1a", "V1b", "V2"):
        assert re.search(rf"^{item}\s+AUTO-PASS", out, re.M), (item, out)
    for item in ("V0c", "V3", "V4", "V5", "V6", "V7", "V8"):
        assert re.search(rf"^{item}\s+MANUAL", out, re.M), item
    sums = list(paths["Evidence"].glob("vps-acceptance-*.SHA256SUMS"))
    assert len(sums) == 1 and "ringkasan.txt" in sums[0].read_text()


@needs_pwsh
def test_acceptance_gagal_tanpa_seri_jam_dan_preflight(tmp_path):
    cfg, paths = write_config(tmp_path)
    facts = compliant_facts()
    facts["PreflightExit"] = 1
    code, out = run_ps(tmp_path, "Test-QuantLabVpsAcceptance.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 1
    assert re.search(r"^V1b\s+AUTO-FAIL", out, re.M) and re.search(r"^V0b\s+AUTO-FAIL", out, re.M)


@needs_pwsh
def test_bootstrap_runbook(tmp_path):
    cfg, _ = write_config(tmp_path)
    doc = (VPS / "docs" / "INSTALL_RUNBOOK.md").read_text(encoding="utf-8")
    steps = re.search(r"-Apply -Only (S01,[S0-9,]+)", doc).group(1)
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, "-Only", steps, facts=fresh_facts())
    assert code == 10 and " S13b " in out and " S14 " not in out and " S15 " not in out, out


@needs_pwsh
def test_rollback_task_stale(tmp_path):
    cfg, _ = write_config(tmp_path)
    stub = tmp_path / "scheduler.ps1"
    stub.write_text(r'''
param($Deploy, $Config)
function global:Get-ScheduledTask($TaskPath, $TaskName) {
    if ($TaskName -eq 'Health') {
        $old = $t.Args.Replace($short, '000000000000')
        $action = @{Execute = $exe; WorkingDirectory = $wd; Arguments = $old}
        return @{State = 'Ready'; Actions = @($action)}
    }
}
& $Deploy -ConfigPath $Config -Only S15
exit $LASTEXITCODE
''', encoding="utf-8")
    code, out = run_ps(tmp_path, stub, SCRIPTS / "Deploy-QuantLabVps.ps1", cfg)
    assert code == 10 and any("Health" in line and "stale" in line for line in tags(out, "RENCANA")), out


# ----------------------------------------------------------------------------- Node S10b (pre-VPS delta 18 Des)

def test_node_portable_dipatok_hash_resmi():
    """S10b memasang Node dari zip resmi nodejs.org dengan SHA-256 yang dipatok (bukan PATH bebas)."""
    text = (VPS / "config" / "vps.config.example.psd1").read_text(encoding="utf-8")
    block = re.search(r"Node = @\{(.*?)\n    \}", text, re.S).group(1)
    version = re.search(r"Version\s+= '([0-9.]+)'", block).group(1)
    assert re.search(rf"Url\s+= 'https://nodejs\.org/dist/v{re.escape(version)}/node-v{re.escape(version)}-win-x64\.zip'", block)
    assert re.search(r"Sha256\s+= '[0-9a-f]{64}'", block)
    assert version.split(".")[0] == "22"  # sama dengan node-version CI W-NAT


@needs_pwsh
def test_deploy_s10b_merencanakan_node_bila_versi_beda(tmp_path):
    cfg, _ = write_config(tmp_path)
    facts = compliant_facts()
    facts["NodeVersion"] = "v20.0.0"
    code, out = run_ps(tmp_path, "Deploy-QuantLabVps.ps1", "-ConfigPath", cfg, facts=facts)
    assert code == 10, out
    assert [l for l in tags(out, "RENCANA")] and all(" S10b " in l for l in tags(out, "RENCANA")), out


# DEPLOY-S15-01 (PR #169). S04c mengikuti pemilih S04 seperti S04b.
DEPLOY_BATCH = "Deploy-QuantLabVps.ps1"
SID_BATCH = "*S-1-5-21-1-2-3-1001"
HAK_BATCH = "SeBatchLogonRight"
LINUX_BATCH = pytest.mark.skipif(sys.platform != "linux", reason="Mock Apply hanya aman di Linux")


@needs_pwsh
@pytest.mark.parametrize("ada,tag,rc", [(False, "RENCANA", 10), (True, "SESUAI", 0)])
def test_s04c_dry_run(tmp_path, ada, tag, rc):
    cfg, _ = write_config(tmp_path)
    facts = dict(compliant_facts(), ServiceUserHasBatchLogonRight=ada)
    code, out = run_ps(tmp_path, DEPLOY_BATCH, "-ConfigPath", cfg, "-Only", "S04", facts=facts)
    assert code in (0, 10) and any(" S04b " in s for s in tags(out, "SESUAI")), out
    lines = [s for s in out.splitlines() if " S04c " in s]
    assert code == rc and len(lines) == 1 and lines[0].startswith(f"[{tag}]"), out
    assert "pemeriksaan galat" not in out and not tags(out, "UBAH"), out


@pytest.fixture
def host_batch(tmp_path):
    if sys.platform != "linux":
        pytest.skip("Tidak menjalankan Apply sintetis di Windows")
    cfg, paths = write_config(tmp_path)
    # Salin deploy apa adanya. Hanya modul sementara yang menerima fakta saat Apply.
    # Penolakan modul asli tetap diuji oleh test_simulasi_menolak_apply.
    scripts = tmp_path / "deployment/vps/scripts"
    scripts.mkdir(parents=True)
    shutil.copytree(VPS / "config", scripts.parent / "config")
    shutil.copy(SCRIPTS / DEPLOY_BATCH, scripts)
    module = "QuantLabVps.psm1"
    source = (SCRIPTS / module).read_text(encoding="utf-8")
    guard = "if ($Apply) { throw 'SIMULATION_REFUSES_APPLY"
    assert source.count(guard) == 1
    (scripts / module).write_text(source.replace(guard, "if (-not $IsLinux) { throw 'SIMULATION_REFUSES_APPLY"),
                                  encoding="utf-8")
    policy = tmp_path / "policy.inf"
    policy.write_text("[Privilege Rights]\nSeServiceLogonRight = *S-1-5-19\n"
                      "SeBatchLogonRight = *S-1-5-32-544,*S-1-5-20\n", encoding="utf-16")
    log = tmp_path / "mutasi.log"
    log.touch()

    def apply(step):
        entries = {}
        for line in policy.read_text(encoding="utf-16").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                entries[key.strip()] = sorted(s.strip() for s in value.split(","))
        facts = dict(compliant_facts(), ServiceUserHasBatchLogonRight=SID_BATCH in entries[HAK_BATCH],
                     Task_Health="missing", Task_LogRotate="missing")
        stub = Path(__file__).with_name("mock_batch_host.ps1")
        code, out = run_ps(tmp_path, stub, scripts / DEPLOY_BATCH, cfg, step, facts=facts)
        return code, out, log.read_text().splitlines(), entries

    return apply, paths["State"]


@needs_pwsh
@LINUX_BATCH
def test_s04c_apply_idempoten_dan_terbatas(host_batch):
    apply, _ = host_batch
    code, out, writes, _ = apply("S04")
    assert code == 0, out
    assert any(" S04c " in s for s in tags(out, "UBAH")), out
    assert len(writes) == 1 and writes[0].split("=")[0].strip() == HAK_BATCH, writes
    code, out, again, entries = apply("S04")
    assert entries == {HAK_BATCH: sorted(["*S-1-5-32-544", "*S-1-5-20", SID_BATCH]),
                       "SeServiceLogonRight": ["*S-1-5-19"]}
    assert code == 0 and any(" S04c " in s for s in tags(out, "SESUAI")), out
    assert again == writes and not tags(out, "UBAH"), out


@needs_pwsh
@LINUX_BATCH
def test_s15_tanpa_hak_batch_berhenti(host_batch):
    apply, state = host_batch
    code, out, writes, _ = apply("S15")
    assert code == 1 and HAK_BATCH in out, out
    assert writes in ([], ["Health S4U"]), writes  # gate awal atau penolakan scheduler
    assert not tags(out, "UBAH") and not any(" S15 " in s for s in tags(out, "SESUAI")), out
    for history in state.glob("deploy-history.jsonl"):
        assert "task-registered" not in history.read_text()


@needs_pwsh
@pytest.mark.parametrize("first,code,second,expected,failures", [
    ("error 0x800705B4", 0, "-0,0040000s", "-0.004000", 1),
    ("+0.0100000s", 1, "+0.0000000s", "0.000000", 1),
    ("timeout", 1, "format asing", "OFFSET_UNMEASURED", 2),
    ("-0.1200000s", 0, "+0.0010000s", "-0.120000", 0),
])
def test_b22_stripchart(tmp_path, first, code, second, expected, failures):
    import csv

    cfg, paths = write_config(tmp_path)
    # Jalankan probe asli dengan w32tm tiruan. Fakta lain tetap disimulasikan.
    scripts = tmp_path / "vps" / "scripts"
    scripts.mkdir(parents=True)
    shutil.copytree(VPS / "config", scripts.parent / "config")
    script = scripts / "Measure-QuantLabClock.ps1"
    shutil.copy(SCRIPTS / script.name, script)
    module = scripts / "QuantLabVps.psm1"
    src = (SCRIPTS / module.name).read_text(encoding="utf-8")
    module.write_text(src.replace("Get-QlFact 'ClockOffsetS' {", "& {") + f"""
$script:calls = 0
function w32tm {{
    if ($args[1] -ne '/computer:time.windows.com') {{ throw 'peer salah' }}
    $script:calls++
    Write-Host "PROBE #$script:calls"
    if ($script:calls -eq 1) {{ $global:LASTEXITCODE = {code}; return '12:34:56, {first}' }}
    $global:LASTEXITCODE = 0
    return '12:35:56, {second}'
}}
""", encoding="utf-8")
    facts = compliant_facts()
    facts["W32TimeStatus"] = "Leap Indicator: 0\nSource: pool.ntp.org,0x9"
    rc, out = run_ps(tmp_path, script, "-ConfigPath", cfg, facts=facts)
    assert rc == 0, out
    assert out.count("PROBE #") == 1 + bool(failures), out
    path, = paths["Evidence"].glob("clock-series-*.csv")
    row, = csv.DictReader(path.read_text().splitlines())
    assert (row["synced"], row["offset_s"]) == ("True", expected)
    log = Path(str(path) + ".errors.log")
    assert (log.read_text().count("OFFSET_UNMEASURED") if log.exists() else 0) == failures


@needs_pwsh
@pytest.mark.parametrize("case", [
    "li3_wait", "ready", "clock_step", "process_restart", "real_reboot", "timeout",
    "unstable_boot", "high_offset",
    "retry_budget", "retry_lost", "query_failed", "lost", "missing_li", "wrong_peer", "missing_event", "late_probe",
])
def test_b22c_resume(tmp_path, monkeypatch, case):
    """Dua proses terpisah. Tirukan event Windows, status W32Time dan jam, tanpa resync."""
    import csv

    monkeypatch.setenv("COMPUTERNAME", "B22C")
    cfg, paths = write_config(tmp_path)
    series = paths["Evidence"] / "clock-series-B22C.csv"
    script = tmp_path / "Measure-QuantLabClock.ps1"
    shutil.copy(SCRIPTS / script.name, script)
    module = tmp_path / "QuantLabVps.psm1"
    src = (SCRIPTS / module.name).read_text(encoding="utf-8")
    # Exercise the production Event 12 query and W32Time parsing even in simulation.
    module.write_text(src.replace("Get-QlFact 'LastBootUtc' {", "& {")
                      .replace("Get-QlFact 'W32TimeStatus' {", "& {") + r"""
$script:bootRead = $false
function Get-WinEvent($FilterHashtable, $MaxEvents) {
    if ($FilterHashtable.LogName -ne 'System' -or $FilterHashtable.Id -ne 12 -or
        $FilterHashtable.ProviderName -ne 'Microsoft-Windows-Kernel-General' -or
        $MaxEvents -ne 1) { throw 'wrong event' }
    if ($script:Ctx.Facts.Case -eq 'missing_event') { return $null }
    if ($script:Ctx.Facts.Case -eq "unstable_boot" -and $script:bootRead) {
        $script:Ctx.Facts.EventUtc = "2026-12-16T03:02:00Z"
    }
    $script:bootRead = $true
    [pscustomobject]@{TimeCreated = ([datetime]$script:Ctx.Facts.EventUtc).ToUniversalTime()}
}
$script:queries = 0
function w32tm {
    $script:queries++
    $scenario = $script:Ctx.Facts.Case
    $global:LASTEXITCODE = 0
    if ($scenario -eq 'query_failed') { $global:LASTEXITCODE = 1 }
    $li = 0
    if ($scenario -eq 'retry_lost' -and $script:queries -eq 3) { $li = 3 }
    if (($scenario -eq 'li3_wait' -and $script:queries -eq 1) -or
        ($scenario -eq 'lost' -and $script:queries -eq 2)) { $li = 3 }
    if ($scenario -eq 'late_probe' -and $script:queries -eq 2) {
        $script:Ctx.Facts.UtcNow = '2026-12-16T03:10:01Z'
    }
    if ($scenario -ne 'missing_li') { "Leap Indicator: $li(warning)" }
    if ($scenario -eq 'wrong_peer') { 'Source: other.example' }
    else { 'Source: time.windows.com,0x9' }
}
""", encoding="utf-8")
    facts = dict(compliant_facts(), Case="first", EventUtc="2026-12-16T02:00:00Z")
    rc, out = run_ps(tmp_path, script, "-ConfigPath", cfg, facts=facts)
    assert rc == 0, out
    original = series.read_bytes()
    facts.update(Case=case, UtcNow="2026-12-16T03:05:00Z")
    if case == "clock_step":
        facts.update(UtcNow="2026-12-16T03:05:01.265Z", LastBootUtc="2026-12-16T02:00:01.265Z")
    if case in ("unstable_boot", "high_offset"):
        facts.update(ClockOffsetS=0.978997, EventUtc="2026-12-16T03:01:00Z")
    if case == "real_reboot":
        facts.update(EventUtc="2026-12-16T03:01:00Z")
    if case.startswith("retry_"):
        facts.update(ClockOffsetS=None)
    if case == "retry_budget":
        facts.update(UtcNow="2026-12-16T03:09:01Z")
    if case in ("missing_li", "wrong_peer", "query_failed"):
        facts.update(UtcNow="2026-12-16T03:09:59.500Z")
    if case == "timeout":
        facts.update(UtcNow="2026-12-16T03:10:00.001Z")
    # Keep fractional seconds when ConvertFrom-Json auto-converts ISO dates.
    facts["UtcNow"] = facts["UtcNow"].replace("T", " ")
    rc, out = run_ps(tmp_path, script, "-ConfigPath", cfg, "-Lanjut", facts=facts)
    log = Path(str(series) + ".lanjut.log").read_text()
    errors = {"retry_budget": "TIMEOUT_600S", "retry_lost": "RESUME_SYNC_LOST",
              "query_failed": "TIMEOUT_600S", "lost": "RESUME_SYNC_LOST", "missing_event": "BOOT_EVENT_12_UNAVAILABLE",
              "missing_li": "TIMEOUT_600S", "wrong_peer": "TIMEOUT_600S",
              "timeout": "TIMEOUT_600S", "late_probe": "TIMEOUT_600S"}
    if case in ("unstable_boot", "high_offset"):
        assert "offset_s=0.978997" in log
        errors["unstable_boot"] = "RESUME_BOOT_CHANGED"
    if case in errors:
        assert rc != 0 and "FAIL " + errors[case] in log, (log, out)
        assert series.read_bytes() == original
        return
    assert rc == 0 and "RECHECK " in log and "APPEND " in log, (log, out)
    if case == "li3_wait":
        assert log.index("LI=3 synced=False") < log.index("LI=0 synced=True")
    first, second = csv.DictReader(series.read_text().splitlines())
    assert second["synced"] == "True"
    assert (second["boot_utc"] != first["boot_utc"]) == (case in ("real_reboot", "high_offset"))
    assert datetime.fromisoformat(second["boot_utc"]) == datetime.fromisoformat(facts["EventUtc"])
    if case == "high_offset":
        assert second["offset_s"] == "0.978997" and series.read_bytes().startswith(original)


PHASE6 = ROOT / "reports" / "fase6_20261219"


@pytest.fixture(scope="module")
def b22_shell():
    # vps-python-lock.yml selects acceptance_ on windows-2022.
    if os.name != "nt":
        if not PWSH:
            pytest.skip("pwsh tidak terpasang")
        return PWSH
    exe = shutil.which("powershell.exe")
    assert exe
    version = subprocess.check_output([exe, "-NoProfile", "-NonInteractive", "-Command",
                                       "$PSVersionTable.PSVersion.ToString()"], text=True)
    assert version.startswith("5.1."), version
    return exe


def append_log(stamp, boot):
    return ("2020-01-01T00:01:40Z START last=2020-01-01T00:00:00Z "
            "deadline=2020-01-01T00:10:00Z budget_ticks=5000000000\n"
            f"{stamp} APPEND utc={stamp} boot={boot} elapsed_ticks=5000000000\n")


def verify_b22(tmp, engine, cfg, series, boot, log, metode="M-A"):
    resume = tmp / "snapshot.lanjut.log"
    if log is not None:
        resume.write_bytes(log.encode())
    # Exercise exception propagation before the host success message, using fixtures only.
    wrapper = tmp / "verify.ps1"
    wrapper.write_text("""
param($Guard, $ConfigPath, $ClockCsv, $Event12Utc, $ResumeLog, $Metode)
$ErrorActionPreference = 'Stop'
try {
    & $Guard -ClockCsv $ClockCsv -ConfigPath $ConfigPath -Event12Utc $Event12Utc -ResumeLog $ResumeLog -Metode $Metode
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
Write-Output 'VERIFIED_FIXTURE'
""")
    rc, out = run_ps(tmp, wrapper, PHASE6 / "Assert-B22RebootSeries.ps1", cfg, series,
                     boot, resume, metode, engine=engine)
    assert ("VERIFIED_FIXTURE" in out) == (rc == 0), out
    if log is not None:
        assert resume.read_bytes() == log.encode()
    return rc, out


@pytest.mark.parametrize("first,following,gap,target,error", [
    ("0.978997", "-0.0637", 138, 0.1, "OFFSET_INVALID"),  # slow recovery
    ("0.978997", "0.91", 300, 0.1, "OFFSET_INVALID"),
    ("0.01", "0.02", 600.000001, 0.1, "CADENCE_INVALID"),
    ("0.01", "0.02", 600, 0.1, None),
    ("0.01", "0.02", 138, 0.1, "BOOT_INVALID"),
    ("0.01", "0.02", 138, 0.1, "SUMBER_NTP"),
    ("0.01", "-0.05", 138, 0.05, "OFFSET_INVALID"),
    *[(x, "0", 138, 0.2, "OFFSET_INVALID") for x in
      ("", "NaN", "Infinity", "-Infinity", "OFFSET_UNMEASURED", "0.1", "-0.1")],
])
def test_acceptance_b22d_verify(tmp_path, first, following, gap, target, error, b22_shell):
    cfg, paths = write_config(tmp_path, replace=[("TargetOffsetS     = 0.1", f"TargetOffsetS     = {target}")])
    series = paths["Evidence"] / "clock-series-test.csv"
    start = datetime(2020, 1, 1, tzinfo=timezone.utc)
    boot = (start + timedelta(seconds=13)).isoformat()
    later = (start + timedelta(seconds=14)).isoformat() if error == "BOOT_INVALID" else boot
    peer = "other" if error == "SUMBER_NTP" else "time.windows.com"
    raw = ("utc,boot_utc,source,synced,offset_s\n"
           f"{start.isoformat()},2019-12-30T00:00:00Z,time.windows.com,True,0\n"
           f"{(start + timedelta(seconds=gap)).isoformat()},{boot},{peer},True,{first}\n"
           f"{(start + timedelta(seconds=gap+300)).isoformat()},{later},time.windows.com,True,{following}\n")
    series.write_bytes(raw.encode())
    stamp = (start + timedelta(seconds=gap)).isoformat()
    log = append_log(stamp, boot)
    rc, out = verify_b22(tmp_path, b22_shell, cfg, series, boot, log)
    assert series.read_bytes() == raw.encode() and "VERIFIKASI_REBOOT_OK" not in out
    assert (rc == 0 if error is None else rc != 0 and error in out), out
    if first == "0.978997":
        assert ("TIMEOUT_600S" if following == "0.91" else "00:07:18") in out, out


@needs_pwsh
@pytest.mark.parametrize("active", ["Measure-QuantLabClock", "Cek-SilangJam"])
def test_b22_duplicate_process(tmp_path, active):
    cfg, paths = write_config(tmp_path)
    launcher = PHASE6 / "Lanjut-SeriJam-B22c.ps1"
    wrapper = tmp_path / launcher.name
    # Redirect only paths and Windows dependencies. No process may be created.
    src = launcher.read_text().replace(r"C:\QuantLab\config\vps.config.b22c.psd1", str(cfg))
    src = src.replace(r"C:\QuantLab\evidence\b22c", str(paths["Evidence"]))
    src = src.replace("(Resolve-Path (Join-Path $PSScriptRoot '..\\..')).Path", f"'{ROOT}'")
    shutil.copy(PHASE6 / "Cek-SilangJam.ps1", tmp_path)
    wrapper.write_text(src.replace("$ErrorActionPreference", f"""
function Get-CimInstance {{ [pscustomobject]@{{CommandLine='powershell.exe -File {active}.ps1'}} }}
function Invoke-CimMethod {{ throw 'UNEXPECTED_CREATE' }}
$ErrorActionPreference""", 1))
    rc, out = run_ps(tmp_path, wrapper, "-Mode", "Lanjut")
    log = (paths["Evidence"] / "jalan.log").read_text()
    assert rc != 0 and "FAIL SUDAH_JALAN" in log and "PID=" not in log, out


@pytest.mark.parametrize("case,error", [
    ("quoted", None), ("extra", "CSV_FIELDS_INVALID row=2"),
    ("missing", "CSV_FIELDS_INVALID row=2"), ("quote", "CSV_FIELDS_INVALID row=2"),
    ("truncated", "CSV_TRUNCATED row=3"), ("duplicate", "CSV_HEADER_INVALID"),
    ("reordered", "CSV_HEADER_INVALID"), ("short_header", "CSV_FIELDS_INVALID"),
    ("nul", "CSV_FIELDS_INVALID row=2"), ("blank", "CSV_FIELDS_INVALID row=2"),
    ("mixed", "OFFSET_INVALID_ATAU_DI_LUAR_AMBANG row=2"),
    ("no_log", "APPEND_LOG_MISSING"), ("no_append", "APPEND_COUNT"),
    ("duplicate_append", "APPEND_COUNT"), ("late", "TIMEOUT_600S_UTC"),
    ("elapsed", "TIMEOUT_600S_MONOTONIC"), ("rollback", "RESUME_CLOCK_ROLLBACK"),
    ("budget", "APPEND_BUDGET_INVALID"), ("wrong_stamp", "APPEND_MISMATCH"),
    ("wrong_boot", "APPEND_MISMATCH"), ("fail", "FAIL write"),
    ("partial_log", "APPEND_LOG_TRUNCATED"), ("legacy", "APPEND_INVALID"),
    ("early", "APPEND_BUDGET_INVALID"), ("space_fail", "FAIL write"),
    ("space_append", "APPEND_LOG_INVALID"), ("no_start", "APPEND_INVALID"), ("single_post", "BOOT_STABILITY_UNCONFIRMED"),
])
def test_acceptance_b22d_evidence(tmp_path, b22_shell, case, error):
    cfg, paths = write_config(tmp_path)
    series = paths["Evidence"] / "snapshot.csv"
    boot = "2020-01-01T00:01:00Z"
    stamp = "2020-01-01T00:09:59Z"
    raw = ("utc,boot_utc,source,synced,offset_s\r\n"
           "2020-01-01T00:00:00Z,2019-12-30T00:00:00Z,time.windows.com,True,0\r\n"
           f'{stamp},{boot},"time.windows.com,0x9",True,0.01\r\n'
           f"2020-01-01T00:14:59Z,{boot},time.windows.com,True,0.02\r\n")
    raw = {
        "extra": raw.replace("0.01", "0,978997"),
        "missing": raw.replace(",0.01", ""),
        "quote": raw.replace('0x9"', '0x9'),
        "truncated": raw.rstrip(),
        "duplicate": raw.replace("offset_s", "synced"),
        "reordered": raw.replace("source,synced", "synced,source"),
        "short_header": raw.replace(",offset_s", ""),
        "nul": raw.replace("0.01", "0.01\x00"),
        "blank": raw.replace(stamp, "\r\n" + stamp),
        "mixed": raw.replace("0.01", "0.978997").replace("True,0.02", "False,-0.0637"),
        "single_post": raw[:raw.index("2020-01-01T00:14")],
    }.get(case, raw)
    log = append_log(stamp, boot)
    start, append = log.splitlines(keepends=True)
    log = {
        "no_log": None, "no_append": start, "no_start": append,
        "duplicate_append": log + append,
        "late": log.replace(stamp, "2020-01-01T00:10:00.0000001Z", 1),
        "elapsed": log.replace("elapsed_ticks=5000000000", "elapsed_ticks=5000000001"),
        "rollback": log.replace(stamp, "2020-01-01T00:09:58Z", 1),
        "budget": log.replace("budget_ticks=5000000000", "budget_ticks=6000000000"),
        "wrong_stamp": log.replace("utc=" + stamp, "utc=2020-01-01T00:09:58Z"),
        "wrong_boot": log.replace(boot, "2020-01-01T00:00:51Z"),
        "early": log.replace("00:01:40Z", "00:00:40Z").replace("budget_ticks=500", "budget_ticks=560"),
        "space_fail": log + f"{stamp}  FAIL write\n",
        "space_append": log + f"{stamp}  APPEND bad\n",
        "fail": log + f"{stamp} FAIL write\n",
        "partial_log": log.rstrip(), "legacy": start + f"{stamp} APPEND utc={stamp}\n",
    }.get(case, log)
    series.write_bytes(raw.encode())
    rc, out = verify_b22(tmp_path, b22_shell, cfg, series, boot, log)
    assert series.read_bytes() == raw.encode()
    assert (rc == 0 if not error else rc != 0 and error in out), out
    if case == "mixed":
        assert out.index(error) < out.index("SUMBER_NTP_ATAU_SYNC_INVALID row=3"), out


@pytest.mark.parametrize("completion,ticks,errors", [
    ("00:10:00Z", 10000000, []),
    ("00:10:00.0000001Z", 10000000, ["TIMEOUT_600S_UTC"]),
    ("00:09:59.900Z", 10000001, ["TIMEOUT_600S_MONOTONIC"]),
    ("00:09:58Z", 10000001, ["TIMEOUT_600S_MONOTONIC", "RESUME_CLOCK_ROLLBACK"]),
])
def test_acceptance_b22d_complete(tmp_path, monkeypatch, b22_shell, completion, ticks, errors):
    """Inject only the two clock readings after real AppendAllText, in a temporary copy."""
    monkeypatch.setenv("COMPUTERNAME", "B22D")
    cfg, paths = write_config(tmp_path)
    series = paths["Evidence"] / "clock-series-B22D.csv"
    prefix = (b"utc,boot_utc,source,synced,offset_s\n"
              b"2020-01-01T00:00:00Z,2019-12-30T00:00:00Z,time.windows.com,True,0\n")
    series.write_bytes(prefix)
    script = tmp_path / "Measure-QuantLabClock.ps1"
    src = (SCRIPTS / script.name).read_text()
    assert src.index("AppendAllText($csv,") < src.index("$completed = Get-QlUtcNow") < src.index(
        "$elapsedTicks = $elapsed.Elapsed.Ticks")
    script.write_text(src.replace("$completed = Get-QlUtcNow",
                                  f"$completed = [datetimeoffset]::Parse('2020-01-01T{completion}').UtcDateTime")
                      .replace("$elapsedTicks = $elapsed.Elapsed.Ticks", f"$elapsedTicks = [long]{ticks}"))
    # ConvertFrom-Json may coerce ISO timestamps to DateTime. Reproduce native Event 12 formatting.
    module = tmp_path / "QuantLabVps.psm1"
    module.write_text((SCRIPTS / module.name).read_text(encoding="utf-8").replace(
        "Get-QlFact 'LastBootUtc' {", "& {") + """
function Get-WinEvent {
    [pscustomobject]@{TimeCreated = [datetimeoffset]::Parse('2020-01-01T00:01:00Z').UtcDateTime}
}
""", encoding="utf-8")
    boot = "2020-01-01T00:01:00Z"
    facts = dict(compliant_facts(), UtcNow="2020-01-01 00:09:59Z")
    rc, out = run_ps(tmp_path, script, "-ConfigPath", cfg, "-Lanjut", facts=facts, engine=b22_shell)
    log_path = Path(str(series) + ".lanjut.log")
    assert log_path.exists(), out
    log = log_path.read_text()
    assert (rc != 0) == bool(errors), (log, out)
    assert "budget_ticks=10000000" in log and f"elapsed_ticks={ticks}" in log, log
    assert log.count(" APPEND ") == 1 and (" FAIL " in log) == bool(errors)
    assert series.read_bytes().startswith(prefix) and len(series.read_bytes().splitlines()) == 3
    for error in errors:
        assert error in log
    # Snapshot with one more stable sample. Check both clocks even without the FAIL entry.
    snapshot = tmp_path / "snapshot.csv"
    snapshot.write_bytes(series.read_bytes() + f"2020-01-01T00:14:59Z,{boot},time.windows.com,True,0\n".encode())
    rc, out = verify_b22(tmp_path, b22_shell, cfg, snapshot, boot,
                         "".join(line for line in log.splitlines(keepends=True) if " FAIL " not in line))
    assert (rc != 0) == bool(errors), (out, log)
    for error in errors:
        assert error in out, (out, log)


# Alat Transisi B22d yang sebenarnya, dengan event, proses dan task palsu. Tanpa sumber daya host.
TRANSISI_MOCK = r"""
param($Tool, $Fixture, $Config, $Sha, $RebootSha)
$fx = Get-Content -LiteralPath $Fixture -Raw | ConvertFrom-Json
function Get-WinEvent {
    [CmdletBinding()] param($LogName, $FilterXPath, $MaxEvents)
    if ($LogName -ne 'System' -or $FilterXPath -notmatch "EventID=(\d+)") { throw 'QUERY_TAK_DIKENAL' }
    $id = [int]$Matches[1]
    $hits = @($fx.events | Where-Object { $_.id -eq $id } | ForEach-Object {
        # Kind=Local seperti EventRecord asli.
        [pscustomobject]@{ TimeCreated = [DateTimeOffset]::Parse($_.at.Substring(1)).LocalDateTime }
    } | Sort-Object TimeCreated -Descending)
    if ($FilterXPath -match "SystemTime>='([^']+)' and @SystemTime<='([^']+)'") {
        $a = [DateTimeOffset]::Parse($Matches[1]).UtcDateTime; $b = [DateTimeOffset]::Parse($Matches[2]).UtcDateTime
        $hits = @($hits | Where-Object { $u = $_.TimeCreated.ToUniversalTime(); $u -ge $a -and $u -le $b })
    }
    if (-not $hits.Count) { throw 'NoMatchingEventsFound' }
    if ($MaxEvents) { $hits | Select-Object -First $MaxEvents } else { $hits }
}
function Get-CimInstance { [CmdletBinding()] param($ClassName, $Filter) $fx.procs }
function Export-ScheduledTask { [CmdletBinding()] param($TaskName) $fx.tasks.$TaskName }
& $Tool -Langkah Verifikasi -ConfigPath $Config -ConfigSha256 $Sha -RebootScriptSha256 $RebootSha -RebootUtc '2020-01-01T00:00:00Z' -Metode 'M-A'
exit $LASTEXITCODE
"""


def transisi_task(trigger, args, extra=""):
    return ('<?xml version="1.0" encoding="UTF-16"?><Task xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">'
            f"<Triggers>{trigger}</Triggers><Principals><Principal><LogonType>S4U</LogonType>"
            "<RunLevel>HighestAvailable</RunLevel></Principal></Principals>"
            f"<Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>{extra}</Settings><Actions><Exec>"
            r"<Command>C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe</Command>"
            f"<Arguments>{args}</Arguments></Exec></Actions></Task>")


@pytest.mark.parametrize("case,error", [
    ("valid", None), ("retry_unmeasured", None), ("age_edge", None), ("age_zero", None),
    ("check_pending", None), ("csv_quoted", None), ("cross_unmeasured", None),
    ("start_1h", None), ("start_3h", None), ("wait_edge", None),
    ("start_early", "JADWAL_DI_LUAR_1_3_JAM"), ("start_late", "JADWAL_DI_LUAR_1_3_JAM"), ("wait_late", "MENUNGGU_LEBIH_360S"),
    ("age_stale", "UMUR_SAMPEL_PRA_REBOOT"), ("age_negative", "UMUR_SAMPEL_PRA_REBOOT"),
    ("replay_b22c", "OFFSET_INVALID_ATAU_DI_LUAR_AMBANG row=2"),
    ("offset_empty", "OFFSET_INVALID"), ("offset_edge", "OFFSET_INVALID"), ("offset_edge_neg", "OFFSET_INVALID"),
    ("recheck_high", "OFFSET_LOG_DI_LUAR_AMBANG"), ("peer", "SUMBER_NTP"), ("li", "SUMBER_NTP"),
    ("csv_extra", "CSV_FIELDS_INVALID row=2"), ("csv_multiline", "CSV_FIELDS_INVALID row=2"),
    ("csv_missing", "BUKTI_HILANG"), ("single_post", "BOOT_STABILITY_UNCONFIRMED"),
    ("event_changed", "BOOT_INVALID"), ("event_missing", "GUARD_TIDAK_DIJALANKAN"),
    ("event_two", "JUMLAH_EVENT12=2"), ("event_later", "ADA_BOOT_LEBIH_BARU"),
    ("event_shifted", "GUARD_TIDAK_DIJALANKAN"), ("no_1074", "EVENT1074"),
    ("append_missing", "APPEND_COUNT"), ("append_late", "TIMEOUT_600S_UTC"), ("rollback", "RESUME_CLOCK_ROLLBACK"),
    ("confirm_missing", "BOOT_CONFIRM_COUNT=0"), ("confirm_wrong", "BOOT_CONFIRM_TIDAK_COCOK"),
    ("confirm_order", "BOOT_CONFIRM_BUKAN_TEPAT"),
    ("guard_missing", "ALAT_HILANG"), ("guard_empty", "GUARD_HASH_BERBEDA"),
    ("proc_partial", "BUKAN_SATU_PASANGAN"), ("proc_double", "BUKAN_SATU_PASANGAN"),
    ("proc_pid", "PERINTAH_ATAU_PID"), ("proc_args", "PERINTAH_ATAU_PID"), ("launch_fail", "PELUNCURAN_GAGAL"),
    ("task_delay", "PEMICU_BUKAN_STARTUP"), ("task_retry", "RETRY_ATAU_SUSULAN"),
    ("task_time", "JADWAL_TIDAK_COCOK"), ("reboot_twice", "BUKAN_SATU_REBOOT"),
    ("config_hash", "CONFIG_HASH_BERBEDA"), ("b22c", "BUKAN_SERI_B22D"),
    ("check_missing", "URUTAN_LOG"), ("check_unsynced", "CHECK_SYNC"), ("check_extra", "CHECK_SYNC"),
    ("recheck_boot", "RECHECK_TIDAK_COCOK"), ("recheck_lost", "RECHECK_TIDAK_COCOK"),
    ("retry_absent", "RETRY_TIDAK_SESUAI"), ("retry_extra", "RETRY_TIDAK_SESUAI"),
    ("retry_order", "URUTAN_LOG"), ("retry_lost", "RETRY_TIDAK_SESUAI"),
    ("confirm_offset", "OFFSET_CSV_TIDAK_COCOK"), ("recheck_differs", "OFFSET_CSV_TIDAK_COCOK"),
    ("errors_missing", "RETRY_TANPA_ERRORS_LOG"), ("errors_twice", "RETRY_GAGAL"), ("errors_corrupt", "ERRORS_LOG_INVALID"),
    ("cross_header", "CEK_SILANG_TIDAK_LENGKAP"), ("cross_no_post", "CEK_SILANG_TIDAK_LENGKAP"),
    ("cross_one_server", "CEK_SILANG_TIDAK_LENGKAP"), ("cross_stale", "CEK_SILANG_BERHENTI"),
    ("cross_corrupt", "CEK_SILANG_INVALID"), ("cross_truncated", "CEK_SILANG_TERPOTONG"),
    ("reboot_args", "AKSI_TIDAK_COCOK"), ("reboot_in_tree", "SKRIP_REBOOT_DI_WORKTREE"),
    ("reboot_hash", "SKRIP_REBOOT_HASH_BERBEDA"),
    # Metode M-B: plafon 1,0 s di jendela, sampel terakhir jendela dan sesudahnya tetap 0,1 s.
    ("mb_replay", None), ("mb_low", None), ("mb_open", "JENDELA_BELUM_TERTUTUP"),
    ("mb_ceiling", "OFFSET_LOG_DI_LUAR_AMBANG"), ("mb_retry_high", "OFFSET_LOG_DI_LUAR_AMBANG"),
    ("mb_after", "OFFSET_INVALID_ATAU_DI_LUAR_AMBANG"),
])
def test_acceptance_b22d_transisi(tmp_path, monkeypatch, b22_shell, case, error):
    monkeypatch.setenv("COMPUTERNAME", "B22D")
    monkeypatch.setenv("TZ", "Asia/Shanghai")  # Efektif di Linux. XPath palsu memeriksa jendela UTC di semua OS.
    ev = tmp_path / ("b22c" if case == "b22c" else "b22d")
    ev.mkdir()
    cfg = tmp_path / "vps.config.b22d.psd1"
    cfg.write_text(f"@{{ Paths = @{{ Evidence = '{ev}' }}\n Time = @{{ NtpServers = 'time.windows.com,0x9'; TargetOffsetS = 0.1 }} }}")
    here = tmp_path / "wt" / "reports" / "fase6_20261219"
    scripts = tmp_path / "wt" / "deployment" / "vps" / "scripts"
    here.mkdir(parents=True)
    scripts.mkdir(parents=True)
    for name in ("Assert-B22RebootSeries.ps1", "Cek-SilangJam.ps1"):
        shutil.copy(PHASE6 / name, here)
    shutil.copy(SCRIPTS / "Measure-QuantLabClock.ps1", scripts)
    tool = here / "Transisi-B22d.ps1"
    src = (PHASE6 / tool.name).read_text(encoding="utf-8")
    if os.name != "nt":  # Hanya syarat edisi yang diganti di salinan Linux.
        assert src.count("Major -ne 5") == 1
        src = src.replace("Major -ne 5", "Major -lt 5")
    tool.write_text(src, encoding="utf-8")

    boot, stamp = "2020-01-01T00:01:00.1234567Z", "2020-01-01T00:02:18.0000000Z"
    peer = "other" if case == "peer" else "time.windows.com,0x9"
    first = {"replay_b22c": "0.978997", "offset_empty": "", "offset_edge": "0.100000",
             "offset_edge_neg": "-0.100000", "csv_extra": "0,978997", "mb_replay": "0.978997", "mb_open": "0.978997", "mb_after": "0.978997",
             "mb_ceiling": "1.000000", "mb_retry_high": "1.200000"}.get(case, "0.001000")
    # Baris pra-reboot tiap 300 s dari awal seri, relatif terhadap jadwal 00:00:00Z.
    start, tick = {"start_1h": ("2019-12-31T23:00:00", 0), "start_early": ("2019-12-31T23:00:00", 1),
                   "start_3h": ("2019-12-31T21:00:00", 0), "start_late": ("2019-12-31T20:59:59.999999", 9),
                   }.get(case, ("2019-12-31T22:00:10", 0))
    t, last = datetime.fromisoformat(start), datetime(2020, 1, 1, 0, 0, 10)
    pre = []
    while t < last:
        pre.append(f"{t:%Y-%m-%dT%H:%M:%S.%f}{tick}Z")
        t += timedelta(seconds=300)
    pre.append("2020-01-01T00:00:10.0000000Z")
    if error:
        error = error.replace("row=2", f"row={len(pre) + 1}")
    raw = ("utc,boot_utc,source,synced,offset_s\n"
           + "".join(f'{u},2019-12-30T00:00:00.0000000Z,"time.windows.com,0x9",True,0.000100\n' for u in pre) +
           f'{stamp},{boot},"{peer}",{case != "li"},{first}\n')
    if case != "single_post":
        raw += f'2020-01-01T00:07:18.0000000Z,{boot},"time.windows.com,0x9",True,-0.063700\n'
    if case.startswith("mb_") and case != "mb_open":
        raw += f'2020-01-01T00:12:18.0000000Z,{boot},"time.windows.com,0x9",True,{"0.100000" if case == "mb_after" else "0.001000"}\n'
    if case == "cross_stale":  # Seri utama terus bertambah, cek silang tertinggal 648 s.
        raw += f'2020-01-01T00:12:18.0000000Z,{boot},"time.windows.com,0x9",True,0.001000\n'
    if case == "csv_quoted":
        raw = raw.replace(pre[0], f'"{pre[0]}"', 1)
    if case == "csv_multiline":
        raw = raw.replace(f'{boot},"time', f'{boot},"ti\nme', 1)
    series = ev / "clock-series-B22D.csv"
    if case != "csv_missing":
        series.write_bytes(raw.encode())
    recheck = {"replay_b22c": "0.978997", "recheck_high": "0.978997", "recheck_differs": "0.002",
               "mb_replay": "0.978997", "mb_open": "0.978997", "mb_after": "0.978997", "mb_ceiling": "1"}.get(case, "0.001")
    retried = case in ("retry_unmeasured", "retry_order", "retry_lost", "errors_missing", "errors_twice", "mb_retry_high")
    if retried or case == "retry_absent":
        recheck = "OFFSET_UNMEASURED"
    done = {"append_late": "2020-01-01T00:10:10.5000000Z", "rollback": "2020-01-01T00:02:17.0000000Z"}.get(case, stamp)
    confirm = f"{stamp} BOOT_CONFIRM boot={boot if case != 'confirm_wrong' else '2020-01-01T00:01:01Z'} offset_csv={first if case != 'confirm_offset' else '0.002000'}"
    lines = ["2020-01-01T00:01:30.0000000Z START last=2020-01-01T00:00:10.0000000Z "
             "deadline=2020-01-01T00:10:10.0000000Z budget_ticks=5200000000"]
    checks = {"check_missing": [], "check_unsynced": ["False"], "check_extra": ["True", "True"],
              "check_pending": ["False", "False", "True"]}.get(case, ["True"])
    lines += [f"2020-01-01T00:02:1{5 + i}.0000000Z CHECK source=time.windows.com,0x9 LI=0 synced={c}" for i, c in enumerate(checks)]
    lines.append(f"2020-01-01T00:02:17.5000000Z RECHECK source=time.windows.com,0x9 LI=0 synced={case != 'recheck_lost'} "
                 f"boot={boot if case != 'recheck_boot' else '2020-01-01T00:01:01Z'} offset_s={recheck}")
    if retried or case == "retry_extra":
        pair = [f"{stamp} RETRY_OFFSET peer=time.windows.com offset_s={"1.2" if case == "mb_retry_high" else "0.001"}",
                f"{stamp} RETRY source=time.windows.com,0x9 LI=0 synced={case != 'retry_lost'}"]
        lines += pair[::-1] if case == "retry_order" else pair
    if retried and case != "errors_missing" or case == "errors_corrupt":
        unmeasured = "2020-01-01T00:02:17.6000000Z OFFSET_UNMEASURED peer=time.windows.com attempt="
        Path(f"{series}.errors.log").write_text({"errors_twice": f"{unmeasured}1\n{unmeasured}2\n",
                                                 "errors_corrupt": "rusak\n"}.get(case, f"{unmeasured}1\n"))
    if case == "confirm_order":
        lines.insert(1, confirm)
    elif case != "confirm_missing":
        lines.append(confirm)
    if case != "append_missing":
        lines.append(f"{done} APPEND utc={stamp} boot={boot} elapsed_ticks=480000000")
    Path(f"{series}.lanjut.log").write_bytes(("\n".join(lines) + "\n").encode())
    logged = {"age_edge": "20.0000000", "age_stale": "20.0000001", "age_negative": "09.9999999", "age_zero": "10.0000000"}.get(case, "11.0000000")
    Path(f"{series}.reboot.log").write_text(f"2020-01-01T00:00:{logged}Z last=2020-01-01T00:00:10.0000000Z\n" * (1 + (case == "reboot_twice")))
    cross = "utc,boot_utc,server,offset_s,raw\n"
    for u in ("2019-12-31T23:59:00.0000000Z", "2020-01-01T00:01:30.0000000Z", *["2020-01-01T00:06:30.0000000Z"] * case.startswith("mb_")):
        for server in ("time.windows.com", "pool.ntp.org"):
            if (case == "cross_header" or case == "cross_no_post" and u.startswith("2020")
                    or case == "cross_one_server" and server == "pool.ntp.org"):
                continue
            cross += f'{u},{u},{server},{"" if case == "cross_unmeasured" else "+0.0010000"},"Tracking, {server}"\n'
    if case == "cross_corrupt":
        cross = cross.replace("+0.0010000", "0,001", 1)
    (ev / "clock-crosscheck.csv").write_bytes(cross.encode()[:-1 if case == "cross_truncated" else None])

    exe = "powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File"
    cmds = [f'{exe} "{scripts / "Measure-QuantLabClock.ps1"}" -ConfigPath "{cfg}" -Hours 30 -IntervalSeconds 300 -Lanjut',
            f'{exe} "{here / "Cek-SilangJam.ps1"}" -Hours 30 -Csv "{ev / "clock-crosscheck.csv"}"']
    jalan = ("2019-12-31T23:00:00Z Baru PID=1 lama\n2019-12-31T23:10:00Z Lanjut FAIL SUDAH_JALAN\n"
             + "".join(f"2020-01-01T00:01:2{i}Z Lanjut PID={10 + i} {c}\n" for i, c in enumerate(cmds)))
    if case == "launch_fail":
        jalan += "2020-01-01T00:01:29Z Lanjut FAIL SUDAH_JALAN\n"
    (ev / "jalan.log").write_text(jalan)
    procs = [{"ProcessId": 10 + i, "CommandLine": c} for i, c in enumerate(cmds)]
    if case == "proc_partial":
        procs.pop()
    if case == "proc_double":
        procs.append(dict(procs[0], ProcessId=12))
    if case == "proc_pid":
        procs[0]["ProcessId"] = 99
    if case == "proc_args":
        procs[0]["CommandLine"] = procs[0]["CommandLine"].replace("-Hours 30", "-Hours 3")
    # Awalan "=" mencegah ConvertFrom-Json PowerShell 7 mengubah teks menjadi DateTime.
    events = [{"id": 1074, "at": "=2020-01-01T00:00:21Z"}, {"id": 12, "at": "=" + boot}]
    if case == "no_1074":
        events.pop(0)
    if case == "event_missing":
        events.pop()
    if case == "event_changed":
        events[1]["at"] = "=2020-01-01T00:01:01.3890000Z"
    if case == "event_shifted":  # Event nyata tepat 8 jam lebih awal tidak boleh diterima.
        events[1]["at"] = "=2019-12-31T16:01:00.1234567Z"
    if case in ("event_two", "event_later"):
        events.append({"id": 12, "at": "=2020-01-01T00:05:00Z" if case == "event_two" else "=2020-01-01T09:00:00Z"})
    launch = f'-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{here / "Lanjut-SeriJam-B22d.ps1"}" -Mode Lanjut'
    delay = "<Delay>PT30S</Delay>" if case == "task_delay" else ""
    retry = "<RestartOnFailure><Count>3</Count></RestartOnFailure>" if case == "task_retry" else ""
    at = "2020-01-01T00:00:00+08:00" if case == "task_time" else "2020-01-01T08:00:00+08:00"
    # Log reboot 00:00:11Z tepat 360 s, atau 360 s + 1 tick, sesudah jadwal.
    plan = {"wait_edge": "2019-12-31T23:54:11Z", "wait_late": "2019-12-31T23:54:10.9999999Z"}.get(case, "2020-01-01T00:00:00Z")
    at = plan if case.startswith("wait_") else at
    tools = here if case == "reboot_in_tree" else tmp_path / "tools"
    tools.mkdir(exist_ok=True)
    reboot = tools / "Reboot-B22d.ps1"
    reboot.write_text("# skrip reboot sintetis\n")
    reboot_args = f'-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{reboot}"' + (" -Paksa" if case == "reboot_args" else "")
    fixture = tmp_path / "fixture.json"
    fixture.write_text(json.dumps({"events": events, "procs": procs, "tasks": {
        "QuantLab-B22d-Lanjut": transisi_task(f"<BootTrigger>{delay}</BootTrigger>", launch, retry),
        "QuantLab-B22d-Reboot": transisi_task(f"<TimeTrigger><StartBoundary>{at}</StartBoundary></TimeTrigger>", reboot_args)}}))
    if case == "guard_missing":
        (here / "Assert-B22RebootSeries.ps1").unlink()
    if case == "guard_empty":
        (here / "Assert-B22RebootSeries.ps1").write_text("exit 0\n")
    driver = tmp_path / "driver.ps1"
    driver.write_text(TRANSISI_MOCK.replace("'2020-01-01T00:00:00Z'", f"'{plan}'")
                      .replace("'M-A'", "'M-B'" if case.startswith("mb_") else "'M-A'"))
    sha = "0" * 64 if case == "config_hash" else hashlib.sha256(cfg.read_bytes()).hexdigest()
    reboot_sha = "0" * 64 if case == "reboot_hash" else hashlib.sha256(reboot.read_bytes()).hexdigest()
    before = {p.name: p.read_bytes() for p in ev.iterdir()}
    rc, out = run_ps(tmp_path, driver, tool, fixture, cfg, sha, reboot_sha, engine=b22_shell)

    assert {p.name: p.read_bytes() for p in ev.iterdir() if p.is_file()} == before  # Sumber tidak berubah.
    if error is None:
        assert rc == 0 and out.count("VERIFIKASI_B22D_OK_INTERIM") == 1, out
        folder, = ev.glob("verifikasi-*")
        assert (folder / series.name).read_bytes() == raw.encode()
        hashes = (folder / "hash.txt").read_text()
        assert hashlib.sha256(raw.encode()).hexdigest() in hashes and "Transisi-B22d.ps1" in hashes and "Reboot-B22d.ps1" in hashes
        assert (folder / "verifikasi.log").read_text().count("OK_INTERIM") == 1
        return
    assert rc != 0 and error in out and "_OK" not in out, out
    for folder in ev.glob("verifikasi-*"):
        log = (folder / "verifikasi.log").read_text()
        assert error in log and "_OK" not in log


def test_acceptance_b22d_transisi_pin():
    guard = (PHASE6 / "Assert-B22RebootSeries.ps1").read_bytes().replace(b"\r\n", b"\n")
    src = (PHASE6 / "Transisi-B22d.ps1").read_text(encoding="utf-8")
    assert f"$guardSha = '{hashlib.sha256(guard).hexdigest()}'" in src
    code = "\n".join(line for line in src.splitlines() if not line.lstrip().startswith("#"))
    assert code.isascii() and code.count("OK_INTERIM") == 1 and "-FilterHashtable" not in code
    for forbidden in ("w32tm", "shutdown", "Register-ScheduledTask", "Stop-Process", "Set-Item", "Invoke-CimMethod"):
        assert forbidden not in code


# ----------------------------------------------------------------------------- metode M-B dan operasi seri B22d
# Definisi: disposisi IQA #205 (7973697275), diputuskan owner sebagai pelonggaran V1b (7974512984).
# Tiap kasus: (detik sesudah T0, offset) untuk sampel pascaboot. T0 = sampel terakhir sebelum reboot.
MB_CASES = {
    "replay_b22c": ([(138, "0.978997"), (438, "-0.0637"), (738, "-0.0219")], None),
    "window_edge": ([(300, "0.978997"), (600, "0.01"), (900, "0.01")], None),
    "one_tick_after": ([(300, "0.01"), (600.0000001, "0.5"), (900, "0.01")], "OFFSET_INVALID"),
    "last_at_600_high": ([(300, "0.01"), (600, "0.5"), (900, "0.01")], "SAMPEL_TERAKHIR_JENDELA"),
    "just_below_ceiling": ([(138, "0.999999"), (438, "0.099999"), (738, "0")], None),
    "ceiling": ([(138, "1.000000"), (438, "0"), (738, "0")], "OFFSET_INVALID"),
    "ceiling_neg": ([(138, "-1.000000"), (438, "0"), (738, "0")], "OFFSET_INVALID"),
    "last_edge": ([(138, "0.5"), (438, "0.100000"), (738, "0")], "SAMPEL_TERAKHIR_JENDELA"),
    "last_edge_neg": ([(138, "0.5"), (438, "-0.100000"), (738, "0")], "SAMPEL_TERAKHIR_JENDELA"),
    "single_ok": ([(400, "0.09"), (700, "0.01"), (1000, "0")], None),
    "single_high": ([(400, "0.5"), (700, "0.01"), (1000, "0")], "SAMPEL_TERAKHIR_JENDELA"),
    "after_edge": ([(138, "0.5"), (438, "0"), (738, "0.100000")], "OFFSET_INVALID"),
    "nan": ([(138, "NaN"), (438, "0"), (738, "0")], "OFFSET_INVALID"),
    "unmeasured": ([(138, "OFFSET_UNMEASURED"), (438, "0"), (738, "0")], None),  # Pesan berbeda per alat.
    "unsynced": ([(138, "0.5"), (438, "0"), (738, "0")], "SUMBER_NTP_ATAU_SYNC_INVALID"),
    "gap": ([(600.0000001, "0"), (900, "0")], "CADENCE_INVALID"),
    "pre_boot_high": ([(138, "0.5"), (438, "0"), (738, "0")], "OFFSET_INVALID"),
    "tight_target": ([(138, "0.5"), (438, "0.06"), (738, "0")], "SAMPEL_TERAKHIR_JENDELA"),
    "second_reboot": ([(138, "0.5"), (438, "0"), (738, "0"), (1038, "0")], "REBOOT"),
    "second_in_window": ([(138, "0.5"), (438, "0"), (738, "0")], "REBOOT"),
}
MB_GAGAL = {"unmeasured"} | {k for k, v in MB_CASES.items() if v[1]}


def iso7(base, seconds):
    ticks = round(seconds * 10**7)
    return f"{base + timedelta(seconds=ticks // 10**7):%Y-%m-%dT%H:%M:%S}.{ticks % 10**7:07d}Z"


def mb_series(case, base, before, after=0):
    """Seri 300 s: `before` sampel sebelum dan termasuk T0, kasus, lalu `after` sampel bersih."""
    rows = [(iso7(base, -300 * i), iso7(base, -300 * before - 60), "True", "0.0001") for i in reversed(range(before))]
    boot, post = iso7(base, 13), list(MB_CASES[case][0])
    post += [(post[-1][0] + 300 * (i + 1), "0.0001") for i in range(after)]
    for i, (sec, offset) in enumerate(post):
        again = case == "second_reboot" and sec > 738 or case == "second_in_window" and sec > 138
        reboot2 = iso7(base, 750 if case == "second_reboot" else 200)
        rows.append((iso7(base, sec), reboot2 if again else boot, str(case != "unsynced" or i > 0), offset))
    if case == "pre_boot_high":
        rows[before - 1] = rows[before - 1][:3] + ("0.5",)
    text = "utc,boot_utc,source,synced,offset_s\n" + "".join(f'{u},{b},"time.windows.com,0x9",{s},{o}\n' for u, b, s, o in rows)
    return text, boot, iso7(base, post[0][0])


@pytest.mark.parametrize("case", MB_CASES)
def test_acceptance_b22d_mb_guard(tmp_path, b22_shell, case):
    target = 0.05 if case == "tight_target" else 0.1
    cfg, paths = write_config(tmp_path, replace=[("TargetOffsetS     = 0.1", f"TargetOffsetS     = {target}")])
    series = paths["Evidence"] / "snapshot.csv"
    raw, boot, stamp = mb_series(case, datetime(2020, 1, 1), 3)
    series.write_bytes(raw.encode())
    error = {"second_reboot": "BOOT_INVALID", "second_in_window": "BOOT_INVALID"}.get(case, MB_CASES[case][1])
    rc, out = verify_b22(tmp_path, b22_shell, cfg, series, boot, append_log(stamp, boot), "M-B")
    assert (rc != 0) == (case in MB_GAGAL), out
    assert not error or error in out, out


@needs_pwsh
def test_b22d_mb_guard_jendela_terbuka(tmp_path):
    """Tanpa sampel sesudah T0 + 600 s, sampel terakhir jendela belum pasti."""
    cfg, paths = write_config(tmp_path)
    raw, boot, stamp = mb_series("replay_b22c", datetime(2020, 1, 1), 3)
    series = paths["Evidence"] / "snapshot.csv"
    series.write_text("\n".join(raw.splitlines()[:-1]) + "\n")
    rc, out = verify_b22(tmp_path, PWSH, cfg, series, boot, append_log(stamp, boot), "M-B")
    assert rc != 0 and "JENDELA_BELUM_TERTUTUP" in out, out


def mb_validate(tmp_path, engine, raw, target=0.1, metode="M-B"):
    cfg, paths = write_config(tmp_path, replace=[("TargetOffsetS     = 0.1", f"TargetOffsetS     = {target}")])
    (paths["State"] / "current.json").write_text(json.dumps(
        {"sha": SHA, "worktree": str(paths["Worktrees"] / SHA[:12]), "venv": str(paths["Venvs"] / SHA[:12])}))
    series = paths["Evidence"] / "series.csv"
    series.write_bytes(raw.encode())
    args = ["-Metode", metode] if metode else []
    rc, out = run_ps(tmp_path, "Test-QuantLabVpsAcceptance.ps1", "-ConfigPath", cfg, "-ClockCsv", series, *args,
                     facts=compliant_facts(), engine=engine)
    row, = [line for line in out.splitlines() if re.match(r"V1b", line)]
    return rc, out, row


@pytest.mark.parametrize("case", MB_CASES)
def test_acceptance_b22d_mb_validator(tmp_path, b22_shell, case):
    raw, _, _ = mb_series(case, datetime(2026, 12, 14, 20), 20, 280)
    rc, out, row = mb_validate(tmp_path, b22_shell, raw, 0.05 if case == "tight_target" else 0.1)
    if case in MB_GAGAL:
        assert rc == 1 and re.match(r"V1b-MB\s+AUTO-FAIL", row) and (MB_CASES[case][1] or "") in row, out
        return
    assert rc == 0 and re.match(r"V1b-MB\s+AUTO-PASS\s+PASS metode M-B, BUKAN PASS V1b", row), out
    # Setiap nilai di dalam jendela ikut dilaporkan, dan tidak ada baris V1b asli yang bisa terbaca sebagai lulus.
    for sec, offset in MB_CASES[case][0]:
        assert (f"={offset}" in row) == (sec <= 600) or offset in ("0", "0.01"), row
    assert not re.search(r"^V1b\s", out, re.M), out


@pytest.mark.parametrize("metode", [None, "M-A"])
def test_acceptance_b22d_ma_default_menolak_replay(tmp_path, b22_shell, metode):
    raw, boot, stamp = mb_series("replay_b22c", datetime(2026, 12, 14, 20), 20, 280)
    rc, out, row = mb_validate(tmp_path, b22_shell, raw, metode=metode)
    assert rc == 1 and re.match(r"V1b\s+AUTO-FAIL.*OFFSET_INVALID_ATAU_DI_LUAR_AMBANG", row), out


@needs_pwsh
def test_b22d_mb_seri_berakhir_di_jendela(tmp_path):
    raw, _, _ = mb_series("replay_b22c", datetime(2026, 12, 15, 20), 300)
    _, out, row = mb_validate(tmp_path, PWSH, "\n".join(raw.splitlines()[:-1]) + "\n")
    assert "AUTO-FAIL" in row and "JENDELA_BELUM_TERTUTUP" in row, out


def test_b22d_mb_bukan_bukti_l8():
    """Baris V1b-MB tidak memenuhi syarat V1b penilai L8. Penerimaannya perlu opsi --mb-* dan keputusan owner."""
    text = (ROOT / "tools" / "owner" / "nilai_bukti_l8.py").read_text(encoding="utf-8")
    assert 'forbidden = "V1b" if mb else "V1b-MB"' in text and "line.split()[:1] == [item]" in text
    assert "def check_vps(folder, wrapper, sha, mb=None)" in text and "V1b-MB, bukan PASS V1b" in text


SERI_MOCK = r"""
param($Tool, $Fixture, $Langkah, $Pra, $Sha, $Izin, $Iqa, $Owner)
$global:fx = Get-Content -LiteralPath $Fixture -Raw | ConvertFrom-Json
$global:tasks = @{}
$global:aksi = @{}
foreach ($p in $fx.tasks.PSObject.Properties) { $global:tasks[$p.Name] = $p.Value }
$global:procs = @($fx.procs)
$global:mut = $fx.mut
function global:Catat($t) { [IO.File]::AppendAllText($global:mut, "$t`n") }
function global:Start-Sleep { [CmdletBinding()] param($Seconds, $Milliseconds) }
function global:Get-WinEvent { [CmdletBinding()] param($LogName, $FilterXPath, $MaxEvents) [pscustomobject]@{ TimeCreated = [DateTime]::UtcNow.AddDays(-1) } }
function global:Get-CimInstance { [CmdletBinding()] param([Parameter(Position=0)]$ClassName, $Filter)
    if ($ClassName -eq 'Win32_OperatingSystem') { return [pscustomobject]@{ LastBootUpTime = [DateTime]::Now.AddDays(-1) } }
    $global:procs }
function global:Invoke-CimMethod { [CmdletBinding()] param([Parameter(Position=0)]$ClassName, $MethodName, $Arguments)
    Catat 'CREATE'
    $id = 100 + $global:procs.Count
    $global:procs += [pscustomobject]@{ ProcessId = $id; CommandLine = $Arguments.CommandLine }
    if ($Arguments.CommandLine -match 'Measure') { [IO.File]::WriteAllText($global:fx.csv, "utc,boot_utc,source,synced,offset_s`n" + [DateTime]::UtcNow.ToString('o') + ',2020-01-01T00:00:00Z,"time.windows.com,0x9",True,' + $global:fx.first + "`n") }
    [pscustomobject]@{ ReturnValue = 0; ProcessId = $id } }
# Seperti modul aslinya, fungsi ini tidak mewarisi $ErrorActionPreference pemanggil.
New-Module -Name TiruanTask {
function Get-ScheduledTask { [CmdletBinding()] param($TaskName)
    if ($global:fx.galat -eq 'Get') { Write-Error 'TS_GALAT'; return }
    foreach ($k in @($global:tasks.Keys)) { if (-not $TaskName -or $k -eq $TaskName) { [pscustomobject]@{ TaskName = $k; State = $global:tasks[$k] } } } }
function Export-ScheduledTask { [CmdletBinding()] param($TaskName)
    if ($global:fx.galat -eq 'Export' -and $TaskName -match 'Reboot') { Write-Error 'TS_GALAT'; return }
    $a = $global:aksi[$TaskName]
    if (-not $a) { return '<Task/>' }
    $b = if ($a[0] -eq 'STARTUP') { '<BootTrigger/>' } else { '<TimeTrigger><StartBoundary>' + $global:fx.boundary + '</StartBoundary></TimeTrigger>' }
    $global:fx.xml.Replace('@PEMICU@', $b).Replace('@ARG@', $a[1]) }
function New-ScheduledTaskPrincipal { [CmdletBinding()] param($UserId, $LogonType, $RunLevel) "$LogonType $RunLevel" }
function New-ScheduledTaskSettingsSet { [CmdletBinding()] param($MultipleInstances, [switch]$AllowStartIfOnBatteries, [switch]$DontStopIfGoingOnBatteries) "$MultipleInstances" }
function New-ScheduledTaskAction { [CmdletBinding()] param($Execute, $Argument) "$Argument" }
function New-ScheduledTaskTrigger { [CmdletBinding()] param([switch]$AtStartup, [switch]$Once, $At) if ($AtStartup) { 'STARTUP' } else { 'ONCE ' + $At.ToUniversalTime().ToString('o') } }
function Register-ScheduledTask { [CmdletBinding()] param($TaskName, $Action, $Trigger, $Principal, $Settings)
    if ($global:fx.galat -eq 'Register' -and $TaskName -match 'Reboot') { Write-Error 'TS_GALAT'; return }
    Catat "REGISTER $TaskName|$Trigger|$Principal|$Settings|$Action"; $global:tasks[$TaskName] = 'Ready'; $global:aksi[$TaskName] = @($Trigger, $Action) }
function Start-ScheduledTask { [CmdletBinding()] param($TaskName) [IO.File]::AppendAllText($global:fx.jalan, $global:fx.uji) }
function Disable-ScheduledTask { [CmdletBinding()] param($TaskName)
    if ($global:fx.galat2 -eq 'Disable') { Write-Error 'TS_GALAT_DISABLE'; return }
    Catat "DISABLE $TaskName"; $global:tasks[$TaskName] = 'Disabled' }
} | Import-Module -Global
function global:Stop-Process { [CmdletBinding()] param($Id, [switch]$Force) Catat "STOP $Id"; $global:procs = @($global:procs | Where-Object { $_.ProcessId -ne $Id }) }
$opsi = @{}
if ($Izin -eq 'ya') { $opsi.IzinOwner = $true }
if ($Langkah -eq 'Pasang') { $opsi.PersetujuanIqa = $Iqa; $opsi.PersetujuanOwner = $Owner }
& $Tool -Langkah $Langkah -PraRegistrasi $Pra -PraRegistrasiSha256 $Sha @opsi
exit $LASTEXITCODE
"""


class SeriB22d:
    """Tiruan host untuk Seri-B22d.ps1 di folder sementara. Hanya jalur, edisi dan dependensi Windows yang diganti."""

    def __init__(self, tmp, engine):
        self.tmp, self.engine = tmp, engine
        self.lab = tmp / "lab"
        self.here = tmp / "wt" / "reports" / "fase6_20261219"
        self.scripts = tmp / "wt" / "deployment" / "vps" / "scripts"
        self.ev, self.state = self.lab / "evidence" / "b22d", self.lab / "state" / "b22d"
        for folder in (self.here, self.scripts, self.lab / "config", self.lab / "tools", self.lab / "evidence", self.lab / "state"):
            folder.mkdir(parents=True)
        for name in ("Cek-SilangJam.ps1", "Assert-B22RebootSeries.ps1", "USULAN_METODE_B22D_20261223.md"):
            shutil.copy(PHASE6 / name, self.here)
        for name in ("Measure-QuantLabClock.ps1", "Test-QuantLabVpsAcceptance.ps1"):
            shutil.copy(SCRIPTS / name, self.scripts)
        (self.scripts / "QuantLabVps.psm1").write_text(
            "function Initialize-QlContext($ConfigPath) {}\nfunction Get-QlClockStatus { "
            "[pscustomobject]@{ Source = 'time.windows.com'; Leap = '0'; Synced = $true; OffsetS = 0.001 } }\nExport-ModuleMember -Function *-Ql*\n")
        self.head = "a" * 40
        git = tmp / "git.ps1"
        git.write_text(f"$global:LASTEXITCODE = 0\nif ($args[2] -eq 'rev-parse') {{ '{self.head}' }}\n"
                       "elseif (Test-Path (Join-Path $args[1] 'kotor')) { ' M x' }\n")
        self.sources = {}
        for name in ("Seri-B22d.ps1", "Lanjut-SeriJam-B22d.ps1", "Reboot-B22d.ps1", "Transisi-B22d.ps1"):
            src = (PHASE6 / name).read_text(encoding="utf-8").replace(r"C:\Program Files\Git\cmd\git.exe", str(git))
            src = re.sub(r"C:(\\QuantLab(?:\\[\w.-]+)*)", lambda m: str(self.lab.joinpath(*m[1].split("\\")[2:])), src)
            src = src.replace("evidence\\b22d\\clock", "evidence/b22d/clock")
            if os.name != "nt":
                src = src.replace("Major -ne 5", "Major -lt 5")
                if name.startswith("Transisi"):  # Pemisah jalur saja.
                    src = src.replace(r"deployment\vps\scripts\Measure", "deployment/vps/scripts/Measure").replace(r"'..\..'", "'../..'")
                src = src.replace("$akun = [Security.Principal.WindowsIdentity]::GetCurrent()", "$akun = [pscustomobject]@{ Name = 'HOST\\op' }")
                src = re.sub(r"if \(-not \(New-Object Security\.Principal\.WindowsPrincipal.*\n", "\n", src)
                src = src.replace(r'"$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"', f"'{engine}'")
            (self.here / name).write_text(src, encoding="utf-8")
        self.old = self.lab / "config" / "vps.config.b22c.psd1"
        self.cfg = self.lab / "config" / "vps.config.b22d.psd1"
        text = "@{{ Paths = @{{ Evidence = '{}' }}\n Time = @{{ NtpServers = 'time.windows.com,0x9'; TargetOffsetS = 0.1 }} }}\n"
        self.old.write_text(text.format(self.lab / "evidence" / "b22c"))
        self.cfg.write_text(text.format(self.ev))
        self.csv = self.ev / "clock-series-B22D.csv"
        self.mut = tmp / "mut.log"
        self.mut.touch()
        self.reboot = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(hours=2)
        self.pra = tmp / "pra.psd1"
        self.fields = {
            "Metode": "M-B", "AlatSha": self.head, "ConfigSha256": self.sha(self.cfg), "BuktiPenyedia": "",
            "DokumenMetodeSha256": self.sha(self.here / "USULAN_METODE_B22D_20261223.md"),
            "RebootScriptSha256": self.sha(self.here / "Reboot-B22d.ps1"), "RebootUtc": f"{self.reboot:%Y-%m-%dT%H:%M:%SZ}",
            "BatasRebootS": 360, "JendelaS": 600, "AmbangS": 0.1, "PlafonS": 1.0}
        self.iqa, self.owner = (f"https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-{i}" for i in (1, 2))
        self.write_pra()
        exe = "powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File"
        self.cmds = [f'{exe} "{self.scripts / "Measure-QuantLabClock.ps1"}" -ConfigPath "{self.cfg}" -Hours 30 -IntervalSeconds 300',
                     f'{exe} "{self.here / "Cek-SilangJam.ps1"}" -Hours 30 -Csv "{self.ev / "clock-crosscheck.csv"}"']
        self.fixture = {"tasks": {"QuantLab-B22c-Lanjut": "Disabled"}, "procs": [], "mut": str(self.mut), "csv": str(self.csv),
                        "jalan": str(self.ev / "jalan.log"), "first": "0.000100",
                        "uji": "2026-01-01T00:00:00Z Lanjut FAIL SUDAH_JALAN\n", "boundary": "x",
                        "galat": "", "galat2": "", "xml": transisi_task("@PEMICU@", "@ARG@")}

    @staticmethod
    def sha(path):
        return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n") if path.suffix == ".md" or path.name.startswith("Reboot")
                              else path.read_bytes()).hexdigest()

    def write_pra(self, **over):
        self.fields.update(over)
        self.pra.write_text("@{\n" + "".join(f"  {k} = {v!r}\n" for k, v in self.fields.items()) + "}\n")
        if self.state.exists():
            shutil.copy(self.pra, self.state / "pra-registrasi.psd1")

    def run(self, step, izin=True, sha=None):
        fixture, driver = self.tmp / "fx.json", self.tmp / "driver.ps1"
        # Awalan spasi mencegah ConvertFrom-Json PowerShell 7 mengubah teks menjadi DateTime.
        self.fixture["boundary"] = " " + self.reboot.isoformat() if self.fixture["boundary"] == "x" else self.fixture["boundary"]
        fixture.write_text(json.dumps(self.fixture))
        driver.write_text(SERI_MOCK)
        return run_ps(self.tmp, driver, self.here / "Seri-B22d.ps1", fixture, step, self.pra,
                      sha or hashlib.sha256(self.pra.read_bytes()).hexdigest(), "ya" if izin else "tidak",
                      self.iqa, self.owner, engine=self.engine)

    def running(self, hours_ago=0.2, rows=2, case=None):
        """Keadaan sesudah Pasang: folder, pra-registrasi beku, CSV, log dan satu pasangan proses."""
        self.ev.mkdir()
        self.state.mkdir()
        self.write_pra()
        start = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0) - timedelta(hours=hours_ago)
        self.csv.write_text(mb_series(case, start + timedelta(seconds=300 * 19), 20, 280)[0] if case else
                            "utc,boot_utc,source,synced,offset_s\n" + "".join(
                                f'{iso7(start, 300 * i)},2020-01-01T00:00:00Z,"time.windows.com,0x9",True,0.0001\n' for i in range(rows)))
        (self.ev / "clock-crosscheck.csv").write_text("utc,boot_utc,server,offset_s,raw\n")
        (self.ev / "jalan.log").write_text("2026-01-01T00:00:00Z Baru PID=100 x\n")
        self.fixture["procs"] = [{"ProcessId": 100 + i, "CommandLine": c} for i, c in enumerate(self.cmds)]
        (self.state / "seri-b22d.log").write_text(
            f"2026-01-01T00:00:00Z Pasang PRA_REGISTRASI metode={self.fields['Metode']} sha256={self.sha(self.pra)} alat=x reboot=x iqa=x owner=x\n")

    def verifikasi(self, case="ok", stamp="20260101T000000000Z"):
        """Folder hasil Transisi-B22d.ps1. Format baris OK dan hash.txt dikunci ke alat aslinya di tes statis."""
        folder = self.ev / f"verifikasi-{stamp}"
        folder.mkdir()
        raw = b"".join(self.csv.read_bytes().splitlines(keepends=True)[:25])
        if case == "bukan_awalan":
            raw = raw.replace(b"0.978997", b"0.078997")
        (folder / self.csv.name).write_bytes(raw)
        digest = "0" * 64 if case == "hash" else hashlib.sha256(raw).hexdigest()
        (folder / "hash.txt").write_text(f"{digest}  {self.csv.name}\n")
        metode = {"M-A": "M-B", "M-B": "M-A"}[self.fields["Metode"]] if case == "metode" else self.fields["Metode"]
        text = ("VERIFIKASI_B22D_GAGAL\nREBOOT_EVENT JUMLAH_EVENT12=2\n" if case == "gagal" else
                f"VERIFIKASI_B22D_OK_INTERIM metode={metode} event12=2026-01-01T00:00:00.0000000Z (bukan PASS V1b)\n")
        if case != "tanpa_hasil":
            (folder / "verifikasi.log").write_text(f"2026-01-01T00:00:00.0000000Z {text}")


@pytest.fixture
def seri(tmp_path, monkeypatch, b22_shell):
    monkeypatch.setenv("COMPUTERNAME", "B22D")
    return SeriB22d(tmp_path, b22_shell)


def test_acceptance_b22d_seri_pasang(seri):
    rc, out = seri.run("Pasang")
    assert rc == 0 and "PASANG_OK" in out, out
    assert seri.mut.read_text().split() == ["CREATE", "CREATE"]
    assert (seri.state / "pra-registrasi.psd1").read_bytes() == seri.pra.read_bytes()
    assert (seri.ev / "jalan.log").read_text().count(" Baru PID=") == 2
    # Pasang kedua selalu ditolak tanpa mutasi.
    rc, out = seri.run("Pasang")
    assert rc == 1 and "FOLDER_SUDAH_ADA" in out and len(seri.mut.read_text().split()) == 2, out


@pytest.mark.parametrize("case,error", [
    ("izin", "PERLU_IZIN_OWNER"), ("hash", "PRA_REGISTRASI_HASH_BERBEDA"), ("metode", "METODE_INVALID"),
    ("tanpa_iqa", "PERSETUJUAN_INVALID belum-ada"), ("owner_bebas", "PERSETUJUAN_INVALID ok"), ("kosong", "PRA_REGISTRASI_KOSONG RebootUtc"),
    ("plafon", "BATAS_PRA_REGISTRASI_BERBEDA"), ("jendela", "BATAS_PRA_REGISTRASI_BERBEDA"), ("ma_tanpa_bukti", "M_A_PERLU_BUKTI_PENYEDIA"),
    ("alat", "ALAT_SHA_BERBEDA"), ("kotor", "WORKTREE_KOTOR"), ("dokumen", "DOKUMEN_METODE_HASH_BERBEDA"),
    ("skrip_reboot", "SKRIP_REBOOT_HASH_BERBEDA"), ("config", "CONFIG_HASH_BERBEDA"), ("config_lain", "CONFIG_BEDA_SELAIN_EVIDENCE"),
    ("jadwal_dekat", "JADWAL_DI_LUAR_1_3_JAM"), ("jadwal_jauh", "JADWAL_DI_LUAR_1_3_JAM"),
    ("tautan_sama", "PERSETUJUAN_IQA_DAN_OWNER_SAMA"), ("tanpa_tools", "FOLDER_TOOLS_TIDAK_ADA"), ("skrip_ada", "SKRIP_REBOOT_SUDAH_ADA"),
    ("task_ada", "TASK_SUDAH_ADA"), ("scheduler_galat", "TS_GALAT"),
    ("task_lama", "TASK_LAMA_AKTIF"), ("proses", "PROSES_LAMA_AKTIF"), ("jam", "JAM_BELUM_SIAP"),
])
def test_acceptance_b22d_seri_pasang_ditolak(seri, case, error):
    over = {"metode": {"Metode": "M-C"}, "kosong": {"RebootUtc": ""},
            "plafon": {"PlafonS": 1.5}, "jendela": {"JendelaS": 900}, "ma_tanpa_bukti": {"Metode": "M-A"},
            "alat": {"AlatSha": "b" * 40}, "dokumen": {"DokumenMetodeSha256": "0" * 64}, "skrip_reboot": {"RebootScriptSha256": "0" * 64},
            "config": {"ConfigSha256": "0" * 64},
            "jadwal_dekat": {"RebootUtc": f"{seri.reboot - timedelta(minutes=58):%Y-%m-%dT%H:%M:%SZ}"},
            "jadwal_jauh": {"RebootUtc": f"{seri.reboot + timedelta(minutes=65):%Y-%m-%dT%H:%M:%SZ}"}}.get(case, {})
    if case == "tanpa_iqa":
        seri.iqa = "belum-ada"  # "-" ditolak pengurai argumen powershell.exe 5.1 sebelum alat berjalan.
    if case == "owner_bebas":
        seri.owner = "ok"
    if case == "tautan_sama":
        seri.owner = seri.iqa
    if case == "tanpa_tools":
        (seri.lab / "tools").rmdir()
    if case == "skrip_ada":
        (seri.lab / "tools" / "Reboot-B22d.ps1").write_text("lama")
    if case == "task_ada":
        seri.fixture["tasks"]["QuantLab-B22d-Reboot"] = "Disabled"
    if case == "scheduler_galat":  # Galat baca tidak boleh terbaca sebagai "tidak ada task".
        seri.fixture["galat"] = "Get"
        seri.fixture["tasks"]["QuantLab-B22c-Lanjut"] = "Ready"
    if case == "config_lain":
        seri.cfg.write_text(seri.cfg.read_text().replace("0.1", "0.2"))
        over = {"ConfigSha256": seri.sha(seri.cfg)}
    if case == "kotor":
        (seri.tmp / "wt" / "kotor").touch()
    if case == "task_lama":
        seri.fixture["tasks"]["QuantLab-B22c-Lanjut"] = "Ready"
    if case == "proses":
        seri.fixture["procs"] = [{"ProcessId": 1, "CommandLine": "powershell.exe -File Measure-QuantLabClock.ps1"}]
    if case == "jam":
        module = seri.scripts / "QuantLabVps.psm1"
        module.write_text(module.read_text().replace("0.001", "0.1"))
    seri.write_pra(**over)
    rc, out = seri.run("Pasang", izin=case != "izin", sha="0" * 64 if case == "hash" else None)
    assert rc == 1 and error in out and "PASANG_OK" not in out, out
    assert not seri.mut.read_text() and not seri.ev.exists() and not seri.state.exists()


def test_acceptance_b22d_seri_pasang_sampel_pertama_gagal(seri):
    seri.fixture["first"] = "0.100000"
    rc, out = seri.run("Pasang")
    assert rc == 1 and "SAMPEL_PERTAMA_GAGAL" in out and "PASANG_OK" not in out, out
    assert "STOP" not in seri.mut.read_text()  # Tidak ada penghentian otomatis.


@pytest.mark.parametrize("case,error", [
    ("valid", None), ("uji_pid", "UJI_TASK_GAGAL"), ("satu_proses", "BUKAN_SATU_PASANGAN"),
    ("metode_ganti", "PRA_REGISTRASI_BERUBAH_SESUDAH_PASANG"), ("jadwal", "JADWAL_TIDAK_COCOK"),
    ("di_luar", "JADWAL_DI_LUAR_1_3_JAM"), ("export_galat", "TS_GALAT"), ("boundary_kosong", "TASK_TERPASANG_TIDAK_SESUAI"),
    ("instance", "BUKAN_IGNORENEW"), ("ulang", "PEMICU_BUKAN_SEKALI"), ("register_galat", "TS_GALAT"),
    ("disable_galat", "TASK REBOOT MUNGKIN MASIH AKTIF"), ("log_pasang", "PRA_REGISTRASI_BERBEDA_DARI_LOG_PASANG"),
])
def test_acceptance_b22d_seri_tugas(seri, case, error):
    seri.running(hours_ago=1.5 if case == "di_luar" else 0.2)
    if case == "uji_pid":
        seri.fixture["uji"] = "2026-01-01T00:00:00Z Lanjut PID=7 x\n"
    if case == "satu_proses":
        seri.fixture["procs"].pop()
    if case == "jadwal":
        seri.fixture["boundary"] = " " + (seri.reboot + timedelta(hours=8)).isoformat()
    if case == "metode_ganti":  # Berganti metode sesudah Pasang harus ditolak.
        frozen = (seri.state / "pra-registrasi.psd1").read_bytes()
        seri.write_pra(BuktiPenyedia="x", Metode="M-A")
        (seri.state / "pra-registrasi.psd1").write_bytes(frozen)
    if case == "boundary_kosong":
        seri.fixture["boundary"] = ""
    if case == "instance":
        seri.fixture["xml"] = seri.fixture["xml"].replace("IgnoreNew", "Parallel")
    if case == "ulang":
        seri.fixture["boundary"] = f"{seri.reboot.isoformat()}</StartBoundary><Repetition><Interval>PT1H</Interval></Repetition><StartBoundary>"
    if case in ("export_galat", "register_galat", "disable_galat"):
        seri.fixture["galat"] = "Register" if case == "register_galat" else "Export"
        seri.fixture["galat2"] = "Disable" if case == "disable_galat" else ""
    if case == "log_pasang":  # Mengganti berkas beku sekaligus hash-nya tetap ditolak.
        seri.write_pra(BuktiPenyedia="lain")
    rc, out = seri.run("Tugas")
    mut = seri.mut.read_text().splitlines()
    if error:
        assert rc == 1 and error in out and "TUGAS_OK" not in out, out
        terdaftar = case in ("jadwal", "export_galat", "boundary_kosong", "instance", "ulang", "disable_galat")
        assert any("REGISTER QuantLab-B22d-Reboot" in m for m in mut) == terdaftar, mut
        assert ("DISABLE QuantLab-B22d-Reboot" in mut) == (terdaftar and case != "disable_galat"), mut
        assert not (seri.state / "tugas-ok.txt").exists()
        return
    assert (seri.state / "tugas-ok.txt").exists()
    assert rc == 0 and "TUGAS_OK" in out, out
    lanjut, reboot = mut
    launcher = seri.here / "Lanjut-SeriJam-B22d.ps1"
    # Argumen harus persis seperti yang dituntut Transisi-B22d.ps1.
    assert lanjut == f'REGISTER QuantLab-B22d-Lanjut|STARTUP|S4U Highest|IgnoreNew|-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{launcher}" -Mode Lanjut'
    assert f"ONCE {seri.reboot:%Y-%m-%dT%H:%M:%S}.0000000Z" in reboot and reboot.endswith('Reboot-B22d.ps1"')
    assert hashlib.sha256((seri.lab / "tools" / "Reboot-B22d.ps1").read_bytes()).hexdigest() == seri.fields["RebootScriptSha256"]


# Validator tiruan menulis paket dan baris hasil. Validator asli diuji terpisah di atas.
VALIDATOR_STUB = r"""
param($ConfigPath, $ClockCsv, $Metode)
$out = Join-Path (Split-Path $ConfigPath) '../evidence/b22d/vps-acceptance-20260101T000000Z'
New-Item -ItemType Directory $out | Out-Null
Copy-Item $ClockCsv (Join-Path $out 'clock-series.csv')
'x' | Set-Content "$out.SHA256SUMS"
$id = if ($Metode -eq 'M-B') { 'V1b-MB' } else { 'V1b' }
"V0a    AUTO-FAIL x"
"$id AUTO-HASIL $Metode"
exit 1
"""


@pytest.mark.parametrize("metode", ["M-A", "M-B"])
@pytest.mark.parametrize("hasil", ["PASS", "FAIL"])
def test_acceptance_b22d_seri_salin_nilai_tutup(seri, metode, hasil):
    seri.fields.update(Metode=metode, BuktiPenyedia="x")
    seri.running(hours_ago=28, case="replay_b22c")
    (seri.scripts / "Test-QuantLabVpsAcceptance.ps1").write_text(VALIDATOR_STUB.replace("HASIL", hasil))
    raw = seri.csv.read_bytes()
    rc, out = seri.run("Nilai")
    assert rc == 1 and "SALINAN_FORMAL_BELUM_ADA" in out, out
    rc, out = seri.run("Salin")
    assert rc == 1 and "VERIFIKASI_BELUM_DIJALANKAN" in out and not list(seri.ev.glob("parsial-*")), out
    seri.verifikasi("gagal", "20250101T000000000Z")  # Verifikasi terakhir yang menentukan.
    seri.verifikasi()
    rc, out = seri.run("Salin")
    assert rc == 0 and "SALIN_OK" in out, out
    formal, = seri.ev.glob("bukti-*")
    assert (formal / seri.csv.name).read_bytes() == raw == seri.csv.read_bytes() and not list(seri.ev.glob("parsial-*"))
    rc, out = seri.run("Salin")
    assert rc == 1 and "SALINAN_FORMAL_SUDAH_ADA" in out, out
    rc, out = seri.run("Nilai", izin=False)
    assert rc == 1 and "PERLU_IZIN_OWNER" in out, out
    rc, out = seri.run("Nilai")
    assert rc == (0 if hasil == "PASS" else 2) and f"AUTO-{hasil} {metode}" in out and "bukan penerimaan" in out, out
    rc, out = seri.run("Nilai")
    assert rc == 1 and "NILAI_SUDAH_DIJALANKAN" in out and len(list(seri.ev.glob("vps-acceptance-*Z"))) == 1, out
    seri.csv.write_bytes(raw + raw.splitlines(keepends=True)[-1])
    seri.fixture["tasks"].update({"QuantLab-B22d-Lanjut": "Ready", "QuantLab-B22d-Reboot": "Ready"})
    rc, out = seri.run("Tutup")
    assert rc == 0 and "TUTUP_OK" in out, out
    assert seri.mut.read_text().splitlines() == ["DISABLE QuantLab-B22d-Lanjut", "DISABLE QuantLab-B22d-Reboot", "STOP 100", "STOP 101"]
    final, = seri.ev.glob("arsip-final-*")
    assert (final / seri.csv.name).read_bytes() == seri.csv.read_bytes() and (formal / seri.csv.name).read_bytes() == raw


@pytest.mark.parametrize("case,error", [
    ("tidak_ada", "VERIFIKASI_BELUM_DIJALANKAN"), ("gagal", "VERIFIKASI_TIDAK_OK"), ("tanpa_hasil", "VERIFIKASI_TANPA_HASIL"),
    ("metode", "VERIFIKASI_METODE_BERBEDA"), ("bukan_awalan", "VERIFIKASI_BUKAN_AWALAN_SERI"), ("hash", "VERIFIKASI_HASH_BERBEDA"),
    ("paket_lama", "PAKET_PENILAIAN_SUDAH_ADA"), ("ok", None),
])
def test_acceptance_b22d_seri_nilai_perlu_verifikasi(seri, case, error):
    """Validator meluluskan seri ini, seperti validator asli di mb_validator[replay_b22c]. Tanpa Verifikasi
    yang sah, Nilai tetap tidak boleh PASS."""
    seri.running(hours_ago=28, case="replay_b22c")
    (seri.scripts / "Test-QuantLabVpsAcceptance.ps1").write_text(VALIDATOR_STUB.replace("HASIL $Metode", "PASS PASS metode M-B"))
    seri.verifikasi("ok" if case in ("tidak_ada", "paket_lama") else case)
    rc, out = seri.run("Salin")
    assert rc == 0, out
    if case == "tidak_ada":
        shutil.rmtree(next(seri.ev.glob("verifikasi-*")))
    if case == "paket_lama":
        (seri.ev / "vps-acceptance-lama").mkdir()
    rc, out = seri.run("Nilai")
    marker = (seri.state / "nilai-sekali.txt").exists()
    if error is None:
        assert rc == 0 and re.search(r"HASIL V1b-MB\s+AUTO-PASS PASS metode M-B", out) and marker, out
        return
    assert error in out and "AUTO-PASS" not in out and "PASS metode" not in out, out
    if case in ("tidak_ada", "paket_lama"):  # Belum dinilai, jadi kesempatan sekali tidak terpakai.
        assert rc == 1 and not marker
        return
    assert rc == 2 and "HASIL_TIDAK_SAH" in out and marker, out
    konsol, = seri.ev.glob("bukti-*/validator-konsol.txt")
    assert re.search(r"V1b-MB\s+AUTO-PASS", konsol.read_text())  # Arsip membuktikan validator saja tidak cukup.


@pytest.mark.parametrize("case", ["parsial", "scheduler_galat"])
def test_acceptance_b22d_seri_tutup(seri, case):
    seri.running()
    seri.fixture["tasks"]["QuantLab-B22d-Lanjut"] = "Ready"
    (seri.ev / "clock-crosscheck.csv").unlink()  # Hanya Measure yang sempat berjalan.
    seri.fixture["procs"].pop()
    if case == "scheduler_galat":
        seri.fixture["galat"] = "Get"
        rc, out = seri.run("Tutup")
        assert rc == 1 and "TS_GALAT" in out and "TUTUP_OK" not in out and not seri.mut.read_text(), out
        return
    rc, out = seri.run("Tutup")
    assert rc == 0 and "TUTUP_OK" in out, out
    final, = seri.ev.glob("arsip-final-*")
    assert "clock-crosscheck.csv" in (final / "tidak-ada.txt").read_text().split()
    assert seri.mut.read_text().splitlines() == ["DISABLE QuantLab-B22d-Lanjut", "STOP 100"]


@pytest.mark.parametrize("case,step,error", [
    ("pendek", "Salin", "BELUM_24_JAM"), ("bukti_diubah", "Nilai", "BUKTI_BERUBAH"), ("asing", "Tutup", "PROSES_ASING"),
])
def test_acceptance_b22d_seri_ditolak(seri, case, step, error):
    if case == "pendek":
        seri.running(hours_ago=23, rows=20)
    else:
        seri.running(hours_ago=28, case="replay_b22c")
    if case != "asing":
        seri.verifikasi()
    if case == "bukti_diubah":
        rc, out = seri.run("Salin")
        assert rc == 0, out
        copy, = seri.ev.glob("bukti-*/clock-series-B22D.csv")
        copy.write_text(copy.read_text().replace("0.978997", "0.078997"))
        (seri.scripts / "Test-QuantLabVpsAcceptance.ps1").write_text(VALIDATOR_STUB)
    if case == "asing":  # PID yang dipakai ulang atau proses seri lain tidak boleh dihentikan.
        seri.fixture["procs"][0]["CommandLine"] = seri.cmds[0].replace("b22d", "b22c")
    rc, out = seri.run(step)
    assert rc == 1 and error in out and "_OK" not in out, out
    assert "STOP" not in seri.mut.read_text() and not (seri.state / "nilai-sekali.txt").exists()


@pytest.mark.parametrize("case,error", [
    ("valid", None), ("late", "NO_FRESH_SAMPLE"), ("early", "DI_LUAR_JADWAL"), ("over", "DI_LUAR_JADWAL"), ("offset", "SAMPEL_PRA_REBOOT_GAGAL"),
    ("unsynced", "SAMPEL_PRA_REBOOT_GAGAL"), ("tugas_gagal", "TUGAS_BELUM_OK"), ("stale", "REBOOT_ABORT"), ("again", "REBOOT_SUDAH_PERNAH"),
])
def test_acceptance_b22d_reboot(seri, case, error):
    """Skrip reboot asli dengan shutdown.exe palsu. Host uji tidak pernah direboot."""
    seri.running()
    now = datetime.now(timezone.utc)
    plan = {"early": now + timedelta(minutes=5), "over": now - timedelta(seconds=400), "late": now - timedelta(seconds=352)}.get(case, now)
    seri.write_pra(RebootUtc=f"{plan:%Y-%m-%dT%H:%M:%SZ}")
    log = Path(f"{seri.csv}.reboot.log")
    if case != "tugas_gagal":
        (seri.state / "tugas-ok.txt").touch()
    if case == "again":
        log.write_text("lama\n")
    stamp = "[DateTime]::UtcNow" + (".AddSeconds(-11)" if case == "stale" else "")
    line = f"""',2020-01-01T00:00:00Z,"time.windows.com,0x9",{case != "unsynced"},{"0.100000" if case == "offset" else "0.0001"}'"""
    append = "" if case == "late" else (
        f"if (-not $global:sudah) {{ $global:sudah = 1; [IO.File]::AppendAllText('{seri.csv}', {stamp}.ToString('o') + {line} + \"`n\") }}")
    driver = seri.tmp / "reboot-driver.ps1"
    driver.write_text(f"""
function global:Start-Sleep {{ param($Seconds, $Milliseconds) {append}; [Threading.Thread]::Sleep(100) }}
function global:shutdown.exe {{ [IO.File]::AppendAllText('{seri.mut}', "SHUTDOWN $args`n"); $global:LASTEXITCODE = 0 }}
try {{ & '{seri.here / "Reboot-B22d.ps1"}' }} catch {{ [Console]::Error.WriteLine($_.Exception.Message); exit 1 }}
exit 0
""")
    rc, out = run_ps(seri.tmp, driver, engine=seri.engine)
    if error is None:
        assert rc == 0 and seri.mut.read_text() == "SHUTDOWN /r /t 0 /c B22d reboot terjadwal\n", out
        assert re.fullmatch(r"\S+Z last=\S+Z\s+", log.read_text())
        return
    assert rc == 1 and error in out and not seri.mut.read_text(), out
    assert error in (seri.state / "reboot-gagal.log").read_text() and (case == "again") == log.exists()


def test_acceptance_b22d_seri_statis():
    """Tidak ada jalur resync, pengubahan W32Time, reboot atau penghapusan bukti di alat operasi."""
    for name in ("Seri-B22d.ps1", "Lanjut-SeriJam-B22d.ps1", "Reboot-B22d.ps1"):
        src = (PHASE6 / name).read_text(encoding="utf-8")
        code = "\n".join(line for line in src.splitlines() if not line.lstrip().startswith("#"))
        assert code.isascii(), name
        for forbidden in ("w32tm", "resync", "W32Time", "Remove-Item", "Set-Date", "Unregister-ScheduledTask", "-FilterHashtable"):
            assert forbidden not in code, (name, forbidden)
        assert ("shutdown" in code) == (name == "Reboot-B22d.ps1")
    # Cmdlet ScheduledTasks tidak mewarisi ErrorActionPreference skrip, jadi setiap panggilan harus eksplisit.
    seri_src = (PHASE6 / "Seri-B22d.ps1").read_text(encoding="utf-8")
    calls = [line for line in seri_src.splitlines() if re.search(r"\w-ScheduledTask", line)]
    assert len(calls) >= 12
    for line in calls:
        assert len(re.findall(r"\w-ScheduledTask", line)) == line.count("-ErrorAction Stop"), line
    # Format OK yang dituntut Nilai harus sama dengan yang ditulis Transisi.
    transisi = (PHASE6 / "Transisi-B22d.ps1").read_text(encoding="utf-8")
    assert '"VERIFIKASI_B22D_OK_INTERIM metode=$Metode event12=$e12Teks (bukan PASS V1b)"' in transisi
    # Peluncur B22d hanya boleh berbeda dari B22c pada identitas dan kunci peluncuran.
    lama = (PHASE6 / "Lanjut-SeriJam-B22c.ps1").read_text(encoding="utf-8").replace("b22c", "b22d").splitlines()
    baru = (PHASE6 / "Lanjut-SeriJam-B22d.ps1").read_text(encoding="utf-8").splitlines()
    hilang = [line for line in lama if line not in baru]
    assert all(line.startswith("#") or line == "}" for line in hilang), hilang
