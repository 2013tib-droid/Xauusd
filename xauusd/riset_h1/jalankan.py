"""Pelaksana satu run H1 atau H1-T6 pada satu tahap, sesuai rencana yang dikunci.

    python -m xauusd.riset_h1.jalankan --strategi h1 --tahap penemuan --data <csv> --source-tz <zona> \\
        --izin <tautan izin owner> --sha-kode <40 hex> --sha-data <64 hex>
    python -m xauusd.riset_h1.jalankan --verify <manifest.json> --data <csv>

Setiap run butuh izin tertulis owner yang menyebut SHA kode dan data. Pelaksana ini tidak memberi izin
itu; ia hanya menolak bila SHA-nya tidak cocok. Tidak ada opsi untuk mengubah parameter, biaya, risiko,
atau akun, dan tidak ada opsi untuk melewati penolakan.

Ditolak bila: SHA kode atau data berbeda, `xauusd/` punya perubahan lokal, kalender tidak ada atau tidak
lengkap, urutan atau jatah run §4.2 dilanggar, ada bar di luar tahap, berkas tidak menutup seluruh tahap, atau `cekdata` memberi
JANGAN LANJUT. Angka hasil baru ditampilkan sesudah manifest lengkap tersimpan.

Pencatatan resmi jumlah percobaan tetap tabel §4.3 rencana, bukan folder hasil.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from .. import cekdata, metrics
from ..data import load_csv
from ..diagnostik import COST_SCENARIOS, _clean, code_identity, digest, scenario_config, sha256_file
from ..engine import Backtest, Config
from ..konsol import amankan
from . import kalender as kal
from .strategi import STRATEGI
from .tahap import TAHAP, Ditolak, Tahap, periksa_bar, periksa_lengkap, periksa_urutan

SCHEMA = "xauusd-riset-h1/1"
SELESAI = "SELESAI"
PENENTU = "biaya_stress"
REZIM_LELANG = pd.Timestamp("2015-03-20", tz="UTC")  # LBMA Gold Price menggantikan London Fix
# Tetap di repo ini dari folder mana pun perintah dijalankan, supaya jatah run tidak bisa dilewati (§4.2).
HASIL = Path(__file__).resolve().parents[2] / "data" / "diagnostics" / "riset_h1"


def konfigurasi() -> Config:
    """Rencana §5 dan §2.1. Sisanya bawaan engine: partial dan BE di 1R, 2R/hari, 4R/minggu, DD 10%,
    batas gap 0,3 x ATR. Blackout ditangani per hari oleh kalender, bukan oleh `news_blackout`."""
    return Config(initial_equity=10_000.0, risk_pct=0.5)


def _segmen(trades: pd.DataFrame, kunci) -> dict:
    """Ringkasan per kelompok trade, hanya keterangan."""
    if trades.empty:
        return {}
    out = {}
    for nama, g in trades.groupby(kunci(trades)):
        rugi = -g["pnl"].clip(upper=0).sum()
        out[str(nama)] = {
            "trades": len(g), "win_rate_pct": float((g["r"] > 0).mean() * 100),
            "expectancy_r": float(g["r"].mean()), "total_r": float(g["r"].sum()),
            "profit_factor": float(g["pnl"].clip(lower=0).sum() / rugi) if rugi else "inf",
        }
    return out


def _bar_entry_hilang(bt: Backtest) -> int:
    """Setup yang bar 15.15-nya tidak ada. Dihitung dari sinyal, karena engine tidak mencatatnya bila bar
    berikutnya sudah di luar sesi. Sinyal di bar terakhir berkas bukan bar hilang, melainkan data habis."""
    entry = bt.signals["entry_at"].to_numpy()[:-1]
    berikut = bt.signals.index.as_unit("ms").asi8[1:]
    return int(((bt.signals["side"].to_numpy()[:-1] != 0) & (berikut != entry)).sum())


def uji(df: pd.DataFrame, strategi: str, tahap: Tahap, kalender: kal.Kalender) -> tuple[dict, dict, dict]:
    """(hasil, angka mentah skenario penentu, tabel untuk review). Murni: tidak membaca atau menulis berkas."""
    periksa_bar(df.index, tahap)
    kalender.periksa_cakupan(tahap.mulai.date(), tahap.akhir.date())
    hasil, mentah, tabel = {}, {}, {}
    for skenario, s in COST_SCENARIOS.items():
        cfg = scenario_config(konfigurasi(), s)
        strat = STRATEGI[strategi](kalender, tahap.trade_mulai)
        bt = Backtest(df, strat, cfg).run()
        t = bt.trades_frame()
        ringkasan = metrics.summarise(t, bt.equity_curve, cfg.initial_equity, cfg.timeframe_minutes)
        dilewati = {"bar_entry_1515_hilang": _bar_entry_hilang(bt), "gap": bt.skipped_gap,
                    "sl_sudah_terlewati_atau_rr": bt.skipped_rr, "lot_minimum": bt.skipped_undersized}
        # Sinyal yang tidak sampai ke titik entry; engine tidak menghitungnya sendiri.
        dilewati["batas_rugi_posisi_terbuka_atau_data_habis"] = (
            int((bt.signals["side"] != 0).sum()) - len(t) - sum(dilewati.values()))
        hasil[skenario] = {
            "config": {k: v for k, v in asdict(cfg).items() if k != "news_blackout"},
            "summary": ringkasan,
            "hari": {k: int(v) for k, v in strat.status.value_counts().sort_index().items()},
            "setup_dilewati": dilewati,
            "partial_tertahan_lot_minimum": bt.partial_blocked,
            "tutup_terlambat": int(t["tutup_terlambat"].sum()) if len(t) else 0,
            "alasan_exit": {k: int(v) for k, v in t["exit_reason"].value_counts().sort_index().items()},
            "per_tahun": _segmen(t, lambda x: x["entry_time"].dt.year),
            "per_arah": _segmen(t, lambda x: x["side"].map({1: "BUY", -1: "SELL"})),
            "per_rezim_lelang": _segmen(t, lambda x: (x["entry_time"] >= REZIM_LELANG).map(
                {False: "sebelum_2015-03-20", True: "sejak_2015-03-20"})),
        }
        tabel[f"trade_{skenario}"] = t
        if skenario == PENENTU:
            lolos, alasan = metrics.passes(ringkasan)
            hasil[skenario]["kriteria"] = {"lolos": lolos, "alasan": alasan}
            mentah = {k: repr(float(ringkasan[k])) for k in
                      ("expectancy_r", "max_drawdown_pct", "profit_factor") if k in ringkasan}
            tabel["hari"] = strat.status.rename("status").rename_axis("tanggal").reset_index()
    return hasil, mentah, tabel


def _muat(data: Path, source_tz: str, tahap: Tahap, sekarang: pd.Timestamp) -> tuple[pd.DataFrame, dict, dict]:
    """Data satu tahap. Penjaga tahap diperiksa sebelum `cekdata` menampilkan apa pun."""
    stats: dict = {}
    df = load_csv(data, source_tz=source_tz, stats=stats)
    periksa_bar(df.index, tahap)
    periksa_lengkap(df.index, tahap)
    temuan, tf = cekdata.periksa(data, source_tz, sekarang)
    cek = {"now_utc": str(sekarang.date()),
           "temuan": [{"level": t.level, "judul": t.judul, "detail": t.detail} for t in temuan]}
    stop = [t.judul for t in temuan if t.level == cekdata.STOP]
    if stop:
        raise Ditolak(f"cekdata JANGAN LANJUT: {'; '.join(stop)}")
    if tf != pd.Timedelta(minutes=15):
        raise Ditolak(f"timeframe data {tf}, seharusnya M15")
    return df, stats, cek


def baca_manifest(path: Path) -> dict:
    """Manifest run yang selesai dan isinya belum berubah sejak ditulis."""
    m = json.loads(path.read_text(encoding="utf-8"))
    if m.get("schema") != SCHEMA or m.get("status") != SELESAI:
        raise Ditolak(f"{path}: bukan manifest riset H1 yang selesai")
    ringkasan = m["results"][PENENTU]["summary"]
    if digest(m["results"]) != m["results_sha256"] or any(
            _clean(float(v)) != ringkasan[k] for k, v in m["angka_mentah"].items()):
        raise Ditolak(f"{path}: isi tidak cocok dengan digest-nya")
    return m


def _sebelumnya(paths, sha_kode: str, sha_data: str, tahap: str) -> tuple[dict, list]:
    hasil, catatan = {}, []
    for p in paths or []:
        m = baca_manifest(Path(p))
        q = m["request"]
        kunci = (q["strategi"], q["tahap"])
        if kunci in hasil:
            raise Ditolak(f"ada dua manifest untuk {kunci[0]} di {kunci[1]}")
        if q["tahap"] == tahap and m["input"]["sha256"] != sha_data:
            raise Ditolak(f"{kunci[0]} di {kunci[1]} memakai data lain, jadi tidak bisa dibandingkan")
        if q["tahap"] == tahap and m["code"]["git_commit"] != sha_kode:
            raise Ditolak(f"{kunci[0]} di {kunci[1]} memakai SHA kode lain, jadi tidak bisa dibandingkan")
        hasil[kunci] = {"lolos": m["results"][PENENTU]["kriteria"]["lolos"], "angka_mentah": m["angka_mentah"]}
        catatan.append({"strategi": kunci[0], "tahap": kunci[1], "results_sha256": m["results_sha256"],
                        "git_commit": m["code"]["git_commit"], "data_sha256": m["input"]["sha256"]})
    # Kedua run penemuan harus dari data dan kode yang sama, juga saat dipakai untuk memilih calon validasi.
    for apa, k in (("data", "data_sha256"), ("SHA kode", "git_commit")):
        if len({c[k] for c in catatan if c["tahap"] == "penemuan"}) > 1:
            raise Ditolak(f"run penemuan H1 dan H1-T6 memakai {apa} yang berbeda")
    return hasil, catatan


def _periksa_kode(sha: str) -> dict:
    kode = code_identity()
    if kode["git_commit"] != sha:
        raise Ditolak(f"SHA kode {kode['git_commit']} tidak sama dengan {sha}")
    if kode["xauusd_dirty"] is not False:
        raise Ditolak("xauusd/ punya perubahan lokal, atau status Git tidak terbaca")
    return kode


def _periksa_data(data: Path, sha: str) -> str:
    nyata = sha256_file(data)
    if nyata != sha:
        raise Ditolak(f"SHA-256 data {nyata} tidak sama dengan {sha}")
    return nyata


def _jejak(folder: Path, sha_kode: str, sha_data: str) -> str:
    """Nama berkas jejak mulai. §4.2: satu run per strategi per tahap. Run yang berhenti sebelum ada angka
    boleh diulang satu kali dengan SHA yang sama; selain itu ditolak."""
    isi = {p.name for p in folder.iterdir()} if folder.exists() else set()
    if not isi:
        return "mulai.json"
    if isi == {"mulai.json"}:
        lama = json.loads((folder / "mulai.json").read_text(encoding="utf-8"))
        if (lama["code"]["git_commit"], lama["input"]["sha256"]) == (sha_kode, sha_data):
            return "mulai_ulang.json"
        raise Ditolak(f"{folder}: ulangan run yang berhenti harus memakai SHA kode dan data yang sama")
    raise Ditolak(f"{folder} sudah berisi. Satu run per strategi per tahap; ulangan hanya menurut §4.2.")


def jalankan(data: Path, source_tz: str, strategi: str, tahap: str, *, izin: str, sha_kode: str, sha_data: str,
             sebelumnya=()) -> tuple[dict, Path]:
    if not re.fullmatch(r"https://github\.com/2013tib-droid/Xauusd/\S+#\S+", izin or ""):
        raise Ditolak("--izin harus tautan ke komentar izin owner di repo ini")
    kode = _periksa_kode(sha_kode)
    _periksa_data(data, sha_data)
    t = TAHAP[tahap]
    kalender = kal.muat()
    kalender.periksa_cakupan(t.mulai.date(), t.akhir.date())
    lama, catatan = _sebelumnya(sebelumnya, sha_kode, sha_data, tahap)
    periksa_urutan(strategi, tahap, lama)
    folder = HASIL / f"{strategi}_{tahap}"
    jejak = _jejak(folder, sha_kode, sha_data)

    sekarang = pd.Timestamp.now(tz="UTC").floor("D")
    df, stats, cek = _muat(data, source_tz, t, sekarang)
    manifest = {
        "schema": SCHEMA, "status": "MULAI", "izin": izin, "code": kode,
        "mulai_utc": str(pd.Timestamp.now(tz="UTC").floor("s")),
        "input": {"path_name": data.name, "sha256": sha_data, "source_tz": source_tz, "load_stats": stats},
        "kalender": {"sha256": sha256_file(kal.KALENDER_RESMI),
                     "rekap": kal.rekap(kalender, t.trade_mulai.date(), t.akhir.date())},
        "cekdata": cek, "sebelumnya": catatan,
        "window": {"mulai": str(t.mulai), "akhir_eksklusif": str(t.akhir), "trade_mulai": str(t.trade_mulai),
                   "first_bar_utc": str(df.index[0]), "last_bar_utc": str(df.index[-1]), "bars": len(df),
                   "bars_per_year": {str(k): int(v) for k, v in df.groupby(df.index.year).size().items()}},
        "request": {"strategi": strategi, "tahap": tahap},
    }
    folder.mkdir(parents=True, exist_ok=True)
    # Jejak bahwa tahap ini sudah dibuka, walaupun run-nya berhenti tanpa angka (§4.2).
    _tulis(folder / jejak, manifest)

    hasil, mentah, tabel = uji(df, strategi, t, kalender)
    for nama, isi in tabel.items():
        isi.drop(columns=["fills"], errors="ignore").to_csv(folder / f"{nama}.csv", index=False)
    manifest |= {"results": _clean(hasil), "results_sha256": digest(hasil), "angka_mentah": mentah,
                 "status": SELESAI, "selesai_utc": str(pd.Timestamp.now(tz="UTC").floor("s"))}
    _tulis(folder / "manifest.json", manifest)
    return manifest, folder


def _tulis(path: Path, isi: dict) -> None:
    path.write_text(json.dumps(_clean(isi), indent=1, ensure_ascii=False), encoding="utf-8")


def verify(path: Path, data: Path) -> bool:
    """Hitung ulang dengan SHA kode dan data yang sama; hanya menjawab cocok atau tidak."""
    m = baca_manifest(path)
    _periksa_kode(m["code"]["git_commit"])
    _periksa_data(data, m["input"]["sha256"])
    t = TAHAP[m["request"]["tahap"]]
    df, _, _ = _muat(data, m["input"]["source_tz"], t, pd.Timestamp(m["cekdata"]["now_utc"], tz="UTC"))
    hasil, _, _ = uji(df, m["request"]["strategi"], t, kal.muat())
    return digest(hasil) == m["results_sha256"]


def ke_teks(m: dict) -> str:
    q, w = m["request"], m["window"]
    L = [f"Riset {q['strategi'].upper()} · tahap {q['tahap']} · bukan izin demo atau live",
         f"Kode {m['code']['git_commit']} · data {m['input']['sha256']} ({m['input']['source_tz']})",
         f"Bar {w['first_bar_utc']} – {w['last_bar_utc']}, trade sejak {w['trade_mulai']}"]
    for skenario, r in m["results"].items():
        s = r["summary"]
        L.append(f"\n== {skenario}{' (penentu)' if skenario == PENENTU else ' (keterangan)'} ==")
        if s["trades"]:
            L.append(f"  {s['trades']} trade, PF {s['profit_factor']}, E {s['expectancy_r']}R, "
                     f"max DD {s['max_drawdown_pct']}%, win rate {s['win_rate_pct']}%")
        else:
            L.append("  tidak ada trade")
        for judul, k in (("hari", "hari"), ("setup dilewati", "setup_dilewati"), ("alasan exit", "alasan_exit")):
            L.append(f"  {judul}: " + (", ".join(f"{a} {b}" for a, b in r[k].items()) or "-"))
        L.append(f"  tutup_terlambat: {r['tutup_terlambat']}")
        for k in ("per_tahun", "per_arah", "per_rezim_lelang"):
            for a, x in r[k].items():
                L.append(f"    {a}: {x['trades']} trade, PF {x['profit_factor']}, E {x['expectancy_r']}R")
    v = m["results"][PENENTU]["kriteria"]
    L.append(f"\nVerdict {PENENTU}: " + ("LOLOS" if v["lolos"] else "GAGAL: " + "; ".join(v["alasan"])))
    L.append(f"Digest hasil: {m['results_sha256']}")
    return "\n".join(L)


def main(argv=None) -> int:
    amankan()
    ap = argparse.ArgumentParser(prog="python -m xauusd.riset_h1.jalankan", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--verify", type=Path, help="manifest lama: hitung ulang dan bandingkan digest")
    ap.add_argument("--strategi", choices=list(STRATEGI))
    ap.add_argument("--tahap", choices=list(TAHAP))
    ap.add_argument("--source-tz")
    ap.add_argument("--izin", help="tautan komentar izin owner untuk run ini")
    ap.add_argument("--sha-kode")
    ap.add_argument("--sha-data")
    ap.add_argument("--sebelumnya", action="append", default=[],
                    help="manifest run sebelumnya yang disyaratkan §4.2; boleh diulang")
    a = ap.parse_args(argv)
    try:
        if not a.data.is_file():
            raise Ditolak(f"berkas tidak ditemukan: {a.data}")
        if a.verify:
            cocok = verify(a.verify, a.data)
            print("REPRODUKSI: COCOK" if cocok else "REPRODUKSI: TIDAK COCOK. Berhenti dan lapor.")
            return 0 if cocok else 1
        wajib = ("strategi", "tahap", "source_tz", "izin", "sha_kode", "sha_data")
        kurang = [f"--{k.replace('_', '-')}" for k in wajib if not getattr(a, k)]
        if kurang:
            ap.error(f"wajib diisi: {', '.join(kurang)}")
        m, folder = jalankan(a.data, a.source_tz, a.strategi, a.tahap, izin=a.izin, sha_kode=a.sha_kode,
                             sha_data=a.sha_data, sebelumnya=a.sebelumnya)
    except (Ditolak, kal.KalenderTidakSah) as exc:
        print(f"DITOLAK: {exc}", file=sys.stderr)
        return 1
    teks = ke_teks(m)
    (folder / "ringkasan.txt").write_text(teks + "\n", encoding="utf-8")
    print(teks)
    print(f"\nManifest: {folder / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
