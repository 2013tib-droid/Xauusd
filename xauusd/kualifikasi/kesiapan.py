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


def validasi(doc):
    salah = []
    if doc.get("skema") != "xauusd-historical-readiness/v1":
        salah.append("skema tidak dikenal")
    if doc.get("phase04_historis") not in ("BLOCKED", "READY_FOR_OWNER_AUTHORIZATION"):
        salah.append("phase04_historis tidak sah")
    lihat = set()
    for i, it in enumerate(doc.get("item", [])):
        for k in FIELD:
            if k not in it:
                salah.append(f"item[{i}] tanpa {k}")
        if it.get("id") in lihat:
            salah.append(f"id ganda {it.get('id')}")
        lihat.add(it.get("id"))
        if it.get("status") not in STATUS:
            salah.append(f"{it.get('id')}: status {it.get('status')!r} tidak sah")
        if it.get("status") == "VERIFIED":
            if not it.get("bukti"):
                salah.append(f"{it['id']}: VERIFIED tanpa bukti")
            if not it.get("diverifikasi_oleh"):
                salah.append(f"{it['id']}: VERIFIED tanpa verifikator independen")
    if not doc.get("item"):
        salah.append("item kosong")
    return salah


def evaluasi(doc):
    """Kembalikan (status_turunan, item_penghalang). Tidak pernah lebih longgar dari dokumen."""
    penghalang = [it["id"] for it in doc["item"] if it["gate_phase04"] and it["status"] != "VERIFIED"]
    turunan = "BLOCKED" if penghalang else "READY_FOR_OWNER_AUTHORIZATION"
    if doc["phase04_historis"] == "BLOCKED":
        turunan = "BLOCKED"
    return turunan, penghalang


def muat(path=BAWAAN):
    return baca_json_ketat(path)
