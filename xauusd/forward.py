"""Evaluator gerbang forward test dan live 0,25% — TRADING_PLAN §8 tahap 2 dan 3 (tahap 11 roadmap).

Membaca jurnal manual (`journal/template.csv`, §9), menghitung metrik dengan urutan §9,
memeriksa pelanggaran aturan yang bisa dideteksi dari jurnal (§2, §3.4, §4, §5), lalu
membandingkan hasil dengan acuan backtest tahap 1 dari `python -m xauusd.run --summary-json`.

    python -m xauusd.forward --jurnal journal/forward.csv --strategi trend --tahap demo \
        --acuan hasil/backtest.json --equity 1000 --out hasil/forward

Kode keluar: 0 LOLOS, 4 BELUM CUKUP DATA, 5 GAGAL (turun satu tahap), 2 input tidak sah.

Batas yang disengaja:
* Alat ini tidak terhubung ke broker dan tidak menaruh order. Ia hanya membaca jurnal.
* "Tidak menyimpang > 30% dari backtest" tidak didefinisikan lebih rinci di §8. Tafsiran di
  sini KONSERVATIF dan menunggu konfirmasi owner: expectancy R, win rate DAN profit factor
  masing-masing harus berada dalam ±30% dari nilai backtest.
* Kepatuhan efektif = baris bertanda Y yang juga tidak punya pelanggaran terdeteksi. Baris Y
  yang ternyata melanggar dihitung tidak patuh.
* Verdict LOLOS bukan perintah naik tahap. Keputusan tetap di owner.
"""

from __future__ import annotations

import argparse
import calendar
import csv
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
import json
import math
from pathlib import Path
import sys

from .engine import CONTRACT_SIZE

STATUS = "IMPLEMENTED — AWAITING VALIDATION"
COLUMNS = ("tanggal", "waktu_wib", "sesi", "strategi", "arah", "bias_h4", "bias_h1", "entry", "sl", "tp",
           "lot", "risiko_usd", "hasil_r", "checklist_lolos", "alasan_exit", "screenshot", "catatan_emosi")
SESI = {  # §2, jam WIB [mulai, selesai)
    "asia": (time(7, 0), time(12, 0)),
    "london": (time(14, 0), time(18, 0)),
    "ny": (time(19, 30), time(23, 0)),
}
STRATEGI = ("breakout", "trend", "smc")
BIAS = ("bullish", "bearish", "netral")
MIN_RR = 1.5                # §5
MIN_KEPATUHAN = 90.0        # §8 tahap 2, §9
MAX_DEVIASI = 0.30          # §8 tahap 2
MIN_TRADE = 30              # §8 tahap 2 dan 3
RISIKO = {"demo": 1.0, "live025": 0.25}  # persen per trade
RISIKO_DRAWDOWN = 0.5       # §3.4: drawdown -10% dari puncak -> 0,5%
TAHAP = {
    "demo": dict(nama="Tahap 2 — forward test demo", minimal_bulan=1,
                 lolos="boleh maju ke tahap 3 (live risiko 0,25%) — keputusan tetap di owner",
                 gagal="turun satu tahap: kembali ke backtest (§8)"),
    "live025": dict(nama="Tahap 3 — live risiko 0,25%", minimal_bulan=0,
                    lolos="boleh naik ke risiko penuh 1% — keputusan tetap di owner",
                    gagal="turun satu tahap: kembali ke demo (§8)"),
}


class JurnalError(ValueError):
    pass


@dataclass
class Trade:
    baris: int
    waktu: datetime
    sesi: str
    strategi: str
    arah: int
    bias_h4: str
    bias_h1: str
    entry: float
    sl: float
    tp: float
    lot: float
    risiko_usd: float
    hasil_r: float
    checklist: bool
    pelanggaran: list = field(default_factory=list)
    catatan_data: list = field(default_factory=list)


def _angka(v, nama, baris):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise JurnalError(f"baris {baris}: {nama} = {v!r} bukan angka") from None
    if not math.isfinite(x):
        raise JurnalError(f"baris {baris}: {nama} = {v!r} bukan angka berhingga")
    return x


