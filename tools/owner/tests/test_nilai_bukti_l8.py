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


# ---- V1b-MB: salinan hasil formal B22d -------------------------------------------------------------

SHA, ALAT = "a" * 40, "c" * 40
ROW = ("V1b-MB AUTO-PASS PASS metode M-B, BUKAN PASS V1b (pelonggaran owner #205): seri 24.05 jam, 289 sampel, "
       "max |offset| di luar jendela 0.0637 s, max gap 438.0 s, reboot 1; T0 2026-12-25T04:00:00.0000000+00:00; "
       "jendela 2026-12-25T04:02:18.0000000Z=0.978997 2026-12-25T04:07:18.0000000Z=-0.063700; "
       "tanpa resync manual tetap perlu bukti owner/IQA")
CONFIG = """@{
    Candidate = @{
        Sha    = '%s'
    }
    Paths = @{ Evidence = '%s' }
    Time = @{
        # komentar boleh berbeda
        NtpServers        = 'time1.example.com,0x1 time2.example.com,0x1'
        SpecialPollInterval = 300          # detik
        TargetOffsetS     = 0.1
        ApplyBootTuning   = $false
    }
    Session = @{
        Mode = 'ManualLogon'
    }
}
"""
IQA = "https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-1"
OWNER = "https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-2"


def digest(data):
    return hashlib.sha256(data).hexdigest()


class BuktiMb:
    """Bukti sintetis lengkap yang diterima. Tiap tes merusak tepat satu hal, manifest tetap konsisten."""

    def __init__(self, root):
        self.root = root
        self.csv = self.csv_formal = b"utc,boot_utc,source,synced,offset_s\nseri\n"
        self.row = self.row_formal = self.row_log = ROW
        self.extra = []          # baris tambahan di ringkasan snapshot
        self.log_extra = []
        self.metode = "M-B"
        self.event12, self.sumber, self.offset = "2026-12-28T01:00:00.1234567Z", "time1.example.com", "+0.0123456"
        self.mulai = "2026-12-28T03:00:00.1234567Z"
        self.jam = None          # mengganti seluruh baris jam pembungkus; [] = hilang
        self.config = CONFIG % (SHA, "evidence")
        self.args = {}

    def _manifest(self, folder, path, sep="  "):
        path.write_text("".join(f"{digest(p.read_bytes())}{sep}{p.name}\n" for p in sorted(folder.iterdir()) if p != path))

    def write(self):
        l8 = build(self.root)
        w = wrapper(self.root, l8)
        clock = [f"{self.mulai} | jam_sebelum_pengukuran event12_utc={self.event12} sumber={self.sumber} "
                 f"offset_s={self.offset} percobaan=1"] if self.jam is None else self.jam
        meta = w / "pembungkus.txt"
        meta.write_text("\n".join([f"t | head={SHA} sha_diminta={SHA} bersih=True", *clock,
                                   f"{self.mulai} | mulai_pengukuran paket L8 termasuk preflight", meta.read_text()]))
        (w / "SHA256SUMS.txt").write_text(f"{digest(meta.read_bytes())}  pembungkus.txt")

        snap = self.root / "vps-acceptance-20261228T020000Z"
        formal = self.root / "vps-acceptance-20261226T050000Z"
        for folder, row, csv in ((snap, self.row, self.csv), (formal, self.row_formal, self.csv_formal)):
            folder.mkdir()
            rows = ["V0a    AUTO-PASS x", f"V0b    AUTO-PASS {SHA}", "V1a    AUTO-PASS x", row, "V2     AUTO-PASS x"]
            rows += self.extra if folder == snap else []
            (folder / "ringkasan.txt").write_bytes("\r\n".join(rows).encode("utf-8-sig"))
            (folder / "clock-series.csv").write_bytes(csv)
            for name in ("deploy-plan.txt", "preflight.txt"):
                (folder / name).write_text("x")
            self._manifest(folder, self.root / f"{folder.name}.SHA256SUMS")

        arsip = self.root / "arsip-final-20261226T060000000Z"
        arsip.mkdir()
        (arsip / "vps.config.b22d.psd1").write_text(CONFIG % ("b" * 40, "evidence/b22d"))
        (arsip / "pra-registrasi.psd1").write_text(
            f"@{{\n  Metode = '{self.metode}'   # x\n  AlatSha = '{ALAT}'\n"
            f"  ConfigSha256 = '{digest((arsip / 'vps.config.b22d.psd1').read_bytes())}'\n}}\n")
        pra = digest((arsip / "pra-registrasi.psd1").read_bytes())
        manifes = digest((self.root / f"{formal.name}.SHA256SUMS").read_bytes())
        log = [f"Pasang PRA_REGISTRASI metode={self.metode} sha256={pra} alat={ALAT} reboot=x iqa=x owner=x",
               f"Nilai NILAI_SELESAI metode=M-B exit_validator=1 paket={formal.name} manifes={manifes}",
               f"Nilai HASIL {self.row_log} (bukan penerimaan, menunggu disposisi IQA)", *self.log_extra]
        (arsip / "seri-b22d.log").write_bytes("".join(f"2026-12-26T05:00:00Z {x}\r\n" for x in log).encode())
        self._manifest(arsip, arsip / "SHA256SUMS")
        config = self.root / "vps.config.psd1"
        config.write_text(self.config)
        self.opsi = {"arsip": arsip, "paket": formal, "config": config, "validator-sha": ALAT, "pra-sha256": pra,
                     "disposisi": IQA, "keputusan": OWNER, **self.args}
        self.base = [str(l8), "--pembungkus", str(w), "--vps", str(snap), "--sha", SHA]
        return self

    def run(self, mb=True):
        opsi = [x for k, v in self.opsi.items() if v is not None for x in (f"--mb-{k}", str(v))] if mb else []
        return nilai.main([*self.base, *opsi])


