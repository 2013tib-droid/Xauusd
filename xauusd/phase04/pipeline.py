"""CLI Phase 04 (tahap 10): pipeline sintetis ujung-ke-ujung dan pemeriksa kesiapan.

    # Mekanika integrasi: fixture 03C -> replay -> jembatan -> simulator USD 100 (SYNTHETIC)
    python -m xauusd.phase04 sintetis --out hasil/phase04

    # Apa saja yang masih kurang sebelum Phase 04 boleh menyentuh data aktual?
    python -m xauusd.phase04 kesiapan [--otorisasi F] [--data-manifest F] [--kalender-manifest F] \
        [--skip-map F] [--spec F]

`kesiapan` hanya membaca berkas; tidak memuat data pasar dan tidak menjalankan backtest.
Kode keluar 0 hanya bila semua prasyarat terpenuhi; selain itu 3. Bahkan bila semua berkas
owner lengkap, gerbang kode 03C (`qualification_gate`) tetap menolak sumber non-sintetis:
membukanya adalah perubahan kode terpisah yang baru boleh dibuat SETELAH otorisasi.
"""

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import sys

from xauusd.research.phase03c.protocol import HOLDOUT_START, Blocked, qualification_gate
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate, to_markdown
from xauusd.smallcap.spec import BrokerSpec

from .skipmap import SkipMap
from .synthetic import DEFAULTS, PROPOSAL_MAP, ROOT, make_bridged_units

STATUS = "IMPLEMENTED — AWAITING VALIDATION"
AUTH_SCOPE = "PHASE04_HISTORICAL_VALIDATION"


