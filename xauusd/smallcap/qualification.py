"""Manifest kualifikasi untuk jalur non-sintetis (QUALIFIED INPUT).

Flag `qualified: true` dan `--units-qualified` adalah pernyataan diri dan tidak cukup.
Jalur non-sintetis mewajibkan manifest JSON yang mengikat keputusan kualifikasi ke data
yang PERSIS sama lewat hash:

    {
      "units_sha256": "<units.units_digest(aliran)>",
      "spec_sha256": "<BrokerSpec.digest()>",
      "data_source": "deskripsi sumber data unit",
      "reviewer": "nama peninjau",
      "reviewer_independent": true,
      "reviewed_at": "YYYY-MM-DD",
      "effective_date": "YYYY-MM-DD",
      "phase04_authorization": "rujukan keputusan owner yang mengotorisasi Phase 04"
    }

Batasnya: manifest membuktikan bahwa keputusan tercatat untuk data dan spec yang sama
persis, bukan bahwa peninjaunya benar-benar independen. Itu tetap tanggung jawab owner.
"""

from datetime import date
import json
import re

from .units import units_digest

REQUIRED_TEXT = ("data_source", "reviewer", "phase04_authorization")
REQUIRED_DATES = ("reviewed_at", "effective_date")
_HEX64 = re.compile(r"[0-9a-f]{64}")


def load_manifest(path):
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    if not isinstance(m, dict):
        raise ValueError("manifest kualifikasi harus objek JSON")
    return m


def verify_manifest(manifest, units, spec):
    """Kembalikan ringkasan manifest yang sudah diverifikasi; PermissionError kalau gagal."""
    if not isinstance(manifest, dict):
        raise PermissionError("Manifest kualifikasi wajib untuk input non-sintetis.")
    problems = []
    for k in REQUIRED_TEXT:
        if not isinstance(manifest.get(k), str) or not manifest[k].strip():
            problems.append(f"{k} kosong")
    for k in REQUIRED_DATES:
        try:
            date.fromisoformat(manifest.get(k))
        except (TypeError, ValueError):
            problems.append(f"{k} bukan tanggal ISO")
    if manifest.get("reviewer_independent") is not True:
        problems.append("reviewer_independent harus true")
    for k in ("units_sha256", "spec_sha256"):
        if not isinstance(manifest.get(k), str) or not _HEX64.fullmatch(manifest[k]):
            problems.append(f"{k} bukan SHA-256 heksadesimal")
    if not problems:
        if manifest["units_sha256"] != units_digest(units):
            problems.append("units_sha256 tidak cocok dengan aliran unit yang diberikan")
        if manifest["spec_sha256"] != spec.digest():
            problems.append("spec_sha256 tidak cocok dengan spec broker yang diberikan")
    if problems:
        raise PermissionError("Manifest kualifikasi ditolak: " + "; ".join(problems))
    keys = ("units_sha256", "spec_sha256", "data_source", "reviewer", "reviewer_independent",
            "reviewed_at", "effective_date", "phase04_authorization")
    return {k: manifest[k] for k in keys}