def test_mb_salinan_sah_tetap_hanya_kandidat(tmp_path, capsys):
    bukti = BuktiMb(tmp_path).write()
    out = tmp_path / "hasil.json"
    bukti.base += ["--json", str(out)]
    assert bukti.run() == 0
    text = capsys.readouterr().out
    assert "V1: V1b-MB, bukan PASS V1b." in text and "VERDICT: KANDIDAT_LULUS_MENUNGGU_IQA" in text
    assert "7200 s sesudah boot, offset +0.012346 s" in text
    assert IQA in text and OWNER in text and text.count("wajib diperiksa manual") == 3
    data = nilai.json.loads(out.read_text(encoding="utf-8"))["vps"]["v1b_mb"]
    assert data["label"] == "V1b-MB, bukan PASS V1b" and data["csv_sha256"] == digest(bukti.csv)


def test_mb_batas_boot_dan_offset_diterima_tepat_di_dalam(tmp_path):
    bukti = BuktiMb(tmp_path)
    bukti.event12, bukti.mulai, bukti.offset = "2026-12-28T01:59:00Z", "2026-12-28T02:09:00.0000010Z", "-0.0999999"
    assert bukti.write().run() == 0


def test_mb_ditolak_tanpa_opsi(tmp_path, capsys):
    bukti = BuktiMb(tmp_path).write()
    with pytest.raises(SystemExit) as stop:
        bukti.run(mb=False)
    assert stop.value.code == 2 and "snapshot memuat baris V1b-MB" in capsys.readouterr().err


@pytest.mark.parametrize("hilang", ["arsip", "paket", "config", "validator-sha", "pra-sha256", "disposisi", "keputusan"])
def test_mb_semua_opsi_wajib(tmp_path, hilang, capsys):
    bukti = BuktiMb(tmp_path)
    bukti.args = {hilang: None}
    with pytest.raises(SystemExit) as stop:
        bukti.write().run()
    assert stop.value.code == 2 and "ketujuh opsi" in capsys.readouterr().err


def test_mb_opsi_tanpa_vps_ditolak(tmp_path):
    bukti = BuktiMb(tmp_path).write()
    bukti.base = bukti.base[:3]
    with pytest.raises(SystemExit):
        bukti.run()


