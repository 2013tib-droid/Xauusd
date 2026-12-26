"""Jeda harian 17:15 New York sebelum 21 Sep 2015 (jadwal COMEX lama), tes penulis.

Ini tes PENULIS, bukan bukti independen. Semua harga sintetis dan rata; tidak ada data
pasar. Tanggal perubahannya sendiri TIDAK dibuktikan di sini: sumbernya ringkasan mesin
pencari, dan teks asli CME belum dibaca (lihat docstring xauusd/cekdata.py).

Jam ramai sintetis jatuh di 09:00 New York, jadi zona yang salah ±1 jam tetap lolos cek
jam puncak. STOP di kasus itu harus datang dari celahnya.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from xauusd import cekdata
from xauusd.data import server_to_utc, utc_to_server

NY = "America/New_York"
M15 = pd.Timedelta(minutes=15)
LAMA, BARU = 17 * 60 + 15, 17 * 60
GANTI = "2015-09-21"
SEKARANG = "2020-01-05"


def _utc(awal, akhir, ganti, lama=LAMA) -> pd.DatetimeIndex:
    """Bar M15: tutup di menit `lama` sebelum tanggal `ganti`, lalu 17:00; buka lagi 18:00."""
    idx = pd.date_range(awal, akhir, freq="15min", tz=NY, inclusive="left").tz_convert("UTC")
    ny = idx.tz_convert(NY)
    menit, hari = ny.hour * 60 + ny.minute, ny.day_of_week
    tutup = np.where(ny < pd.Timestamp(ganti, tz=NY), lama, BARU)
    pagi, malam = menit < tutup, menit >= 18 * 60
    return idx[((hari < 4) & (pagi | malam)) | ((hari == 4) & pagi) | ((hari == 6) & malam)]


def _df(idx_utc) -> pd.DataFrame:
    lebar = np.where(idx_utc.tz_convert(NY).hour == 9, 2.0, 0.5)
    return pd.DataFrame({"open": 1200.0, "high": 1200 + lebar, "low": 1199.5, "close": 1200.0},
                        index=idx_utc)


class Berkas:
    """Berkas bayangan: jam di berkas `stempel`, dibaca sebagai zona mana pun tanpa CSV."""

    def __init__(self, idx_utc, stempel="UTC", geser=pd.Timedelta(0)):
        self.df = _df(idx_utc)
        self.hasil = {}
        self.server = pd.DatetimeIndex(utc_to_server(idx_utc, stempel)).tz_localize(None) + geser

    def baca(self, tz):
        utc = pd.DatetimeIndex(server_to_utc(self.server, tz))
        ok = ~utc.isna()
        return self.df[ok].set_axis(utc[ok])

    def cek(self, tz):
        if tz not in self.hasil:
            self.hasil[tz] = cekdata.cek_zona(self.baca(tz), tz, M15)
        return self.hasil[tz]

    def zona(self, tz):
        tahun = (self.server[-1] - self.server[0]).days / 365.25
        lain = [self.cek(z) for z in cekdata.KANDIDAT if z != tz]
        return cekdata.temuan_zona(self.cek(tz), tahun, lain)


JADWAL = {"17:15 lalu 17:00": GANTI, "17:00 terus": "2000-01-01"}


@pytest.fixture(scope="module", params=JADWAL.values(), ids=JADWAL.keys())
def dekade(request):
    return _utc("2010-01-03", "2020-01-01", request.param)


# ------------------------------------------------- 2010–2019: zona benar lolos


def test_utc_dipilih_otomatis_dan_tidak_ditolak(dekade, tmp_path, capsys):
    path = tmp_path / "utc.csv"
    df = _df(dekade)
    df.insert(0, "datetime", dekade.tz_localize(None))
    df.to_csv(path, index=False)
    assert cekdata.main(["--data", str(path), "--now", SEKARANG]) == 0  # tanpa --source-tz
    keluaran = capsys.readouterr().out
    assert "Paling cocok: UTC" in keluaran and "JANGAN LANJUT" not in keluaran

    # Hitungan di keluaran dibandingkan dengan jadwal yang dibuat, bukan dengan kode cekdata.
    ny = dekade.tz_convert(NY)
    hari = ny.normalize()[(ny.day_of_week < 4) & (ny.hour == 16) & (ny.minute == 45)]
    sebelum = int((hari < pd.Timestamp(GANTI, tz=NY)).sum())
    sesudah = len(hari) - sebelum
    lama = bool(((ny.hour == 17) & (ny.minute == 0)).any())
    baru_, lama_ = (0, sebelum) if lama else (sebelum, 0)
    assert f"Sebelum {GANTI}: {baru_} jeda mulai 17:00, {lama_} mulai 17:15, 0 jam lain." in keluaran
    assert f"Sejak {GANTI}: {sesudah} jeda mulai 17:00, 0 mulai 17:15, 0 jam lain." in keluaran


def test_utc_eksplisit_ok_tanpa_minggu_meleset(dekade):
    b = Berkas(dekade)
    c = b.cek("UTC")
    assert (c.offset_panas, c.offset_dingin, c.minggu_meleset) == (0, 0, [])
    assert b.zona("UTC").level == cekdata.OK


# --------------------------------------------------- 2010–2019: zona salah STOP


@pytest.mark.parametrize("stempel,geser,dibaca", [
    ("Europe/Athens", 0, "UTC"),
    ("Etc/GMT-2", 0, "UTC"),
    ("UTC", 1, "UTC"),
    ("UTC", -1, "UTC"),
    ("Europe/Athens", 0, "Etc/GMT-2"),
    ("Europe/Athens", 0, "Etc/GMT-3"),
    ("NY+7", 0, "Etc/GMT-2"),
    ("NY+7", 0, "Etc/GMT-3"),
])
def test_zona_salah_tetap_dihentikan(dekade, stempel, geser, dibaca):
    b = Berkas(dekade, stempel, pd.Timedelta(hours=geser))
    c = b.cek(dibaca)
    assert not cekdata._offset_benar(c)  # celahnya sendiri yang menolak, bukan jam puncak
    assert b.zona(dibaca).level == cekdata.STOP


def test_geser_satu_jam_lolos_puncak_jadi_hanya_celah_yang_menolak(dekade):
    for geser in (1, -1):
        assert Berkas(dekade, "UTC", pd.Timedelta(hours=geser)).cek("UTC").puncak_sesuai


@pytest.mark.parametrize("benar,salah", [("Europe/Athens", "NY+7"), ("NY+7", "Europe/Athens")])
def test_pasangan_athens_ny7_tetap_terbedakan(dekade, benar, salah):
    b = Berkas(dekade, benar)
    assert b.zona(benar).level == cekdata.OK
    assert b.zona(salah).level == cekdata.STOP


# --------------------------------------------- jam selain dua itu, dan sesudah tanggal


@pytest.mark.parametrize("menit", [16 * 60 + 15, 16 * 60 + 45, 17 * 60 + 30, 17 * 60 + 45])
def test_jam_lain_sebelum_tanggal_ditolak(menit):
    b = Berkas(_utc("2010-01-03", "2015-01-01", GANTI, lama=menit))
    assert b.cek("UTC").offset_panas == (menit - BARU) / 60
    assert b.zona("UTC").level == cekdata.STOP


@pytest.mark.parametrize("awal,akhir", [(GANTI, "2016-12-30"), ("2016-01-03", "2019-12-31")])
def test_1715_seluruhnya_sesudah_tanggal_ditolak(awal, akhir):
    b = Berkas(_utc(awal, akhir, "2030-01-01"))
    c = b.cek("UTC")
    assert (c.offset_panas, c.offset_dingin) == (0.25, 0.25)
    assert c.sumber == "jeda harian 17:00 New York"
    assert b.zona("UTC").level == cekdata.STOP


def test_1715_yang_tidak_pernah_berubah_ditolak():
    assert Berkas(_utc("2010-01-03", "2020-01-01", "2030-01-01")).zona("UTC").level == cekdata.STOP


# --------------------------------------------------------------- batas tanggal


@pytest.mark.parametrize("waktu,harapan", [
    ("2015-09-17 17:15", LAMA), ("2015-09-17 17:00", BARU),
    ("2015-09-20 17:15", LAMA), ("2015-09-20 17:00", BARU),
    ("2015-09-21 17:15", BARU), ("2015-09-21 17:00", BARU),
    ("2015-09-22 17:15", BARU), ("2015-09-22 17:00", BARU),
    # Hanya tepat 17:15: tidak ada toleransi.
    ("2015-09-17 17:14", BARU), ("2015-09-17 17:16", BARU), ("2015-09-17 17:10", BARU),
    ("2015-01-15 17:15", LAMA), ("2015-01-15 16:15", BARU), ("2015-01-15 18:15", BARU),
])
def test_harapan_jeda_di_batas(waktu, harapan):
    ts = pd.DatetimeIndex([pd.Timestamp(waktu, tz=NY).tz_convert("UTC")])
    assert cekdata._harapan_jeda(ts).tolist() == [harapan]


def test_batas_memakai_tanggal_new_york_bukan_utc():
    ts = pd.DatetimeIndex(["2015-09-20 23:59", "2015-09-21 00:00"]).tz_localize(NY).tz_convert("UTC")
    assert cekdata._sebelum_jeda_berubah(ts).tolist() == [True, False]


@pytest.mark.parametrize("ganti,meleset", [
    ("2015-09-17", []),            # sudah 17:00 sejak Kamis sebelumnya
    ("2015-09-20", []),            # sehari sebelum
    ("2015-09-21", []),            # tepat
    ("2015-09-22", ["2015-W39"]),  # Senin 21 Sep masih 17:15
    ("2015-09-29", ["2015-W39", "2015-W40"]),
])
def test_perubahan_di_sekitar_batas(ganti, meleset):
    c = Berkas(_utc("2015-03-01", "2016-03-01", ganti)).cek("UTC")
    assert (c.offset_panas, c.offset_dingin) == (0, 0)
    assert c.minggu_meleset == meleset


# -------------------------------------------------------------------- laporan


def test_laporan_menghitung_tiap_jam_mulai():
    idx = _utc("2015-08-30", "2015-10-04", "2015-09-24")  # Senin–Rabu 21–23 Sep masih 17:15
    ny = idx.tz_convert(NY)
    # 1 Sep: buang bar 17:00, jadi jedanya mulai 17:00. 2 Sep: buang juga 16:45.
    buang = ((ny.day == 1) & (ny.month == 9) & (ny.hour == 17)) | (
        (ny.day == 2) & (ny.month == 9) & ((ny.hour == 17) | ((ny.hour == 16) & (ny.minute == 45))))
    t = cekdata.cek_jadwal_jeda(_df(idx[~buang]), "UTC", M15)
    assert t.level == cekdata.INFO
    assert t.detail[0] == f"Sebelum {GANTI}: 1 jeda mulai 17:00, 10 mulai 17:15, 1 jam lain."
    assert t.detail[1] == f"Sejak {GANTI}: 5 jeda mulai 17:00, 3 mulai 17:15, 0 jam lain."
    assert any("dihitung bergeser" in d for d in t.detail)
    assert any("belum dicocokkan dengan teks asli CME" in d for d in t.detail)


def test_laporan_data_baru_tidak_menyebut_jadwal_lama():
    t = cekdata.cek_jadwal_jeda(_df(_utc("2018-01-07", "2018-03-01", GANTI)), "UTC", M15)
    assert len(t.detail) == 1 and t.detail[0].startswith(f"Sejak {GANTI}: ")


def test_laporan_tanpa_jeda_tidak_muncul():
    idx = pd.date_range("2014-01-06", "2014-01-10", freq="15min", tz="UTC")
    assert cekdata.cek_jadwal_jeda(_df(idx), "UTC", M15) is None


# ------------------------------------------------------------ batas yang diketahui


def test_geser_15_menit_hanya_tak_terlihat_sebelum_tanggal(dekade):
    """Akibat menerima dua jam: salah 15 menit tepat bisa tersamar di data lama saja.

    Semua kandidat berjarak jam penuh. Data 2010–2019 tetap menolaknya karena bagian
    sejak 21 Sep 2015 hanya menerima 17:00.
    """
    lama = bool((dekade.tz_convert(NY).hour == 17).any())
    geser = pd.Timedelta(minutes=-15 if lama else 15)
    assert Berkas(dekade, "UTC", geser).zona("UTC").level == cekdata.STOP
    hanya_lama = dekade[dekade < pd.Timestamp("2015-01-01", tz=NY)]
    assert cekdata._offset_benar(Berkas(hanya_lama, "UTC", geser).cek("UTC"))
