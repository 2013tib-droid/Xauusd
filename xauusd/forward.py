"""Audit jurnal forward dan gerbang kualifikasi §8.

Acuan tanpa provenance independen ditolak. Selama gerbang historis 03C tertutup,
CLI mengembalikan 2 untuk acuan forward. analisis_sintetis menguji mekanika
audit dan perbandingan secara terpisah, dengan status operasional BLOCKED.
"""

from __future__ import annotations

import argparse
import calendar
import csv
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from fractions import Fraction
import json
import math
from pathlib import Path
import sys

from .engine import CONTRACT_SIZE
from .research.phase03c.protocol import Blocked, qualification_gate

COLUMNS = ("tanggal", "waktu_wib", "sesi", "strategi", "arah", "bias_h4", "bias_h1", "entry", "sl", "tp",
           "lot", "risiko_usd", "hasil_r", "checklist_lolos", "alasan_exit", "screenshot", "catatan_emosi")
FILL_COLUMNS = ("trade_id", "exit_time_wib", "exit_fill", "commission_usd", "financing_usd",
                "planned_execution_cost_usd", "planned_financing_usd")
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
    "demo": dict(nama="Tahap 2 — forward test demo", minimal_bulan=1),
    "live025": dict(nama="Tahap 3 — live risiko 0,25%", minimal_bulan=0),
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
    trade_id: str = ""
    exit_time: datetime | None = None
    exit_fill: float | None = None
    commission_usd: float = 0.0
    financing_usd: float = 0.0
    planned_execution_cost_usd: float = 0.0
    planned_financing_usd: float = 0.0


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
        headers = reader.fieldnames or []
        if len(set(headers)) != len(headers):
            raise JurnalError("nama kolom jurnal duplikat")
        has_fills = any(c in headers for c in FILL_COLUMNS)
        if has_fills and not all(c in headers for c in FILL_COLUMNS):
            raise JurnalError("kolom rekonsiliasi fill wajib lengkap")
        for baris, row in enumerate(reader, start=2):
            if None in row or any(v is None for v in row.values()):
                raise JurnalError(f"baris {baris}: jumlah kolom jurnal tidak cocok")
            if not any(v.strip() for v in row.values()):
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
            if waktu.utcoffset() is not None:
                raise JurnalError(f"baris {baris}: waktu_wib harus waktu lokal WIB tanpa offset")
            if has_fills:
                t.trade_id = row["trade_id"].strip()
                try:
                    t.exit_time = datetime.fromisoformat(row["exit_time_wib"].strip())
                except ValueError:
                    raise JurnalError(f"baris {baris}: exit_time_wib tidak sah") from None
                for name in FILL_COLUMNS[2:]:
                    setattr(t, name, _angka(row[name], name, baris))
                if (not t.trade_id or t.exit_time.utcoffset() is not None or t.exit_time <= waktu
                        or t.exit_fill <= 0 or min(t.commission_usd, t.planned_execution_cost_usd,
                                                   t.planned_financing_usd) < 0):
                    raise JurnalError(f"baris {baris}: identitas, waktu exit atau biaya fill tidak sah")
            out.append(t)
    if not out:
        raise JurnalError("jurnal kosong")
    _check_journal_order(out)
    return out


def _check_journal_order(trades):
    ids, entries = set(), set()
    previous = None
    for t in trades:
        # One position, so two rows at the same entry instant are invalid even with distinct IDs.
        if t.waktu in entries or (t.trade_id and t.trade_id in ids):
            raise JurnalError(f"baris {t.baris}: transaksi duplikat")
        if previous is not None:
            if t.waktu < previous.waktu:
                raise JurnalError("jurnal harus urut menurut tanggal dan waktu entry")
            if previous.exit_time is not None and t.waktu < previous.exit_time:
                raise JurnalError(f"baris {t.baris}: posisi tumpang-tindih")
        entries.add(t.waktu)
        ids.add(t.trade_id)
        previous = t


