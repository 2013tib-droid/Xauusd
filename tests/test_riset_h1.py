"""H1 dan H1-T6 terhadap rencana yang terkunci pada 5395e35. HANYA data sintetis.

Kalendernya juga sintetis (MENUNGGU U3), dan tidak ada tes yang membaca data harga asli.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from dataclasses import replace
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mt5_palsu  # noqa: E402

from xauusd.engine import Backtest, size_position  # noqa: E402
from xauusd.indicators import atr as hitung_atr  # noqa: E402
from xauusd.riset_h1 import cli, kalender as kal  # noqa: E402
from xauusd.riset_h1.penjaga import TAHAP, Ditolak, periksa_bar  # noqa: E402
from xauusd.riset_h1.strategi import H1, H1T6  # noqa: E402
from xauusd.riset_h1.uji import jalankan, konfigurasi, tandai_terlambat  # noqa: E402
from xauusd.strategies import REGISTRY  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures_riset_h1" / "kalender_sintetis.json"
UTC, LONDON = ZoneInfo("UTC"), ZoneInfo("Europe/London")
PENEMUAN = TAHAP["penemuan"]
DINGIN = dt.date(2010, 2, 10)  # Rabu; entry 15.15 UTC = 22.15 WIB, 23.45 WIB = 16.45 UTC = 16.45 London
PANAS = dt.date(2010, 6, 9)    # Rabu; entry 14.15 UTC = 21.15 WIB, 23.45 WIB = 16.45 UTC = 17.45 London


def isi_kalender(**ganti) -> dict:
    return {**json.loads(FIXTURE.read_text(encoding="utf-8")), **ganti}


def kalender_kosong() -> kal.Kalender:
    return kal.Kalender(isi_kalender(libur=[], event=[]))


def event(jenis="CPI", tanggal="2010-02-10", jam="08:30", umum=False, zona="America/New_York"):
    return {"jenis": jenis, "tanggal": tanggal, "jam": jam, "zona": zona, "diumumkan_hari_itu": umum,
            "sumber": "SINTETIS"}


# ------------------------------------------------------------------ pasar buatan
def ts(hari: dt.date, jam: str, zona=LONDON) -> pd.Timestamp:
    j, m = map(int, jam.split(":"))
    return pd.Timestamp(dt.datetime(hari.year, hari.month, hari.day, j, m, tzinfo=zona)).tz_convert("UTC")


def pasar(hari: dt.date, dorongan=2.0, sesudah: dict | None = None, hilang=(), tren=0.05, harga=1100.0,
          akhir: pd.Timestamp | None = None) -> pd.DataFrame:
    """Tren lurus (bias H4 dan H1 searah), lalu dorongan 14.00-15.00 London pada `hari`.

    Sesudah bar sinyal harga diam di level dorongan. `sesudah` = {jam London: (o, h, l, c)} relatif
    terhadap level itu; bar yang tidak disebut diam dengan range +-0,5.
    """
    idx = pd.date_range("2010-01-01", pd.Timestamp(hari) + pd.Timedelta(days=2), freq="15min", tz="UTC",
                        inclusive="left")
    idx = idx[idx.day_of_week < 5]
    garis = harga + tren * np.arange(len(idx))
    df = pd.DataFrame({"open": garis, "high": garis + 1, "low": garis - 1, "close": garis + tren, "volume": 1.0},
                      index=idx)
    df["high"] = df[["open", "close"]].max(axis=1) + 1
    df["low"] = df[["open", "close"]].min(axis=1) - 1
    dasar = float(df.at[ts(hari, "14:00"), "open"])
    for k, jam in enumerate(("14:00", "14:15", "14:30", "14:45")):
        o, c = dasar + dorongan * k / 4, dasar + dorongan * (k + 1) / 4
        df.loc[ts(hari, jam), ["open", "high", "low", "close"]] = [o, max(o, c) + .5, min(o, c) - .5, c]
    level = dasar + dorongan
    diam = idx[(idx >= ts(hari, "15:00")) & (idx < ts(hari, "19:00"))]
    df.loc[diam, ["open", "high", "low", "close"]] = [level, level + .5, level - .5, level]
    for jam, ohlc in (sesudah or {}).items():
        df.loc[ts(hari, jam), ["open", "high", "low", "close"]] = [level + x for x in ohlc]
    df = df.drop([ts(hari, j) for j in hilang])
    df = df[df.index < akhir] if akhir is not None else df
    df.attrs["level"] = level
    return df


def satu(df, strategi=H1, kalender=None, cfg=None) -> tuple[dict, Backtest]:
    bt = Backtest(df, strategi(kalender or kalender_kosong(), PENEMUAN), cfg or konfigurasi("base")).run()
    trades = tandai_terlambat(bt.trades_frame(), strategi)
    # Pasar lurus tidak punya dorongan besar di hari lain, jadi hanya hari uji yang boleh menghasilkan trade.
    assert len(trades) <= 1
    return (trades.iloc[0].to_dict() if len(trades) else {}), bt


def status(bt: Backtest, hari: dt.date) -> str:
    return bt.strategy.hari.set_index("tanggal")["status"][hari]


# ------------------------------------------------------------------ sinyal §2.3
@pytest.mark.parametrize("hari,entry_utc", [(DINGIN, "15:15"), (PANAS, "14:15")])
@pytest.mark.parametrize("dorongan,side", [(2.0, -1), (-2.0, 1)])
def test_arah_melawan_dorongan_dan_jam_entry(hari, entry_utc, dorongan, side):
    df = pasar(hari, dorongan)
    t, bt = satu(df)
    assert t["side"] == side
    assert t["entry_time"] == ts(hari, "15:15") == ts(hari, entry_utc, UTC)
    a = float(bt.df.at[ts(hari, "15:00"), "atr"])
    jendela = df.loc[ts(hari, "14:00"):ts(hari, "15:00")]
    ujung = jendela["low"].min() if side == 1 else jendela["high"].max()
    close = df.at[ts(hari, "15:00"), "close"]
    pilihan = [close - side * 1.5 * a, ujung - side * 0.3 * a]
    assert bt.signals.at[ts(hari, "15:00"), "sl"] == pytest.approx(min(pilihan) if side == 1 else max(pilihan))
    # TP 1,5 x jarak SL dari entry sebenarnya (slippage 0 di skenario base).
    assert side * (t["tp"] - t["entry"]) == pytest.approx(1.5 * t["risk_dist"])


@pytest.mark.parametrize("jam", ["14:00", "14:15", "14:30", "14:45", "15:00"])
@pytest.mark.parametrize("dorongan", [2.0, -2.0])
def test_sl_memakai_ujung_harga_bila_lebih_jauh(jam, dorongan):
    df = pasar(DINGIN, dorongan)
    kolom, s = ("low", 1) if dorongan < 0 else ("high", -1)
    df.loc[ts(DINGIN, jam), kolom] -= s * 20
    df.loc[ts(DINGIN, "13:45"), kolom] -= s * 40  # sebelum 14.00, tidak ikut dihitung
    _, bt = satu(df)
    a = float(bt.df.at[ts(DINGIN, "15:00"), "atr"])
    assert bt.signals.at[ts(DINGIN, "15:00"), "sl"] == pytest.approx(df.at[ts(DINGIN, jam), kolom] - s * 0.3 * a)


@pytest.mark.parametrize("m,ada", [(0.5, True), (0.4999, False), (-0.5, True), (-0.4999, False), (0.0, False)])
def test_ambang_dorongan_tepat_di_batas_diterima(m, ada):
    df = pasar(DINGIN, m)
    siap = df.assign(session="ny", atr=2.0)
    sig = H1(kalender_kosong(), PENEMUAN).generate(siap)
    assert bool(sig.at[ts(DINGIN, "15:00"), "side"]) is ada


def test_hanya_senin_sampai_kamis():
    assert satu(pasar(dt.date(2010, 2, 12)))[0] == {}  # Jumat
    assert all(satu(pasar(dt.date(2010, 2, h)))[0] for h in (8, 9, 10, 11))


def test_pemanasan_30_hari_kalender_tanpa_trade():
    assert PENEMUAN.mulai_trade == pd.Timestamp("2010-01-31", tz="UTC")
    assert satu(pasar(dt.date(2010, 1, 28)))[0] == {}
    assert satu(pasar(dt.date(2010, 2, 1)))[0]


@pytest.mark.parametrize("h4,h1,harap", [(1, 1, "sinyal"), (-1, -1, "sinyal"), (0, 0, "bias_netral"),
                                         (1, 0, "bias_netral"), (0, -1, "bias_netral"),
                                         (1, -1, "bias_berlawanan"), (-1, 1, "bias_berlawanan")])
def test_bias_harus_sama_dan_tidak_netral(monkeypatch, h4, h1, harap):
    monkeypatch.setattr("xauusd.riset_h1.strategi.htf_bias",
                        lambda df, rule: pd.Series(h4 if rule == "4h" else h1, index=df.index))
    t, bt = satu(pasar(DINGIN))
    assert status(bt, DINGIN) == harap and bool(t) is (harap == "sinyal")


# ------------------------------------------------------------------ data tidak biasa §2.1
@pytest.mark.parametrize("jam", ["14:00", "14:15", "14:30", "14:45", "15:00"])
def test_bar_sinyal_hilang_tanpa_trade(jam):
    t, bt = satu(pasar(DINGIN, hilang=[jam]))
    assert t == {} and status(bt, DINGIN) == "bar_sinyal_hilang"


def test_bar_entry_hilang_tidak_pindah_ke_bar_berikutnya():
    t, bt = satu(pasar(DINGIN, hilang=["15:15"]))
    assert t == {} and bt.skipped_entry_time == 1 and status(bt, DINGIN) == "sinyal"
    assert bt.skipped_gap == bt.skipped_rr == bt.skipped_undersized == 0


@pytest.mark.parametrize("dorongan", [2.0, -2.0])
def test_batas_gap_tepat_diterima_dan_di_atasnya_dilewati(dorongan):
    df = pasar(DINGIN, dorongan)
    batas = 0.3 * float(hitung_atr(df).at[ts(DINGIN, "15:00")])
    for arah in (1, -1):
        for geser, ada in ((batas, True), (batas + 1e-6, False)):
            g = arah * geser
            t, bt = satu(pasar(DINGIN, dorongan, {"15:15": (g, g + .5, g - .5, g)}))
            assert bool(t) is ada and bt.skipped_gap == int(not ada)


def test_sl_terlewati_di_open_entry_tanpa_trade():
    cfg = replace(konfigurasi("base"), max_entry_gap_atr=None)  # supaya sampai ke pemeriksaan SL
    t, bt = satu(pasar(DINGIN, -2.0, {"15:15": (-30, -29, -31, -30)}), cfg=cfg)
    assert t == {} and bt.skipped_rr == 1


def test_bar_hilang_saat_posisi_terbuka_sl_tp_tetap():
    df = pasar(PANAS, 2.0, {"16:15": (0, 30, -.5, 0)}, hilang=["15:30", "15:45", "16:00"])
    t, _ = satu(df)
    assert t["exit_reason"] == "sl" and t["exit_time"] == ts(PANAS, "16:15") and not t["tutup_terlambat"]
    # SELL keluar di ask pada harga SL semula.
    assert t["exit"] == pytest.approx(t["sl"])


def test_data_habis_saat_posisi_terbuka_ditutup_di_close():
    t, _ = satu(pasar(DINGIN, akhir=ts(DINGIN, "16:00")))
    assert t["exit_reason"] == "end_of_data" and t["exit_time"] == ts(DINGIN, "15:45")


# ------------------------------------------------------------------ penutupan menurut jam
@pytest.mark.parametrize("strategi,hari,tutup_utc,bars", [
    (H1, DINGIN, "16:45", 6), (H1, PANAS, "16:45", 10),
    (H1T6, DINGIN, "16:45", 6), (H1T6, PANAS, "15:45", 6)])
@pytest.mark.parametrize("dorongan", [2.0, -2.0])
def test_tutup_menurut_jam_di_open_dengan_slippage(strategi, hari, tutup_utc, bars, dorongan):
    cfg = konfigurasi("biaya_stress")
    df = pasar(hari, dorongan)
    t, _ = satu(df, strategi, cfg=cfg)
    assert t["exit_reason"] == "jam_tutup" and t["exit_time"] == ts(hari, tutup_utc, UTC)
    assert t["bars_held"] == bars and not t["tutup_terlambat"]
    buka = df.at[t["exit_time"], "open"]
    assert t["exit"] == pytest.approx(buka - 0.10 if t["side"] == 1 else buka + 0.375 + 0.10)


@pytest.mark.parametrize("strategi,hari,hilang,keluar", [
    (H1, DINGIN, ["16:45"], "17:00"), (H1, PANAS, ["17:45", "18:00"], "18:15"),
    (H1T6, PANAS, ["16:45"], "17:00"), (H1T6, DINGIN, ["16:45"], "17:00")])
def test_bar_jam_tutup_hilang_ditutup_di_bar_berikutnya_dan_ditandai(strategi, hari, hilang, keluar):
    t, _ = satu(pasar(hari, hilang=hilang), strategi)
    assert t["exit_reason"] == "jam_tutup" and t["exit_time"] == ts(hari, keluar)
    assert t["tutup_terlambat"]


def test_bar_hilang_sampai_hari_berikutnya_tetap_ditutup_di_bar_pertama():
    df = pasar(DINGIN)
    besok = ts(DINGIN + dt.timedelta(days=1), "02:00")
    t, _ = satu(df[(df.index < ts(DINGIN, "16:30")) | (df.index >= besok)])
    assert t["exit_time"] == besok and t["tutup_terlambat"]


def test_minggu_dst_as_dan_inggris_berbeda_memakai_jam_london():
    hari = dt.date(2010, 3, 24)  # AS sudah musim panas, Inggris belum
    t, _ = satu(pasar(hari))
    assert t["entry_time"] == ts(hari, "22:15", ZoneInfo("Asia/Jakarta")) == ts(
        hari, "11:15", ZoneInfo("America/New_York"))
    assert t["exit_time"] == ts(hari, "12:45", ZoneInfo("America/New_York"))


# ------------------------------------------------------------------ urutan exit §2.1
def rencana_trade(dorongan):
    t, _ = satu(pasar(PANAS, dorongan))
    return t


@pytest.mark.parametrize("dorongan", [2.0, -2.0])
def test_urutan_exit_di_open_bar(dorongan):
    """SL, lalu 1R, lalu TP, lalu jam tutup. Semua diuji di bar 23.45 WIB, jadi jam tutup selalu ikut tiba."""
    s = 1 if dorongan < 0 else -1
    cfg = konfigurasi("base")
    d = rencana_trade(dorongan)["risk_dist"]
    spread = 0.25

    def buka(x):  # x dalam satuan R dari entry -> offset bid dari level
        g = s * x * d + (spread if s == 1 else -spread)
        return g, g + .01, g - .01, g

    t, _ = satu(pasar(PANAS, dorongan, {"17:45": buka(-1.5)}), cfg=cfg)
    assert t["exit_reason"] == "sl" and s * (t["exit"] - t["entry"]) == pytest.approx(-1.5 * d)  # di open
    t, _ = satu(pasar(PANAS, dorongan, {"17:45": buka(1.2)}), cfg=cfg)
    assert [f["reason"] for f in t["fills"]] == ["partial", "jam_tutup"]
    assert s * (t["fills"][0]["price"] - t["entry"]) == pytest.approx(d)          # harga 1R, bukan open
    assert s * (t["fills"][1]["price"] - t["entry"]) == pytest.approx(1.2 * d)
    t, _ = satu(pasar(PANAS, dorongan, {"17:45": buka(1.8)}), cfg=cfg)
    assert [f["reason"] for f in t["fills"]] == ["partial", "tp"] and t["exit"] == pytest.approx(t["tp"])
    # Di bar tutup, gerak sesudah open tidak dilihat.
    g = buka(0)
    t, _ = satu(pasar(PANAS, dorongan, {"17:45": (g[0], g[0] + 50, g[0] - 50, g[0])}), cfg=cfg)
    assert t["exit_reason"] == "jam_tutup" and t["exit"] == pytest.approx(t["entry"])


@pytest.mark.parametrize("dorongan", [2.0, -2.0])
@pytest.mark.parametrize("jam", ["15:15", "15:45"])  # bar entry ikut diperiksa
def test_dalam_bar_sl_menang_atas_1r_dan_tp(dorongan, jam):
    t, _ = satu(pasar(PANAS, dorongan, {jam: (0, 50, -50, 0)}), cfg=konfigurasi("biaya_stress"))
    s = t["side"]
    assert [f["reason"] for f in t["fills"]] == ["sl"] and t["exit_time"] == ts(PANAS, jam)
    assert t["exit"] == pytest.approx(t["sl"] - s * 0.10)


@pytest.mark.parametrize("dorongan", [2.0, -2.0])
def test_partial_lalu_breakeven_berlaku_mulai_bar_berikutnya(dorongan):
    s, d = (1 if dorongan < 0 else -1), rencana_trade(dorongan)["risk_dist"]
    # Bar 15.30 menyentuh 1,2R lalu tutup di 1R; bar 15.45 kembali ke bawah entry.
    naik, tutup, balik = s * 1.2 * d, s * 1.0 * d + s * .3, -s * .5
    bar1 = (0, max(naik, 0) + (0 if s == 1 else .1), min(naik, 0) - (.1 if s == 1 else .3), tutup)
    bar2 = (tutup, max(tutup, balik), min(tutup, balik), balik)
    t, _ = satu(pasar(PANAS, dorongan, {"15:30": bar1, "15:45": bar2}))
    assert [f["reason"] for f in t["fills"]] == ["partial", "be_stop"]
    assert t["fills"][0]["time"] == ts(PANAS, "15:30") and t["exit_time"] == ts(PANAS, "15:45")
    assert t["fills"][0]["lot"] == pytest.approx(t["lot"] / 2, abs=0.01)


# ------------------------------------------------------------------ libur dan blackout §2.1
def test_kalender_sintetis_menunggu_u3():
    assert kal.KALENDER_SHA256 is None
    assert isi_kalender()["status"] == "SINTETIS" and "MENUNGGU U3" in isi_kalender()["catatan"]


@pytest.mark.parametrize("tgl,harap", [
    (1, "libur_bank_inggris"), (2, "libur_bursa_as"), (3, "libur_bursa_as_tutup_awal"),
    (8, "blackout"),     # PCE 10.00 New York: blackout berakhir 10.15, tepat di jam entry
    (9, "sinyal"),       # CPI 08.30 New York sudah lewat
    (15, "blackout"),    # Ketua Fed tanpa jam mulai, dan tidak jelas kapan diumumkan
    (16, "sinyal"),      # mendadak menurut sumber resmi
    (17, "blackout"),    # FOMC 12.15 New York: mulai 11.45, tepat di 23.45 WIB
    (18, "sinyal"),      # FOMC 14.00 New York
])
def test_hari_kalender_dilewati(tgl, harap):
    hari = dt.date(2010, 2, tgl)
    t, bt = satu(pasar(hari), kalender=kal.muat(FIXTURE))
    assert status(bt, hari) == harap and bool(t) is (harap == "sinyal")


@pytest.mark.parametrize("jenis,jam,bentrok", [
    ("PCE", "09:59", False), ("PCE", "10:00", True), ("CPI", "12:00", True), ("CPI", "12:01", False),
    ("KETUA_FED", "09:30", False), ("KETUA_FED", "10:00", True),
    ("FOMC", "09:14", False), ("FOMC", "09:15", True), ("FOMC", "12:15", True), ("FOMC", "12:16", False)])
@pytest.mark.parametrize("strategi", [H1, H1T6])
def test_batas_blackout_musim_dingin_termasuk_tepat_di_batas(strategi, jenis, jam, bentrok):
    k = kal.Kalender(isi_kalender(libur=[], event=[event(jenis, jam=jam)]))
    t, _ = satu(pasar(DINGIN), strategi, kalender=k)
    assert bool(t) is not bentrok


def test_h1t6_melewati_hari_yang_sama_dengan_h1():
    """Jendela blackout sampai 23.45 WIB juga untuk H1-T6, walaupun ia tutup 16.45 London."""
    k = kal.Kalender(isi_kalender(libur=[], event=[event("CPI", "2010-06-09", "12:00")]))
    for strategi in (H1, H1T6):
        assert satu(pasar(PANAS), strategi, kalender=k)[0] == {}


def test_ketua_fed_mendadak_tanpa_jam_mulai_tetap_dilewati():
    k = kal.Kalender(isi_kalender(libur=[], event=[event("KETUA_FED", jam=None, umum=True)]))
    assert k.alasan_lewati(DINGIN) == "blackout"


def test_24_dan_31_desember_tanpa_trade():
    k = kalender_kosong()
    assert k.alasan_lewati(dt.date(2013, 12, 24)) == k.alasan_lewati(dt.date(2013, 12, 31)) == "24_31_des"
    assert k.alasan_lewati(dt.date(2013, 12, 23)) is None


@pytest.mark.parametrize("ganti", [
    {"schema": "lain"}, {"status": "ENTAH"}, {"libur": [{"tanggal": "2010-02-01", "jenis": "x"}]},
    {"libur": [{"tanggal": "2009-02-01", "jenis": "bursa_as"}]}, {"libur": [{"tanggal": "1/2/2010", "jenis": "bursa_as"}]},
    {"event": [event("JOBLESS")]}, {"event": [event("CPI", jam=None)]}, {"event": [event("CPI", jam="8.30")]},
    {"event": [event("CPI", umum=1)]}, {"event": [{**event(umum=True), "sumber": ""}]},
    {"event": [{"jenis": "CPI", "tanggal": "2010-02-10"}]}, {"event": None}])
def test_kalender_rusak_ditolak(ganti):
    with pytest.raises(Ditolak, match="kalender tidak sah"):
        kal.Kalender(isi_kalender(**ganti))


def test_kalender_harus_mencakup_seluruh_tahap():
    k = kal.Kalender(isi_kalender(cakupan={"sejak": "2010-01-01", "sampai": "2019-12-31"}))
    with pytest.raises(Ditolak, match="tidak mencakup"):
        jalankan(pasar(DINGIN), "H1", "penemuan", k)


def test_hitung_hari_yang_dilewati(capsys):
    r = kal.muat(FIXTURE).hitung_hari(PENEMUAN)
    des = sum(dt.date(y, 12, d).weekday() < 4 for y in range(2010, 2020) for d in (24, 31))
    assert r["per_alasan"] == {"24_31_des": des, "blackout": 3, "libur_bank_inggris": 1, "libur_bursa_as": 1,
                               "libur_bursa_as_tutup_awal": 1}
    assert r["dilewati"] == des + 6 and r["sisa"] == r["hari_senin_kamis"] - des - 6
    assert r["hari_acara_mendadak_tidak_dilewati"] == 1 and r["hari_pengumuman_tidak_jelas_dilewati"] == 1
    assert cli.main(["hari", "--kalender", str(FIXTURE)]) == 0
    assert "MENUNGGU U3" in capsys.readouterr().out


# ------------------------------------------------------------------ penjaga tahap §3
def m15(awal, n=100):
    return pd.date_range(awal, periods=n, freq="15min", tz="UTC")


@pytest.mark.parametrize("tahap,awal,akhir", [("penemuan", "2010-01-01", "2019-12-31 23:45"),
                                              ("validasi", "2023-01-01", "2024-12-31 23:45"),
                                              ("holdout", "2025-01-01", "2026-11-30 23:45")])
def test_batas_tahap(tahap, awal, akhir):
    awal, akhir = pd.Timestamp(awal, tz="UTC"), pd.Timestamp(akhir, tz="UTC")
    menit = pd.Timedelta(minutes=15)
    periksa_bar(pd.DatetimeIndex([awal, awal + menit, awal + 2 * menit, akhir]), tahap)
    for luar in ([awal - menit, awal, awal + menit], [akhir - menit, akhir, akhir + menit]):
        with pytest.raises(Ditolak):
            periksa_bar(pd.DatetimeIndex(luar), tahap)


def test_periode_tahap_sama_dengan_rencana():
    assert {n: (str(t.awal.date()), str(t.akhir.date())) for n, t in TAHAP.items()} == {
        "penemuan": ("2010-01-01", "2020-01-01"), "validasi": ("2023-01-01", "2025-01-01"),
        "holdout": ("2025-01-01", "2026-12-01")}


@pytest.mark.parametrize("awal", ["2020-01-01", "2021-06-01", "2022-12-30"])
@pytest.mark.parametrize("tahap", list(TAHAP))
def test_2020_sampai_2022_selalu_ditolak(awal, tahap):
    with pytest.raises(Ditolak, match="2020-2022"):
        periksa_bar(m15(awal), tahap)


def test_satu_bar_2022_di_berkas_validasi_ditolak_bukan_dipotong():
    with pytest.raises(Ditolak, match="1 bar ada di 2020-2022"):
        periksa_bar(m15("2022-12-31 23:45"), "validasi")


def test_tahap_lain_dan_index_cacat_ditolak():
    baik = m15("2010-02-01")
    for idx, tahap in ((m15("2023-02-01"), "penemuan"), (m15("2025-02-01"), "validasi"), (m15("2024-02-01"), "holdout"),
                       (m15("2009-02-01"), "penemuan"), (m15("2026-12-01"), "holdout"), (baik, "development"),
                       (baik[::-1], "penemuan"), (baik.append(baik[-1:]), "penemuan"),
                       (baik.tz_localize(None), "penemuan"), (baik.tz_convert("Asia/Jakarta"), "penemuan"),
                       (baik[:0], "penemuan"), (pd.date_range("2010-02-01", periods=99, freq="5min", tz="UTC"), "penemuan"),
                       (pd.date_range("2010-02-01", periods=99, freq="1h", tz="UTC"), "penemuan")):
        with pytest.raises(Ditolak):
            periksa_bar(idx, tahap)


def test_jalankan_memeriksa_tahap_sebelum_menghitung(monkeypatch):
    monkeypatch.setattr("xauusd.riset_h1.uji.Backtest", lambda *a: pytest.fail("backtest tidak boleh dimulai"))
    df = pasar(DINGIN)
    df.index = df.index + pd.Timedelta(days=3652)
    for tahap in TAHAP:
        with pytest.raises(Ditolak):
            jalankan(df, "H1", tahap, kalender_kosong())


# ------------------------------------------------------------------ risiko, akun, larangan §2.1 dan §5
def test_konfigurasi_terkunci():
    for skenario, spread, komisi, slip in (("base", .25, 7.0, 0.0), ("biaya_stress", .375, 10.5, .10)):
        c = konfigurasi(skenario)
        c.validate()
        assert (c.initial_equity, c.risk_pct, c.min_lot, c.undersized_policy) == (10_000, 0.5, 0.01, "skip")
        assert (c.spread, c.commission_per_lot, c.slippage) == pytest.approx((spread, komisi, slip))
        assert (c.partial_at_r, c.partial_fraction, c.breakeven_at_r) == (1.0, 0.5, 1.0)
        assert (c.daily_loss_limit_r, c.weekly_loss_limit_r) == (2.0, 4.0)
        assert (c.drawdown_derisk_pct, c.drawdown_derisk_factor, c.max_entry_gap_atr) == (10.0, 0.5, 0.3)


def test_sl_terbesar_sama_dengan_tabel_rencana():
    """§5.2 pilihan B2: $49,79 saat normal, $22,29 saat DD 10% (equity $9.000, risiko dipotong setengah)."""
    c = konfigurasi("biaya_stress")
    for modal, sl in ((10_000, 49.79), (9_000 / 2, 22.29)):
        for jarak, lot in ((sl, 0.01), (sl + 0.01, 0.0)):
            assert size_position(modal, jarak, c.risk_pct,
                                 cost_per_lot=c.commission_per_lot + c.slippage * 100)[0] == lot


def test_h1_tidak_terdaftar_di_cli_lama_dan_web():
    assert set(REGISTRY) == {"breakout", "trend", "smc"}


# ------------------------------------------------------------------ acuan independen atas data acak
def acuan(df: pd.DataFrame, t6: bool, spread: float, slip: float, komisi: float) -> list[tuple]:
    """Tulis ulang aturan §2.1/§2.3 tanpa memakai `strategi.py` atau engine. Lambat dan sengaja lugas."""
    a = hitung_atr(df)
    bar = {t.to_pydatetime(): r for t, r in zip(df.index, df[["open", "high", "low", "close"]].itertuples(index=False))}
    waktu, urut = list(bar), {t: i for i, t in enumerate(bar)}

    def bias(rule_jam, saat):
        awal = saat.replace(hour=saat.hour - saat.hour % rule_jam, minute=0)
        cl = df["close"][df.index < awal].resample(f"{rule_jam}h").last().dropna()
        e = cl.ewm(span=50, adjust=False).mean()
        return int(np.sign(cl.iloc[-1] - e.iloc[-1]))

    hasil = []
    hari = dt.date(2010, 1, 31)
    while hari <= waktu[-1].date():
        jam = lambda j, m, z=LONDON: dt.datetime(hari.year, hari.month, hari.day, j, m, tzinfo=z).astimezone(UTC)  # noqa: E731
        t = [jam(14, 0), jam(14, 15), jam(14, 30), jam(14, 45), jam(15, 0)]
        masuk, tutup = jam(15, 15), jam(23, 45, ZoneInfo("Asia/Jakarta"))
        tutup = min(tutup, jam(16, 45)) if t6 else tutup
        if (hari.weekday() < 4 and (hari.month, hari.day) not in ((12, 24), (12, 31))
                and all(x in bar for x in (*t, masuk))):
            at, m = a[t[4]], bar[t[3]].close - bar[t[0]].open
            b = bias(4, t[4])
            if b != 0 and b == bias(1, t[4]) and abs(m) >= .25 * at and abs(bar[masuk].open - bar[t[4]].close) <= .3 * at:
                s, c = (-1 if m > 0 else 1), bar[t[4]].close
                if s == 1:
                    sl = min(c - 1.5 * at, min(bar[x].low for x in t) - .3 * at)
                else:
                    sl = max(c + 1.5 * at, max(bar[x].high for x in t) + .3 * at)
                e = bar[masuk].open + (spread + slip if s == 1 else -slip)
                r = s * (e - sl)
                tp = e + s * 1.5 * (r + slip)
                bagian, sl_kini, separuh = [], sl, False
                for x in waktu[urut[masuk]:]:
                    off = 0 if s == 1 else spread
                    o, cl = bar[x].open + off, bar[x].close + off
                    buruk, baik = (bar[x].low, bar[x].high + off) if s == 1 else (bar[x].high + off, bar[x].low + off)
                    if s * (o - sl_kini) <= 0:
                        bagian.append(o - s * slip); break
                    if not separuh and s * (o - e) >= r:
                        separuh = True; bagian.append(e + s * r)
                    if s * (o - tp) >= 0:
                        bagian.append(tp); break
                    if x >= tutup:
                        bagian.append(o - s * slip); break
                    if s * (buruk - sl_kini) <= 0:
                        bagian.append(sl_kini - s * slip); break
                    if not separuh and s * (baik - e) >= r:
                        separuh = True; bagian.append(e + s * r)
                    if s * (baik - tp) >= 0:
                        bagian.append(tp); break
                    be = e + s * (komisi / 100 + slip)
                    # Sama dengan #217: hanya di bar yang menyentuh 1R dan tutup di sisi untung level BE.
                    if s * (baik - e) >= r and s * (cl - be) > 0:
                        sl_kini = be if s * (be - sl_kini) > 0 else sl_kini
                hasil.append((masuk, s, round(sl, 6), round(tp, 6), x, [round(float(p), 6) for p in bagian], x > tutup))
        hari += dt.timedelta(days=1)
    return hasil


@pytest.fixture(scope="module")
def acak() -> pd.DataFrame:
    """Satu tahun data acak dengan gap dan 4% bar hilang. Musim panas, dingin dan minggu DST ikut."""
    rng = np.random.default_rng(5)
    df = mt5_palsu.bangkitkan("2010-01-01", "2011-01-20", seed=3)[["open", "high", "low", "close"]].assign(volume=1.0)
    gap = np.cumsum(np.where(rng.random(len(df)) < .3, rng.normal(0, .4, len(df)), 0))
    df[["open", "high", "low", "close"]] = df[["open", "high", "low", "close"]].add(gap, axis=0)
    return df[rng.random(len(df)) > .04]


@pytest.mark.parametrize("skenario", ["base", "biaya_stress"])
@pytest.mark.parametrize("strategi", [H1, H1T6])
def test_sama_dengan_acuan_independen(acak, strategi, skenario):
    # Akun besar dan tanpa rem mingguan: yang dibandingkan di sini aturan sinyal dan exit saja.
    cfg = replace(konfigurasi(skenario), initial_equity=1e7, weekly_loss_limit_r=None)
    bt = Backtest(acak, strategi(kalender_kosong(), PENEMUAN), cfg).run()
    t = tandai_terlambat(bt.trades_frame(), strategi)
    punya = [(r.entry_time.to_pydatetime(), r.side, round(bt.signals["sl"].iloc[acak.index.get_loc(r.entry_time) - 1], 6),
              round(r.tp, 6), r.exit_time.to_pydatetime(), [round(float(f["price"]), 6) for f in r.fills],
              r.tutup_terlambat) for r in t.itertuples()]
    harap = acuan(acak, strategi is H1T6, cfg.spread, cfg.slippage, cfg.commission_per_lot)
    assert punya == harap
    assert len(harap) > 60 and any(x[-1] for x in harap) and {x[1] for x in harap} == {1, -1}
    assert {len(x[5]) for x in harap} == {1, 2}


def test_tanpa_lookahead(acak):
    df = acak.iloc[:9000]
    penuh = H1(kalender_kosong(), PENEMUAN).generate(df.assign(session="ny", atr=hitung_atr(df)))
    letak = np.flatnonzero(penuh["side"])
    assert len(letak) > 15
    for i in letak:
        potong = df.iloc[: i + 1]
        akhir = H1(kalender_kosong(), PENEMUAN).generate(potong.assign(session="ny", atr=hitung_atr(potong)))
        pd.testing.assert_series_equal(akhir.iloc[-1], penuh.iloc[i])
    # Mengacak masa depan tidak mengubah sinyal yang sudah ada.
    i = letak[len(letak) // 2]
    ubah = df.copy()
    ubah.iloc[i + 1:, :4] += np.random.default_rng(1).normal(0, 30, len(df) - i - 1)[:, None]
    baru = H1(kalender_kosong(), PENEMUAN).generate(ubah.assign(session="ny", atr=hitung_atr(ubah)))
    pd.testing.assert_frame_equal(baru.iloc[: i + 1], penuh.iloc[: i + 1])


def test_tanpa_grid_averaging_atau_martingale(acak):
    cfg = konfigurasi("biaya_stress")
    bt = Backtest(acak, H1(kalender_kosong(), PENEMUAN), cfg).run()
    t = bt.trades_frame()
    assert len(t) > 60
    assert t["entry_time"].dt.tz_convert("Asia/Jakarta").dt.date.is_unique            # satu entry per hari
    assert (t["entry_time"].iloc[1:].to_numpy() > t["exit_time"].iloc[:-1].to_numpy()).all()  # satu posisi
    modal = [10_000.0, *t["equity_after"].iloc[:-1]]
    puncak = max(modal)
    assert (t["risk_usd"].to_numpy() <= 0.005 * np.array(modal) + 1e-9).all()
    for r, m in zip(t.itertuples(), modal):
        assert sum(f["lot"] for f in r.fills) == pytest.approx(r.lot)                  # lot hanya berkurang
        assert np.isfinite(r.sl) and r.risk_dist > 0
        biaya = cfg.commission_per_lot + cfg.slippage * 100
        penuh, _ = size_position(m, r.risk_dist, 0.5, cost_per_lot=biaya)
        setengah, _ = size_position(m / 2, r.risk_dist, 0.5, cost_per_lot=biaya)
        assert r.lot in (penuh, setengah)
        if m > 0.9 * puncak and r.lot != penuh:
            assert r.lot == setengah  # hanya bila drawdown 10% belum pulih


# ------------------------------------------------------------------ percobaan dan CLI
def test_kriteria_dan_isi_laporan(acak):
    hasil, trades = jalankan(acak, "H1", "penemuan", kal.muat(FIXTURE))
    assert set(hasil) == {"base", "biaya_stress"}
    for skenario, r in hasil.items():
        t = trades[skenario]
        assert r["summary"]["trades"] == len(t) < 200 and not r["trading_plan_s8"]["lolos"]
        assert any(x == f"jumlah trade {len(t)} < 200" for x in r["trading_plan_s8"]["alasan"])
        assert r["hari"]["sinyal"] == r["sinyal"] == len(t) + sum(r["sinyal_dilewati"].values())
        assert all(v >= 0 for v in r["sinyal_dilewati"].values()) and r["sinyal_dilewati"]["bar_entry_hilang"] > 0
        assert r["tutup_terlambat"] == t["tutup_terlambat"].sum() > 0
        k = r["keterangan"]
        assert k["buy"]["trades"] + k["sell"]["trades"] == len(t)
        assert k["sebelum_20_mar_2015"]["trades"] == len(t) and k["sejak_20_mar_2015"] == {"trades": 0}
        assert k["sebelum_20_mar_2015"]["expectancy_r"] == pytest.approx(r["summary"]["expectancy_r"])


def test_tanpa_trade_tetap_menghasilkan_laporan():
    hasil, _ = jalankan(pasar(DINGIN, 0.0), "H1-T6", "penemuan", kalender_kosong())
    assert hasil["biaya_stress"]["trading_plan_s8"] == {"lolos": False, "alasan": ["tidak ada trade"]}


SHA_KODE = "a" * 40
IZIN = cli.IZIN_AWALAN + "pull/0#sintetis"


@pytest.fixture
def paket(tmp_path, monkeypatch):
    """Berkas sintetis lengkap, dengan kunci kalender dan SHA kode tiruan supaya alur `run` bisa diuji."""
    data = mt5_palsu.tulis(tmp_path / "sintetis.csv", mt5_palsu.bangkitkan("2010-01-01", "2010-12-20"))
    k = tmp_path / "k.json"
    k.write_text(json.dumps(isi_kalender(status="RESMI")), encoding="utf-8")
    monkeypatch.setattr(kal, "KALENDER_SHA256", cli.sha256_file(k))
    monkeypatch.setattr(cli, "code_identity", lambda: {"git_commit": SHA_KODE, "xauusd_dirty": False})
    return {"--strategi": "H1", "--tahap": "penemuan", "--data": str(data), "--source-tz": "NY+7", "--kalender": str(k),
            "--sha-kode": SHA_KODE, "--sha-data": cli.sha256_file(data), "--izin": IZIN, "--out": str(tmp_path / "out")}


def argumen(p: dict) -> list[str]:
    return ["run", *(x for kv in p.items() for x in kv)]


def test_run_tertutup_sebelum_u3_ada(paket, monkeypatch, capsys):
    monkeypatch.setattr(kal, "KALENDER_SHA256", None)
    monkeypatch.setattr(cli, "load_csv", lambda *a, **k: pytest.fail("data tidak boleh dibuka"))
    assert cli.main(argumen(paket)) == 1
    assert "MENUNGGU U3" in capsys.readouterr().err and not Path(paket["--out"]).exists()


def test_run_dan_verify(paket, tmp_path, capsys):
    assert cli.main(argumen(paket)) == 0
    teks = capsys.readouterr().out
    m = json.loads((tmp_path / "out" / "manifest.json").read_text(encoding="utf-8"))
    assert m["status"] == "SELESAI" and m["rencana_sha"].startswith("5395e35") and "biaya_stress (penentu §8)" in teks
    assert (tmp_path / "out" / "trade_biaya_stress.csv").is_file()
    periksa = ["verify", "--manifest", str(tmp_path / "out" / "manifest.json"), "--data", paket["--data"],
               "--kalender", paket["--kalender"]]
    assert cli.main(periksa) == 0 and "VERIFIKASI: COCOK" in capsys.readouterr().out
    # Run kedua ke folder yang sama ditolak, dan hasil lama tidak tersentuh.
    assert cli.main(argumen(paket)) == 1 and "satu run per strategi per tahap" in capsys.readouterr().err
    m["results"]["base"]["sinyal"] += 1
    (tmp_path / "out" / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    assert cli.main(periksa) == 1 and "TIDAK COCOK" in capsys.readouterr().out


@pytest.mark.parametrize("ubah,pesan", [
    ({"--sha-kode": "b" * 40}, "SHA kode"), ({"--sha-data": "0" * 64}, "SHA-256 data"),
    ({"--izin": "ya"}, "izin tertulis"), ({"--kalender": str(FIXTURE)}, "SHA-256 kalender"),
    ({"--tahap": "validasi"}, "di luar tahap validasi"), ({"--tahap": "holdout"}, "di luar tahap holdout"),
    ({"--source-tz": "UTC"}, "JANGAN LANJUT")])
def test_run_berhenti_bila_syarat_tidak_cocok(paket, ubah, pesan, monkeypatch, capsys):
    monkeypatch.setattr(cli, "jalankan", lambda *a: pytest.fail("run tidak boleh dimulai"))
    assert cli.main(argumen({**paket, **ubah})) == 1
    assert pesan in capsys.readouterr().err and not Path(paket["--out"]).exists()


@pytest.mark.parametrize("kotor", [True, None])
def test_kode_yang_berubah_lokal_ditolak(paket, kotor, monkeypatch, capsys):
    monkeypatch.setattr(cli, "code_identity", lambda: {"git_commit": SHA_KODE, "xauusd_dirty": kotor})
    assert cli.main(argumen(paket)) == 1 and "perubahan lokal" in capsys.readouterr().err


def test_kalender_sintetis_ditolak_walau_sha_cocok(paket, monkeypatch, capsys):
    monkeypatch.setattr(kal, "KALENDER_SHA256", cli.sha256_file(FIXTURE))
    assert cli.main(argumen({**paket, "--kalender": str(FIXTURE)})) == 1
    assert "kalender sintetis" in capsys.readouterr().err


def test_run_yang_berhenti_di_tengah_tercatat_tanpa_angka(paket, tmp_path, monkeypatch):
    def putus(*a):
        raise RuntimeError("listrik padam")
    monkeypatch.setattr(cli, "jalankan", putus)
    with pytest.raises(RuntimeError):
        cli.main(argumen(paket))
    m = json.loads((tmp_path / "out" / "manifest.json").read_text(encoding="utf-8"))
    assert m["status"] == "DIMULAI" and "results" not in m
