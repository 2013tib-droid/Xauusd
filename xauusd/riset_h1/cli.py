"""CLI riset H1. Semua syarat diperiksa sebelum run dimulai, dan penolakan tidak memuat angka hasil.

    python -m xauusd.riset_h1 hari --kalender K.json
    python -m xauusd.riset_h1 run --strategi H1 --tahap penemuan --data F.csv --source-tz Z --kalender K.json \
        --sha-kode <40 hex> --sha-data <64 hex> --izin <tautan izin owner>
    python -m xauusd.riset_h1 verify --manifest M.json --data F.csv --kalender K.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .. import cekdata
from ..data import load_csv
from ..diagnostik import _clean, code_identity, digest, sha256_file
from ..konsol import amankan
from . import RENCANA_SHA, kalender as kal
from .penjaga import TAHAP, Ditolak, ambil_tahap, periksa_bar
from .strategi import STRATEGI
from .uji import PENENTU, jalankan

SCHEMA = "xauusd-riset-h1/1"
IZIN_AWALAN = "https://github.com/2013tib-droid/Xauusd/"
KELUARAN = Path("data/diagnostics/riset_h1")  # diabaikan Git


def _tulis(path: Path, isi: dict) -> None:
    path.write_text(json.dumps(_clean(isi), indent=1, ensure_ascii=False), encoding="utf-8")


def _kalender_terkunci(path: Path) -> kal.Kalender:
    if kal.KALENDER_SHA256 is None:
        raise Ditolak("MENUNGGU U3: kalender resmi belum ada, jadi run belum bisa dijalankan (§6 langkah 2b)")
    if not path.is_file() or sha256_file(path) != kal.KALENDER_SHA256:
        raise Ditolak("SHA-256 kalender tidak cocok dengan yang dikunci di kode")
    kalender = kal.muat(path)
    if kalender.status != "RESMI":
        raise Ditolak("kalender sintetis tidak boleh dipakai untuk run")
    return kalender


def _siapkan(q: dict, data: Path, path_kalender: Path) -> tuple:
    """Semua gerbang sebelum run: kalender, kode, data, tahap, lalu cekdata."""
    tahap = ambil_tahap(q["tahap"])
    kalender = _kalender_terkunci(path_kalender)
    kalender.periksa_cakupan(tahap)
    kode = code_identity()
    if kode["git_commit"] != q["sha_kode"] or kode["xauusd_dirty"] is not False:
        raise Ditolak("SHA kode tidak cocok dengan izin, atau ada perubahan lokal di xauusd/")
    if not data.is_file() or sha256_file(data) != q["sha_data"]:
        raise Ditolak("SHA-256 data tidak cocok dengan izin")
    stats: dict = {}
    df = load_csv(data, source_tz=q["source_tz"], stats=stats)
    periksa_bar(df.index, tahap.nama)
    temuan, _ = cekdata.periksa(data, q["source_tz"], tahap.akhir)
    stop = [t.judul for t in temuan if t.level == cekdata.STOP]
    if stop:
        raise Ditolak(f"cekdata: JANGAN LANJUT ({', '.join(stop)})")
    return df, kalender, {
        "code": kode, "load_stats": stats,
        "cekdata": [{"level": t.level, "judul": t.judul, "detail": t.detail} for t in temuan]}


def run(a) -> int:
    q = {k: getattr(a, k) for k in ("strategi", "tahap", "source_tz", "sha_kode", "sha_data", "izin")}
    if not q["izin"].startswith(IZIN_AWALAN):
        raise Ditolak(f"--izin harus tautan ke izin tertulis owner di {IZIN_AWALAN}")
    out = Path(a.out) if a.out else KELUARAN / f"{a.strategi}_{a.tahap}_{a.sha_kode[:12]}"
    if out.exists():
        raise Ditolak(f"{out} sudah ada: satu run per strategi per tahap, ulangan hanya menurut §4.2")
    df, kalender, asal = _siapkan(q, Path(a.data), Path(a.kalender))
    manifest = {"schema": SCHEMA, "status": "DIMULAI", "rencana_sha": RENCANA_SHA, "request": q,
                "kalender_sha256": kal.KALENDER_SHA256, **asal,
                "bar": {"jumlah": len(df), "pertama": str(df.index[0]), "terakhir": str(df.index[-1])}}
    out.mkdir(parents=True)
    # Sejak berkas ini ada, tahapnya dianggap dibuka, walaupun run berhenti tanpa angka (§4.2).
    _tulis(out / "manifest.json", manifest)
    hasil, trades = jalankan(df, a.strategi, a.tahap, kalender)
    for skenario, t in trades.items():
        t.drop(columns="fills").to_csv(out / f"trade_{skenario}.csv", index=False)
    manifest.update(status="SELESAI", results=hasil, results_sha256=digest(hasil))
    _tulis(out / "manifest.json", manifest)
    print(ke_teks(manifest))
    print(f"\nManifest: {out / 'manifest.json'}")
    return 0


def verify(a) -> int:
    """Cocokkan hasil dengan SHA yang sama. Pemeriksaan, bukan run baru (§4.2)."""
    try:
        lama = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
        sah = lama["schema"] == SCHEMA and lama["status"] == "SELESAI"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Ditolak(f"manifest tidak terbaca: {exc!r}") from exc
    if not sah or lama["kalender_sha256"] != kal.KALENDER_SHA256:
        raise Ditolak("manifest bukan run H1 yang selesai dengan kalender yang sama")
    q = lama["request"]
    df, kalender, _ = _siapkan(q, Path(a.data), Path(a.kalender))
    hasil, _ = jalankan(df, q["strategi"], q["tahap"], kalender)
    cocok = digest(hasil) == lama["results_sha256"] == digest(lama["results"])
    print("VERIFIKASI: COCOK" if cocok else "VERIFIKASI: TIDAK COCOK. Berhenti dan lapor (§6).")
    return 0 if cocok else 1


def hari(a) -> int:
    kalender = kal.muat(a.kalender)
    if kalender.status != "RESMI":
        print("KALENDER SINTETIS, MENUNGGU U3. Angka ini bukan jumlah hari sebenarnya.\n")
    for nama in [a.tahap] if a.tahap else TAHAP:
        print(json.dumps(kalender.hitung_hari(ambil_tahap(nama)), indent=1, ensure_ascii=False))
    return 0


def ke_teks(m: dict) -> str:
    q = m["request"]
    baris = [f"{q['strategi']} · {q['tahap']} · kode {q['sha_kode'][:12]} · data {q['sha_data'][:12]}",
             f"Izin: {q['izin']}"]
    for skenario, r in m["results"].items():
        s, penentu = r["summary"], skenario == PENENTU
        baris.append(f"\n== {skenario} ({'penentu §8' if penentu else 'keterangan saja'}) ==")
        if s["trades"]:
            baris.append(f"  {s['trades']} trade, PF {s['profit_factor']:.3f}, "
                         f"MaxDD {s['max_drawdown_pct']:.2f}%, E {s['expectancy_r']:.4f}R")
        else:
            baris.append("  tidak ada trade")
        if penentu:
            v = r["trading_plan_s8"]
            baris.append("  LOLOS" if v["lolos"] else "  GAGAL: " + "; ".join(v["alasan"]))
        baris += [f"  tutup_terlambat: {r['tutup_terlambat']}", f"  hari: {r['hari']}",
                  f"  sinyal: {r['sinyal']}, dilewati: {r['sinyal_dilewati']}"]
        for k, v in r["keterangan"].items():
            baris.append(f"  {k}: {json.dumps(_clean(v), ensure_ascii=False)}")
    baris.append("\nKeterangan per bagian tidak boleh dijadikan strategi (§4.1). Hasil bisa lebih optimis karena "
                 "tanya jawab Ketua Fed bisa berlanjut sesudah blackout, dan daftar pidato lama bisa tidak lengkap "
                 "(§2.1).\nHasil akun $10.000 tidak berlaku untuk akun $1.000 (§5.2).")
    return "\n".join(baris)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m xauusd.riset_h1", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="perintah", required=True)
    h = sub.add_parser("hari", help="jumlah hari yang dilewati menurut kalender, tanpa data harga")
    h.add_argument("--kalender", required=True)
    h.add_argument("--tahap", choices=list(TAHAP))
    r = sub.add_parser("run", help="satu run dengan izin tertulis owner")
    r.add_argument("--strategi", required=True, choices=list(STRATEGI))
    r.add_argument("--tahap", required=True, choices=list(TAHAP))
    for nama in ("--data", "--source-tz", "--kalender", "--sha-kode", "--sha-data", "--izin"):
        r.add_argument(nama, required=True)
    r.add_argument("--out")
    v = sub.add_parser("verify", help="cocokkan hasil lama dengan SHA yang sama")
    for nama in ("--manifest", "--data", "--kalender"):
        v.add_argument(nama, required=True)
    return p


def main(argv=None) -> int:
    amankan()
    a = build_parser().parse_args(argv)
    try:
        return {"hari": hari, "run": run, "verify": verify}[a.perintah](a)
    except Ditolak as exc:
        print(f"DITOLAK: {exc}", file=sys.stderr)
        return 1