def _stop_terbatas(t):
    """SL ada di sisi merugikan entry. Tanpa itu risiko trade tidak terbatas (§3.4)."""
    return t.arah * (Fraction(str(t.entry)) - Fraction(str(t.sl))) > 0


def rr_nyata(t):
    """RR trade dari entry, SL dan TP di jurnal (§5). None bila SL tidak ada atau di sisi yang salah."""
    jarak_sl = t.arah * (t.entry - t.sl)
    return t.arah * (t.tp - t.entry) / jarak_sl if jarak_sl > 0 else None


def _reconcile(t):
    """Risiko stop dan P&L dari fill serta biaya USD, dengan aritmetika rasional.

    Tanpa stop yang membatasi, risiko dihitung tidak ada; R memakai risiko yang
    dilaporkan agar kerugian tetap masuk batas −2R/−4R dan loss beruntun, bukan 0R.
    """
    qty = Fraction(str(t.lot)) * CONTRACT_SIZE
    entry = Fraction(str(t.entry))
    risk = max(0, t.arah * (entry - Fraction(str(t.sl)))) * qty
    risk += Fraction(str(t.planned_execution_cost_usd)) + Fraction(str(t.planned_financing_usd))
    if t.exit_time is None:
        # Legacy journal can show reported statistics for diagnosis only.
        pnl = Fraction(str(t.hasil_r)) * Fraction(str(t.risiko_usd))
        return risk, pnl, Fraction(str(t.hasil_r))
    pnl = t.arah * (Fraction(str(t.exit_fill)) - entry) * qty
    pnl -= Fraction(str(t.commission_usd)) + Fraction(str(t.financing_usd))
    denominator = risk if _stop_terbatas(t) and risk > 0 else Fraction(str(t.risiko_usd))
    return risk, pnl, pnl / denominator


def _sesi_dari_jam(jam):
    return next((nama for nama, (a, b) in SESI.items() if a <= jam < b), None)


def _cek_spek_lot(spek_lot):
    """Validasi dict spek lot broker {min_lot, lot_step, max_lot}; kembalikan Fraction-nya."""
    try:
        mn, st, mx = (Fraction(str(spek_lot[k])) for k in ("min_lot", "lot_step", "max_lot"))
    except (KeyError, TypeError, ValueError) as exc:
        raise JurnalError(f"spek lot tidak lengkap atau bukan angka: {exc}") from None
    if not (0 < st <= mn <= mx) or (mn / st).denominator != 1:
        raise JurnalError("spek lot tidak sah: butuh 0 < lot_step <= min_lot <= max_lot, min_lot kelipatan step")
    return mn, st, mx


