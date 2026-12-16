"""python -m xauusd.riset {matriks,jalankan,sintetis}

    # Sel mana yang sudah boleh jalan, dan apa yang menghalangi sisanya?
    python -m xauusd.riset matriks [--json F] [--artefak DIR] [--mandat-holdout F] \
        [--otorisasi F] [--data-manifest F] [--kalender-manifest F] [--skip-map F] [--spec F]

    # Preflight satu sel. BLOCKED -> exit 3 dan daftar gate. READY -> rencana + manifest pra-jalan,
    # tetapi TIDAK menjalankan backtest: dispatch historis ditambahkan bersama perubahan kode P6.
    python -m xauusd.riset jalankan --sel R2 [argumen gate seperti di atas] [--keluar DIR]

    # Gladi rantai R2 -> R3 pada fixture sintetis, M5 dan M15, semua anak tangga modal.
    python -m xauusd.riset sintetis --out hasil/gladi [--jalur 200] [--reps 2]

Exit: 0 lulus, 2 matriks/argumen tidak sah, 3 BLOCKED.
"""

import argparse
import json
from pathlib import Path
import sys

from xauusd.kualifikasi import kesiapan

from . import matriks as M


def _gate_args(p):
    p.add_argument("--matriks", default=str(M.BAWAAN))
    p.add_argument("--checklist", default=str(kesiapan.BAWAAN))
    p.add_argument("--artefak", help="direktori artefak sel (<dir>/<sel>/manifest.json)")
    p.add_argument("--mandat-holdout")
    p.add_argument("--otorisasi")
    p.add_argument("--data-manifest")
    p.add_argument("--kalender-manifest")
    p.add_argument("--skip-map")
    p.add_argument("--spec")


def _evaluasi(a):
    doc, sha = M.muat(a.matriks)
    salah = M.validasi(doc)
    if salah:
        return None, sha, salah
    p04 = {"authorization": a.otorisasi, "data_manifest": a.data_manifest,
           "calendar_manifest": a.kalender_manifest, "spec": a.spec}
    if a.skip_map:
        p04["skip_map"] = a.skip_map
    status = M.kumpulkan_gate(matriks_sha=sha, checklist=a.checklist, artefak=a.artefak,
                              mandat_holdout=a.mandat_holdout, phase04=p04)
    return M.evaluasi(doc, status), sha, []


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m xauusd.riset", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("matriks", help="status semua sel matriks riset")
    _gate_args(m)
    m.add_argument("--json", help="tulis hasil JSON ke berkas ini")
    j = sub.add_parser("jalankan", help="preflight satu sel (fail-closed)")
    _gate_args(j)
    j.add_argument("--sel", required=True)
    j.add_argument("--keluar", help="tulis manifest pra-jalan ke direktori ini bila READY")
    s = sub.add_parser("sintetis", help="gladi sintetis R2 -> R3 (SYNTHETIC)")
    s.add_argument("--matriks", default=str(M.BAWAAN))
    s.add_argument("--out", required=True)
    s.add_argument("--jalur", type=int, default=200)
    s.add_argument("--reps", type=int, default=2)
    s.add_argument("--tf", type=int, nargs="+", default=[5, 15], choices=[5, 15])
    a = ap.parse_args(argv)

    if a.cmd == "sintetis":
        from .sintetis import gladi
        try:
            man = gladi(a.out, matriks=a.matriks, timeframe=tuple(a.tf), reps=a.reps, jalur=a.jalur)
        except (OSError, ValueError) as exc:
            print(f"MATRIKS TIDAK SAH: {exc}", file=sys.stderr)
            return 2
        for tf, v in man["timeframe"].items():
            print(f"{tf}: {v['unit']} unit sintetis, sha256 {v['units_sha256'][:16]}…, "
                  f"{len(v['sel'])} sel R3 × {next(iter(v['sel'].values()))['arm']} arm")
        print(f"Label {man['label']} — mekanika saja, bukan bukti edge. Manifest: {Path(a.out) / 'manifest.json'}")
        return 0

    try:
        hasil, sha, salah = _evaluasi(a)
    except (OSError, ValueError) as exc:
        print(f"MATRIKS TIDAK TERBACA: {exc}", file=sys.stderr)
        return 2
    if salah:
        print("MATRIKS TIDAK SAH:\n  " + "\n  ".join(salah), file=sys.stderr)
        return 2

    if a.cmd == "matriks":
        if a.json:
            Path(a.json).write_text(json.dumps({"matriks_sha256": sha, "sel": hasil,
                                                "penghalang": M.ringkasan_penghalang(hasil)},
                                               indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(M.ke_markdown(hasil, sha))
        return 0 if all(h["status"] == "READY" for h in hasil) else 3

    sel = next((h for h in hasil if h["id"] == a.sel), None)
    if sel is None:
        print(f"sel {a.sel!r} tidak ada di matriks", file=sys.stderr)
        return 2
    if sel["status"] != "READY":
        print(f"BLOCKED {sel['id']} — {len(sel['kurang'])} gate belum lulus:")
        for r in sel["rinci"]:
            if not r["lulus"]:
                print(f"  {r['gate']:<14} {r['keterangan']}")
        return 3
    pra = {"sel": sel["id"], "status": "PRA_JALAN", "matriks_sha256": sha, "gate": sel["rinci"],
           "perintah": sel["perintah"],
           "catatan": "Preflight lulus. Modul ini tidak menjalankan backtest; jalankan perintah di atas "
                      "dan tulis manifest SELESAI hanya dari keluaran yang ter-hash."}
    if a.keluar:
        d = Path(a.keluar) / sel["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "pra_jalan.json").write_text(json.dumps(pra, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(pra, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