V1B = "V1b    AUTO-PASS seri jam 24.05 jam"
RUSAK = {
    # Syarat IQA #210 butir 4.
    "hash_csv": (dict(csv=b"utc\nlain\n"), "clock-series.csv snapshot berbeda"),
    "baris_ganda": (dict(extra=[ROW]), "V1b-MB belum AUTO-PASS"),
    "v1b_bersamaan": (dict(extra=[V1B]), "snapshot memuat baris V1b"),
    "v1b_gagal_bersamaan": (dict(extra=["V1b    AUTO-FAIL x"]), "snapshot memuat baris V1b"),
    "auto_fail": (dict(row=ROW.replace("AUTO-PASS", "AUTO-FAIL")), "V1b-MB belum AUTO-PASS"),
    "hanya_v1b": (dict(row=V1B), "snapshot memuat baris V1b"),
    "keputusan_kosong": (dict(args={"keputusan": ""}), "rujukan keputusan"),
    "keputusan_repo_lain": (dict(args={"keputusan": OWNER.replace("Xauusd", "lain")}), "rujukan keputusan"),
    "disposisi_bukan_komentar": (dict(args={"disposisi": "sudah disetujui"}), "rujukan disposisi"),
    "rujukan_sama": (dict(args={"disposisi": OWNER}), "tautan yang sama"),
    "l8_sebelum_snapshot": (dict(event12="2026-12-28T00:30:00Z", mulai="2026-12-28T01:30:00Z"), "mendahului L8"),
    "boot_kurang": (dict(event12="2026-12-28T01:59:00Z", mulai="2026-12-28T02:08:59Z"), "syarat > 600 s"),
    "boot_tepat": (dict(event12="2026-12-28T01:59:00Z", mulai="2026-12-28T02:09:00Z"), "syarat > 600 s"),
    "offset_tepat": (dict(offset="+0.1000000"), "syarat < 0.1 s"),
    "offset_negatif": (dict(offset="-0.2500000"), "syarat < 0.1 s"),
    "offset_hilang": (dict(offset="TIDAK_TERUKUR"), "tidak terukur"),
    "boot_hilang": (dict(event12="TIDAK_TERUKUR"), "waktu UTC tidak sah"),
    "catatan_hilang": (dict(jam=[]), "catatan jam_sebelum_pengukuran"),
    "reboot_sesudah_snapshot": (dict(event12="2026-12-28T02:30:00Z"), "reboot sesudah snapshot"),
    # Ikatan ke hasil formal.
    "jendela_berbeda": (dict(row=ROW.replace("0.978997", "0.078997")), "berbeda dari hasil formal"),
    "t0_berbeda": (dict(row=ROW.replace("T04:00:00", "T04:00:01")), "berbeda dari hasil formal"),
    "log_berbeda": (dict(row_log=ROW.replace("289", "290")), "berbeda dari hasil formal"),
    "formal_gagal": (dict(row_log=ROW.replace("AUTO-PASS", "AUTO-FAIL")), "bukan V1b-MB AUTO-PASS"),
    "tidak_sah": (dict(log_extra=["Nilai HASIL_TIDAK_SAH VERIFIKASI_TIDAK_OK (keluaran validator hanya di arsip)"]), "HASIL_TIDAK_SAH"),
    "hasil_ganda": (dict(log_extra=[f"Nilai HASIL {ROW} (bukan penerimaan, menunggu disposisi IQA)"]), "log HASIL"),
    "metode_ma": (dict(metode="M-A"), "bukan M-B"),
    "validator_lain": (dict(args={"validator-sha": "d" * 40}), "SHA validator"),
    "pra_lain": (dict(args={"pra-sha256": "0" * 64}), "hash pra-registrasi"),
    "time_berbeda": (dict(config=CONFIG.replace("TargetOffsetS     = 0.1", "TargetOffsetS     = 0.5") % (SHA, "e")), "nilai Time"),
    "time_rusak": (dict(config=CONFIG.replace("= 300 ", "= (300) ") % (SHA, "e")), "tidak terbaca"),
    "sha_config": (dict(config=CONFIG % ("b" * 40, "e")), "Candidate.Sha"),
    "sumber_asing": (dict(sumber="time.windows.com"), "bukan peer config"),
}