def audit(trades, *, tahap, equity_awal=None, spek_lot=None):
    """Tandai pelanggaran yang bisa dideteksi dari jurnal. Mengubah trades di tempat.

    `spek_lot` (opsional) = {min_lot, lot_step, max_lot} dari profil broker. Lot jurnal di
    bawah minimum, di atas maksimum, atau bukan kelipatan step tidak mungkin dieksekusi broker
    itu: tandanya salah catat atau akun/simbol berbeda (TRADING_PLAN §3.2)."""
    trades = list(trades)
    lot_rule = _cek_spek_lot(spek_lot) if spek_lot is not None else None
    _check_journal_order(trades)
    batas_pct = RISIKO[tahap]
    if equity_awal is not None and (not math.isfinite(equity_awal) or equity_awal <= 0):
        raise JurnalError("--equity harus berhingga dan > 0")
    equity = puncak = Fraction(str(equity_awal)) if equity_awal is not None else None
    derisk = False
    hari_r, minggu_r, sesi_hari = {}, {}, {}
    kalah_beruntun, kalah_terakhir = 0, None
    for t in trades:
        t.pelanggaran = p = []
        t.catatan_data = []
        risk, pnl, hasil = _reconcile(t)
        if t.exit_time is None:
            t.catatan_data.append("jurnal legacy: waktu exit, fill dan biaya belum direkonsiliasi")
        if equity is None:
            t.catatan_data.append("equity awal belum tersedia")
        if lot_rule is not None:
            mn, st, mx = lot_rule
            lot = Fraction(str(t.lot))
            if lot < mn:
                p.append(f"§3.2 lot {t.lot:g} < lot minimum {float(mn):g}: tidak dapat dieksekusi broker ini")
            elif lot > mx:
                p.append(f"§3.2 lot {t.lot:g} > lot maksimum {float(mx):g}")
            if (lot / st).denominator != 1:
                p.append(f"§3.2 lot {t.lot:g} bukan kelipatan lot_step {float(st):g}")
        if Fraction(str(t.risiko_usd)) < risk:
            p.append(f"§3 risiko dilaporkan {t.risiko_usd:.2f} USD < risiko dihitung {float(risk):.2f} USD")
        if t.exit_time is not None:
            # Biaya yang diketahui sebelum entry harus masuk anggaran; realisasi di atas
            # rencana berarti risiko rencana dilaporkan terlalu kecil (Q3-F3/F5).
            if Fraction(str(t.financing_usd)) > Fraction(str(t.planned_financing_usd)):
                p.append(f"§3 financing realisasi {t.financing_usd:.2f} USD > allowance rencana "
                         f"{t.planned_financing_usd:.2f} USD")
            if Fraction(str(t.commission_usd)) > Fraction(str(t.planned_execution_cost_usd)):
                p.append(f"§3 komisi realisasi {t.commission_usd:.2f} USD > biaya eksekusi rencana "
                         f"{t.planned_execution_cost_usd:.2f} USD")
        if t.exit_time is not None and abs(Fraction(str(t.hasil_r)) - hasil) > Fraction(1, 100):
            p.append("hasil_r tidak cocok dengan P&L dan risiko yang dihitung dari fill")
        # §3.4 dan §3.1: SL wajib, di sisi yang benar; §5 RR minimum.
        rr = rr_nyata(t)
        if rr is None:
            p.append("§3.4 SL tidak ada atau di sisi yang salah")
        elif rr < MIN_RR - 1e-9:
            p.append(f"§5 RR {rr:.2f} < {MIN_RR}")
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
        if hari_r.get(d, 0) <= -2:
            p.append("§3.4 entry sesudah −2R hari itu")
        minggu = tuple(d.isocalendar()[:2])
        if minggu_r.get(minggu, 0) <= -4:
            p.append("§3.4 entry sesudah −4R minggu itu")
        if kalah_beruntun >= 2 and t.waktu < kalah_terakhir + timedelta(hours=1):
            p.append("§3.4 entry < 1 jam sesudah loss beruntun kedua")
        # §3.4 / §8 ukuran risiko terhadap equity berjalan.
        if equity is not None:
            # §3.4: sesudah drawdown −10% risiko 0,5% sampai equity kembali ke puncak lama.
            if equity <= Fraction(9, 10) * puncak:
                derisk = True
            batas = min(RISIKO_DRAWDOWN if derisk else batas_pct, batas_pct)
            limit = equity * Fraction(str(batas)) / 100
            audited_risk = max(risk, Fraction(str(t.risiko_usd)))
            if not _stop_terbatas(t):
                p.append("§3 risiko tidak terbatas: tanpa SL yang sah risiko trade tidak dapat dibatasi")
            elif audited_risk > limit:
                p.append(f"§3 risiko {float(audited_risk):.2f} USD > {batas:g}% equity ({float(limit):.2f})")
            equity += pnl
            if equity >= puncak:
                puncak, derisk = equity, False
        settled = t.exit_time or t.waktu
        settlement_day = settled.date()
        settlement_week = tuple(settlement_day.isocalendar()[:2])
        hari_r[settlement_day] = hari_r.get(settlement_day, 0) + hasil
        minggu_r[settlement_week] = minggu_r.get(settlement_week, 0) + hasil
        if hasil < 0:
            kalah_beruntun += 1
            kalah_terakhir = settled
        else:
            kalah_beruntun = 0
    return trades


