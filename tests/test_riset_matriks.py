"""MAS-D: matriks eksekusi riset historis dan entrypoint fail-closed (fixture sintetis saja)."""

import copy
import json
from pathlib import Path
import shutil

import pytest

from xauusd.kualifikasi import kesiapan
from xauusd.riset import cli
from xauusd.riset import matriks as M

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bawaan():
    return M.muat()


def _salah(doc, root=ROOT):
    return M.validasi(doc, root=root)


def test_matriks_bawaan_sah(bawaan):
    doc, sha = bawaan
    assert _salah(doc) == []
    assert len(sha) == 64
    assert {s["id"] for s in doc["sel"]} >= {"R0-M5", "R0-M15", "R1-M5", "R1-M15", "R2", "R4-HOLDOUT"}


def test_cli_matriks_main_semua_blocked(tmp_path, capsys):
    out = tmp_path / "m.json"
    assert cli.main(["matriks", "--json", str(out)]) == 3
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert all(h["status"] == "BLOCKED" for h in rep["sel"])
    # Gate akar transitif: data tick B2 menahan R2 dan semua turunannya.
    assert set(rep["penghalang"]["K:B2"]) == {"R2", "R3-100", "R3-250", "R3-500", "R3-1000", "R3-2000",
                                              "R4-HOLDOUT"}
    assert not any(g.startswith("A:") for g in rep["penghalang"])
    assert "0/11 sel READY" in capsys.readouterr().out


def test_pin_menolak_ambang_yang_diubah(tmp_path, bawaan):
    doc, _ = bawaan
    (tmp_path / "configs").mkdir()
    for rel in doc["pin"]:
        shutil.copy(ROOT / rel, tmp_path / rel)
    p = tmp_path / "configs/phase_03c.v2.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    cfg["acceptance"]["profit_factor"] = 1.1  # melonggarkan ambang
    p.write_text(json.dumps(cfg), encoding="utf-8")
    assert any("SHA-256 berubah" in s for s in _salah(doc, root=tmp_path))


@pytest.mark.parametrize("ubah, pesan", [
    (lambda d: d["keluarga"]["strategi"].pop(), "keluarga kandidat"),
    (lambda d: d["seleksi"].update(skor="WIN_RATE"), "skor seleksi"),
    (lambda d: d["target"].update(bukan_kriteria_seleksi=False), "target win rate"),
    (lambda d: d["target"].update(win_rate_min=0.55), "target win rate"),
    (lambda d: d["akun"]["risiko"].append(0.1), "akun.risiko"),
    (lambda d: d["akun"]["stress"].remove("joint"), "akun.stress"),
    (lambda d: d["akun"].update(jalur=500), "akun.jalur"),
    (lambda d: d["jendela"].update(holdout=["2025-06-01", "2026-12-01"]), "jendela"),
    (lambda d: d["periode"].update(akhir_eksklusif="2027-01-01"), "periode"),
    (lambda d: d.update(sel=[s for s in d["sel"] if s["id"] != "R3-250"]), "tangga modal"),
    (lambda d: d["sel"][-1]["gate"].remove("H:MANDAT"), "sel holdout wajib"),
    (lambda d: d["sel"][-1]["gate"].remove("A:R2"), "sel holdout wajib"),
    (lambda d: next(s for s in d["sel"] if s["id"] == "R2")["gate"].remove("P:P6"), "gerbang kode P6"),
    (lambda d: next(s for s in d["sel"] if s["id"] == "R2")["gate"].append("H:MANDAT"), "hanya untuk jendela holdout"),
    (lambda d: d["sel"][0]["gate"].append("A:R2"), "lebih dulu"),
    (lambda d: d["sel"][0]["gate"].append("K:TIDAK_ADA"), "tidak dikenal"),
    (lambda d: d["sel"][0].update(tf=30), "tf harus"),
    (lambda d: d["sel"].append(copy.deepcopy(d["sel"][0])), "ganda"),
])
def test_validasi_menolak_matriks_yang_dilonggarkan(bawaan, ubah, pesan):
    doc = copy.deepcopy(bawaan[0])
    ubah(doc)
    salah = _salah(doc)
    assert any(pesan in s for s in salah), salah


def _semua(ok=True, kecuali=()):
    return lambda g: (ok and g not in kecuali, "uji")


def test_evaluasi_ready_dan_propagasi(bawaan):
    doc, _ = bawaan
    assert all(h["status"] == "READY" for h in M.evaluasi(doc, _semua()))
    hasil = M.evaluasi(doc, _semua(kecuali={"K:B2", "A:R2", "A:R3-100"}))
    status = {h["id"]: h["status"] for h in hasil}
    assert status["R2"] == "BLOCKED" and status["R1-M5"] == "READY"
    akar = M.akar_per_sel(hasil)
    assert akar["R3-500"] == ["K:B2"] and akar["R4-HOLDOUT"] == ["K:B2"]


def _checklist_terverifikasi(tmp_path):
    doc = json.loads(kesiapan.BAWAAN.read_text(encoding="utf-8"))
    for it in doc["item"]:
        it["status"] = "VERIFIED"
        it["diverifikasi_oleh"] = "reviewer-uji"
        it["bukti"] = it["bukti"] or ["uji"]
    p = tmp_path / "checklist.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def test_checklist_penuh_tetap_tertahan_gerbang_kode(tmp_path, bawaan):
    """Walau seluruh checklist VERIFIED, P6 (kode 03C) menahan setiap sel backtest."""
    doc, sha = bawaan
    status = M.kumpulkan_gate(matriks_sha=sha, checklist=_checklist_terverifikasi(tmp_path))
    hasil = {h["id"]: h for h in M.evaluasi(doc, status)}
    assert hasil["R0-M5"]["status"] == "READY" and hasil["R0-M15"]["status"] == "READY"
    for sid, h in hasil.items():
        if h["tahap"] != "R0":
            assert h["status"] == "BLOCKED", sid
    assert "P:P6" in hasil["R1-M15"]["kurang"]
    assert "C:HOLDOUT" in hasil["R4-HOLDOUT"]["kurang"]