@pytest.mark.parametrize("kasus", RUSAK)
def test_mb_ditolak(tmp_path, kasus, capsys):
    bukti = BuktiMb(tmp_path)
    ubah, pesan = RUSAK[kasus]
    for key, value in ubah.items():
        assert hasattr(bukti, key)
        setattr(bukti, key, value)
    with pytest.raises(SystemExit) as stop:
        bukti.write().run()
    assert stop.value.code == 2 and pesan in capsys.readouterr().err


@pytest.mark.parametrize("target", ["arsip/seri-b22d.log", "arsip/pra-registrasi.psd1", "paket/ringkasan.txt", "paket/clock-series.csv"])
def test_mb_bukti_formal_yang_diubah_ditolak(tmp_path, target):
    bukti = BuktiMb(tmp_path).write()
    folder, name = target.split("/")
    path = bukti.opsi[folder] / name
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(SystemExit):
        bukti.run()


def test_mb_manifes_paket_terikat_log_nilai(tmp_path, capsys):
    """Mengubah paket formal berikut manifest-nya tetap ketahuan dari hash di log Nilai."""
    bukti = BuktiMb(tmp_path).write()
    paket = bukti.opsi["paket"]
    (paket / "preflight.txt").write_text("diganti")
    bukti._manifest(paket, tmp_path / f"{paket.name}.SHA256SUMS")
    with pytest.raises(SystemExit):
        bukti.run()
    assert "bukan yang dicatat Nilai" in capsys.readouterr().err


def test_mode_v1b_asli_menolak_baris_ganda_metode(tmp_path, capsys):
    """Celah IQA #210: snapshot V1b dan V1b-MB sekaligus dulu diterima mode bawaan."""
    bukti = BuktiMb(tmp_path)
    bukti.row = V1B
    assert bukti.write().run(mb=False) == 0
    root = tmp_path / "ganda"
    root.mkdir()
    bukti = BuktiMb(root)
    bukti.extra = [V1B]
    with pytest.raises(SystemExit):
        bukti.write().run(mb=False)
    assert "snapshot memuat baris V1b-MB" in capsys.readouterr().err


def test_mb_format_sumber_dikunci():
    """Penilai membaca keluaran alat ini. Bila formatnya berubah, penilai harus ikut diperiksa."""
    seri = (ROOT / "reports/fase6_20261219/Seri-B22d.ps1").read_text(encoding="utf-8")
    for text in ('+ " $Langkah $Pesan"', 'PRA_REGISTRASI metode=$($pra.Metode) sha256=$PraRegistrasiSha256 alat=',
                 'NILAI_SELESAI metode=$($pra.Metode) exit_validator=$kode paket=$($paket[0].Name) manifes=$(',
                 'HASIL $($hasil[0]) (bukan penerimaan, menunggu disposisi IQA)', 'HASIL_TIDAK_SAH $tolak',
                 "'arsip-final-'", "(Join-Path $state 'seri-b22d.log')", "(Join-Path $state 'pra-registrasi.psd1')",
                 r"'config\vps.config.b22d.psd1'"):
        assert text in seri, text
    wrap = (ROOT / "tools/owner/l8_tanpa_agen.ps1").read_text(encoding="utf-8")
    assert 'Note "jam_sebelum_pengukuran $(Baca-JamSebelumPengukuran)"' in wrap
    assert wrap.index("Periksa-Larangan 'sesudah_jeda'") < wrap.index('Note "jam_sebelum_pengukuran') < wrap.index('Note "mulai_pengukuran')


def test_mb_blok_time_config_asli_terbaca():
    for name in ("vps.config.example.psd1", "vps.config.volume-tunggal.example.psd1"):
        time = nilai.psd1_time(ROOT / "deployment/vps/config" / name)
        assert time["TargetOffsetS"] == "0.1" and "NtpServers" in time and len(time) == 6
    time = nilai.psd1_time(ROOT / "reports/fase6_20261219/bukti/vps.config.b22.psd1")
    assert time["NtpServers"].startswith("'time1.tencentyun.com,0x1 ") and time["ApplyBootTuning"] == "$false"
