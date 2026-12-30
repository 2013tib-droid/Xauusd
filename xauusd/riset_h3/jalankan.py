"""Pelaksana satu run H3-A atau H3-B pada satu tahap, sesuai rencana yang dikunci di `ace315d`.

    python -m xauusd.riset_h3.jalankan --strategi h3-a --tahap penemuan --data <csv> --source-tz <zona> \\
        --dfii10 <csv> --sha-dfii10 <64 hex> --izin <tautan izin owner> --sha-kode <40 hex> --sha-data <64 hex>
    python -m xauusd.riset_h3.jalankan --verify <manifest.json> --data <csv> --dfii10 <csv>

Setiap run butuh izin tertulis owner yang menyebut SHA dokumen, kode dan kedua data. Pelaksana ini tidak
memberi izin itu; ia hanya menolak bila SHA-nya tidak cocok. Tidak ada opsi untuk mengubah parameter,
biaya, risiko atau akun, dan tidak ada opsi untuk melewati penolakan.

Urutannya: DFII10 dan ketersediaannya diperiksa dulu, baru berkas harga dibuka. Satu run mencakup kedua
skenario biaya dan pembanding "selalu BUY". Angka hasil baru ditampilkan sesudah manifest lengkap tersimpan.

Yang TIDAK bisa diperiksa di sini dan tetap tugas pemberi izin: apakah H2 (#232) sudah memakai data tahap
itu, dan apakah ulangan karena bug masih punya jatah. Pencatatan resminya tabel §9 rencana.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pandas as pd

from .. import metrics
from ..diagnostik import COST_SCENARIOS, _clean, digest, scenario_config, sha256_file
from ..engine import Backtest, Config
from ..konsol import amankan
from ..riset_h1 import jalankan as j1
from ..riset_h1 import kalender as kal_h1
from ..riset_h1.tahap import TAHAP, Ditolak, Tahap, periksa_bar
from ..riset_h1.waktu import LONDON, jam
from . import dfii10, kalender as kal, penilai
from .strategi import H3

SCHEMA = "xauusd-riset-h3/1"
SELESAI = "SELESAI"
RENCANA = {"dokumen": "reports/riset_h3_yield_20261229/RENCANA_RISET_H3.md",
           "dikunci_di": "ace315d68fc5ddcc2e7b0bc88b16a468dc6e8784",
           "sha256": "42c9c86bdf744ad08df3d7c6ef65c81306b74cd5ddbcd7e92123f969675bac97"}
# §3.1 butir 1: berkas harga penemuan harus sama persis dengan yang dipakai H1.
SHA_HARGA_PENEMUAN = "81d3ece636afeff2a0a1a1b7184636b68dca0d21facedda90eb185f6062775ef"
SPREAD = {"penemuan": 0.25, "validasi": 0.55, "holdout": 0.55}
SWAP = 74.84  # USD per lot per malam, debit di kedua arah
SWAP_KALI = {"base": 1.0, "biaya_stress": 1.5}
# Tetap di repo ini dari folder mana pun perintah dijalankan, supaya jatah run tidak bisa dilewati.
HASIL = Path(__file__).resolve().parents[2] / "data" / "diagnostics" / "riset_h3"


def konfigurasi(tahap: str, skenario: str) -> Config:
    """Rencana §2.3 dan §2.5. Sisanya bawaan engine: partial dan BE di 1R, 2R/hari, 4R/minggu, DD 10%,
    batas gap 0,3 x ATR, rollover 21.00 UTC, Rabu tiga malam."""
    dasar = Config(initial_equity=10_000.0, risk_pct=0.5, spread=SPREAD[tahap])
    return replace(scenario_config(dasar, COST_SCENARIOS[skenario]),
                   financing_per_lot_night=round(SWAP * SWAP_KALI[skenario], 2))


def _terkena_berita(t: pd.DataFrame, kalender: kal_h1.Kalender) -> int:
    """Posisi `tutup_terlambat` yang masih terbuka di jendela §7 sesudah 12.00 London (D4)."""
    n = 0
    for x in t[t["tutup_terlambat"]].itertuples():
        mulai = jam(x.entry_time.tz_convert(LONDON).date(), kal.JAM_TUTUP, LONDON)
        n += any(a <= x.exit_time and b >= mulai for a, b in (e.jendela() for e in kalender.acara))
    return n


def _satu(df, strat: H3, cfg: Config, kalender) -> tuple[dict, pd.DataFrame]:
    bt = Backtest(df, strat, cfg).run()
    t = bt.trades_frame()
    dilewati = {"bar_entry_0900_hilang": j1._bar_entry_hilang(bt), "gap": bt.skipped_gap,
                "sl_sudah_terlewati_atau_rr": bt.skipped_rr, "lot_minimum": bt.skipped_undersized}
    # Sinyal yang tidak sampai ke titik entry; engine tidak menghitungnya sendiri.
    dilewati["batas_rugi_posisi_terbuka_atau_data_habis"] = (
        int((bt.signals["side"] != 0).sum()) - len(t) - sum(dilewati.values()))
    return {
        "summary": metrics.summarise(t, bt.equity_curve, cfg.initial_equity, cfg.timeframe_minutes),
        "hari": {k: int(v) for k, v in strat.status.value_counts().sort_index().items()},
        "setup_dilewati": dilewati,
        "partial_tertahan_lot_minimum": bt.partial_blocked,
        "tutup_terlambat": int(t["tutup_terlambat"].sum()) if len(t) else 0,
        "tutup_terlambat_terkena_berita": _terkena_berita(t, kalender) if len(t) else 0,
        "swap_usd": float(t["financing"].sum()) if len(t) else 0.0,
        "alasan_exit": {k: int(v) for k, v in t["exit_reason"].value_counts().sort_index().items()},
        "per_tahun": j1._segmen(t, lambda x: x["entry_time"].dt.year),
        "per_arah": j1._segmen(t, lambda x: x["side"].map({1: "BUY", -1: "SELL"})),
    }, t


def uji(df: pd.DataFrame, strategi: str, tahap: Tahap, kalender: kal_h1.Kalender,
        angka: list[dfii10.Angka]) -> tuple[dict, dict, dict]:
    """(hasil, angka mentah skenario penentu, tabel untuk review). Murni: tidak membaca atau menulis berkas."""
    periksa_bar(df.index, tahap)
    kalender.periksa_cakupan(tahap.mulai.date(), tahap.akhir.date())
    arah = dfii10.arah_harian(angka, dfii10.VARIAN[strategi])
    skenario, tabel, kriteria = {}, {}, {}
    for nama in COST_SCENARIOS:
        cfg = konfigurasi(tahap.nama, nama)
        strat = H3(strategi, arah, kalender, tahap.trade_mulai)
        isi, t = _satu(df, strat, cfg, kalender)
        banding, tb = _satu(df, H3(strategi, arah, kalender, tahap.trade_mulai, selalu_buy=True), cfg, kalender)
        kriteria[nama] = penilai.nilai(t, isi["summary"], tahap.nama)
        skenario[nama] = {"config": {k: v for k, v in asdict(cfg).items() if k != "news_blackout"},
                          **isi, "kriteria": kriteria[nama], "pembanding_selalu_buy": banding}
        tabel[f"trade_{nama}"], tabel[f"pembanding_{nama}"] = t, tb
        tabel["hari"] = strat.status.rename("status").rename_axis("tanggal").reset_index()
    s = skenario[penilai.PENENTU]
    e = s["summary"].get("expectancy_r")
    eb = s["pembanding_selalu_buy"]["summary"].get("expectancy_r")
    hasil = {"skenario": skenario, "putusan": penilai.putusan(tahap.nama, kriteria, e, eb)}
    mentah = {k: repr(float(s["summary"][k])) for k in
              ("expectancy_r", "max_drawdown_pct", "profit_factor") if k in s["summary"]}
    return hasil, mentah, tabel


def baca_manifest(path: Path) -> dict:
    """Manifest run yang selesai dan isinya belum berubah sejak ditulis."""
    m = json.loads(path.read_text(encoding="utf-8"))
    if m.get("schema") != SCHEMA or m.get("status") != SELESAI:
        raise Ditolak(f"{path}: bukan manifest riset H3 yang selesai")
    ringkasan = m["results"]["skenario"][penilai.PENENTU]["summary"]
    if digest(m["results"]) != m["results_sha256"] or any(
            _clean(float(v)) != ringkasan[k] for k, v in m["angka_mentah"].items()):
        raise Ditolak(f"{path}: isi tidak cocok dengan digest-nya")
    return m


def _sidik(m: dict) -> dict:
    return {"SHA kode": m["code"]["git_commit"], "data harga": m["input"]["sha256"],
            "data DFII10": [x["sha256"] for x in m["dfii10"]["berkas"]]}


def _sebelumnya(paths, tahap: str, sekarang: dict) -> tuple[dict, list]:
    hasil, catatan = {}, []
    for p in paths or []:
        m = baca_manifest(Path(p))
        kunci = (m["request"]["strategi"], m["request"]["tahap"])
        if kunci in hasil:
            raise Ditolak(f"ada dua manifest untuk {kunci[0]} di {kunci[1]}")
        hasil[kunci] = {"putusan": m["results"]["putusan"], "angka_mentah": m["angka_mentah"]}
        catatan.append({"strategi": kunci[0], "tahap": kunci[1], "results_sha256": m["results_sha256"], **_sidik(m)})
    # Run di tahap yang sama, dan kedua run penemuan, harus dari kode dan data yang sama.
    penemuan = [c for c in catatan if c["tahap"] == "penemuan"]
    for apa in ("SHA kode", "data harga", "data DFII10"):
        acuan = [c[apa] for c in penemuan] + ([sekarang[apa]] if tahap == "penemuan" else [])
        if any(x != acuan[0] for x in acuan):
            raise Ditolak(f"run penemuan H3-A dan H3-B memakai {apa} yang berbeda")
    return hasil, catatan


def _muat_dfii10(paths, sha, tahap: Tahap) -> tuple[list, dict]:
    berkas = dfii10.periksa_sha(paths, sha)
    federal = kal.muat_federal()
    angka = dfii10.muat(paths, tahap, federal)
    k = dfii10.ketersediaan(angka, federal)
    dfii10.periksa_ketersediaan(k)
    return angka, {"berkas": berkas, "ketersediaan": k, "libur_federal_sha256": sha256_file(kal.LIBUR_FEDERAL)}


def jalankan(data: Path, source_tz: str, strategi: str, tahap: str, *, dfii, sha_dfii, izin: str, sha_kode: str,
             sha_data: str, sebelumnya=()) -> tuple[dict, Path]:
    if not re.fullmatch(r"https://github\.com/2013tib-droid/Xauusd/\S+#\S+", izin or ""):
        raise Ditolak("--izin harus tautan ke komentar izin owner di repo ini")
    if tahap == "penemuan" and sha_data != SHA_HARGA_PENEMUAN:
        raise Ditolak("penemuan wajib memakai berkas harga yang sama dengan H1 (rencana §3.1)")
    kode = j1._periksa_kode(sha_kode)
    t = TAHAP[tahap]
    kalender = kal.muat()
    kalender.periksa_cakupan(t.mulai.date(), t.akhir.date())
    lama, catatan = _sebelumnya(sebelumnya, tahap, {"SHA kode": sha_kode, "data harga": sha_data,
                                                    "data DFII10": list(sha_dfii)})
    penilai.periksa_urutan(strategi, tahap, lama)
    folder = HASIL / f"{strategi}_{tahap}"
    # Jejak menyimpan satu sidik data; DFII10 ikut di dalamnya supaya ulangan tidak bisa menggantinya.
    jejak = _jejak(folder, sha_kode, sha_data, list(sha_dfii))

    angka, catatan_dfii = _muat_dfii10(dfii, sha_dfii, t)  # sebelum berkas harga dibuka (§2.2 butir 5)
    j1._periksa_data(data, sha_data)
    manifest = {
        "schema": SCHEMA, "status": "MULAI", "izin": izin, "rencana": RENCANA, "code": kode,
        "percobaan_ke_di_data_ini": penilai.PERCOBAAN_KE.get((strategi, tahap), 1),
        "mulai_utc": str(pd.Timestamp.now(tz="UTC").floor("s")),
        "input": {"path_name": data.name, "sha256": sha_data, "source_tz": source_tz},
        "dfii10": catatan_dfii,
        "kalender": {"sha256": sha256_file(kal_h1.KALENDER_RESMI),
                     "rekap": kal.rekap(kalender, t.trade_mulai.date(), t.akhir.date())},
        "sebelumnya": catatan,
        "window": {"mulai": str(t.mulai), "akhir_eksklusif": str(t.akhir), "trade_mulai": str(t.trade_mulai)},
        "request": {"strategi": strategi, "tahap": tahap},
    }
    # Ditulis sebelum isi harga dibaca: run yang berhenti saat memuat harga pun tercatat dan memakai jatah (§4.2).
    folder.mkdir(parents=True, exist_ok=True)
    j1._tulis(folder / jejak, manifest)

    df, stats, cek = j1._muat(data, source_tz, t, pd.Timestamp.now(tz="UTC").floor("D"))
    manifest["input"]["load_stats"] = stats
    manifest["cekdata"] = cek
    manifest["window"] |= {"first_bar_utc": str(df.index[0]), "last_bar_utc": str(df.index[-1]), "bars": len(df)}
    j1._tulis(folder / jejak, manifest)

    hasil, mentah, tabel = uji(df, strategi, t, kalender, angka)
    for nama, isi in tabel.items():
        isi.drop(columns=["fills"], errors="ignore").to_csv(folder / f"{nama}.csv", index=False)
    manifest |= {"results": _clean(hasil), "results_sha256": digest(hasil), "angka_mentah": mentah,
                 "status": SELESAI, "selesai_utc": str(pd.Timestamp.now(tz="UTC").floor("s"))}
    j1._tulis(folder / "manifest.json", manifest)
    return manifest, folder


def _jejak(folder: Path, sha_kode: str, sha_data: str, sha_dfii: list[str]) -> str:
    """Seperti H1: run yang berhenti sebelum ada angka boleh diulang satu kali dengan SHA yang sama."""
    nama = j1._jejak(folder, sha_kode, sha_data)
    if nama != "mulai.json":
        lama = json.loads((folder / "mulai.json").read_text(encoding="utf-8"))
        if [x["sha256"] for x in lama["dfii10"]["berkas"]] != sha_dfii:
            raise Ditolak(f"{folder}: ulangan run yang berhenti harus memakai DFII10 yang sama")
    return nama


def verify(path: Path, data: Path, dfii) -> bool:
    """Hitung ulang dengan SHA kode dan data yang sama; hanya menjawab cocok atau tidak."""
    m = baca_manifest(path)
    j1._periksa_kode(m["code"]["git_commit"])
    t = TAHAP[m["request"]["tahap"]]
    angka, _ = _muat_dfii10(dfii, [x["sha256"] for x in m["dfii10"]["berkas"]], t)
    j1._periksa_data(data, m["input"]["sha256"])
    df, _, _ = j1._muat(data, m["input"]["source_tz"], t, pd.Timestamp(m["cekdata"]["now_utc"], tz="UTC"))
    hasil, _, _ = uji(df, m["request"]["strategi"], t, kal.muat(), angka)
    return digest(hasil) == m["results_sha256"]


def ke_teks(m: dict) -> str:
    q, w = m["request"], m["window"]
    L = [f"Riset {q['strategi'].upper()} · tahap {q['tahap']} · percobaan ke-{m['percobaan_ke_di_data_ini']} "
         "di data ini · bukan izin demo atau live",
         f"Kode {m['code']['git_commit']} · harga {m['input']['sha256']} ({m['input']['source_tz']})",
         f"DFII10 {', '.join(x['sha256'] for x in m['dfii10']['berkas'])}",
         f"Bar {w['first_bar_utc']} – {w['last_bar_utc']}, trade sejak {w['trade_mulai']}",
         dfii10.ke_teks(m["dfii10"]["ketersediaan"])]

    def baris(s):
        if not s["trades"]:
            return "tidak ada trade"
        return (f"{s['trades']} trade, PF {s['profit_factor']}, E {s['expectancy_r']}R, "
                f"max DD {s['max_drawdown_pct']}%, win rate {s['win_rate_pct']}%")

    for nama, r in m["results"]["skenario"].items():
        k = r["kriteria"]
        L += [f"\n== {nama} ==", f"  {baris(r['summary'])}, t {k['t']}",
              f"  selalu BUY (pembanding, tidak bisa dipilih): {baris(r['pembanding_selalu_buy']['summary'])}"]
        for judul in ("hari", "setup_dilewati", "alasan_exit"):
            L.append(f"  {judul}: " + (", ".join(f"{a} {b}" for a, b in r[judul].items()) or "-"))
        L.append(f"  tutup_terlambat: {r['tutup_terlambat']}, terkena berita: {r['tutup_terlambat_terkena_berita']}, "
                 f"swap ${r['swap_usd']}")
        for a, x in [*r["per_tahun"].items(), *r["per_arah"].items()]:
            L.append(f"    {a}: {x['trades']} trade, PF {x['profit_factor']}, E {x['expectancy_r']}R")
        L.append("  kriteria: " + ("lolos" if k["lolos"] else "gagal: " + "; ".join(k["alasan"])))
    L += [f"\nPutusan: {m['results']['putusan']}", f"Digest hasil: {m['results_sha256']}"]
    return "\n".join(L)


def main(argv=None) -> int:
    amankan()
    ap = argparse.ArgumentParser(prog="python -m xauusd.riset_h3.jalankan", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--dfii10", required=True, action="append", type=Path)
    ap.add_argument("--sha-dfii10", action="append", default=[])
    ap.add_argument("--verify", type=Path, help="manifest lama: hitung ulang dan bandingkan digest")
    ap.add_argument("--strategi", choices=list(dfii10.VARIAN))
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
            cocok = verify(a.verify, a.data, a.dfii10)
            print("REPRODUKSI: COCOK" if cocok else "REPRODUKSI: TIDAK COCOK. Berhenti dan lapor.")
            return 0 if cocok else 1
        wajib = ("strategi", "tahap", "source_tz", "izin", "sha_kode", "sha_data", "sha_dfii10")
        kurang = [f"--{k.replace('_', '-')}" for k in wajib if not getattr(a, k)]
        if kurang:
            ap.error(f"wajib diisi: {', '.join(kurang)}")
        m, folder = jalankan(a.data, a.source_tz, a.strategi, a.tahap, dfii=a.dfii10, sha_dfii=a.sha_dfii10,
                             izin=a.izin, sha_kode=a.sha_kode, sha_data=a.sha_data, sebelumnya=a.sebelumnya)
    except (Ditolak, kal_h1.KalenderTidakSah) as exc:
        print(f"DITOLAK: {exc}", file=sys.stderr)
        return 1
    teks = ke_teks(m)
    (folder / "ringkasan.txt").write_text(teks + "\n", encoding="utf-8")
    print(teks)
    print(f"\nManifest: {folder / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
