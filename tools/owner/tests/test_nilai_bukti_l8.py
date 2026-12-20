"""Penilai bukti L8/V4 (tools/owner/nilai_bukti_l8.py) atas folder bukti sintetis berformat asli."""
import hashlib
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("nilai_bukti_l8", ROOT / "tools/owner/nilai_bukti_l8.py")
nilai = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nilai)

W = "xauusd.realtime.market_data.sdk_worker"
C = "xauusd.realtime.market_data.collector"


def junit(fail):
    body = '<failure message="AdapterError: SDK_TIMEOUT">E AdapterError: SDK_TIMEOUT</failure>' if fail else ""
    return (f'<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" errors="0" '
            f'failures="{int(fail)}" skipped="0" tests="1"><testcase name="t">{body}</testcase></testsuite></testsuites>')


def log(fail, fail_closed=True):
    lines = [f"1 {W} sdk_startup outcome=READY elapsed_ns=1 budget_ns=2"]
    if fail:
        lines.append(f"5 {W} sdk_deadline operation=pages recovery=True phase=execution deadline_ns=150000000 "
                     "elapsed_ns=151000000 worker_started_ns=30000000 worker_finished_ns=None worker_serialized_ns=None")
        if fail_closed:
            lines.append(f"6 {C} collector_stopped reason=RECOVERY_SESSION_LOST")
        lines.append("E   xauusd.realtime.market_data.adapter.AdapterError: SDK_TIMEOUT")
    # PowerShell 5.1 *> = UTF-16 LE ber-BOM (format bukti asli).
    return "\r\n".join(lines).encode("utf-16")


def build(tmp_path, fail=(), not_fail_closed=(), orphan=(), drop=(), ulang=30, ringkasan_override=None, load=True):
    folder = tmp_path / "l8_20261220-010000-abcdef"
    folder.mkdir()
    tags = ["idle-lifecycle"] + [f"idle-spawn-{i}" for i in range(1, 4)] + [f"idle-dciqa-{i}" for i in range(1, ulang + 1)]
    if load:
        tags += [f"{a}-dciqa-{i}" for a in ("L1", "L2") for i in range(1, 6)]
    summary = []
    for tag in tags:
        if tag in drop:
            continue
        failed = tag in fail
        (folder / f"{tag}.xml").write_text(junit(failed), encoding="utf-8")
        (folder / f"{tag}.log").write_bytes(log(failed, tag not in not_fail_closed))
        lost = 1 if failed and tag not in not_fail_closed else 0
        summary.append(f"{tag} 01:00:00 exit={int(failed)} 28.0s ram_free=5.00GiB cpu=5% sdk_deadline={int(failed)} "
                       f"phases=[] session_lost={lost} orphans={int(tag in orphan)}")
    summary.append("LANGKAH1 ...")
    text = ringkasan_override(summary) if ringkasan_override else "\n".join(summary)
    (folder / "ringkasan.txt").write_text(text, encoding="utf-8")
    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in sorted(folder.iterdir())]
    (folder / "SHA256SUMS.txt").write_text("\n".join(sums), encoding="ascii")
    return folder


def wrapper(tmp_path, l8, extra="", refs=("PR #142 review", "OWN-20261220-01")):
    folder = tmp_path / "l8run_x"
    folder.mkdir()
    (folder / "pembungkus.txt").write_text(
        "t | mulai lokal=x uji_kering=False\n"
        "t | proses_terlarang_awal=[] dikecualikan=[]\n"
        f"t | review_ref=[{refs[0]}] edr_l8_01_ref=[{refs[1]}]\n"
        f"t | folder_bukti_paket=[{l8.name}]\n{extra}t | exit_pembungkus=0\n", encoding="utf-8")
    (folder / "SHA256SUMS.txt").write_text(
        f"{hashlib.sha256((folder / 'pembungkus.txt').read_bytes()).hexdigest()}  pembungkus.txt", encoding="ascii")
    return folder


def test_all_green_is_only_a_candidate(tmp_path):
    l8 = build(tmp_path)
    result = nilai.assess(l8, wrapper=wrapper(tmp_path, l8))
    assert result["verdict"] == "KANDIDAT_LULUS_MENUNGGU_IQA", result["masalah"]
    assert result["v3"] == {"1a": True, "1b": True, "1c_gagal": 0, "1c_n": 30}
    assert "PASS" not in nilai.render(result).split("VERDICT")[1].split("\n")[0]
    assert nilai.main([str(l8)]) == 0


@pytest.mark.parametrize("source", ["pembungkus.txt", "ringkasan.txt"])
def test_monitor_error_blocks_clean_run(tmp_path, source):
    marker = "2026-12-20T01:02:03.0000000Z | galat_pemantau tahap=selama_run pesan=akses ditolak"
    if source == "ringkasan.txt":
        l8 = build(tmp_path, ringkasan_override=lambda rows: "\n".join([marker, *rows]))
        w = None
        args = [str(l8)]
    else:
        l8 = build(tmp_path)
        w = wrapper(tmp_path, l8, extra=marker + "\n")
        args = [str(l8), "--pembungkus", str(w)]
    result = nilai.assess(l8, wrapper=w)
    assert result["v3"]["1c_gagal"] == 0
    assert result["verdict"] == "TIDAK_DAPAT_DINILAI"
    assert len(result["masalah"]) == 1
    assert source in result["masalah"][0] and "galat_pemantau" in result["masalah"][0]
    assert nilai.main(args) == 2