def metrik(trades):
    """Urutan §9: kepatuhan, expectancy R, profit factor, baru P/L."""
    n = len(trades)
    reconciled = [_reconcile(t) for t in trades]
    r = [float(hasil) for _, _, hasil in reconciled]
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
        pnl_usd=float(sum(pnl for _, pnl, _ in reconciled)),
        mulai=trades[0].waktu.date().isoformat() if n else None,
        selesai=trades[-1].waktu.date().isoformat() if n else None,
        baris_melanggar=sum(bool(t.pelanggaran) for t in trades),
    )


def tambah_bulan(d, n):
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def _read_summary(path, strategi):
    with open(path, encoding="utf-8") as f:
        a = json.load(f)
    if not isinstance(a, dict) or a.get("format") != "xauusd.run/summary/v1":
        raise JurnalError("acuan bukan keluaran python -m xauusd.run --summary-json")
    if strategi not in a.get("strategi", {}):
        raise JurnalError(f"acuan tidak memuat strategi {strategi!r}")
    return a


def _require_qualified_reference(acuan):
    data = acuan.get("data") if isinstance(acuan, dict) else None
    if not isinstance(data, dict):
        raise JurnalError("metadata acuan tidak sah")
    if data.get("synthetic") is True or data.get("jendela") == "SINTETIS":
        raise JurnalError("acuan memakai DATA SINTETIS")
    if data.get("jendela") != "DEVELOPMENT":
        raise JurnalError("acuan harus berasal dari jendela DEVELOPMENT yang diizinkan")
    try:
        qualification_gate("historical")
    except Blocked as exc:
        raise JurnalError(f"acuan forward BLOCKED: {exc}") from exc
    # No independently governed trust root or approved, bound reference exists today.
    # Opening 03C alone must never enable forward eligibility.
    raise JurnalError("acuan forward BLOCKED: bukti kualifikasi dan provenance independen belum tersedia")


def baca_acuan(path, strategi):
    acuan = _read_summary(path, strategi)
    _require_qualified_reference(acuan)


def deviasi(nilai, acuan):
    if acuan is None or not math.isfinite(acuan) or acuan == 0 or not math.isfinite(nilai):
        return None
    return abs(nilai - acuan) / abs(acuan)


def evaluasi(trades, *, strategi, tahap, acuan, equity_awal=None):
    _require_qualified_reference(acuan)


def analisis_sintetis(trades, *, strategi, tahap, acuan, equity_awal=None, spek_lot=None):
    """Diagnostik mekanika dengan fixture sintetis, tanpa kelayakan operasional."""
    if tahap not in TAHAP:
        raise JurnalError(f"tahap harus salah satu dari {tuple(TAHAP)}")
    if equity_awal is None:
        raise JurnalError("audit perbandingan wajib --equity untuk memeriksa batas risiko")
    audit(trades, tahap=tahap, equity_awal=equity_awal, spek_lot=spek_lot)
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
        verdict, langkah, kode = "GAGAL", "kontrol tahap 1 gagal", 5
    elif gagal and m["trade"] >= MIN_TRADE:
        verdict, langkah, kode = "GAGAL", "kontrol sintetis gagal", 5
    elif kurang or gagal:
        verdict, kode = "BELUM CUKUP DATA", 4
        langkah = "sampel sintetis belum memenuhi syarat minimum"
        if gagal:
            langkah += "; yang sudah tidak memenuhi: " + "; ".join(gagal)
    else:
        verdict, langkah, kode = "LOLOS", "kontrol sintetis lulus", 0
    return dict(status="BLOCKED", mode="SINTETIS", tahap=info["nama"], strategi=strategi, verdict=verdict, langkah=langkah,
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
        acuan = baca_acuan(a.acuan, a.strategi)
        rep = evaluasi(baca_jurnal(a.jurnal), strategi=a.strategi, tahap=a.tahap,
                       acuan=acuan, equity_awal=a.equity)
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
