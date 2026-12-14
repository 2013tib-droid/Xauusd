"""Checklist kesiapan historis yang bisa dibaca mesin (configs/historical_readiness.json).

Phase 04 historis hanya bisa keluar dari BLOCKED bila setiap item ber-`gate_phase04`
berstatus VERIFIED dengan bukti dan verifikator. Alat ini tidak pernah memberi
otorisasi; ia hanya menolak klaim yang tidak didukung struktur bukti.
"""
from pathlib import Path

from .manifest import baca_json_ketat

STATUS = ("VERIFIED", "REPORTED", "PENDING", "BLOCKED", "NOT_QUALIFIED")
FIELD = ("id", "judul", "status", "pemilik_tindakan", "bukti", "syarat_tutup", "gate_phase04")
BAWAAN = Path(__file__).resolve().parents[2] / "configs" / "historical_readiness.json"


GATE_V1 = frozenset("B2 M5 M15-DEV B3 B18-M1 B18-M15 B18-2023 B19-2021 B19-2026 "
                    "D-01 D-02 PROV XSRC B17 B5".split())


def validasi(doc):
    if not isinstance(doc, dict) or not isinstance(doc.get("item"), list):
        return ["dokumen atau daftar item tidak sah"]
    salah = []
    if doc.get("skema") != "xauusd-historical-readiness/v1":
        salah.append("skema tidak dikenal")
    if doc.get("phase04_historis") not in ("BLOCKED", "READY_FOR_OWNER_AUTHORIZATION"):
        salah.append("phase04_historis tidak sah")
    lihat = set()
    for i, it in enumerate(doc.get("item", [])):
        if not isinstance(it, dict) or not isinstance(it.get("id"), str):
            salah.append(f"item[{i}] tanpa id sah")
            continue
        if it.get("gate_phase04") is not (it["id"] in GATE_V1):
            salah.append(f"item[{i}] gate_phase04 berbeda dari skema v1")
        for k in FIELD:
            if k not in it:
                salah.append(f"item[{i}] tanpa {k}")
        if it.get("id") in lihat:
            salah.append(f"id ganda {it.get('id')}")
        lihat.add(it.get("id"))
        if it.get("status") not in STATUS:
            salah.append(f"{it.get('id')}: status {it.get('status')!r} tidak sah")
        if it.get("status") == "VERIFIED":
            if not (isinstance(it.get("bukti"), list) and it["bukti"]
                    and all(isinstance(b, str) and b.strip() for b in it["bukti"])):
                salah.append(f"{it['id']}: VERIFIED tanpa bukti")
            if not isinstance(it.get("diverifikasi_oleh"), str) or not it["diverifikasi_oleh"].strip():
                salah.append(f"{it['id']}: VERIFIED tanpa verifikator independen")
    if lihat != GATE_V1 | {"L5"}:
        salah.append("inventaris berbeda dari skema v1")
    if not doc.get("item"):
        salah.append("item kosong")
    return salah


def evaluasi(doc):
    """Kembalikan (status_turunan, item_penghalang). Tidak pernah lebih longgar dari dokumen."""
    if validasi(doc):
        return "BLOCKED", ["SKEMA_INVALID"]
    penghalang = [it["id"] for it in doc["item"] if it["gate_phase04"] and it["status"] != "VERIFIED"]
    turunan = "BLOCKED" if penghalang else "READY_FOR_OWNER_AUTHORIZATION"
    if doc["phase04_historis"] == "BLOCKED":
        turunan = "BLOCKED"
    return turunan, penghalang


def muat(path=BAWAAN):
    return baca_json_ketat(path)