def _iso_date(v):
    try:
        return date.fromisoformat(v)
    except (TypeError, ValueError):
        return None


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _load_json(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("harus objek JSON")
    return data


def check_authorization(path):
    """Berkas otorisasi owner. Skema minimum ada di docs/PHASE_04_INTEGRATION.md."""
    if path is None or not Path(path).exists():
        return "BLOCKED", "berkas otorisasi Phase 04 tidak ada (keputusan owner, tahap 10)"
    try:
        a = _load_json(path)
    except (OSError, ValueError) as exc:
        return "BLOCKED", f"berkas otorisasi tidak terbaca: {exc}"
    problems = []
    if a.get("scope") != AUTH_SCOPE:
        problems.append(f"scope harus {AUTH_SCOPE}")
    for k in ("authorized_by", "decision_ref"):
        if not isinstance(a.get(k), str) or not a[k].strip():
            problems.append(f"{k} kosong")
    if _iso_date(a.get("authorized_at")) is None:
        problems.append("authorized_at bukan tanggal ISO")
    end = _iso_date(a.get("development_window_end"))
    if end is None or end > HOLDOUT_START.date():
        problems.append(f"development_window_end wajib <= {HOLDOUT_START.date()} (holdout terkunci)")
    if a.get("holdout_access") is not False:
        problems.append("holdout_access harus false")
    return ("PASS", "otorisasi tercatat") if not problems else ("BLOCKED", "; ".join(problems))


def check_manifest(path, what):
    """Manifest kualifikasi data/kalender: qualified dan peninjau independen, berkas terikat hash."""
    if path is None or not Path(path).exists():
        return "BLOCKED", f"manifest kualifikasi {what} tidak ada"
    try:
        m = _load_json(path)
    except (OSError, ValueError) as exc:
        return "BLOCKED", f"manifest {what} tidak terbaca: {exc}"
    problems = []
    if m.get("qualified") is not True:
        problems.append("qualified harus true")
    if m.get("reviewer_independent") is not True:
        problems.append("reviewer_independent harus true")
    files = m.get("files")
    if not isinstance(files, dict) or not files:
        problems.append("files (path -> sha256) wajib diisi")
    else:
        base = Path(path).parent
        for rel, digest in files.items():
            p = base / rel
            if not p.exists():
                problems.append(f"{rel} tidak ditemukan")
            elif _sha256(p) != digest:
                problems.append(f"{rel} sha256 tidak cocok")
    return ("PASS", f"{what} qualified") if not problems else ("BLOCKED", "; ".join(problems))


def check_skip_map(path):
    try:
        m = SkipMap.load(path)
    except (OSError, ValueError) as exc:
        return "BLOCKED", f"peta skip tidak sah: {exc}"
    if not m.approved:
        return "BLOCKED", f"peta skip {Path(path).name} belum disetujui owner (D-B16-2)"
    return "PASS", f"disetujui ({m.decision_ref})"


def check_spec(path):
    try:
        spec = BrokerSpec.load(path) if path else ILLUSTRATIVE_SPEC
    except (OSError, ValueError, PermissionError) as exc:
        return "BLOCKED", f"spec broker ditolak: {exc}"
    problems = spec.qualification_problems()
    return ("PASS", "spec broker qualified") if not problems else ("BLOCKED", "; ".join(problems))


def check_code_gate():
    try:
        qualification_gate("historical")
    except Blocked as exc:
        return "BLOCKED", (f"kode 03C menolak sumber non-sintetis ({exc}); dibuka hanya lewat perubahan "
                           "kode terpisah sesudah otorisasi")
    return "PASS", "gerbang kode menerima sumber historis"


def readiness(*, authorization=None, data_manifest=None, calendar_manifest=None,
              skip_map=PROPOSAL_MAP, spec=None):
    checks = [
        ("P1", "Otorisasi eksplisit Phase 04 dari owner", check_authorization(authorization)),
        ("P2", "Data tick bid/ask berkualifikasi (tahap 9)", check_manifest(data_manifest, "data historis")),
        ("P3", "Kalender berita point-in-time berkualifikasi", check_manifest(calendar_manifest, "kalender")),
        ("P4", "Peta skip hulu disetujui (D-B16-2)", check_skip_map(skip_map)),
        ("P5", "Spec broker qualified (C1–C3, B17)", check_spec(spec)),
        ("P6", "Gerbang kode 03C untuk sumber historis", check_code_gate()),
        ("P7", "Holdout terkunci", ("PASS", f"jendela >= {HOLDOUT_START.date()} ditolak oleh protokol")),
    ]
    rows = [dict(id=i, prasyarat=name, status=s, keterangan=why) for i, name, (s, why) in checks]
    ready = all(r["status"] == "PASS" for r in rows)
    return dict(phase="04", status=STATUS, ready=ready,
                verdict="SIAP MENJALANKAN PHASE 04" if ready else "BELUM SIAP — PHASE 04 NOT AUTHORIZED",
                checks=rows)


def readiness_markdown(rep):
    lines = [f"# Kesiapan Phase 04 — {rep['verdict']}", "",
             "| # | Prasyarat | Status | Keterangan |", "|---|---|---|---|"]
    lines += [f"| {r['id']} | {r['prasyarat']} | {r['status']} | {r['keterangan']} |" for r in rep["checks"]]
    return "\n".join(lines) + "\n"


def run_synthetic(out, *, paths, params=None):
    units = make_bridged_units(**(params or {}))
    rep = evaluate(units, ILLUSTRATIVE_SPEC, paths=paths, synthetic=True)
    rep["phase04_status"] = STATUS
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "phase04_sintetis.json").write_text(json.dumps(rep, indent=1, default=float), encoding="utf-8")
    ledger = rep["synthetic"]["ledger"]
    head = ["# Phase 04 — pipeline sintetis ujung-ke-ujung", "",
            f"Status: **{STATUS}**. Label: SYNTHETIC — mekanika integrasi saja, BUKAN bukti edge.", "",
            f"Generator: `{rep['synthetic']['generator']}`, parameter `{rep['synthetic']['params']}`.",
            f"SHA-256 unit: `{rep['synthetic']['units_sha256']}`.", "",
            "Pembukuan jembatan (peluang 03C -> unit):", "", "```",
            json.dumps(ledger, indent=1, sort_keys=True), "```", ""]
    (out / "phase04_sintetis.md").write_text("\n".join(head) + to_markdown(rep), encoding="utf-8")
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m xauusd.phase04", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sintetis", help="pipeline sintetis ujung-ke-ujung (SYNTHETIC)")
    s.add_argument("--out", required=True)
    s.add_argument("--paths", type=int, default=2000)
    s.add_argument("--reps", type=int, default=DEFAULTS["reps"])
    k = sub.add_parser("kesiapan", help="periksa prasyarat Phase 04 untuk data aktual")
    k.add_argument("--otorisasi")
    k.add_argument("--data-manifest")
    k.add_argument("--kalender-manifest")
    k.add_argument("--skip-map", default=str(PROPOSAL_MAP))
    k.add_argument("--spec")
    k.add_argument("--json", help="tulis hasil JSON ke berkas ini")
    a = ap.parse_args(argv)
    if a.cmd == "sintetis":
        rep = run_synthetic(a.out, paths=a.paths, params={"reps": a.reps})
        print(f"{len(rep['arms'])} arm disimulasikan; ringkasan di {Path(a.out) / 'phase04_sintetis.md'}")
        return 0
    rep = readiness(authorization=a.otorisasi, data_manifest=a.data_manifest,
                    calendar_manifest=a.kalender_manifest, skip_map=a.skip_map, spec=a.spec)
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(readiness_markdown(rep))
    return 0 if rep["ready"] else 3


if __name__ == "__main__":
    sys.exit(main())
