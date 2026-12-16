"""Gladi sintetis matriks: rantai R2 -> R3 pada fixture 03C, per timeframe dan anak tangga modal.

Tujuannya membuktikan bahwa setelah data qualified, sel R3 tinggal diberi aliran unit OOS
yang asli tanpa perubahan arsitektur: rantai yang sama (sinyal 03C -> RiskGate -> eksekusi
tick -> jembatan Phase 04 -> simulator akun) dijalankan di M5 dan M15 untuk setiap modal
di tangga amandemen 01. Semua keluaran berlabel SYNTHETIC — bukan bukti edge, bukan hasil
investasi, dan tidak boleh dikutip sebagai performa.

Manifest reproduksi memuat SHA-256 matriks, pin konfigurasi, digest unit per timeframe,
dan digest laporan per sel. Dua jalankan dengan argumen sama harus menghasilkan digest
laporan yang sama (dites).
"""

import hashlib
import json
from pathlib import Path
import platform
import subprocess

from xauusd.phase04.synthetic import make_bridged_units
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate

from .matriks import BAWAAN, ROOT, MatriksTidakSah, muat, validasi

LABEL = "SYNTHETIC"


def _git_head():
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                             text=True, timeout=10, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _digest(obj):
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=float)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _ringkas_arm(arm):
    c = arm["chronological"]
    return {"risiko": arm["base_rate"], "kebijakan": arm["policy"], "status": c["status"],
            "eksekusi": c["executed"], "peluang": c["opportunities"], "skip_min_lot": c["skips"]["MIN_LOT"],
            "ekuitas_akhir": round(float(c["terminal_equity"]), 6)}


def gladi(out, *, matriks=BAWAAN, timeframe=(5, 15), reps=2, jalur=200):
    """Jalankan gladi sintetis dan tulis `<out>/manifest.json` + `<out>/<tf>/<sel>.json`."""
    if (not timeframe or any(type(tf) is not int or tf not in (5, 15) for tf in timeframe)
            or len(set(timeframe)) != len(timeframe)
            or any(type(n) is not int or n < 1 for n in (reps, jalur))):
        raise MatriksTidakSah("timeframe unik M5/M15 dan jalur/reps positif wajib")
    doc, matriks_sha = muat(matriks)
    salah = validasi(doc)
    if salah:
        raise MatriksTidakSah("; ".join(salah))
    np_version = __import__("numpy").__version__
    out = Path(out)
    sel_r3 = [s for s in doc["sel"] if s["tahap"] == "R3"]
    manifest = {"label": LABEL, "status": "GLADI_SINTETIS", "matriks_sha256": matriks_sha,
                "pin": doc["pin"], "git_head": _git_head(), "python": platform.python_version(),
                "numpy": np_version, "seed": doc["akun"]["seed"], "jalur": jalur, "reps": reps,
                "spec_sha256": ILLUSTRATIVE_SPEC.digest(),
                "spec": "ILLUSTRATIVE_SPEC (tidak qualified)", "timeframe": {}}
    for tf in timeframe:
        units = make_bridged_units(timeframe=tf, reps=reps)
        sel_out = {}
        for s in sel_r3:
            rep = evaluate(units, ILLUSTRATIVE_SPEC, paths=jalur, synthetic=True,
                           initial_equity=float(s["modal_awal_usd"]))
            ringkas = {"label": LABEL, "sel": s["id"], "tf": tf, "modal_awal_usd": s["modal_awal_usd"],
                       "arm": [_ringkas_arm(a) for a in rep["arms"]]}
            dest = out / f"M{tf}" / f"{s['id']}.json"
            dest.parent.mkdir(parents=True, exist_ok=True)
            payload = (json.dumps(rep, indent=1, default=float, sort_keys=True, allow_nan=False) + "\n").encode()
            dest.write_bytes(payload)
            sel_out[s["id"]] = {"berkas_sha256": hashlib.sha256(payload).hexdigest(),
                                "laporan_sha256": _digest(rep), "ringkas": ringkas,
                                "arm": len(rep["arms"]),
                                "stress": sorted(rep["arms"][0]["chronological_stress"]) if rep["arms"] else []}
        manifest["timeframe"][f"M{tf}"] = {"units_sha256": units.digest, "unit": len(units),
                                           "ledger": units.ledger, "sel": sel_out}
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True, default=float) + "\n",
                                       encoding="utf-8")
    return manifest
