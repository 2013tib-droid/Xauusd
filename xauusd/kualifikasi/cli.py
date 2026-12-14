"""python -m xauusd.kualifikasi {kesiapan,pisah,periksa-m1}

Exit: 0 lulus, 2 ditolak/argumen, 3 BLOCKED / NOT_QUALIFIED.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from . import kesiapan
from .bar import agregasi, baca_mt5, periksa_m1
from .pisah import PemisahanDitolak, pisah


def _utc(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m xauusd.kualifikasi")
    sub = p.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("kesiapan", help="validasi checklist kesiapan historis")
    k.add_argument("--checklist", default=str(kesiapan.BAWAAN))
    k.add_argument("--json", action="store_true")
    s = sub.add_parser("pisah", help="pisahkan partisi development (butuh mandat)")
    s.add_argument("--sumber", required=True)
    s.add_argument("--mandat", required=True)
    s.add_argument("--keluar", required=True)
    s.add_argument("--zona", required=True, help="keputusan D-TZ untuk SHA sumber ini")
    s.add_argument("--mandat-asli", action="store_true",
                   help="kustodian menyatakan mandat owner untuk data asli sudah diperiksa")
    m = sub.add_parser("periksa-m1", help="integritas M1 + ringkasan agregasi (tanpa backtest)")
    m.add_argument("--data", required=True)
    m.add_argument("--zona", required=True)
    m.add_argument("--mulai", required=True)
    m.add_argument("--akhir", required=True)
    a = p.parse_args(argv)

    if a.cmd == "kesiapan":
        doc = kesiapan.muat(a.checklist)
        salah = kesiapan.validasi(doc)
        if salah:
            print("CHECKLIST TIDAK SAH:\n  " + "\n  ".join(salah))
            return 2
        status, penghalang = kesiapan.evaluasi(doc)
        if a.json:
            print(json.dumps({"phase04_historis": status, "penghalang": penghalang}, indent=1))
        else:
            for it in doc["item"]:
                print(f"{it['id']:<12} {it['status']:<14} {it['judul']}")
            print(f"\nPhase 04 historis: {status} ({len(penghalang)} gate belum VERIFIED)")
        return 3 if status == "BLOCKED" else 0

    if a.cmd == "pisah":
        try:
            man = pisah(a.sumber, a.mandat, a.keluar, zona=a.zona, mandat_asli=a.mandat_asli)
        except PemisahanDitolak as exc:
            print(f"DITOLAK {exc}", file=sys.stderr)
            return 2
        print(json.dumps(man, indent=1, ensure_ascii=False))
        return 0

    if a.cmd == "periksa-m1":
        bars, dibuang = baca_mt5(Path(a.data).read_bytes(), a.zona)
        mulai, akhir = _utc(a.mulai), _utc(a.akhir)
        h = periksa_m1(bars, mulai, akhir)
        ringkas = {"jumlah_bar": h.jumlah_bar, "menit_diharapkan": h.menit_diharapkan,
                   "menit_hilang": h.menit_hilang, "temuan": h.kode(), "dibuang_dst": dibuang}
        for tf in (5, 15):
            st = {}
            for b in agregasi(bars, tf, mulai, akhir):
                st[b.status] = st.get(b.status, 0) + 1
            ringkas[f"M{tf}"] = st
        print(json.dumps(ringkas, indent=1))
        return 0 if h.lulus and not dibuang else 3
    return 2