def test_checklist_rusak_menahan_semua_gate_k(tmp_path, bawaan):
    p = tmp_path / "rusak.json"
    p.write_text('{"skema": "lain", "item": []}', encoding="utf-8")
    status = M.kumpulkan_gate(matriks_sha=bawaan[1], checklist=p)
    ok, why = status("K:B2")
    assert not ok and "tidak sah" in why


def _tulis_artefak(d, sel, **kw):
    (d / sel).mkdir(parents=True, exist_ok=True)
    (d / sel / "manifest.json").write_text(json.dumps({"sel": sel, **kw}), encoding="utf-8")


def test_artefak_sintetis_atau_matriks_lain_ditolak(tmp_path, bawaan):
    sha = bawaan[1]
    _tulis_artefak(tmp_path, "R0-M5", status=M.SELESAI, matriks_sha256=sha, label="SYNTHETIC")
    _tulis_artefak(tmp_path, "R0-M15", status=M.SELESAI, matriks_sha256="0" * 64)
    _tulis_artefak(tmp_path, "R2", status="GLADI_SINTETIS", matriks_sha256=sha)
    _tulis_artefak(tmp_path, "R1-M5", status=M.SELESAI, matriks_sha256=sha)
    assert M._artefak(tmp_path, "R0-M5", sha)[0] is False
    assert M._artefak(tmp_path, "R0-M15", sha)[0] is False
    assert M._artefak(tmp_path, "R2", sha)[0] is False
    assert M._artefak(tmp_path, "R1-M5", sha) == (True, M.SELESAI)
    assert M._artefak(None, "R1-M5", sha)[0] is False


def test_mandat_holdout_dan_gerbang_kode(tmp_path):
    p = tmp_path / "mandat.json"
    sah = {"scope": M.MANDAT_SCOPE, "authorized_by": "owner", "decision_ref": "D-uji",
           "authorized_at": "2026-12-15", "sekali_pakai": True, "seleksi_sha256": "a" * 64}
    p.write_text(json.dumps(sah), encoding="utf-8")
    assert M.cek_mandat(p)[0] is True
    assert M.cek_mandat(p, seleksi_sha="b" * 64)[0] is False
    p.write_text(json.dumps({**sah, "sekali_pakai": False}), encoding="utf-8")
    assert M.cek_mandat(p)[0] is False
    assert M.cek_mandat(None)[0] is False
    # Holdout tetap terkunci di kode, apa pun isi mandatnya.
    assert M.cek_kode_holdout()[0] is False


def test_jalankan_blocked_exit_3(capsys):
    assert cli.main(["jalankan", "--sel", "R2"]) == 3
    out = capsys.readouterr().out
    assert "BLOCKED R2" in out and "K:B2" in out and "P:P6" in out


def test_jalankan_sel_tidak_ada_exit_2():
    assert cli.main(["jalankan", "--sel", "R9"]) == 2


def test_jalankan_ready_hanya_menulis_pra_jalan(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "kumpulkan_gate", lambda **kw: _semua())
    assert cli.main(["jalankan", "--sel", "R3-100", "--keluar", str(tmp_path)]) == 0
    files = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())
    assert files == ["R3-100/pra_jalan.json"]
    pra = json.loads((tmp_path / "R3-100/pra_jalan.json").read_text(encoding="utf-8"))
    assert pra["status"] == "PRA_JALAN" and "--initial-equity 100" in pra["perintah"]


def test_matriks_tidak_sah_exit_2(tmp_path, bawaan):
    doc = copy.deepcopy(bawaan[0])
    doc["akun"]["risiko"] = [0.01]
    p = tmp_path / "m.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert cli.main(["matriks", "--matriks", str(p)]) == 2
    assert cli.main(["sintetis", "--matriks", str(p), "--out", str(tmp_path / "o")]) == 2


def test_nan_ditolak(tmp_path):
    p = tmp_path / "m.json"
    p.write_text('{"skema": "xauusd-research-matrix/v1", "x": NaN}', encoding="utf-8")
    with pytest.raises(M.MatriksTidakSah):
        M.muat(p)


def test_gladi_sintetis_reproducible_dan_berlabel(tmp_path):
    from xauusd.riset.sintetis import gladi

    a = gladi(tmp_path / "a", timeframe=(5,), reps=1, jalur=20)
    b = gladi(tmp_path / "b", timeframe=(5,), reps=1, jalur=20)
    assert a["label"] == "SYNTHETIC" and a["status"] == "GLADI_SINTETIS"
    assert a["timeframe"] == b["timeframe"]
    sel = a["timeframe"]["M5"]["sel"]
    assert sorted(sel) == sorted(["R3-100", "R3-250", "R3-500", "R3-1000", "R3-2000"])
    assert all(v["arm"] == 12 and v["stress"] == sorted(["spread_x1.5", "slippage_x2", "commission_x1.5", "leverage_x0.5", "joint"]) for v in sel.values())
    # Manifest gladi tidak bisa dipakai sebagai artefak riset historis.
    assert M._artefak(tmp_path, "a", a["matriks_sha256"])[0] is False
