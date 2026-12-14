"""Paket 2 — checklist kesiapan historis yang bisa dibaca mesin."""
import copy
import json

from xauusd.kualifikasi import kesiapan
from xauusd.kualifikasi.cli import main


def test_checklist_repo_sah_dan_phase04_blocked():
    doc = kesiapan.muat()
    assert kesiapan.validasi(doc) == []
    status, penghalang = kesiapan.evaluasi(doc)
    assert status == "BLOCKED" and {"B2", "B3", "B19-2026", "D-01", "B5"} <= set(penghalang)
    assert not any(it["status"] == "VERIFIED" for it in doc["item"])
    assert main(["kesiapan"]) == 3


def test_verified_tanpa_bukti_atau_verifikator_ditolak():
    doc = copy.deepcopy(kesiapan.muat())
    doc["item"][0].update(status="VERIFIED", bukti=[])
    salah = kesiapan.validasi(doc)
    assert any("tanpa bukti" in s for s in salah) and any("verifikator" in s for s in salah)


def test_status_tidak_dikenal_dan_id_ganda():
    doc = copy.deepcopy(kesiapan.muat())
    doc["item"][1]["status"] = "CLEAR"
    doc["item"].append(dict(doc["item"][0]))
    salah = kesiapan.validasi(doc)
    assert any("tidak sah" in s for s in salah) and any("ganda" in s for s in salah)


def test_dokumen_blocked_tidak_bisa_dilonggarkan_oleh_item():
    doc = copy.deepcopy(kesiapan.muat())
    for it in doc["item"]:
        it.update(status="VERIFIED", diverifikasi_oleh="iqa")
    assert kesiapan.evaluasi(doc)[0] == "BLOCKED"
    doc["phase04_historis"] = "READY_FOR_OWNER_AUTHORIZATION"
    assert kesiapan.evaluasi(doc)[0] == "READY_FOR_OWNER_AUTHORIZATION"


def test_sumber_kalender_tetap_not_qualified():
    from pathlib import Path
    p = Path(kesiapan.BAWAAN).parent / "historical_calendar_sources.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    from xauusd.kualifikasi.kalender import KELUARGA
    assert doc["status"] == "NOT_QUALIFIED" and set(doc["keluarga"]) == set(KELUARGA)
    assert doc["bulan"] == 83
