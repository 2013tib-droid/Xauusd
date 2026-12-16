"""python -m xauusd.kualifikasi {kesiapan,pisah,periksa-m1,ekspor-dev,verifikasi-dev}

Exit: 0 lulus, 2 ditolak/argumen, 3 BLOCKED / NOT_QUALIFIED / selesai dengan temuan.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from . import ekspor_dev, kesiapan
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
    e = sub.add_parser("ekspor-dev", help="M1 development -> M5/M15 + manifest SHA-256 (tanpa backtest)")
    e.add_argument("--sumber", required=True, choices=("mt5-tab", "mt5-sdk"))
    e.add_argument("--data", required=True, help="berkas TAB MT5 atau direktori akuisisi Dev")
    e.add_argument("--zona", help="D-TZ sumber (wajib untuk mt5-tab; mt5-sdk memakai bukti jam plan)")
    e.add_argument("--sha256-masukan", help="ikat ke SHA-256 dataset yang keputusan D-TZ-nya berlaku")
    e.add_argument("--keluar", required=True)
    e.add_argument("--mandat-id", required=True)
    e.add_argument("--hak-simpan-ref", required=True)
    e.add_argument("--bukti-zona", required=True, help="referensi keputusan D-TZ / bukti jam")
    e.add_argument("--mulai", default="2020-01-01T00:00:00Z")
    e.add_argument("--akhir", default="2023-01-01T00:00:00Z")
    e.add_argument("--penutupan", help="JSON {penutupan:[{mulai,akhir,bukti}]} penutupan pasar berbukti")
    e.add_argument("--m15-referensi", help="ekspor TAB M15 development untuk pembandingan")
    e.add_argument("--zona-m15", help="D-TZ M15 referensi (wajib bila --m15-referensi)")
    e.add_argument("--sha256-m15", help="ikat referensi M15 ke SHA-256 keputusan D-TZ-nya")
    e.add_argument("--lanjut", action="store_true", help="lanjutkan run yang identitasnya sama")
    e.add_argument("--cadangan-mib", type=int, default=512)
    v = sub.add_parser("verifikasi-dev", help="verifikasi ulang SHA-256 artefak ekspor-dev")
    v.add_argument("--keluar", required=True)
    a = p.parse_args(argv)

    if a.cmd in ("ekspor-dev", "verifikasi-dev"):
        return _ekspor(a)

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


def _ekspor(a):
    try:
        if a.cmd == "verifikasi-dev":
            n = ekspor_dev.verifikasi(a.keluar)
            print(json.dumps({"verifikasi": "COCOK", "berkas": n}))
            return 0
        if a.sumber == "mt5-tab":
            if not a.zona:
                raise ekspor_dev.EksporDitolak("ZONA", "--zona wajib untuk mt5-tab (keputusan D-TZ)")
            sumber = ekspor_dev.SumberTab(a.data, a.zona, sha256_harap=a.sha256_masukan)
        else:
            if a.zona or a.sha256_masukan:
                raise ekspor_dev.EksporDitolak("ZONA", "mt5-sdk memakai bukti jam dan SHA summary akuisisi; jangan isi --zona/--sha256-masukan")
            sumber = ekspor_dev.SumberSdk(a.data)
        ref = None
        if a.m15_referensi:
            if not a.zona_m15:
                raise ekspor_dev.EksporDitolak("ZONA", "--zona-m15 wajib bila --m15-referensi dipakai")
            ref = ekspor_dev.SumberTab(a.m15_referensi, a.zona_m15, label="M15 referensi",
                                      sha256_harap=a.sha256_m15)
        if a.cadangan_mib < 0:
            raise ekspor_dev.EksporDitolak("ARGUMEN", "--cadangan-mib tidak boleh negatif")
        man = ekspor_dev.ekspor_dev(
            sumber, a.keluar, mulai=a.mulai, akhir=a.akhir, mandat_id=a.mandat_id,
            hak_simpan_ref=a.hak_simpan_ref, bukti_zona=a.bukti_zona, penutupan_path=a.penutupan,
            referensi=ref, lanjut=a.lanjut, cadangan_byte=a.cadangan_mib * 2**20)
    except ekspor_dev.EksporDitolak as exc:
        print(f"DITOLAK {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"status": man["status"], "qualified": man["qualified"],
                      "identitas_sha256": man["identitas_sha256"], "cakupan": man["cakupan"],
                      "banding_m15": man["banding_m15"], "bulan_dilanjutkan": man["bulan_dilanjutkan"]},
                     indent=1, ensure_ascii=False))
    return 0 if man["status"] == "SELESAI_TANPA_TEMUAN" else 3
