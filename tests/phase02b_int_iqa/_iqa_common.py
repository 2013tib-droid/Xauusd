"""Helper bersama untuk suite IQA independen Phase 02B-INT.

Semua data sintetis dibangkitkan di direktori sementara; tidak ada berkas data
pasar yang di-commit (lihat scripts/check_dataset_commit.py).
"""
from datetime import UTC, datetime

from tools.phase02b_int.adapters import Source, digest

SHA = "3cc61372ad2097982098efc49cc8e47183faa08c"
START = datetime(2024, 1, 1, tzinfo=UTC)


def make_receipt(path, layout="m1-csv", provider="iqa", kind="m1", **kwargs):
    defaults = {"timezone": "UTC", "stamp": "open" if kind == "m1" else "instant",
                "synthetic": True, "precision": 2, "tick_size": "0.01"}
    defaults |= kwargs
    return Source(provider, "iqa/feed", "GOLD", layout, kind, digest(path.read_bytes()),
                  timestamp_evidence="IQA synthetic clock", **defaults)

