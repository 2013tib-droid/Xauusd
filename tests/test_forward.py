"""Evaluator gerbang forward test (TRADING_PLAN §8 tahap 2–3) dan audit jurnal (§2, §3.4, §4, §5).

Semua jurnal di sini buatan. Tidak ada data pasar.
"""

import csv
from datetime import date, datetime, timedelta
import json
from pathlib import Path

import pytest

from xauusd import forward, run
from xauusd.forward import JurnalError, baca_acuan, baca_jurnal, evaluasi

ROOT = Path(__file__).resolve().parents[1]
MULAI = date(2026, 1, 5)  # Senin


def _row(d, jam="15:00", sesi="london", strategi="trend", arah="buy", h4="bullish", h1="bullish",
         hasil=1.5, checklist="Y", sl_jarak=9.0, rr=1.5, lot=0.01):
    entry = 2000.0
    s = 1 if arah == "buy" else -1
    return dict(tanggal=d.isoformat(), waktu_wib=jam, sesi=sesi, strategi=strategi, arah=arah, bias_h4=h4,
                bias_h1=h1, entry=entry, sl=entry - s * sl_jarak, tp=entry + s * sl_jarak * rr, lot=lot,
                risiko_usd=round(abs(sl_jarak) * lot * 100, 2), hasil_r=hasil, checklist_lolos=checklist,
                alasan_exit="tp" if hasil > 0 else "sl", screenshot="", catatan_emosi="")


def _hari_kerja(n, mulai=MULAI):
    d, out = mulai, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def _patuh(n, mulai=MULAI):
    """Bergantian menang 1,5R / kalah 1R: expectancy 0,25R, PF 1,5, win rate 50%."""
    return [_row(d, hasil=1.5 if i % 2 == 0 else -1.0) for i, d in enumerate(_hari_kerja(n, mulai))]