def _pilihan(v, nama, pilihan, baris):
    v = (v or "").strip().lower()
    if v not in pilihan:
        raise JurnalError(f"baris {baris}: {nama} = {v!r}; yang sah {pilihan}")
    return v


def baca_jurnal(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        hilang = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if hilang:
            raise JurnalError(f"kolom jurnal hilang: {hilang}")
        out = []
        for baris, row in enumerate(reader, start=2):
            if not any((v or "").strip() for v in row.values()):
                continue
            try:
                waktu = datetime.combine(date.fromisoformat(row["tanggal"].strip()),
                                         time.fromisoformat(row["waktu_wib"].strip()))
            except ValueError:
                raise JurnalError(f"baris {baris}: tanggal/waktu_wib tidak sah") from None
            arah = _pilihan(row["arah"], "arah", ("buy", "sell"), baris)
            t = Trade(
                baris=baris, waktu=waktu, sesi=_pilihan(row["sesi"], "sesi", tuple(SESI), baris),
                strategi=_pilihan(row["strategi"], "strategi", STRATEGI, baris), arah=1 if arah == "buy" else -1,
                bias_h4=_pilihan(row["bias_h4"], "bias_h4", BIAS, baris),
                bias_h1=_pilihan(row["bias_h1"], "bias_h1", BIAS, baris),
                entry=_angka(row["entry"], "entry", baris), sl=_angka(row["sl"], "sl", baris),
                tp=_angka(row["tp"], "tp", baris), lot=_angka(row["lot"], "lot", baris),
                risiko_usd=_angka(row["risiko_usd"], "risiko_usd", baris),
                hasil_r=_angka(row["hasil_r"], "hasil_r", baris),
                checklist=_pilihan(row["checklist_lolos"], "checklist_lolos", ("y", "n"), baris) == "y",
            )
            if t.lot <= 0 or t.risiko_usd <= 0 or t.entry <= 0:
                raise JurnalError(f"baris {baris}: entry, lot dan risiko_usd harus > 0")
            out.append(t)
    if not out:
        raise JurnalError("jurnal kosong")
    if any(b.waktu < a.waktu for a, b in zip(out, out[1:])):
        raise JurnalError("jurnal harus urut menurut tanggal dan waktu entry")
    return out


def _sesi_dari_jam(jam):
    return next((nama for nama, (a, b) in SESI.items() if a <= jam < b), None)


def audit(trades, *, tahap, equity_awal=None):
    """Tandai pelanggaran yang bisa dideteksi dari jurnal. Mengubah trades di tempat."""
    batas_pct = RISIKO[tahap]
    equity = puncak = equity_awal
    hari_r, minggu_r, sesi_hari = {}, {}, {}
    kalah_beruntun, kalah_terakhir = 0, None
    for t in trades:
        p = t.pelanggaran
        # §3.4 dan §3.1: SL wajib, di sisi yang benar; §5 RR minimum.
        jarak_sl = t.arah * (t.entry - t.sl)
        jarak_tp = t.arah * (t.tp - t.entry)
        if jarak_sl <= 0:
            p.append("§3.4 SL tidak ada atau di sisi yang salah")
        elif jarak_tp / jarak_sl < MIN_RR - 1e-9:
            p.append(f"§5 RR {jarak_tp / jarak_sl:.2f} < {MIN_RR}")
        if jarak_sl > 0:
            hitung = jarak_sl * t.lot * CONTRACT_SIZE
            if abs(hitung - t.risiko_usd) > 0.05 * t.risiko_usd + 0.01:
                t.catatan_data.append(f"risiko_usd {t.risiko_usd:.2f} ≠ |entry−SL|×lot×{CONTRACT_SIZE:g} "
                                      f"= {hitung:.2f}")
        # §4: bias berlawanan -> hanya smc.
        if t.bias_h4 != t.bias_h1 and t.strategi != "smc":
            p.append("§4 bias H4/H1 tidak searah, hanya smc yang boleh")
        # §2: jam dan sesi.
        jam, hari = t.waktu.time(), t.waktu.weekday()
        sesi_jam = _sesi_dari_jam(jam)
        if sesi_jam is None:
            p.append(f"§2 {jam:%H:%M} WIB di luar jam sesi (zona terlarang)")
        elif sesi_jam != t.sesi:
            p.append(f"§2 jam {jam:%H:%M} adalah sesi {sesi_jam}, jurnal menulis {t.sesi}")
        if (sesi_jam or t.sesi) == "asia" and t.strategi != "smc":
            p.append("§2 sesi Asia: breakout dan trend dilarang")
        if hari == 4 and jam >= time(21, 0):
            p.append("§2 Jumat setelah 21:00 WIB")
        if hari == 0 and jam < time(12, 0):
            p.append("§2 Senin sebelum 12:00 WIB")
        if hari >= 5:
            p.append("§2 akhir pekan")
        d = t.waktu.date()
        sesi_hari.setdefault(d, set()).add(t.sesi)
        if len(sesi_hari[d]) > 2:
            p.append("§2 lebih dari 2 sesi dalam sehari")
        # §3.4 batas kerugian: trade baru sesudah batas tercapai adalah pelanggaran.
        if hari_r.get(d, 0.0) <= -2 + 1e-9:
            p.append("§3.4 entry sesudah −2R hari itu")
        minggu = tuple(d.isocalendar()[:2])
        if minggu_r.get(minggu, 0.0) <= -4 + 1e-9:
            p.append("§3.4 entry sesudah −4R minggu itu")
        if kalah_beruntun >= 2 and t.waktu < kalah_terakhir + timedelta(hours=1):
            p.append("§3.4 entry < 1 jam sesudah entry loss beruntun kedua")
        # §3.4 / §8 ukuran risiko terhadap equity berjalan.
        if equity is not None:
            batas = RISIKO_DRAWDOWN if (puncak and equity <= 0.9 * puncak) else batas_pct
            batas = min(batas, batas_pct)
            if t.risiko_usd > equity * batas / 100 + 1e-9:
                p.append(f"§3 risiko {t.risiko_usd:.2f} USD > {batas:g}% equity ({equity * batas / 100:.2f})")
            equity += t.hasil_r * t.risiko_usd
            puncak = max(puncak, equity)
        hari_r[d] = hari_r.get(d, 0.0) + t.hasil_r
        minggu_r[minggu] = minggu_r.get(minggu, 0.0) + t.hasil_r
        if t.hasil_r < 0:
            kalah_beruntun += 1
            kalah_terakhir = t.waktu
        else:
            kalah_beruntun = 0
    return trades


def metrik(trades):
    """Urutan §9: kepatuhan, expectancy R, profit factor, baru P/L."""
    n = len(trades)
    r = [t.hasil_r for t in trades]
    menang = sum(x for x in r if x > 0)
    kalah = -sum(x for x in r if x < 0)
    patuh_jurnal = sum(t.checklist for t in trades)
    patuh_efektif = sum(t.checklist and not t.pelanggaran for t in trades)
    return dict(
        trade=n,
        kepatuhan_jurnal_pct=100 * patuh_jurnal / n if n else 0.0,
        kepatuhan_efektif_pct=100 * patuh_efektif / n if n else 0.0,
        expectancy_r=sum(r) / n if n else 0.0,
        profit_factor=(menang / kalah if kalah else (math.inf if menang else 0.0)),
        win_rate_pct=100 * sum(x > 0 for x in r) / n if n else 0.0,
        total_r=sum(r),
        pnl_usd=sum(t.hasil_r * t.risiko_usd for t in trades),
        mulai=trades[0].waktu.date().isoformat() if n else None,
        selesai=trades[-1].waktu.date().isoformat() if n else None,
        baris_melanggar=sum(bool(t.pelanggaran) for t in trades),
    )


def tambah_bulan(d, n):
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def baca_acuan(path, strategi):
    with open(path, encoding="utf-8") as f:
        a = json.load(f)
    if a.get("format") != "xauusd.run/summary/v1":
        raise JurnalError("acuan bukan keluaran python -m xauusd.run --summary-json")
    if a["data"].get("synthetic"):
        raise JurnalError("acuan backtest memakai DATA SINTETIS; tidak sah sebagai acuan §8")
    if strategi not in a.get("strategi", {}):
        raise JurnalError(f"acuan tidak memuat strategi {strategi!r}")
    return a


def deviasi(nilai, acuan):
    if acuan is None or not math.isfinite(acuan) or acuan == 0 or not math.isfinite(nilai):
        return None
    return abs(nilai - acuan) / abs(acuan)


def evaluasi(trades, *, strategi, tahap, acuan, equity_awal=None):
    if tahap not in TAHAP:
        raise JurnalError(f"tahap harus salah satu dari {tuple(TAHAP)}")
    if tahap == "live025" and equity_awal is None:
        raise JurnalError("tahap live025 wajib --equity untuk memeriksa batas risiko 0,25%")
    audit(trades, tahap=tahap, equity_awal=equity_awal)
    milik = [t for t in trades if t.strategi == strategi]
    m = metrik(milik)
    m_akun = metrik(trades)
    info = TAHAP[tahap]
    gagal, kurang, catatan = [], [], []
    ref = acuan["strategi"][strategi]
    if not ref.get("tahap1_lolos"):
        gagal.append("acuan backtest strategi ini belum lolos tahap 1 §8: " + "; ".join(ref.get("tahap1_alasan", [])))
    if acuan["data"].get("jendela") != "DEVELOPMENT":
        catatan.append(f"acuan backtest menyentuh jendela {acuan['data'].get('jendela')} Phase 04")
    if m["trade"] < MIN_TRADE:
        kurang.append(f"baru {m['trade']} trade {strategi}; minimum {MIN_TRADE}")
    if m["trade"] and info["minimal_bulan"]:
        mulai, selesai = date.fromisoformat(m["mulai"]), date.fromisoformat(m["selesai"])
        if selesai < tambah_bulan(mulai, info["minimal_bulan"]):
            kurang.append(f"rentang {mulai} → {selesai} belum {info['minimal_bulan']} bulan")
    if m["trade"]:
        if m["kepatuhan_efektif_pct"] < MIN_KEPATUHAN:
            gagal.append(f"kepatuhan efektif {m['kepatuhan_efektif_pct']:.1f}% < {MIN_KEPATUHAN:g}%")
        s = ref["summary"]
        banding = {"expectancy_r": (m["expectancy_r"], s.get("expectancy_r")),
                   "win_rate_pct": (m["win_rate_pct"], s.get("win_rate_pct")),
                   "profit_factor": (m["profit_factor"], s.get("profit_factor"))}
        m["deviasi"] = {}
        for k, (nilai, acu) in banding.items():
            dv = deviasi(nilai, acu)
            m["deviasi"][k] = dv
            if dv is None:
                gagal.append(f"deviasi {k} tidak bisa dihitung (forward {nilai}, backtest {acu})")
            elif dv > MAX_DEVIASI:
                gagal.append(f"{k} menyimpang {dv * 100:.0f}% dari backtest (> {MAX_DEVIASI * 100:.0f}%)")
    if tahap == "live025":
        lebih = [t.baris for t in milik if any(v.startswith("§3 risiko") for v in t.pelanggaran)]
        if lebih:
            gagal.append(f"risiko melebihi 0,25% di baris {lebih}")
    acuan_gagal = not ref.get("tahap1_lolos")
    if acuan_gagal:
        verdict, langkah, kode = "GAGAL", "kembali ke tahap 1: backtest strategi ini belum lolos (§8)", 5
    elif gagal and m["trade"] >= MIN_TRADE:
        verdict, langkah, kode = "GAGAL", info["gagal"], 5
    elif kurang or gagal:
        verdict, kode = "BELUM CUKUP DATA", 4
        langkah = "lanjutkan tahap ini sampai syarat minimum terpenuhi"
        if gagal:
            langkah += "; yang sudah tidak memenuhi: " + "; ".join(gagal)
    else:
        verdict, langkah, kode = "LOLOS", info["lolos"], 0
    return dict(status=STATUS, tahap=info["nama"], strategi=strategi, verdict=verdict, langkah=langkah,
                kode_keluar=kode, gagal=gagal, kurang=kurang, catatan=catatan, metrik=m, metrik_akun=m_akun,
                tafsiran_deviasi="konservatif: expectancy R, win rate dan profit factor masing-masing ≤ ±30% "
                                 "(menunggu konfirmasi owner)",
                pelanggaran=[dict(baris=t.baris, waktu=t.waktu.isoformat(), strategi=t.strategi,
                                  checklist=("Y" if t.checklist else "N"), aturan=t.pelanggaran)
                             for t in trades if t.pelanggaran],
                catatan_data=[dict(baris=t.baris, catatan=t.catatan_data) for t in trades if t.catatan_data])


def _f(x, pct=False):
    if x is None:
        return "—"
    if isinstance(x, float) and math.isinf(x):
        return "∞"
    return f"{x:.1f}%" if pct else (f"{x:.2f}" if isinstance(x, float) else str(x))


def markdown(rep):
    m = rep["metrik"]
    L = [f"# {rep['tahap']} — strategi {rep['strategi']}", "",
         f"**Verdict: {rep['verdict']}.** {rep['langkah']}", "",
         f"Status alat: {rep['status']}. Tafsiran deviasi: {rep['tafsiran_deviasi']}.", "",
         "## Metrik (urutan §9)", "",
         "| Metrik | Nilai |", "|---|---|",
         f"| Trade | {m['trade']} ({m['mulai']} → {m['selesai']}) |",
         f"| Kepatuhan checklist (jurnal) | {_f(m['kepatuhan_jurnal_pct'], True)} |",
         f"| Kepatuhan efektif (Y tanpa pelanggaran terdeteksi) | {_f(m['kepatuhan_efektif_pct'], True)} |",
         f"| Expectancy | {_f(m['expectancy_r'])}R |",
         f"| Profit factor | {_f(m['profit_factor'])} |",
         f"| Win rate | {_f(m['win_rate_pct'], True)} |",
         f"| P/L | {_f(m['pnl_usd'])} USD |", ""]
    if m.get("deviasi"):
        L += ["Deviasi dari backtest: " + ", ".join(
            f"{k} {_f(v * 100 if v is not None else None, True)}" for k, v in m["deviasi"].items()), ""]
    for judul, isi in (("Gagal", rep["gagal"]), ("Belum cukup", rep["kurang"]), ("Catatan", rep["catatan"])):
        if isi:
            L += [f"## {judul}", ""] + [f"- {x}" for x in isi] + [""]
    if rep["pelanggaran"]:
        L += ["## Pelanggaran terdeteksi dari jurnal (seluruh akun)", "",
              "| Baris | Waktu WIB | Strategi | Checklist | Aturan |", "|---|---|---|---|---|"]
        L += [f"| {p['baris']} | {p['waktu']} | {p['strategi']} | {p['checklist']} | {'; '.join(p['aturan'])} |"
              for p in rep["pelanggaran"]]
        L.append("")
    if rep["catatan_data"]:
        L += ["## Catatan data", ""] + [f"- baris {c['baris']}: {'; '.join(c['catatan'])}"
                                        for c in rep["catatan_data"]] + [""]
    L.append("Alat ini hanya membaca jurnal. Tidak ada koneksi broker dan tidak ada order.")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m xauusd.forward", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jurnal", required=True)
    ap.add_argument("--strategi", required=True, choices=STRATEGI)
    ap.add_argument("--tahap", required=True, choices=tuple(TAHAP))
    ap.add_argument("--acuan", required=True, help="JSON dari python -m xauusd.run --summary-json")
    ap.add_argument("--equity", type=float, help="equity awal USD untuk audit ukuran risiko")
    ap.add_argument("--out", help="folder keluaran (forward.json, forward.md)")
    a = ap.parse_args(argv)
    try:
        rep = evaluasi(baca_jurnal(a.jurnal), strategi=a.strategi, tahap=a.tahap,
                       acuan=baca_acuan(a.acuan, a.strategi), equity_awal=a.equity)
    except (JurnalError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"Input tidak sah: {exc}", file=sys.stderr)
        return 2
    text = markdown(rep)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "forward.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False, default=str) + "\n",
                                          encoding="utf-8")
        (out / "forward.md").write_text(text, encoding="utf-8")
    print(text)
    return rep["kode_keluar"]


if __name__ == "__main__":
    raise SystemExit(main())