def test_one_fail_closed_timeout_still_fails_gate(tmp_path):
    l8 = build(tmp_path, fail=("idle-dciqa-21",))
    result = nilai.assess(l8)
    assert result["verdict"] == "GAGAL" and result["v3"]["1c_gagal"] == 1
    assert result["v4"]["pelanggaran"] == [] and result["v4"]["run_gagal_fail_closed"] == 1
    assert nilai.main([str(l8)]) == 1


def test_failure_without_session_lost_violates_v4(tmp_path):
    l8 = build(tmp_path, fail=("L2-dciqa-3",), not_fail_closed=("L2-dciqa-3",))
    result = nilai.assess(l8)
    assert result["verdict"] == "GAGAL"
    assert result["v3"]["1c_gagal"] == 0  # beban = karakterisasi, tetapi V4 tetap ditegakkan
    assert any("L2-dciqa-3" in p for p in result["v4"]["pelanggaran"])


def test_orphan_worker_fails(tmp_path):
    l8 = build(tmp_path, orphan=("idle-spawn-2",))
    result = nilai.assess(l8)
    assert result["verdict"] == "GAGAL" and not result["v3"]["1b"]


@pytest.mark.parametrize("damage", ["tamper", "unlisted", "missing_run", "inconsistent"])
def test_unassessable_evidence(tmp_path, damage):
    if damage == "missing_run":
        l8 = build(tmp_path, drop=("idle-dciqa-30",))
    elif damage == "inconsistent":
        # ringkasan mengaku lulus padahal JUnit gagal
        l8 = build(tmp_path, fail=("idle-dciqa-5",),
                   ringkasan_override=lambda rows: "\n".join(r.replace("idle-dciqa-5 01:00:00 exit=1", "idle-dciqa-5 01:00:00 exit=0") for r in rows))
    else:
        l8 = build(tmp_path)
        if damage == "tamper":
            (l8 / "idle-dciqa-7.xml").write_text(junit(False).replace("pytest", "pytesT"), encoding="utf-8")
        else:
            (l8 / "tambahan.log").write_text("x", encoding="utf-8")
    result = nilai.assess(l8)
    assert result["verdict"] == "TIDAK_DAPAT_DINILAI", result["masalah"]
    assert nilai.main([str(l8)]) == 2


def test_gate_cannot_be_lowered(tmp_path):
    l8 = build(tmp_path, ulang=10)
    with pytest.raises(ValueError):
        nilai.assess(l8, ulang=10)
    with pytest.raises(SystemExit):
        nilai.main([str(l8), "--ulang", "10"])
    # Folder dengan 10 run dinilai terhadap gate 30 -> tidak lengkap.
    assert nilai.assess(l8)["verdict"] == "TIDAK_DAPAT_DINILAI"


@pytest.mark.parametrize("problem", ["contaminated", "dry", "no_refs", "other_folder"])
def test_wrapper_problems_make_run_invalid(tmp_path, problem):
    l8 = build(tmp_path)
    if problem == "contaminated":
        w = wrapper(tmp_path, l8, extra="t | TERKONTAMINASI: proses terlarang muncul selama run [agen=Code=1]\n")
    elif problem == "dry":
        w = wrapper(tmp_path, l8, extra="t | mulai lokal=x uji_kering=True\n")
    elif problem == "no_refs":
        w = wrapper(tmp_path, l8, refs=("", ""))
    else:
        w = wrapper(tmp_path, l8)
        text = (w / "pembungkus.txt").read_text(encoding="utf-8").replace(l8.name, "l8_lain")
        (w / "pembungkus.txt").write_text(text, encoding="utf-8")
    assert nilai.assess(l8, wrapper=w)["verdict"] == "TIDAK_DAPAT_DINILAI"


def test_parses_real_15_dec_summary_format(tmp_path):
    """Format ringkasan asli laptop 15 Des (bukti di repo): 1+3+30+10 run, 3 kegagalan 1c."""
    (tmp_path / "ringkasan.txt").write_bytes((ROOT / "reports/native_delivery_20261215/bukti/l8_ringkasan.txt").read_bytes())
    summary = nilai.parse_summary(tmp_path)
    runs = summary["runs"]
    assert len(runs) == 44
    assert sorted(t for t, r in runs.items() if t.startswith("idle-dciqa") and r["exit"] != 0) == \
        ["idle-dciqa-21", "idle-dciqa-23", "idle-dciqa-24"]
    assert all(v == 0 for v in summary["orphans"].values())


@pytest.mark.parametrize("fault", ["", "offset", "sha", "csv", "wrapper"])
def test_vps_snapshot(tmp_path, fault):
    sha = "a" * 40
    other = "b" * 40
    folder = tmp_path / "vps-acceptance-test"
    folder.mkdir()
    lines = []
    for item in ("V0a", "V0b", "V1a", "V1b", "V2"):
        status = "AUTO-FAIL" if fault == "offset" and item == "V1b" else "AUTO-PASS"
        lines.append(f"{item:<6} {status} {other if fault == 'sha' else sha}")
    manifest = []
    for name in ("ringkasan.txt", "deploy-plan.txt", "clock-series.csv", "preflight.txt"):
        data = ("\n".join(lines) if name == "ringkasan.txt" else name).encode("utf-8-sig")
        (folder / name).write_bytes(data)
        manifest.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
    (tmp_path / (folder.name + ".SHA256SUMS")).write_text("\n".join(manifest))
    if fault == "csv":
        (folder / "clock-series.csv").write_bytes(b"changed")
    (tmp_path / "pembungkus.txt").write_text(
        f"t | head={other if fault == 'wrapper' else sha} sha_diminta={sha} bersih=True")
    if fault:
        with pytest.raises(ValueError):
            nilai.check_vps(folder, tmp_path, sha)
    else:
        nilai.check_vps(folder, tmp_path, sha)