def _tulis(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=forward.COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


def _acuan(path, **ubah):
    a = {"format": "xauusd.run/summary/v1",
         "data": {"synthetic": False, "jendela": "DEVELOPMENT"},
         "strategi": {"trend": {"tahap1_lolos": True, "tahap1_alasan": [],
                                "summary": {"expectancy_r": 0.28, "win_rate_pct": 50.0, "profit_factor": 1.6}}}}
    for k, v in ubah.items():
        if k == "data":
            a["data"].update(v)
        else:
            a["strategi"]["trend"][k] = v
    path.write_text(json.dumps(a))
    return path


def _eval(tmp_path, rows, tahap="demo", equity=1000.0, **acuan):
    trades = baca_jurnal(_tulis(tmp_path / "j.csv", rows))
    return evaluasi(trades, strategi="trend", tahap=tahap, acuan=baca_acuan(_acuan(tmp_path / "a.json", **acuan),
                                                                           "trend"), equity_awal=equity)


def test_compliant_demo_passes(tmp_path):
    rep = _eval(tmp_path, _patuh(44))
    assert rep["verdict"] == "LOLOS" and rep["kode_keluar"] == 0, rep
    assert rep["metrik"]["kepatuhan_efektif_pct"] == 100
    assert rep["metrik"]["expectancy_r"] == pytest.approx(0.25)
    assert rep["pelanggaran"] == []
    assert "keputusan tetap di owner" in rep["langkah"]


def test_minimums_trades_and_one_month(tmp_path):
    rep = _eval(tmp_path, _patuh(20))
    assert rep["verdict"] == "BELUM CUKUP DATA" and any("minimum 30" in k for k in rep["kurang"])
    rows = _patuh(30)
    # 30 trade dalam 3 minggu: 2 trade per hari di dua sesi.
    padat = []
    for i, d in enumerate(_hari_kerja(15)):
        padat.append(_row(d, hasil=1.5))
        padat.append(_row(d, jam="20:00", sesi="ny", hasil=-1.0))
    rep = _eval(tmp_path, padat)
    assert rep["metrik"]["trade"] == 30 and any("bulan" in k for k in rep["kurang"])
    assert rep["verdict"] == "BELUM CUKUP DATA"
    assert _eval(tmp_path, rows)["verdict"] == "LOLOS"  # 30 hari kerja = 6 minggu >= 1 bulan
    assert forward.tambah_bulan(date(2026, 1, 31), 1) == date(2026, 2, 28)


def test_deviation_over_30_percent_fails(tmp_path):
    rows = [_row(d, hasil=1.5 if i % 3 else -1.0) for i, d in enumerate(_hari_kerja(44))]
    rep = _eval(tmp_path, rows)
    assert rep["verdict"] == "GAGAL" and rep["kode_keluar"] == 5
    assert "kembali ke backtest" in rep["langkah"]
    assert any(g.startswith("expectancy_r menyimpang") for g in rep["gagal"])


def test_reference_must_pass_stage1_and_be_real(tmp_path):
    rep = _eval(tmp_path, _patuh(44), tahap1_lolos=False, tahap1_alasan=["profit factor 1.1 < 1.3"])
    assert rep["verdict"] == "GAGAL" and "tahap 1" in rep["langkah"]
    with pytest.raises(JurnalError, match="SINTETIS"):
        baca_acuan(_acuan(tmp_path / "s.json", data={"synthetic": True}), "trend")
    with pytest.raises(JurnalError, match="tidak memuat"):
        baca_acuan(_acuan(tmp_path / "x.json"), "smc")
    rep = _eval(tmp_path, _patuh(44), data={"jendela": "HOLDOUT_TERSENTUH"})
    assert any("HOLDOUT" in c for c in rep["catatan"])


@pytest.mark.parametrize("ubah, aturan", [
    (dict(sesi="asia", jam="08:00", strategi="trend"), "§2 sesi Asia"),
    (dict(jam="12:30"), "§2 12:30 WIB di luar jam sesi"),
    (dict(jam="20:00"), "sesi ny, jurnal menulis london"),
    (dict(h1="bearish"), "§4"),
    (dict(rr=1.2), "§5 RR 1.20"),
    (dict(sl_jarak=-5.0), "§3.4 SL"),
    (dict(sl_jarak=12.0), "§3 risiko 12.00 USD > 1%"),
])
def test_single_row_violations(tmp_path, ubah, aturan):
    rows = _patuh(44)
    rows[10] = _row(date.fromisoformat(rows[10]["tanggal"]), **{"hasil": 1.5, **ubah})
    rep = _eval(tmp_path, rows)
    (p,) = rep["pelanggaran"]
    assert any(aturan in a for a in p["aturan"]), p
    assert rep["metrik"]["kepatuhan_jurnal_pct"] == 100
    assert rep["metrik"]["kepatuhan_efektif_pct"] == pytest.approx(100 * 43 / 44)


def test_calendar_rules_friday_monday_weekend():
    fri, mon, sat = date(2026, 1, 9), date(2026, 1, 12), date(2026, 1, 10)
    trades = [forward.Trade(baris=i, waktu=datetime.combine(d, datetime.strptime(j, "%H:%M").time()),
                            sesi=s, strategi="smc", arah=1, bias_h4="bullish", bias_h1="bullish", entry=2000,
                            sl=1991, tp=2013.5, lot=0.01, risiko_usd=9, hasil_r=0.5, checklist=True)
              for i, (d, j, s) in enumerate([(fri, "21:30", "ny"), (sat, "15:00", "london"),
                                             (mon, "08:00", "asia")], start=2)]
    forward.audit(trades, tahap="demo")
    assert any("Jumat" in a for a in trades[0].pelanggaran)
    assert any("akhir pekan" in a for a in trades[1].pelanggaran)
    assert any("Senin" in a for a in trades[2].pelanggaran)


def test_loss_limits_daily_weekly_and_streak(tmp_path):
    d = date(2026, 1, 6)
    rows = [_row(d, jam="14:00", hasil=-1.0), _row(d, jam="14:30", hasil=-1.0), _row(d, jam="15:00", hasil=1.5)]
    rep = _eval(tmp_path, rows)
    aturan = rep["pelanggaran"][0]["aturan"]
    assert any("−2R hari itu" in a for a in aturan) and any("< 1 jam" in a for a in aturan)
    week = [_row(date(2026, 1, 5) + timedelta(days=i), hasil=-1.0) for i in range(4)]
    week.append(_row(date(2026, 1, 9), jam="20:00", sesi="ny", hasil=1.5))
    rep = _eval(tmp_path, week)
    assert any("−4R minggu itu" in a for p in rep["pelanggaran"] for a in p["aturan"])
    # tiga sesi dalam sehari
    tri = [_row(d, jam="08:00", sesi="asia", strategi="smc"), _row(d, jam="15:00"),
           _row(d, jam="20:00", sesi="ny")]
    rep = _eval(tmp_path, tri)
    assert any("2 sesi" in a for p in rep["pelanggaran"] for a in p["aturan"])


def test_drawdown_lowers_risk_limit(tmp_path):
    rows = [_row(d, hasil=-1.0, sl_jarak=40.0) for d in _hari_kerja(3)]  # 40 USD = 4% x3 -> dd 12%
    rows.append(_row(_hari_kerja(4)[-1], hasil=1.5, sl_jarak=6.0))       # 6 USD > 0,5% dari 880
    trades = baca_jurnal(_tulis(tmp_path / "j.csv", rows))
    forward.audit(trades, tahap="demo", equity_awal=1000.0)
    assert any("> 0.5% equity" in a for a in trades[-1].pelanggaran)


def test_live_stage_requires_equity_and_enforces_quarter_percent(tmp_path):
    with pytest.raises(JurnalError, match="--equity"):
        _eval(tmp_path, _patuh(44), tahap="live025", equity=None)
    rep = _eval(tmp_path, _patuh(44), tahap="live025", equity=1000.0)  # 9 USD > 2,5 USD
    assert rep["verdict"] == "GAGAL" and "kembali ke demo" in rep["langkah"]
    rep = _eval(tmp_path, _patuh(44), tahap="live025", equity=4000.0)  # 9 USD <= 10 USD
    assert rep["verdict"] == "LOLOS" and "risiko penuh 1%" in rep["langkah"]


def test_invalid_journal_rows_are_refused_with_line_numbers(tmp_path):
    rows = _patuh(3)
    rows[1]["arah"] = "long"
    with pytest.raises(JurnalError, match="baris 3: arah"):
        baca_jurnal(_tulis(tmp_path / "j.csv", rows))
    rows = _patuh(3)
    rows[2]["hasil_r"] = "nan"
    with pytest.raises(JurnalError, match="baris 4"):
        baca_jurnal(_tulis(tmp_path / "j.csv", rows))
    rows = list(reversed(_patuh(3)))
    with pytest.raises(JurnalError, match="urut"):
        baca_jurnal(_tulis(tmp_path / "j.csv", rows))


def test_template_journal_is_readable_and_audited():
    trades = forward.audit(baca_jurnal(ROOT / "journal/template.csv"), tahap="demo")
    assert len(trades) == 3
    # Baris contoh pertama punya RR 13,9/9,3 = 1,49 (< 1,5).
    assert any(a.startswith("§5 RR 1.49") for a in trades[0].pelanggaran)


def test_cli_exit_codes_and_files(tmp_path, capsys):
    j = _tulis(tmp_path / "j.csv", _patuh(44))
    a = _acuan(tmp_path / "a.json")
    out = tmp_path / "out"
    assert forward.main(["--jurnal", str(j), "--strategi", "trend", "--tahap", "demo", "--acuan", str(a),
                         "--equity", "1000", "--out", str(out)]) == 0
    assert "Verdict: LOLOS" in (out / "forward.md").read_text()
    assert json.loads((out / "forward.json").read_text())["verdict"] == "LOLOS"
    j2 = _tulis(tmp_path / "j2.csv", _patuh(10))
    assert forward.main(["--jurnal", str(j2), "--strategi", "trend", "--tahap", "demo", "--acuan", str(a)]) == 4


def test_run_summary_json_feeds_forward_and_synthetic_is_refused(tmp_path, capsys):
    s = tmp_path / "bt.json"
    assert run.main(["--synthetic", "--strategy", "trend", "--summary-json", str(s)]) == 0
    data = json.loads(s.read_text())
    assert data["format"] == "xauusd.run/summary/v1" and data["data"]["jendela"] == "SINTETIS"
    tr = data["strategi"]["trend"]
    assert set(tr) >= {"summary", "tahap1_lolos", "tahap1_alasan", "skipped_undersized"}
    j = _tulis(tmp_path / "j.csv", _patuh(44))
    assert forward.main(["--jurnal", str(j), "--strategi", "trend", "--tahap", "demo", "--acuan", str(s)]) == 2
    assert "SINTETIS" in capsys.readouterr().err


@pytest.mark.parametrize("n_tidak, verdict", [(4, "LOLOS"), (5, "GAGAL")])
def test_compliance_threshold_is_90_percent(tmp_path, n_tidak, verdict):
    rows = _patuh(44)
    for i in range(n_tidak):
        rows[2 * i]["checklist_lolos"] = "N"  # 40/44 = 90,9% lolos; 39/44 = 88,6% gagal
    assert _eval(tmp_path, rows)["verdict"] == verdict


@pytest.mark.parametrize("acuan_exp, verdict", [(0.35, "LOLOS"), (0.42, "GAGAL")])
def test_deviation_threshold_is_30_percent(tmp_path, acuan_exp, verdict):
    # forward 0,25R: vs 0,35 menyimpang 28,6%; vs 0,42 menyimpang 40,5%.
    rep = _eval(tmp_path, _patuh(44),
                summary={"expectancy_r": acuan_exp, "win_rate_pct": 50.0, "profit_factor": 1.5})
    assert rep["verdict"] == verdict
