"""Riset H1 dan H1-T6: tiap aturan yang dikunci di rencana §2–§4 (`5395e35`) diuji dengan data sintetis.

Aturan jam di engine (urutan exit, bar tutup yang hilang) dihitung tangan di
`web/tests/engine_cases.json`, supaya Python dan JS memakai kasus yang sama.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mt5_palsu  # noqa: E402
from test_no_lookahead import assert_prefix_equal, cut_points, perturb, prepare  # noqa: E402

from xauusd import now, run  # noqa: E402
from xauusd.diagnostik import COST_SCENARIOS, scenario_config  # noqa: E402
from xauusd.engine import Backtest  # noqa: E402
from xauusd.riset_h1 import jalankan as j  # noqa: E402
from xauusd.riset_h1 import kalender as kal  # noqa: E402
from xauusd.riset_h1 import strategi as st  # noqa: E402
from xauusd.riset_h1.tahap import TAHAP, Ditolak, Tahap, periksa_bar, periksa_lengkap, periksa_urutan, terpilih  # noqa: E402
from xauusd.strategies import REGISTRY  # noqa: E402

AWAL = pd.Timestamp("2010-01-01", tz="UTC")
KOSONG = kal.Kalender(date(2009, 1, 1), date(2027, 1, 1), {}, [])
SELASA_PANAS, SELASA_DINGIN = "2012-07-10", "2012-01-10"
ATR = 4.0


def utc(teks: str) -> pd.Timestamp:
    return pd.Timestamp(teks, tz="UTC")


def jam_ms(teks: str) -> float:
    return utc(teks).timestamp() * 1000


# --------------------------------------------------------------- satu hari buatan
def hari(tanggal=SELASA_PANAS, dorong=2.0, ubah=(), hapus=()):
    """Satu hari M15 di sekitar 1600 dengan ATR tetap 4. `dorong` = close 14.45 - open 14.00 London.

    `ubah`: (jam London, kolom, harga). `hapus`: jam London yang bar-nya hilang."""
    lokal = pd.date_range(f"{tanggal} 00:00", periods=96, freq="15min", tz="Europe/London")
    df = pd.DataFrame({"open": 1600.0, "high": 1600.5, "low": 1599.5, "close": 1600.0}, index=lokal)
    df.loc[f"{tanggal} 14:45", "close"] = 1600.0 + dorong
    for pukul, kolom, harga in ubah:
        df.loc[f"{tanggal} {pukul}", kolom] = harga
    df = df.drop([lokal[lokal.get_loc(pd.Timestamp(f"{tanggal} {p}", tz="Europe/London"))] for p in hapus])
    df.index = df.index.tz_convert("UTC")
    return df.assign(atr=ATR)


@pytest.fixture
def bias(monkeypatch):
    """Tetapkan bias H4 dan H1; bawaannya keduanya naik."""
    nilai = {"4h": 1, "1h": 1}
    monkeypatch.setattr(st, "htf_bias", lambda df, tf: pd.Series(nilai[tf], index=df.index))
    return nilai


def sinyal(df, cls=st.H1, kalender=KOSONG, mulai=AWAL):
    s = cls(kalender, mulai)
    sig = s.generate(df)
    aktif = sig[sig["side"] != 0]
    assert len(aktif) <= 1
    return (aktif.iloc[0] if len(aktif) else None), s.status


# --------------------------------------------------------------- sinyal, dihitung tangan
@pytest.mark.parametrize(("dorong", "side", "sl"), [(2.0, -1, 1606.0), (-2.0, 1, 1594.0)])
def test_melawan_dorongan_dengan_sl_dasar(bias, dorong, side, sl):
    s, status = sinyal(hari(dorong=dorong))
    assert s.name == utc("2012-07-10 14:00")  # bar 15.00 London
    assert (s["side"], s["sl"], s["tp_rr"]) == (side, sl, 1.5)
    assert status.tolist() == ["sinyal"]


@pytest.mark.parametrize(("dorong", "kolom", "ujung", "sl"), [(2.0, "high", 1608.0, 1609.2), (-2.0, "low", 1592.0, 1590.8)])
@pytest.mark.parametrize("pukul", ["14:00", "14:15", "14:30", "14:45", "15:00"])
def test_sl_memakai_ujung_harga_1400_sampai_1515_bila_lebih_jauh(bias, dorong, kolom, ujung, sl, pukul):
    s, _ = sinyal(hari(dorong=dorong, ubah=[(pukul, kolom, ujung)]))
    assert s["sl"] == pytest.approx(sl)


@pytest.mark.parametrize("pukul", ["13:45", "15:15"])
def test_ujung_harga_di_luar_jendela_tidak_dipakai(bias, pukul):
    s, _ = sinyal(hari(ubah=[(pukul, "high", 1650.0)]))
    assert s["sl"] == 1606.0


@pytest.mark.parametrize(("dorong", "ada"), [(1.0, True), (0.99, False), (-1.0, True), (-0.99, False), (0.0, False)])
def test_ambang_dorongan_termasuk_batasnya(bias, dorong, ada):
    s, status = sinyal(hari(dorong=dorong))
    assert (s is not None) == ada
    assert status.iloc[0] == ("sinyal" if ada else "dorongan_kecil")


def test_ambang_dorongan_tidak_gugur_karena_pembulatan_float(bias):
    # 1601,3 - 1600,3 terbaca tepat 1,0 atau sedikit di bawahnya; keduanya harus diterima.
    for buka in np.round(np.arange(1590, 1610, 0.1), 1):
        df = hari(ubah=[("14:00", "open", buka), ("14:45", "close", round(buka + 1.0, 1))])
        assert sinyal(df)[0] is not None, buka


def test_dorongan_dari_open_1400_ke_close_1445_saja(bias):
    df = hari(dorong=0.0, ubah=[("14:15", "close", 1620.0), ("15:00", "open", 1620.0), ("13:45", "close", 1500.0)])
    assert sinyal(df)[1].iloc[0] == "dorongan_kecil"


@pytest.mark.parametrize(("h4", "h1", "ada"), [
    (1, 1, True), (-1, -1, True), (1, -1, False), (-1, 1, False), (0, 0, False), (1, 0, False), (0, -1, False)])
@pytest.mark.parametrize("dorong", [2.0, -2.0])
def test_bias_harus_sama_dan_tidak_netral_untuk_kedua_arah(bias, h4, h1, ada, dorong):
    bias.update({"4h": h4, "1h": h1})
    s, status = sinyal(hari(dorong=dorong))
    assert (s is not None) == ada
    assert status.iloc[0] == ("sinyal" if ada else "bias_tidak_searah")


@pytest.mark.parametrize(("tanggal", "ada"), [
    ("2012-07-09", True), ("2012-07-10", True), ("2012-07-11", True), ("2012-07-12", True),
    ("2012-07-13", False), ("2012-07-14", False), ("2012-07-15", False)])
def test_hanya_senin_sampai_kamis(bias, tanggal, ada):
    assert (sinyal(hari(tanggal))[0] is not None) == ada


@pytest.mark.parametrize("pukul", ["14:00", "14:15", "14:30", "14:45", "15:00"])
def test_bar_dorongan_atau_sinyal_hilang(bias, pukul):
    s, status = sinyal(hari(hapus=[pukul]))
    assert s is None and status.iloc[0] == "bar_1400_1500_hilang"


def test_bar_lain_yang_hilang_tidak_membatalkan_sinyal(bias):
    assert sinyal(hari(hapus=["13:45", "13:30", "09:00"]))[0] is not None


@pytest.mark.parametrize(("tanggal", "entry", "h1", "t6"), [
    (SELASA_PANAS, "14:15", "16:45", "15:45"),
    (SELASA_DINGIN, "15:15", "16:45", "16:45"),   # 16.45 London = 23.45 WIB
    ("2012-03-13", "15:15", "16:45", "16:45"),    # AS sudah DST, Inggris belum
    ("2012-10-30", "15:15", "16:45", "16:45"),    # Inggris sudah selesai DST, AS belum
])
def test_jam_entry_dan_tutup_mengikuti_london_dan_wib(bias, tanggal, entry, h1, t6):
    for cls, tutup in ((st.H1, h1), (st.H1T6, t6)):
        s, _ = sinyal(hari(tanggal), cls)
        assert s["entry_at"] == jam_ms(f"{tanggal} {entry}")
        assert s["exit_at"] == jam_ms(f"{tanggal} {tutup}")
    assert pd.Timestamp(f"{tanggal} 23:45", tz="Asia/Jakarta") == utc(f"{tanggal} 16:45")


def test_h1_t6_hanya_berbeda_di_jam_tutup(bias):
    a, b = sinyal(hari())[0], sinyal(hari(), st.H1T6)[0]
    assert a.drop("exit_at").equals(b.drop("exit_at")) and b["exit_at"] < a["exit_at"]


def test_pemanasan_30_hari_kalender(bias):
    assert [str(t.trade_mulai.date()) for t in TAHAP.values()] == ["2010-01-31", "2023-01-31", "2025-01-31"]
    entry = utc("2012-07-10 14:15")
    assert sinyal(hari(), mulai=entry)[0] is not None
    s, status = sinyal(hari(), mulai=entry + pd.Timedelta(minutes=1))
    assert s is None and status.iloc[0] == "pemanasan"


# --------------------------------------------------------------- kalender
def acara(jenis, tanggal, pukul="10:00", zona="America/New_York", **lain):
    return {"jenis": jenis, "tanggal": tanggal, "jam": pukul, "zona": zona, "sumber": "sintetis", **lain}


def isi_kalender(acara_=(), libur=(), dari="2009-01-01", sampai="2027-01-01"):
    return {"schema": kal.SCHEMA, "cakupan": {"dari": dari, "sampai": sampai},
            "libur": [{"tanggal": t, "jenis": k, "sumber": "sintetis"} for t, k in libur], "acara": list(acara_)}


def dilewati(tanggal, *acara_):
    return kal.baca(isi_kalender(acara_)).alasan_lewati(date.fromisoformat(tanggal))


@pytest.mark.parametrize(("jenis", "tanggal", "pukul", "lewati"), [
    ("PCE", "2024-11-27", "10:00", True),    # berakhir 10.15 New York = tepat jam entry
    ("PCE", "2024-11-27", "09:59", False),
    ("PCE", "2024-06-27", "08:30", False),
    ("CPI", "2012-07-10", "12:00", True),    # panas: 23.45 WIB = 12.45 New York
    ("CPI", "2012-07-10", "13:00", True),    # mulai 12.45, tepat di batas
    ("CPI", "2012-07-10", "13:01", False),
    ("PCE", "2012-03-13", "10:00", False),   # entry = 11.15 New York di minggu ini
    ("PCE", "2012-03-13", "11:00", True),
    ("FOMC", "2012-07-10", "14:00", False),
    ("FOMC", "2012-07-10", "12:30", True),
    ("FOMC", "2012-07-10", "13:15", True),   # 30 menit sebelum = 12.45
    ("FOMC", "2012-07-10", "13:16", False),
    ("FOMC", "2012-07-10", "09:15", True),   # 60 menit sesudah = 10.15
    ("FOMC", "2012-07-10", "09:14", False),
    ("KESAKSIAN_KETUA_FED", "2012-07-10", "09:30", False),  # sisa celah yang ditulis di §2.1
    ("PIDATO_KETUA_FED", "2012-07-10", "10:00", True),
])
def test_blackout_menyentuh_jendela_posisi(jenis, tanggal, pukul, lewati):
    assert dilewati(tanggal, acara(jenis, tanggal, pukul)) == ([jenis] if lewati else [])


def test_acara_di_zona_lain_jatuh_di_hari_yang_benar():
    # 00.00 Tokyo 11 Juli = 15.00 UTC 10 Juli, di tengah jendela posisi 10 Juli.
    a = acara("PIDATO_KETUA_FED", "2012-07-11", "00:00", "Asia/Tokyo")
    assert dilewati("2012-07-10", a) and not dilewati("2012-07-11", a)


def test_ketua_fed_tanpa_jam_dilewati_dan_acara_mendadak_tidak():
    tanpa_jam = acara("PIDATO_KETUA_FED", "2012-07-10", None)
    assert dilewati("2012-07-10", tanpa_jam) == ["PIDATO_KETUA_FED_TANPA_JAM"]
    mendadak = acara("PIDATO_KETUA_FED", "2012-07-10", diumumkan="HARI_YANG_SAMA", bukti_mendadak="siaran pers")
    tidak_jelas = acara("PIDATO_KETUA_FED", "2012-07-11", diumumkan="TIDAK_JELAS")
    k = kal.baca(isi_kalender([mendadak, tidak_jelas]))
    r = kal.rekap(k, date(2012, 7, 9), date(2012, 7, 16))
    assert (r["senin_kamis"], r["dilewati"]) == (4, 1)
    assert (r["acara_mendadak_tidak_dilewati"], r["acara_pengumuman_tidak_jelas"]) == (1, 1)
    assert k.alasan_lewati(date(2012, 7, 10)) == []


def test_acara_mendadak_tanpa_jam_mulai_tetap_dilewati():
    """Keputusan owner 25 Des 2026: pengecualian acara mendadak hanya untuk yang jam mulainya tercatat."""
    k = kal.baca(isi_kalender([acara("PIDATO_KETUA_FED", "2012-07-10", None, diumumkan="HARI_YANG_SAMA",
                                     bukti_mendadak="siaran pers")]))
    assert k.alasan_lewati(date(2012, 7, 10)) == ["PIDATO_KETUA_FED_TANPA_JAM"]
    assert k.acara_mendadak(date(2012, 7, 10)) == []


def test_libur_serta_24_dan_31_des():
    k = kal.baca(isi_kalender(libur=[("2012-08-27", "BANK_INGGRIS"), ("2012-11-22", "BURSA_AS_TUTUP_AWAL"),
                                     ("2012-09-03", "BURSA_AS_LIBUR")]))
    for t in ("2012-08-27", "2012-11-22", "2012-09-03", "2012-12-24", "2012-12-31"):
        assert k.alasan_lewati(date.fromisoformat(t)), t
    for t in ("2012-08-28", "2012-12-20", "2012-12-26"):
        assert not k.alasan_lewati(date.fromisoformat(t)), t


def test_hari_di_kalender_tidak_menghasilkan_sinyal(bias):
    k = kal.baca(isi_kalender(libur=[(SELASA_PANAS, "BURSA_AS_TUTUP_AWAL")]))
    s, status = sinyal(hari(), kalender=k)
    assert s is None and status.iloc[0] == "libur_atau_blackout"


@pytest.mark.parametrize("rusak", [
    {"schema": "lain"},
    {"cakupan": {"dari": "2010-01-01"}},
    {"cakupan": {"dari": "2012-01-01", "sampai": "2012-02-01"}},              # acara di luar cakupan
    {"acara": [acara("ISM", "2012-07-10")]},
    {"acara": [acara("CPI", "2012-07-10", None)]},                            # rilis wajib punya jam
    {"acara": [acara("CPI", "2012-07-10", "8:30 AM")]},
    {"acara": [acara("CPI", "2012-07-10", zona="New York")]},
    {"acara": [acara("CPI", "2012-07-10", sumber="")]},
    {"acara": [acara("CPI", "2012-07-32")]},
    {"acara": [{k: v for k, v in acara("PIDATO_KETUA_FED", "2012-07-10").items() if k != "jam"}]},
    {"acara": [acara("PIDATO_KETUA_FED", "2012-07-10", diumumkan="HARI_YANG_SAMA")]},  # tanpa bukti
    {"acara": [acara("PIDATO_KETUA_FED", "2012-07-10", diumumkan="mungkin")]},
    {"acara": [acara("CPI", "2012-07-10")] * 2},
    {"libur": [{"tanggal": "2012-07-10", "jenis": "LAIN", "sumber": "x"}]},
    {"libur": [{"tanggal": "2012-07-10", "jenis": "BURSA_AS_LIBUR"}]},
    {"libur": [{"tanggal": "2012-07-10", "jenis": "BURSA_AS_LIBUR", "sumber": "x"}] * 2},
])
def test_kalender_yang_perlu_ditebak_ditolak(rusak):
    with pytest.raises(kal.KalenderTidakSah):
        kal.baca({**isi_kalender([acara("CPI", "2012-07-10")]), **rusak})


def kalender_lengkap():
    """Satu acara tiap jenis tiap tahun, di Jumat atau jam yang tidak mengganggu H1."""
    acara_, libur = [], []
    for t in range(2010, 2027):
        acara_ += [acara(x, f"{t}-02-03", "08:30") for x in kal.JENDELA]
        libur += [(f"{t}-05-03", "BANK_INGGRIS"), (f"{t}-07-04", "BURSA_AS_LIBUR")]
    return isi_kalender(acara_, libur, "2010-01-01", "2026-12-01")


def test_cakupan_kalender():
    isi = kalender_lengkap()
    for t in TAHAP.values():
        kal.baca(isi).periksa_cakupan(t.mulai.date(), t.akhir.date())
    tanpa_pce_2014 = {**isi, "acara": [a for a in isi["acara"]
                                       if not (a["jenis"] == "PCE" and a["tanggal"].startswith("2014"))]}
    with pytest.raises(kal.KalenderTidakSah, match="PCE 2014"):
        kal.baca(tanpa_pce_2014).periksa_cakupan(date(2010, 1, 1), date(2020, 1, 1))
    with pytest.raises(kal.KalenderTidakSah, match="BURSA_AS 2011"):
        kal.baca({**isi, "libur": [x for x in isi["libur"] if x["tanggal"] != "2011-07-04"]}).periksa_cakupan(
            date(2010, 1, 1), date(2020, 1, 1))
    with pytest.raises(kal.KalenderTidakSah, match="tidak menutup"):
        kal.baca(isi).periksa_cakupan(date(2025, 1, 1), date(2026, 12, 2))
    with pytest.raises(kal.KalenderTidakSah, match="di luar cakupan"):
        kal.baca(isi).alasan_lewati(date(2026, 12, 1))


def test_kalender_yang_belum_ada_menghentikan_run(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(kal, "KALENDER_RESMI", tmp_path / "belum.json")
    with pytest.raises(kal.KalenderTidakSah, match="KALENDER BELUM ADA"):
        kal.muat()
    assert kal.main([]) == 1 and "DITOLAK" in capsys.readouterr().err


# --------------------------------------------------------------- kalender asli (U3)
def test_kalender_asli_menutup_semua_tahap_dan_jumlahnya_wajar():
    k = kal.muat()
    for t in TAHAP.values():
        k.periksa_cakupan(t.mulai.date(), t.akhir.date())
    n = {}
    for a in k.acara:
        n[a.jenis, a.tanggal.year] = n.get((a.jenis, a.tanggal.year), 0) + 1
    for th in range(2010, 2026):
        # 2019 dan 2025: rilis tertunda atau digabung karena pemerintah AS tutup.
        for j in ("CPI", "NFP", "PPI", "RETAIL_SALES", "PCE"):
            assert n[j, th] == 12 or (th in (2019, 2025) and 10 <= n[j, th] <= 11), (j, th)
        assert n["FOMC", th] == (10 if th == 2020 else 8), th
        assert n["KESAKSIAN_KETUA_FED", th] >= 4, th  # dua laporan tengah tahunan, masing-masing dua sidang
    # Pidato yang hanya ada di arsip tahunan Fed, tidak di daftar JSON-nya: 13.30 New York.
    assert ("PIDATO_KETUA_FED", utc("2016-12-19 18:30")) in {(a.jenis, a.waktu) for a in k.acara}


@pytest.mark.parametrize(("hari_", "alasan"), [
    ("2024-11-27", ["PCE"]),                              # contoh di §2.1: PCE pukul 10.00 New York
    ("2024-10-31", []),                                   # PCE pukul 08.30, sudah lewat
    ("2011-06-22", ["FOMC"]),                             # pernyataan pukul 12.30 New York
    ("2024-09-18", []),                                   # FOMC pukul 14.00 tidak bertabrakan
    ("2024-07-09", ["KESAKSIAN_KETUA_FED"]),              # sidang pukul 10.00
    ("2012-07-18", ["KESAKSIAN_KETUA_FED_TANPA_JAM"]),    # sidang hari kedua, jamnya tidak tercatat
    ("2011-07-21", ["KESAKSIAN_KETUA_FED"]),              # daftar Fed menulis "Chiarman"
    ("2013-08-26", ["BANK_INGGRIS"]),
    ("2012-06-05", ["BANK_INGGRIS"]),                     # Jubilee, lewat proklamasi
    ("2022-09-19", ["BANK_INGGRIS"]),
    ("2025-01-09", ["BURSA_AS_LIBUR"]),                   # hari berkabung
    ("2024-07-03", ["BURSA_AS_TUTUP_AWAL"]),
    ("2013-07-03", ["BURSA_AS_TUTUP_AWAL"]),
    ("2025-12-24", ["BURSA_AS_TUTUP_AWAL", "24_31_DES"]),
    # Bukan dari berkas resmi, dimasukkan atas keputusan owner 26 Des 2026.
    ("2012-07-03", ["BURSA_AS_TUTUP_AWAL"]),
    ("2012-10-29", ["BURSA_AS_LIBUR"]),
    ("2012-10-30", ["BURSA_AS_LIBUR"]),
    ("2018-12-05", ["BURSA_AS_LIBUR"]),
])
def test_kalender_asli_di_tanggal_yang_diketahui(hari_, alasan):
    assert kal.muat().alasan_lewati(date.fromisoformat(hari_)) == alasan


def test_hanya_empat_hari_yang_bukan_dari_berkas_resmi():
    isi = json.loads(kal.KALENDER_RESMI.read_text(encoding="utf-8"))
    tanpa_url = [x for x in isi["libur"] + isi["acara"] if not x["sumber"].startswith("https://")]
    assert [x["tanggal"] for x in tanpa_url] == ["2012-07-03", "2012-10-29", "2012-10-30", "2018-12-05"]
    assert all(x["sumber"].startswith("bukan dari berkas resmi: ") for x in tanpa_url)


def test_rekap_kalender_asli_sama_dengan_laporan_ke_owner():
    r = kal.rekap(kal.muat(), date(2010, 1, 1), date(2026, 12, 1))
    assert [x["dilewati"] for x in r["per_tahun"].values()] == [
        27, 28, 30, 21, 23, 20, 20, 20, 23, 26, 26, 24, 23, 20, 24, 23, 14]
    assert (r["acara_mendadak_tidak_dilewati"], r["acara_pengumuman_tidak_jelas"]) == (0, 152)
    per_tahap = [kal.rekap(kal.muat(), t.trade_mulai.date(), t.akhir.date()) for t in TAHAP.values()]
    assert [(x["dilewati"], x["senin_kamis"]) for x in per_tahap] == [(237, 2070), (42, 401), (34, 381)]


# --------------------------------------------------------------- penjaga tahap dan urutan
@pytest.mark.parametrize(("tahap", "bar", "boleh"), [
    ("penemuan", "2010-01-01 00:00", True), ("penemuan", "2009-12-31 23:45", False),
    ("penemuan", "2019-12-31 23:45", True), ("penemuan", "2020-01-01 00:00", False),
    ("validasi", "2022-12-31 23:45", False), ("validasi", "2023-01-01 00:00", True),
    ("validasi", "2024-12-31 23:45", True), ("validasi", "2025-01-01 00:00", False),
    ("holdout", "2024-12-31 23:45", False), ("holdout", "2025-01-01 00:00", True),
    ("holdout", "2026-11-30 23:45", True), ("holdout", "2026-12-01 00:00", False),
])
def test_satu_bar_di_luar_tahap_ditolak(tahap, bar, boleh):
    t = TAHAP[tahap]
    index = pd.DatetimeIndex([t.mulai + pd.Timedelta(days=100), utc(bar)])
    if boleh:
        periksa_bar(index, t)
    else:
        with pytest.raises(Ditolak, match="1 bar di luar tahap"):
            periksa_bar(index, t)


@pytest.mark.parametrize("tahap", list(TAHAP))
@pytest.mark.parametrize("bar", ["2020-01-01", "2021-06-15", "2022-12-31 23:45"])
def test_2020_sampai_2022_ditolak_di_semua_tahap(tahap, bar):
    with pytest.raises(Ditolak):
        periksa_bar(pd.DatetimeIndex([utc(bar)]), TAHAP[tahap])


@pytest.mark.parametrize(("tahap", "awal", "akhir", "boleh"), [
    # Bar pertama dan terakhir yang wajar menurut jam pasar emas.
    ("penemuan", "2010-01-03 23:00", "2019-12-31 21:45", True), ("validasi", "2023-01-02 23:00", "2024-12-31 21:45", True),
    ("holdout", "2025-01-01 23:00", "2026-11-30 21:45", True),
    ("penemuan", "2010-01-04 23:45", "2019-12-28 00:00", True), ("penemuan", "2010-01-05 00:00", "2019-12-31 21:45", False),
    ("penemuan", "2010-01-03 23:00", "2019-12-27 23:45", False)])
def test_berkas_harus_menutup_seluruh_tahap(tahap, awal, akhir, boleh):
    index = pd.DatetimeIndex([utc(awal), utc(akhir)])
    if boleh:
        periksa_lengkap(index, TAHAP[tahap])
    else:
        with pytest.raises(Ditolak, match="tidak menutup seluruh tahap"):
            periksa_lengkap(index, TAHAP[tahap])


def hasil(e=0.2, dd=10.0, lolos=True):
    return {"lolos": lolos, "angka_mentah": {"expectancy_r": repr(e), "max_drawdown_pct": repr(dd)}}


@pytest.mark.parametrize(("t6", "calon"), [
    (hasil(0.25), "h1-t6"),                      # tepat 0,05R; 0.25 - 0.2 di float kurang dari 0.05
    (hasil(0.2499999999), "h1"),
    (hasil(0.40, dd=10.0000000001), "h1"),
    (hasil(0.40, dd=9.0), "h1-t6"),
    (hasil(0.40, dd=9.0, lolos=False), "h1"),
])
def test_h1_t6_menggantikan_h1_hanya_menurut_aturan(t6, calon):
    assert terpilih(hasil(), t6) == calon


def test_urutan_run():
    h1, t6 = ("h1", "penemuan"), ("h1-t6", "penemuan")
    periksa_urutan("h1", "penemuan", {})
    periksa_urutan("h1-t6", "penemuan", {h1: hasil()})
    periksa_urutan("h1", "validasi", {h1: hasil(), t6: hasil(lolos=False)})
    periksa_urutan("h1-t6", "validasi", {h1: hasil(), t6: hasil(0.3)})
    periksa_urutan("h1", "holdout", {h1: hasil(), t6: hasil(), ("h1", "validasi"): hasil()})
    for strategi, tahap, ada in [
        ("h1-t6", "penemuan", {}), ("h1-t6", "penemuan", {h1: hasil(lolos=False)}),
        ("h1", "validasi", {h1: hasil()}),                                   # H1-T6 belum dijalankan
        ("h1", "validasi", {h1: hasil(lolos=False), t6: hasil()}),
        ("h1", "validasi", {h1: hasil(), t6: hasil(0.3)}),                   # H1 tidak terpilih
        ("h1-t6", "validasi", {h1: hasil(), t6: hasil()}),
        ("h1", "holdout", {h1: hasil(), t6: hasil()}),
        ("h1", "holdout", {h1: hasil(), t6: hasil(), ("h1", "validasi"): hasil(lolos=False)}),
    ]:
        with pytest.raises(Ditolak):
            periksa_urutan(strategi, tahap, ada)


# --------------------------------------------------------------- lewat engine, data sintetis panjang
@pytest.fixture(scope="module")
def pasar():
    return mt5_palsu.bangkitkan("2010-01-04", "2011-01-01", seed=3)[["open", "high", "low", "close"]].assign(volume=1)


def uji(df, cls=st.H1, skenario="biaya_stress", mulai=AWAL):
    return Backtest(df, cls(KOSONG, mulai), scenario_config(j.konfigurasi(), COST_SCENARIOS[skenario])).run()


@pytest.mark.parametrize("cls", [st.H1, st.H1T6])
def test_trade_menuruti_jam_dan_batas_posisi(pasar, cls):
    bt = uji(pasar, cls)
    t = bt.trades_frame()
    assert len(t) >= 50 and set(t["side"]) == {1, -1}
    masuk, keluar = t["entry_time"].dt.tz_convert("Europe/London"), t["exit_time"].dt.tz_convert("Asia/Jakarta")
    assert set(masuk.dt.strftime("%H:%M")) == {"15:15"} and set(masuk.dt.weekday) <= {0, 1, 2, 3}
    assert masuk.dt.date.is_unique
    assert (keluar.dt.date == masuk.dt.date).all() and (keluar.dt.strftime("%H:%M") <= "23:45").all()
    # Batas 12 bar dan trailing 2R tidak pernah aktif (§2.1).
    assert set(t["exit_reason"]) <= {"sl", "tp", "be_stop", "jam_tutup"}
    assert {"sl", "jam_tutup"} <= set(t["exit_reason"]) and not t["tutup_terlambat"].any()
    if cls is st.H1T6:
        assert (t["exit_time"].dt.tz_convert("Europe/London").dt.strftime("%H:%M") <= "16:45").all()
    # SL paling dekat 1,5 x ATR dari close bar sinyal, TP 1,5R dari entry sebenarnya.
    i = pasar.index.get_indexer(t["entry_time"]) - 1
    awal = np.where(t["side"] == 1, t["entry"] - t["risk_dist"], t["entry"] + t["risk_dist"])
    jarak = np.abs(pasar["close"].to_numpy()[i] - awal)
    assert (jarak >= 1.5 * bt.df["atr"].to_numpy()[i] - 1e-6).all()
    slip = COST_SCENARIOS["biaya_stress"]["slippage"]
    assert np.abs(t["tp"] - t["entry"]).to_numpy() == pytest.approx(1.5 * (t["risk_dist"] + slip).to_numpy())


def test_di_musim_dingin_h1_t6_sama_dengan_h1(pasar):
    a, b = (uji(pasar, c).trades_frame() for c in (st.H1, st.H1T6))
    dingin = lambda t: t[t["entry_time"].dt.tz_convert("Europe/London").map(lambda x: x.dst()) == pd.Timedelta(0)]
    kolom = ["entry_time", "exit_time", "exit", "exit_reason"]  # lot ikut equity, jadi bisa berbeda
    assert len(dingin(a)) >= 10
    pd.testing.assert_frame_equal(dingin(a)[kolom].reset_index(drop=True), dingin(b)[kolom].reset_index(drop=True))
    assert not a[kolom].equals(b[kolom])


def test_bar_entry_dan_bar_tutup_yang_hilang(pasar):
    penuh = uji(pasar).trades_frame()
    hari_ = penuh["entry_time"].iloc[5]
    tanpa_entry = uji(pasar.drop(hari_))
    assert tanpa_entry.skipped_entry_time == 1
    assert hari_.date() not in {t.entry_time.date() for t in tanpa_entry.trades}

    x = penuh[penuh["exit_reason"] == "jam_tutup"].iloc[0]
    bt = uji(pasar.drop(x["exit_time"]))
    t = next(t for t in bt.trades if t.entry_time == x["entry_time"])
    assert t.tutup_terlambat and t.exit_time == x["exit_time"] + pd.Timedelta(minutes=15)


def test_bar_entry_hilang_sampai_luar_sesi_tetap_berlabel_benar(pasar):
    """Musim dingin: tanpa bar 15.15–15.45, bar berikutnya 23.00 WIB, di luar sesi, jadi engine tidak mencatatnya."""
    t = uji(pasar, mulai=TAHAP["penemuan"].trade_mulai).trades_frame()["entry_time"]
    entry = next(x for x in t if x.tz_convert("Asia/Jakarta").hour == 22)
    potong = pasar.drop([entry + k * pd.Timedelta(minutes=15) for k in range(3)])
    isi, _, _ = j.uji(potong, "h1", TAHAP["penemuan"], kal.baca(kalender_lengkap()))
    lewat = isi["biaya_stress"]["setup_dilewati"]
    assert (lewat["bar_entry_1515_hilang"], lewat["batas_rugi_posisi_terbuka_atau_data_habis"]) == (1, 0)


def test_data_habis_ditutup_di_close_bar_terakhir(pasar):
    x = uji(pasar).trades_frame().query("exit_reason == 'jam_tutup'").iloc[0]
    potong = pasar[pasar.index < x["exit_time"]]
    t = uji(potong).trades[-1]
    assert (t.exit_reason, t.exit_time, t.tutup_terlambat) == ("end_of_data", potong.index[-1], False)


def test_sinyal_tanpa_bar_entry_di_ujung_data_tetap_tercatat(pasar):
    entry = uji(pasar, mulai=TAHAP["penemuan"].trade_mulai).trades[0].entry_time
    isi, _, _ = j.uji(pasar[pasar.index < entry], "h1", TAHAP["penemuan"], kal.baca(kalender_lengkap()))
    x = isi["biaya_stress"]
    assert x["setup_dilewati"]["batas_rugi_posisi_terbuka_atau_data_habis"] == 1
    assert x["hari"]["sinyal"] == x["summary"]["trades"] + sum(x["setup_dilewati"].values())


@pytest.mark.parametrize("cls", [st.H1, st.H1T6])
def test_tanpa_lookahead(pasar, cls):
    df = pasar.iloc[:8000]
    penuh = cls(KOSONG, AWAL).generate(prepare(df))
    bar = np.flatnonzero(penuh["side"].to_numpy())
    assert len(bar) >= 10
    for k, t in enumerate(cut_points(df, extra=bar[:12].tolist())):
        for cara, ubah in (("potong", df.iloc[: t + 1]), ("perturbasi", perturb(df, t, k))):
            dapat = cls(KOSONG, AWAL).generate(prepare(ubah))
            for kolom in penuh:
                assert_prefix_equal(penuh[kolom], dapat[kolom], t, f"{kolom} {cara}@{t}")


def test_keputusan_engine_tidak_membaca_masa_depan(pasar):
    df = pasar.iloc[:8000]
    penuh = uji(df)
    for k, x in enumerate(penuh.trades[:12]):
        t = df.index.get_loc(x.exit_time)
        lain = uji(perturb(df, t, k))
        assert_prefix_equal(penuh.equity_curve, lain.equity_curve, t, f"equity@{t}")
        assert [y.exit for y in lain.trades if y.exit_time <= x.exit_time] == \
            [y.exit for y in penuh.trades if y.exit_time <= x.exit_time]


# --------------------------------------------------------------- pelaksana run
def test_konfigurasi_sesuai_rencana():
    c = scenario_config(j.konfigurasi(), COST_SCENARIOS["biaya_stress"])
    assert (c.initial_equity, c.risk_pct, c.min_lot, c.undersized_policy) == (10_000, 0.5, 0.01, "skip")
    assert (c.spread, c.commission_per_lot, c.slippage) == pytest.approx((0.375, 10.5, 0.10))
    assert (c.partial_at_r, c.partial_fraction, c.breakeven_at_r, c.max_entry_gap_atr) == (1, 0.5, 1, 0.3)
    assert (c.daily_loss_limit_r, c.weekly_loss_limit_r, c.drawdown_derisk_pct, c.drawdown_derisk_factor) == (2, 4, 10, 0.5)
    assert st.H1.entry_gap_limited and "ny" in c.sessions


def test_h1_tidak_tersedia_di_alat_lain(capsys):
    assert not set(st.STRATEGI) & set(REGISTRY)
    assert run.main(["--strategy", "h1", "--synthetic"]) != 0
    assert "tidak dikenal" in capsys.readouterr().err


IZIN = "https://github.com/2013tib-droid/Xauusd/pull/219#issuecomment-1"
SHA = "a" * 40


@pytest.fixture(scope="module")
def berkas(tmp_path_factory):
    d = mt5_palsu.bangkitkan("2010-01-04", "2010-09-01", seed=3)
    return mt5_palsu.tulis(tmp_path_factory.mktemp("h1") / "XAUUSD_M15.csv", d)


@pytest.fixture
def siap(tmp_path, monkeypatch):
    """Identitas kode dan kalender sintetis; kode = dict yang bisa diubah tes. Tahap penemuan dipendekkan
    supaya `berkas` menutupnya penuh."""
    monkeypatch.setattr(j, "HASIL", tmp_path / "hasil")
    monkeypatch.setattr(j, "TAHAP", {**TAHAP, "penemuan": Tahap("penemuan", AWAL, utc("2010-09-03"))})
    kode = {"git_commit": SHA, "xauusd_dirty": False}
    monkeypatch.setattr(j, "code_identity", lambda: dict(kode))
    path = tmp_path / "kalender.json"
    path.write_text(json.dumps(kalender_lengkap()))
    monkeypatch.setattr(kal, "KALENDER_RESMI", path)
    return kode


def argumen(berkas, strategi="h1", tahap="penemuan", **ganti):
    a = {"data": berkas, "source-tz": "NY+7", "strategi": strategi, "tahap": tahap, "izin": IZIN, "sha-kode": SHA,
         "sha-data": j.sha256_file(berkas), **ganti}
    return [x for k, v in a.items() if v is not None for x in (f"--{k}", str(v))]


def test_run_lengkap_dan_verify(berkas, siap, tmp_path, capsys, monkeypatch):
    assert j.main(argumen(berkas)) == 0
    teks = capsys.readouterr().out
    folder = tmp_path / "hasil" / "h1_penemuan"
    m = json.loads((folder / "manifest.json").read_text())
    assert m["status"] == "SELESAI" and m["izin"] == IZIN and m["window"]["trade_mulai"].startswith("2010-01-31")
    stress = m["results"]["biaya_stress"]
    assert "kriteria" in stress and "kriteria" not in m["results"]["base"]
    assert stress["summary"]["trades"] == sum(x["trades"] for x in stress["per_arah"].values()) > 0
    assert set(stress["per_rezim_lelang"]) == {"sebelum_2015-03-20"}
    # Tiap sinyal berakhir sebagai trade atau tercatat di salah satu alasan.
    assert stress["hari"]["sinyal"] == stress["summary"]["trades"] + sum(stress["setup_dilewati"].values())
    assert stress["setup_dilewati"]["batas_rugi_posisi_terbuka_atau_data_habis"] == 0
    assert stress["hari"]["pemanasan"] > 0
    assert "Verdict biaya_stress: GAGAL" in teks  # kurang dari 200 trade
    assert {p.name for p in folder.iterdir()} >= {"hari.csv", "trade_base.csv", "trade_biaya_stress.csv"}

    assert j.main(["--data", str(berkas), "--verify", str(folder / "manifest.json")]) == 0
    keluar = capsys.readouterr().out
    assert keluar.strip() == "REPRODUKSI: COCOK"  # tanpa angka hasil

    # Jatah satu run per strategi per tahap.
    assert j.main(argumen(berkas)) == 1 and "Satu run" in capsys.readouterr().err
    # Folder hasil tidak bisa dipindah untuk mendapat run kedua, juga dari folder kerja lain.
    with pytest.raises(SystemExit):
        j.main(argumen(berkas, out=tmp_path / "lain"))
    assert "--out" in capsys.readouterr().err
    monkeypatch.chdir(tmp_path)
    assert j.main(argumen(berkas)) == 1 and "Satu run" in capsys.readouterr().err
    # H1 gagal, jadi H1-T6 tidak boleh jalan.
    assert j.main(argumen(berkas, "h1-t6", sebelumnya=folder / "manifest.json")) == 1
    assert "h1 gagal di penemuan" in capsys.readouterr().err

    siap["git_commit"] = "b" * 40
    assert j.main(["--data", str(berkas), "--verify", str(folder / "manifest.json")]) == 1
    assert "SHA kode" in capsys.readouterr().err

    m["results"]["biaya_stress"]["kriteria"]["lolos"] = True
    (tmp_path / "ubah.json").write_text(json.dumps(m))
    with pytest.raises(Ditolak, match="digest"):
        j.baca_manifest(tmp_path / "ubah.json")


@pytest.mark.parametrize(("ganti", "pesan"), [
    ({"sha-kode": "b" * 40}, "SHA kode"), ({"sha-data": "0" * 64}, "SHA-256 data"),
    ({"izin": "sudah boleh"}, "--izin"), ({"tahap": "validasi"}, "butuh manifest h1 di penemuan"),
    ({"strategi": "h1-t6"}, "butuh manifest h1 di penemuan"), ({"source-tz": "UTC"}, "cekdata JANGAN LANJUT"),
])
def test_run_ditolak(berkas, siap, tmp_path, capsys, ganti, pesan):
    assert j.main(argumen(berkas, **ganti)) == 1
    keluar = capsys.readouterr()
    assert pesan in keluar.err and "trade" not in keluar.out
    assert not (tmp_path / "hasil").exists()


@pytest.mark.parametrize(("tahap", "h1", "t6", "pesan"), [
    # H1-T6 di penemuan: dibandingkan dengan run H1.
    ("penemuan", ("k", "d"), None, None),
    ("penemuan", ("k", "lain"), None, "h1 di penemuan memakai data lain"),
    ("penemuan", ("lain", "d"), None, "h1 di penemuan memakai SHA kode lain"),
    # Validasi: datanya memang lain, tetapi kedua run penemuan harus setara.
    ("validasi", ("p", "q"), ("p", "q"), None),
    ("validasi", ("p", "q"), ("p", "lain"), "data yang berbeda"),
    ("validasi", ("p", "q"), ("lain", "q"), "SHA kode yang berbeda"),
])
def test_run_yang_dibandingkan_harus_sama_kode_dan_datanya(monkeypatch, tahap, h1, t6, pesan):
    def manifest(path):
        kode, data = {"h1": h1, "h1-t6": t6}[path.name]
        return {"request": {"strategi": path.name, "tahap": "penemuan"}, "code": {"git_commit": kode},
                "input": {"sha256": data}, "results": {"biaya_stress": {"kriteria": {"lolos": True}}},
                "results_sha256": "x", "angka_mentah": {}}

    monkeypatch.setattr(j, "baca_manifest", manifest)
    paths = ["h1"] + (["h1-t6"] if t6 else [])
    if pesan is None:
        assert len(j._sebelumnya(paths, "k", "d", tahap)[0]) == len(paths)
    else:
        with pytest.raises(Ditolak, match=pesan):
            j._sebelumnya(paths, "k", "d", tahap)


def test_perubahan_lokal_dan_kalender_kosong_ditolak(berkas, siap, tmp_path, capsys, monkeypatch):
    for kotor in (True, None):
        siap["xauusd_dirty"] = kotor
        assert j.main(argumen(berkas)) == 1 and "perubahan lokal" in capsys.readouterr().err
    siap["xauusd_dirty"] = False
    monkeypatch.setattr(kal, "KALENDER_RESMI", tmp_path / "belum.json")
    assert j.main(argumen(berkas)) == 1 and "KALENDER BELUM ADA" in capsys.readouterr().err


def test_folder_hasil_bawaan_ada_di_repo():
    assert j.HASIL == Path(__file__).resolve().parents[1] / "data" / "diagnostics" / "riset_h1"


@pytest.mark.parametrize(("sejak", "sampai"), [("2010-06-01", "2010-09-01"), ("2010-01-04", "2010-07-01")])
def test_berkas_yang_hanya_memuat_sebagian_tahap_ditolak(siap, tmp_path, capsys, monkeypatch, sejak, sampai):
    f = mt5_palsu.tulis(tmp_path / "sebagian.csv", mt5_palsu.bangkitkan(sejak, sampai))
    monkeypatch.setattr(j.cekdata, "periksa", lambda *a: pytest.fail("cekdata tidak boleh sempat jalan"))
    assert j.main(argumen(f)) == 1
    assert "tidak menutup seluruh tahap penemuan" in capsys.readouterr().err
    assert not (tmp_path / "hasil").exists()


def test_berkas_dengan_bar_di_luar_tahap_ditolak_sebelum_cekdata(siap, tmp_path, capsys, monkeypatch):
    d = mt5_palsu.bangkitkan("2019-12-02", "2020-01-10")
    f = mt5_palsu.tulis(tmp_path / "campur.csv", d)
    monkeypatch.setattr(j.cekdata, "periksa", lambda *a: pytest.fail("cekdata tidak boleh sempat jalan"))
    assert j.main(argumen(f)) == 1
    assert "di luar tahap penemuan" in capsys.readouterr().err


def test_run_yang_berhenti_sebelum_ada_angka_boleh_diulang_sekali(berkas, siap, tmp_path, capsys, monkeypatch):
    def putus(*a):
        raise RuntimeError("mati listrik")

    with monkeypatch.context() as mp:
        mp.setattr(j, "uji", putus)
        with pytest.raises(RuntimeError):
            j.main(argumen(berkas))
        siap["git_commit"] = "b" * 40
        assert j.main(argumen(berkas, **{"sha-kode": "b" * 40})) == 1
        assert "SHA kode dan data yang sama" in capsys.readouterr().err
        siap["git_commit"] = SHA
        with pytest.raises(RuntimeError):
            j.main(argumen(berkas))
    assert j.main(argumen(berkas)) == 1  # berhenti dua kali: butuh izin baru
