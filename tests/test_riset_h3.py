"""Riset H3: tiap aturan yang dikunci di rencana §2–§5 dan §7 (`ace315d`) diuji dengan data sintetis.

Tidak ada harga atau angka DFII10 asli di sini. Angka imbal hasil dan libur federal di tes dibuat sendiri.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from datetime import date, timedelta
from math import inf
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mt5_palsu  # noqa: E402
from test_no_lookahead import assert_prefix_equal, cut_points, perturb, prepare  # noqa: E402

from xauusd import metrics  # noqa: E402
from xauusd.engine import Backtest  # noqa: E402
from xauusd.riset_h1 import jalankan as j1  # noqa: E402
from xauusd.riset_h1 import kalender as kal_h1  # noqa: E402
from xauusd.riset_h1.tahap import TAHAP, Ditolak, Tahap  # noqa: E402
from xauusd.riset_h3 import dfii10 as df10  # noqa: E402
from xauusd.riset_h3 import jalankan as j  # noqa: E402
from xauusd.riset_h3 import kalender as kal  # noqa: E402
from xauusd.riset_h3 import penilai as pn  # noqa: E402
from xauusd.riset_h3 import strategi as st  # noqa: E402
from xauusd.strategies import REGISTRY  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
AWAL = pd.Timestamp("2010-01-01", tz="UTC")
KOSONG = kal.untuk_h3(kal_h1.Kalender(date(2009, 1, 1), date(2027, 1, 1), {}, []))
FEDERAL = kal.LiburFederal(date(2009, 1, 1), date(2028, 1, 1), frozenset({date(2012, 7, 4), date(2012, 9, 3)}))
A, B = df10.VARIAN["h3-a"], df10.VARIAN["h3-b"]


def utc(teks: str) -> pd.Timestamp:
    return pd.Timestamp(teks, tz="UTC")


def tgl(teks: str) -> date:
    return date.fromisoformat(teks)


# --------------------------------------------------------------- DFII10 buatan
def angka(*isi):
    """Tiap isi: (tanggal, basis poin) atau (tanggal, basis poin, versi). Versi None = tidak diketahui."""
    hasil = []
    for tanggal, bp, *versi in isi:
        d, terbit = tgl(tanggal), FEDERAL.hari_terbit(tgl(tanggal))
        v = terbit if not versi else versi[0] and tgl(versi[0])
        boleh = None if v is None else df10.waktu_pakai(v, terbit)
        hasil.append(df10.Angka(d, None if v is None else bp, v, terbit, boleh))
    return hasil


# 9–13 Juli 2012 = Senin–Jumat, minggu tanpa libur.
def test_arah_dan_hari_pakai_minggu_biasa():
    h = df10.arah_harian(angka(("2012-07-06", 100), ("2012-07-09", 98), ("2012-07-10", 101), ("2012-07-13", 90)), A)
    assert h[tgl("2012-07-11")] == ("ada_arah", 1)    # angka Senin turun -> BUY Rabu
    assert h[tgl("2012-07-12")] == ("ada_arah", -1)   # angka Selasa naik -> SELL Kamis
    assert h[tgl("2012-07-17")] == ("ada_arah", 1)    # angka Jumat -> Selasa berikutnya
    assert set(h) == {tgl(f"2012-07-{x}") for x in (10, 11, 12, 17)}


@pytest.mark.parametrize(("bp", "hasil"), [
    (98, ("ada_arah", 1)), (102, ("ada_arah", -1)), (99, ("perubahan_kecil", 0)), (100, ("perubahan_kecil", 0)),
    (101, ("perubahan_kecil", 0))])
def test_ambang_h3a_termasuk_batasnya(bp, hasil):
    assert df10.arah_harian(angka(("2012-07-09", 100), ("2012-07-10", bp)), A)[tgl("2012-07-12")] == hasil


@pytest.mark.parametrize(("bp", "hasil"), [(95, ("ada_arah", 1)), (105, ("ada_arah", -1)), (96, ("perubahan_kecil", 0))])
def test_h3b_memakai_lima_pengamatan_sebelumnya(bp, hasil):
    seri = angka(("2012-07-05", 500), ("2012-07-06", 100), ("2012-07-09", 7), ("2012-07-10", 8), ("2012-07-11", 9),
                 ("2012-07-12", 10), ("2012-07-13", bp))
    assert df10.arah_harian(seri, B)[tgl("2012-07-17")] == hasil
    assert df10.arah_harian(seri[2:], B)[tgl("2012-07-17")] == ("pembanding_tidak_boleh_dipakai", 0)


def test_waktu_boleh_pakai_memakai_yang_lebih_lambat():
    a, b = angka(("2012-07-09", 1), ("2012-07-10", 1, "2012-07-13"))
    assert a.boleh_pakai == utc("2012-07-10 22:00") and not a.terlambat  # 18.00 New York musim panas
    assert b.boleh_pakai == utc("2012-07-13 22:00") and b.terlambat
    assert angka(("2012-01-09", 1))[0].boleh_pakai == utc("2012-01-10 23:00")
    # Muncul di ALFRED sebelum jadwal: jadwal tetap menang.
    d = angka(("2012-07-03", 1, "2012-07-04"))[0]
    assert d.terbit_jadwal == tgl("2012-07-05") and d.boleh_pakai == utc("2012-07-05 22:00")


@pytest.mark.parametrize(("pengamatan", "terbit", "entry"), [
    ("2012-07-03", "2012-07-05", "2012-07-06"),   # 4 Juli libur federal
    ("2012-08-31", "2012-09-04", "2012-09-05"),   # Jumat sebelum Labor Day
    ("2012-03-13", "2012-03-14", "2012-03-15"),   # AS sudah DST, Inggris belum
    ("2012-10-30", "2012-10-31", "2012-11-01"),   # Inggris sudah selesai DST, AS belum
])
def test_hari_terbit_dan_hari_entry(pengamatan, terbit, entry):
    a = angka((pengamatan, 1))[0]
    assert (a.terbit_jadwal, df10._entry_pertama(a.boleh_pakai)) == (tgl(terbit), tgl(entry))


def test_angka_yang_terbit_sesudah_entry_diabaikan():
    # Kantor Fed tutup mendadak: angka Senin dan Selasa baru muncul Kamis.
    seri = angka(("2012-07-06", 100), ("2012-07-09", 90, "2012-07-12"), ("2012-07-10", 120, "2012-07-12"))
    h = df10.arah_harian(seri, A)
    assert tgl("2012-07-11") not in h and tgl("2012-07-12") not in h
    assert h[tgl("2012-07-13")] == ("ada_arah", -1)  # dua angka baru sekaligus: yang terbaru saja


def test_pembanding_yang_terbit_terlambat_membatalkan_dan_tidak_diganti():
    seri = angka(("2012-07-06", 100), ("2012-07-09", 100, "2012-07-13"), ("2012-07-10", 80))
    h = df10.arah_harian(seri, A)
    assert h[tgl("2012-07-12")] == ("pembanding_tidak_boleh_dipakai", 0)
    assert tgl("2012-07-16") not in h  # angka lama yang datang belakangan bukan pengamatan terbaru
    # H3-B: juga untuk pengamatan di antaranya.
    lima = [("2012-07-05", 100), ("2012-07-06", 1), ("2012-07-09", 1, "2012-07-16"), ("2012-07-10", 1),
            ("2012-07-11", 1), ("2012-07-12", 50)]
    assert df10.arah_harian(angka(*lima), B)[tgl("2012-07-16")][0] == "pembanding_tidak_boleh_dipakai"
    lima[2] = ("2012-07-09", 1)
    assert df10.arah_harian(angka(*lima), B)[tgl("2012-07-16")] == ("ada_arah", 1)


def test_versi_tidak_diketahui_tidak_pernah_dipakai():
    seri = angka(("2012-07-06", 100), ("2012-07-09", 100, None), ("2012-07-10", 80), ("2012-07-11", 60))
    h = df10.arah_harian(seri, A)
    assert tgl("2012-07-11") not in h
    assert h[tgl("2012-07-12")][0] == "pembanding_tidak_boleh_dipakai"
    assert h[tgl("2012-07-13")] == ("ada_arah", 1)


@pytest.mark.parametrize(("versi", "status"), [("2012-07-12", "ada_arah"), ("2012-07-13", "angka_terlalu_tua")])
def test_umur_angka_paling_banyak_enam_hari(versi, status):
    # Pengamatan hari Sabtu tidak ada di data asli; dipakai di sini supaya umurnya bisa tepat enam hari.
    seri = angka(("2012-07-06", 100), ("2012-07-07", 90, versi))
    entry = {"2012-07-12": "2012-07-13", "2012-07-13": "2012-07-16"}[versi]  # umur 6 dan 9 hari
    assert df10.arah_harian(seri, A)[tgl(entry)][0] == status


def test_umur_tujuh_hari_ditolak():
    # Pengamatan Selasa yang baru muncul Senin berikutnya, jadi paling cepat dipakai Selasa.
    seri = angka(("2012-07-09", 100), ("2012-07-10", 90, "2012-07-16"))
    assert df10.arah_harian(seri, A)[tgl("2012-07-17")] == ("angka_terlalu_tua", 0)


@pytest.mark.parametrize(("sebelum", "varian", "status"), [
    ("2012-07-05", A, "ada_arah"), ("2012-07-04", A, "pengamatan_terlalu_berjauhan")])
def test_jarak_pengamatan_h3a(sebelum, varian, status):
    assert df10.arah_harian(angka((sebelum, 100), ("2012-07-10", 80)), varian)[tgl("2012-07-12")][0] == status


@pytest.mark.parametrize(("awal", "status"), [("2012-07-02", "ada_arah"), ("2012-07-01", "pengamatan_terlalu_berjauhan")])
def test_jarak_pengamatan_h3b(awal, status):
    seri = angka((awal, 100), *((f"2012-07-{x:02}", 100) for x in (9, 10, 11, 12)), ("2012-07-14", 80))
    assert df10.arah_harian(seri, B)[tgl("2012-07-17")][0] == status


def test_mengubah_angka_yang_belum_terbit_tidak_mengubah_masa_lalu():
    rng = np.random.default_rng(5)
    hari = [h.date() for h in pd.bdate_range("2012-01-02", "2012-06-29")]
    isi = [(str(d), int(rng.integers(0, 40)), *([str(FEDERAL.hari_terbit(d) + timedelta(days=int(rng.integers(1, 5))))]
                                             if rng.random() < 0.15 else [])) for d in hari]
    for varian in (A, B):
        penuh = df10.arah_harian(angka(*isi), varian)
        assert sum(s == "ada_arah" for s, _ in penuh.values()) > 30
        for batas in sorted(penuh)[5::9]:
            entry = df10.jam(batas, "09:00", "Europe/London")
            ganti = [(x[0], x[1] + 77, *x[2:]) if a.boleh_pakai > entry else x for x, a in zip(isi, angka(*isi))]
            lain = df10.arah_harian(angka(*ganti), varian)
            assert {k: v for k, v in penuh.items() if k <= batas} == {k: v for k, v in lain.items() if k <= batas}


# --------------------------------------------------------------- berkas ALFRED buatan
PENDEK = Tahap("penemuan", utc("2012-07-01"), utc("2012-07-21"))


def matriks(path, awal="2012-07-02", akhir="2012-07-20", ubah=(), versi_akhir=None):
    """Tiap pengamatan muncul di hari kerja berikutnya dan bertahan. `ubah`: (pengamatan, versi, teks)."""
    hari = [h.date() for h in pd.bdate_range(awal, akhir) if h.date() not in FEDERAL.tanggal]
    versi = [v for v in hari if str(v) <= (versi_akhir or akhir)]
    isi = {d: {v: f"{0.5 + k / 100:.2f}" if v >= FEDERAL.hari_terbit(d) else "" for v in versi}
           for k, d in enumerate(hari)}
    for d, v, teks in ubah:
        isi[tgl(d)][tgl(v)] = teks
    with Path(path).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["observation_date", *(f"DFII10_{v:%Y%m%d}" for v in versi)])
        w.writerows([d, *x.values()] for d, x in isi.items())
    return path


def muat(path, tahap=PENDEK):
    return {str(a.tanggal): a for a in df10.muat(path if isinstance(path, list) else [path], tahap, FEDERAL)}


def test_angka_pertama_yang_dipakai_dan_revisi_diabaikan(tmp_path):
    f = matriks(tmp_path / "a.csv", ubah=[("2012-07-09", "2012-07-11", "9.99"), ("2012-07-10", "2012-07-11", "."),
                                          ("2012-07-10", "2012-07-12", "0.77"), ("2012-07-10", "2012-07-13", "0.88")])
    a = muat(f)
    assert (a["2012-07-09"].bp, a["2012-07-09"].versi) == (54, tgl("2012-07-10"))  # revisi 9,99 diabaikan
    kosong_dulu = a["2012-07-10"]  # kosong di versi pertama, diisi kemudian
    assert (kosong_dulu.bp, kosong_dulu.versi, kosong_dulu.terlambat) == (77, tgl("2012-07-12"), True)
    assert "2012-07-20" not in a  # kosong di semua versi: bukan pengamatan


def test_angka_di_versi_tertua_dianggap_tidak_diketahui(tmp_path):
    a = muat(matriks(tmp_path / "a.csv", ubah=[("2012-07-02", "2012-07-02", "")]))
    assert a["2012-07-02"].versi == tgl("2012-07-03")
    f = tmp_path / "b.csv"
    f.write_text((tmp_path / "a.csv").read_text())
    baris = [x.split(",") for x in f.read_text().splitlines()]
    f.write_text("\n".join(",".join([x[0], *x[2:]]) for x in baris))  # versi 2 Juli dibuang
    b = muat(f)["2012-07-02"]
    assert (b.bp, b.versi, b.boleh_pakai) == (None, None, None)


def test_beberapa_berkas_digabung_seperti_satu(tmp_path):
    satu = matriks(tmp_path / "a.csv")
    baris = [x.split(",") for x in satu.read_text().splitlines()]
    for nama, potong in (("b.csv", slice(1, 6)), ("c.csv", slice(6, None))):
        (tmp_path / nama).write_text("\n".join(",".join([x[0], *x[potong]]) for x in baris))
    assert muat([tmp_path / "c.csv", tmp_path / "b.csv"]) == muat(satu)
    with pytest.raises(Ditolak, match="berkas lain"):
        muat([satu, tmp_path / "b.csv"])


@pytest.mark.parametrize(("teks", "bp"), [("1.5", 150), ("-0.29", -29), ("0.29", 29), (".57", 57), ("2", 200)])
def test_basis_poin_bulat(tmp_path, teks, bp):
    assert muat(matriks(tmp_path / "a.csv", ubah=[("2012-07-09", "2012-07-10", teks)]))["2012-07-09"].bp == bp


@pytest.mark.parametrize("rusak", ["0.123", "abc", "1,5", "nan", "1e2"])
def test_isi_rusak_ditolak_tanpa_mencetak_isinya(tmp_path, rusak):
    with pytest.raises(Ditolak) as e:
        muat(matriks(tmp_path / "a.csv", ubah=[("2012-07-09", "2012-07-10", rusak)]))
    assert rusak not in str(e.value) and "baris" in str(e.value)


@pytest.mark.parametrize(("ubah", "pesan"), [
    (lambda b: ["DATE" + b[0][16:], *b[1:]], "observation_date"),
    (lambda b: [b[0].replace("DFII10_20120703", "DGS10_20120703"), *b[1:]], "judul kolom"),
    (lambda b: [b[0].replace("DFII10_20120703", "DFII10_20120702"), *b[1:]], "ganda"),
    (lambda b: [*b, b[-1]], "ganda"),
    (lambda b: [*b[:-1], b[-1] + ",1.00"], "jumlah kolom"),
    (lambda b: [*b[:-1], "2012-13-01" + b[-1][10:]], "tidak sah"),
    (lambda b: [*b, "2012-07-23" + b[-1][10:]], "di luar tahap"),
    (lambda b: [b[0].replace("DFII10_20120720", "DFII10_20120723"), *b[1:]], "di luar tahap"),
    (lambda b: b[:6], "tidak menutup"),
    (lambda b: [b[0], *b[7:]], "tidak menutup"),
])
def test_berkas_yang_salah_ditolak(tmp_path, ubah, pesan):
    f = matriks(tmp_path / "a.csv")
    f.write_text("\n".join(ubah(f.read_text().splitlines())))
    with pytest.raises(Ditolak, match=pesan):
        muat(f)


def test_versi_sebelum_tanggal_pengamatan_ditolak(tmp_path):
    for n, versi in enumerate(("2012-07-06", "2012-07-02")):  # yang kedua juga versi tertua berkas
        with pytest.raises(Ditolak, match="sebelum tanggalnya"):
            muat(matriks(tmp_path / f"{n}.csv", ubah=[("2012-07-09", versi, "1.00")]))


# T5: angka 9 Juli sudah ada di versi 9 Juli. Angka pertama lainnya naik-turun 50 bp, jadi selalu ada arah.
NAIK_TURUN = [(str(d), str(FEDERAL.hari_terbit(d)), f"{1 + k % 2 / 2 + k // 5 / 10:.2f}")
              for k, d in enumerate(h.date() for h in pd.bdate_range("2012-07-02", "2012-07-19"))
              if d not in FEDERAL.tanggal]
T5 = ("2012-07-09", "2012-07-09", "3.00")


def test_t5_versi_sama_tanggal_dianggap_tidak_diketahui(tmp_path):
    biasa = muat(matriks(tmp_path / "a.csv", ubah=NAIK_TURUN))
    t5 = muat(matriks(tmp_path / "b.csv", ubah=[*NAIK_TURUN, T5]))
    d = tgl("2012-07-09")
    assert t5["2012-07-09"] == df10.Angka(d, None, None, tgl("2012-07-10"), None)
    assert biasa["2012-07-09"].versi == tgl("2012-07-10")
    assert {k: v for k, v in t5.items() if k != "2012-07-09"} == {k: v for k, v in biasa.items() if k != "2012-07-09"}


def test_t5_dihitung_dalam_batas_sepuluh_persen(tmp_path):
    def hitung(nama, *ubah):
        return df10.ketersediaan(list(muat(matriks(tmp_path / nama, ubah=ubah)).values()), FEDERAL)

    satu = hitung("a.csv", T5)
    assert satu["total"] == {"pengamatan": 13, "versi_tidak_diketahui": 1, "terlambat": 0,
                             "hari_kerja_tanpa_pengamatan": 0}
    df10.periksa_ketersediaan(satu)  # 1 dari 13
    dua = hitung("b.csv", T5, ("2012-07-12", "2012-07-12", "3.00"))
    assert dua["total"]["versi_tidak_diketahui"] == 2
    with pytest.raises(Ditolak, match="tidak dijalankan"):  # 2 dari 13
        df10.periksa_ketersediaan(dua)


@pytest.mark.parametrize(("varian", "tertahan", "sesudahnya"), [
    (A, ["2012-07-12"], "2012-07-13"),  # hanya pengamatan 10 Juli memakai 9 Juli
    # Pengamatan 10–13 dan 16 Juli: 9 Juli salah satu dari lima pengamatan sebelumnya.
    (B, ["2012-07-12", "2012-07-13", "2012-07-16", "2012-07-17", "2012-07-18"], "2012-07-19")])
def test_t5_tidak_memberi_trade_sebagai_d_atau_pembanding(tmp_path, varian, tertahan, sesudahnya):
    def arah(nama, *lain):
        isi = muat(matriks(tmp_path / nama, ubah=[*NAIK_TURUN, *lain]))
        return df10.arah_harian(list(isi.values()), varian)

    biasa, t5 = arah("a.csv"), arah("b.csv", T5)
    assert tgl("2012-07-11") in biasa and tgl("2012-07-11") not in t5  # sebagai D
    for hari in map(tgl, tertahan):
        assert biasa[hari][0] == "ada_arah" and t5[hari] == ("pembanding_tidak_boleh_dipakai", 0)
    assert t5[tgl(sesudahnya)] == biasa[tgl(sesudahnya)] and t5[tgl(sesudahnya)][0] == "ada_arah"


@pytest.mark.parametrize("revisi", [
    [("2012-07-10", "9.99")], [("2012-07-10", ""), ("2012-07-11", ".")], [("2012-07-10", "3.00"), ("2012-07-16", "0.10")]])
def test_t5_revisi_tidak_menghidupkan_angkanya(tmp_path, revisi):
    dasar = [*NAIK_TURUN, T5]
    ubah = [*dasar, *(("2012-07-09", v, teks) for v, teks in revisi)]
    a = muat(matriks(tmp_path / "a.csv", ubah=ubah))
    assert (a["2012-07-09"].bp, a["2012-07-09"].versi, a["2012-07-09"].boleh_pakai) == (None, None, None)
    assert a == muat(matriks(tmp_path / "b.csv", ubah=dasar))


def test_ketersediaan_menggabungkan_dua_sebab_dan_batasnya_termasuk():
    hari = [str(h.date()) for h in pd.bdate_range("2012-07-05", periods=20)]
    baik = [(d, 1) for d in hari]
    baik[0] = (hari[0], 1, None)
    baik[5] = (hari[5], 1, str(FEDERAL.hari_terbit(tgl(hari[5])) + timedelta(days=1)))
    k = df10.ketersediaan(angka(*baik), FEDERAL)
    assert k["total"] == {"pengamatan": 20, "versi_tidak_diketahui": 1, "terlambat": 1, "hari_kerja_tanpa_pengamatan": 0}
    assert k["terpenuhi"] and k["tidak_tersedia_pct"] == 10  # tepat 10% masih boleh
    df10.periksa_ketersediaan(k)
    baik[7] = (hari[7], 1, None)
    with pytest.raises(Ditolak, match="tidak dijalankan"):
        df10.periksa_ketersediaan(df10.ketersediaan(angka(*baik), FEDERAL))
    del baik[9]
    assert df10.ketersediaan(angka(*baik), FEDERAL)["total"]["hari_kerja_tanpa_pengamatan"] == 1


# --------------------------------------------------------------- libur federal dan kalender
def isi_federal(ubah=lambda x: x):
    libur = [{"tanggal": str(date(th, m, d) + timedelta(days=(7 - date(th, m, d).weekday()) % 7 if
                                                         date(th, m, d).weekday() >= 5 else 0)),
              "nama": "buatan", "sumber": "sintetis"}
             for th in range(2010, 2027) for m, d in ((1, 18), (2, 15), (5, 25), (7, 6), (9, 7), (10, 12), (11, 11),
                                                      (11, 26), (12, 25), (6, 19))]
    return ubah({"schema": kal.SCHEMA_FEDERAL, "cakupan": {"dari": "2010-01-01", "sampai": "2027-01-01"},
                 "libur": libur})


def test_libur_federal_diperiksa_ketat(tmp_path):
    f = kal.baca_federal(isi_federal())
    f.periksa_cakupan(date(2010, 1, 1), date(2026, 12, 1))
    with pytest.raises(kal_h1.KalenderTidakSah, match="cakupan"):
        f.periksa_cakupan(date(2010, 1, 1), date(2026, 12, 30))
    for rusak in (lambda x: x | {"schema": "lain"}, lambda x: x | {"libur": x["libur"] + x["libur"][:1]},
                  lambda x: x | {"libur": x["libur"][2:]},
                  lambda x: x | {"libur": [*x["libur"], {"tanggal": "2012-07-07", "nama": "a", "sumber": "b"}]},
                  lambda x: x | {"libur": [*x["libur"], {"tanggal": "2012-07-09", "nama": "a"}]}):
        with pytest.raises(kal_h1.KalenderTidakSah):
            kal.baca_federal(isi_federal(rusak))
    with pytest.raises(kal_h1.KalenderTidakSah, match="LIBUR FEDERAL BELUM ADA"):
        kal.muat_federal(tmp_path / "tidak_ada.json")


def test_daftar_libur_federal_sama_dengan_aturan_undang_undang():
    """Daftar OPM dihitung ulang dari 5 U.S.C. 6103 dan EO 11582 (Sabtu -> Jumat, Minggu -> Senin)."""
    def ke(th, bulan, hari, n):  # Senin/Kamis ke-n
        d = date(th, bulan, 1)
        return d + timedelta(days=(hari - d.weekday()) % 7 + 7 * (n - 1))

    harap = set()
    for th in range(2010, 2028):
        akhir_mei = date(th, 5, 31)
        tetap = [date(th, 1, 1), date(th, 7, 4), date(th, 11, 11), date(th, 12, 25)]
        tetap += [date(th, 6, 19)] if th >= 2021 else []  # Juneteenth sejak 17 Jun 2021
        harap |= {d + timedelta(days={5: -1, 6: 1}.get(d.weekday(), 0)) for d in tetap}
        harap |= {ke(th, 1, 0, 3), ke(th, 2, 0, 3), akhir_mei - timedelta(days=akhir_mei.weekday()),
                  ke(th, 9, 0, 1), ke(th, 10, 0, 2), ke(th, 11, 3, 4)}
    f = kal.muat_federal()
    assert f.tanggal == {d for d in harap if f.dari <= d < f.sampai} and len(f.tanggal) == 176
    # Jumat 31 Des 2010: libur tahun baru 2011 yang digeser. Angka Kamis terbit Senin.
    assert f.hari_terbit(date(2010, 12, 30)) == date(2011, 1, 3)
    for t in kal.TAHAP.values():
        f.periksa_cakupan(t.trade_mulai.date(), t.akhir.date())


def acara(jenis, tanggal, pukul="10:00", zona="Europe/London", **lain):
    return {"jenis": jenis, "tanggal": tanggal, "jam": pukul, "zona": zona, "sumber": "sintetis", **lain}


def baca_kalender(*acara_, libur=()):
    return kal.untuk_h3(kal_h1.baca({"schema": kal_h1.SCHEMA, "cakupan": {"dari": "2009-01-01", "sampai": "2027-01-01"},
                                     "libur": [{"tanggal": t, "jenis": k, "sumber": "sintetis"} for t, k in libur],
                                     "acara": list(acara_)}))


@pytest.mark.parametrize(("jenis", "pukul", "lewati"), [
    ("CPI", "08:44", False), ("CPI", "08:45", True), ("CPI", "10:30", True), ("CPI", "12:15", True),
    ("CPI", "12:16", False), ("FOMC", "07:59", False), ("FOMC", "08:00", True), ("FOMC", "12:30", True),
    ("FOMC", "12:31", False)])
def test_blackout_menyentuh_0900_sampai_1200_london(jenis, pukul, lewati):
    for hari in ("2012-07-10", "2012-01-10"):
        assert bool(baca_kalender(acara(jenis, hari, pukul)).alasan_lewati(tgl(hari))) == lewati


def test_acara_tanpa_jam_mendadak_dan_libur():
    hari = tgl("2012-07-10")
    pidato = "PIDATO_KETUA_FED"
    assert baca_kalender(acara(pidato, "2012-07-10", None)).alasan_lewati(hari) == [f"{pidato}_TANPA_JAM"]
    assert not baca_kalender(acara(pidato, "2012-07-10", None)).alasan_lewati(tgl("2012-07-11"))
    mendadak = acara(pidato, "2012-07-10", diumumkan="HARI_YANG_SAMA", bukti_mendadak="x")
    k = baca_kalender(mendadak)
    assert not k.alasan_lewati(hari) and len(k.acara_mendadak(hari)) == 1
    k = baca_kalender(libur=[("2012-07-10", "BANK_INGGRIS"), ("2012-07-11", "BURSA_AS_TUTUP_AWAL")])
    assert k.alasan_lewati(hari) and k.alasan_lewati(tgl("2012-07-11"))
    assert KOSONG.alasan_lewati(tgl("2012-12-24")) and KOSONG.alasan_lewati(tgl("2012-12-31"))


def test_rekap_kalender_asli_sama_dengan_rencana_35():
    k = kal.muat()
    dapat = {n: kal.rekap(k, t.trade_mulai.date(), t.akhir.date()) for n, t in TAHAP.items()}
    assert {n: (r["senin_jumat"], r["dilewati"]) for n, r in dapat.items()} == {
        "penemuan": (2587, 204), "validasi": (501, 33), "holdout": (477, 29)}


# --------------------------------------------------------------- sinyal di satu hari buatan
SELASA_PANAS, SELASA_DINGIN = "2012-07-10", "2012-01-10"


def hari_bar(tanggal=SELASA_PANAS, hapus=()):
    lokal = pd.date_range(f"{tanggal} 00:00", periods=96, freq="15min", tz="Europe/London")
    df = pd.DataFrame({"open": 1600.0, "high": 1600.5, "low": 1599.5, "close": 1600.0, "atr": 4.0}, index=lokal)
    df = df.drop([pd.Timestamp(f"{tanggal} {p}", tz="Europe/London") for p in hapus])
    df.index = df.index.tz_convert("UTC")
    return df


@pytest.fixture
def bias(monkeypatch):
    nilai = {"4h": 1, "1h": 1}
    monkeypatch.setattr(st, "htf_bias", lambda df, tf: pd.Series(nilai[tf], index=df.index))
    return nilai


def sinyal(df, tanggal=SELASA_PANAS, arah=1, kalender=KOSONG, mulai=AWAL, **lain):
    s = st.H3("h3-a", {tgl(tanggal): ("ada_arah", arah)} if arah else {}, kalender, mulai, **lain)
    sig = s.generate(df)
    aktif = sig[sig["side"] != 0]
    assert len(aktif) <= 1
    return (aktif.iloc[0] if len(aktif) else None), s.status.iloc[0]


@pytest.mark.parametrize(("tanggal", "jam_utc"), [
    (SELASA_PANAS, ("07:45", "08:00", "11:00")), (SELASA_DINGIN, ("08:45", "09:00", "12:00"))])
@pytest.mark.parametrize(("arah", "sl"), [(1, 1594.0), (-1, 1606.0)])
def test_sinyal_di_0845_london(bias, tanggal, jam_utc, arah, sl):
    s, status = sinyal(hari_bar(tanggal), tanggal, arah)
    bar, entry, tutup = (utc(f"{tanggal} {p}") for p in jam_utc)
    assert (s.name, s["side"], s["sl"], s["tp_rr"], status) == (bar, arah, sl, 1.5, "sinyal")
    assert (s["entry_at"], s["exit_at"]) == (entry.timestamp() * 1000, tutup.timestamp() * 1000)


@pytest.mark.parametrize(("h4", "h1", "ada"), [(1, 1, True), (-1, -1, True), (1, -1, False), (0, 0, False), (1, 0, False)])
@pytest.mark.parametrize("arah", [1, -1])
def test_bias_searah_dan_tidak_netral_untuk_kedua_arah(bias, h4, h1, ada, arah):
    bias.update({"4h": h4, "1h": h1})
    s, status = sinyal(hari_bar(), arah=arah)
    assert (s is not None) == ada and status == ("sinyal" if ada else "bias_tidak_searah")


def test_sebab_hari_dilewati(bias):
    assert sinyal(hari_bar(hapus=["08:45"]))[1] == "bar_0845_hilang"
    assert sinyal(hari_bar(hapus=["08:30", "07:00"]))[1] == "sinyal"
    assert sinyal(hari_bar(), arah=0)[1] == "tidak_ada_angka_baru"
    assert sinyal(hari_bar(), kalender=baca_kalender(libur=[(SELASA_PANAS, "BANK_INGGRIS")]))[1] == "libur_atau_blackout"
    assert sinyal(hari_bar(), mulai=utc("2012-07-10 08:00"))[1] == "sinyal"
    assert sinyal(hari_bar(), mulai=utc("2012-07-10 08:01"))[1] == "pemanasan"


def test_pembanding_hanya_mengganti_arah(bias):
    a, b = sinyal(hari_bar(), arah=-1)[0], sinyal(hari_bar(), arah=-1, selalu_buy=True)[0]
    assert (a["side"], b["side"], b["sl"]) == (-1, 1, 1594.0)
    assert a[["tp_rr", "entry_at", "exit_at"]].equals(b[["tp_rr", "entry_at", "exit_at"]])
    assert sinyal(hari_bar(), arah=0, selalu_buy=True)[0] is None


def test_candle_h1_yang_tutup_tepat_0900_belum_dipakai():
    df = mt5_palsu.bangkitkan("2012-06-01", "2012-07-11", seed=1)[["open", "high", "low", "close"]].assign(volume=1)
    for bar in (utc("2012-07-10 07:45"), utc("2012-01-10 08:45")):
        if bar not in df.index:
            continue
        lain = df.copy()
        lain.loc[bar - pd.Timedelta(minutes=45):bar, ["open", "high", "low", "close"]] += 500  # candle 08.00–09.00
        for tf in ("1h", "4h"):
            assert st.htf_bias(lain, tf)[bar] == st.htf_bias(df, tf)[bar]


# --------------------------------------------------------------- lewat engine, data sintetis panjang
@pytest.fixture(scope="module")
def pasar():
    return mt5_palsu.bangkitkan("2010-01-04", "2011-01-01", seed=3)[["open", "high", "low", "close"]].assign(volume=1)


def arah_acak(seed=7, sampai="2020-01-01"):
    rng = np.random.default_rng(seed)
    return {h.date(): ("ada_arah", int(rng.choice([1, -1]))) for h in pd.bdate_range("2010-01-04", sampai)}


ARAH = arah_acak()


def uji(df, skenario="biaya_stress", mulai=AWAL, arah=ARAH, **lain):
    return Backtest(df, st.H3("h3-a", arah, KOSONG, mulai, **lain), j.konfigurasi("penemuan", skenario)).run()


def test_trade_menuruti_jam_dan_batas_posisi(pasar):
    bt = uji(pasar)
    t = bt.trades_frame()
    assert len(t) >= 50 and set(t["side"]) == {1, -1}
    masuk, keluar = (t[k].dt.tz_convert("Europe/London") for k in ("entry_time", "exit_time"))
    assert set(masuk.dt.strftime("%H:%M")) == {"09:00"} and set(masuk.dt.weekday) == {0, 1, 2, 3, 4}
    assert masuk.dt.date.is_unique and (keluar.dt.date == masuk.dt.date).all()
    assert (keluar.dt.strftime("%H:%M") <= "12:00").all() and (keluar.dt.strftime("%H:%M") == "12:00").any()
    # Batas 12 bar jatuh tepat di 12.00, jadi tidak pernah menutup lebih awal; trailing 2R tidak pernah aktif.
    assert set(t["exit_reason"]) <= {"sl", "tp", "be_stop", "time_stop", "jam_tutup"}
    waktu = t["exit_reason"].isin(["time_stop", "jam_tutup"])
    assert (keluar[waktu].dt.strftime("%H:%M") == "12:00").all() and not t["tutup_terlambat"].any()
    assert (t["financing"] == 0).all()
    i = pasar.index.get_indexer(t["entry_time"]) - 1
    sl_awal = t["entry"] - t["side"] * t["risk_dist"]
    jarak = np.abs(pasar["close"].to_numpy()[i] - sl_awal)
    assert jarak.to_numpy() == pytest.approx(1.5 * bt.df["atr"].to_numpy()[i])
    assert np.abs(t["tp"] - t["entry"]).to_numpy() == pytest.approx(1.5 * (t["risk_dist"] + 0.10).to_numpy())


def test_bar_entry_hilang_tidak_memindahkan_entry(pasar):
    entry = uji(pasar).trades[5].entry_time
    bt = uji(pasar.drop(entry))
    assert bt.skipped_entry_time == 1 and entry.date() not in {t.entry_time.date() for t in bt.trades}


def test_bar_tengah_hilang_tidak_memperpanjang_posisi(pasar):
    x = next(t for t in uji(pasar).trades if t.exit_reason in ("time_stop", "jam_tutup"))
    bt = uji(pasar.drop(x.entry_time + pd.Timedelta(minutes=45)))
    y = next(t for t in bt.trades if t.entry_time == x.entry_time)
    assert (y.exit_time, y.exit_reason, y.tutup_terlambat) == (x.exit_time, "jam_tutup", False)


def test_tutup_terlambat_membayar_swap_dan_dicek_terhadap_berita(pasar):
    x = next(t for t in uji(pasar).trades if t.exit_reason in ("time_stop", "jam_tutup")
             and t.entry_time.weekday() == 0)
    besok = x.exit_time.normalize() + pd.Timedelta(days=1)
    potong = pasar[(pasar.index < x.exit_time) | (pasar.index >= besok)]
    for skenario, swap in (("base", 74.84), ("biaya_stress", 112.26)):
        t = uji(potong, skenario).trades_frame().query("tutup_terlambat")
        assert len(t) == 1 and t.iloc[0]["entry_time"] == x.entry_time
        sisa = t.iloc[0]["fills"][-1]["lot"]  # sebagian bisa sudah ditutup di 1R, sebelum pergantian hari
        assert t.iloc[0]["financing"] == pytest.approx(swap * sisa) and sisa > 0
    hari = str(x.entry_time.date())
    for pukul, n in (("12:00", 1), ("16:00", 1), ("11:45", 1), ("11:44", 0)):
        assert j._terkena_berita(t, baca_kalender(acara("CPI", hari, pukul))) == n


def test_tanpa_lookahead_harga(pasar):
    df = pasar.iloc[:8000]
    buat = lambda x: st.H3("h3-a", ARAH, KOSONG, AWAL).generate(prepare(x))
    penuh = buat(df)
    bar = np.flatnonzero(penuh["side"].to_numpy())
    assert len(bar) >= 10
    for k, t in enumerate(cut_points(df, extra=bar[:12].tolist())):
        for cara, ubah in (("potong", df.iloc[: t + 1]), ("perturbasi", perturb(df, t, k))):
            dapat = buat(ubah)
            for kolom in penuh:
                assert_prefix_equal(penuh[kolom], dapat[kolom], t, f"{kolom} {cara}@{t}")


# --------------------------------------------------------------- biaya, penilaian dan urutan
@pytest.mark.parametrize(("tahap", "skenario", "biaya"), [
    ("penemuan", "base", (0.25, 7.0, 0.0, 74.84)), ("penemuan", "biaya_stress", (0.375, 10.5, 0.10, 112.26)),
    ("validasi", "base", (0.55, 7.0, 0.0, 74.84)), ("holdout", "biaya_stress", (0.825, 10.5, 0.10, 112.26))])
def test_konfigurasi_sesuai_rencana(tahap, skenario, biaya):
    c = j.konfigurasi(tahap, skenario)
    c.validate()
    assert (c.spread, c.commission_per_lot, c.slippage, c.financing_per_lot_night) == pytest.approx(biaya)
    assert (c.initial_equity, c.risk_pct, c.min_lot, c.undersized_policy) == (10_000, 0.5, 0.01, "skip")
    assert (c.rollover_hour_utc, c.triple_weekday, c.time_stop_bars, c.max_entry_gap_atr) == (21, 2, 12, 0.3)
    assert (c.partial_at_r, c.partial_fraction, c.breakeven_at_r) == (1, 0.5, 1)
    assert (c.daily_loss_limit_r, c.weekly_loss_limit_r, c.drawdown_derisk_pct, c.drawdown_derisk_factor) == (2, 4, 10, 0.5)
    assert st.H3.entry_gap_limited


def frame(awal, akhir):
    w = [utc("2014-12-31 09:00")] * len(awal) + [utc("2015-01-01 00:00")] * len(akhir)
    return pd.DataFrame({"entry_time": w, "r": [*awal, *akhir]})


RINGKASAN = {"trades": 200, "profit_factor": 1.3, "max_drawdown_pct": 15.0, "expectancy_r": 0.151}


@pytest.mark.parametrize(("buruk", "boleh"), [(100, True), (101, False)])
def test_batas_ketersediaan_tepat_sepuluh_persen(buruk, boleh):
    hari = [str(h.date()) for h in pd.bdate_range("2012-01-02", periods=1000)]
    k = df10.ketersediaan(angka(*((h, 1, None) if i < buruk else (h, 1) for i, h in enumerate(hari))), FEDERAL)
    assert k["tidak_tersedia_pct"] == pytest.approx(buruk / 10) and k["terpenuhi"] is boleh


@pytest.mark.parametrize(("t", "lolos"), [(3.0, True), (float(np.nextafter(3.0, 0)), False)])
def test_batas_t(monkeypatch, t, lolos):
    monkeypatch.setattr(pn, "t_stat", lambda r: t)
    assert pn.nilai(frame([1.0, 0.5] * 50, [1.0, 0.5] * 50), RINGKASAN, "penemuan")["lolos"] is lolos


def test_selisih_pembulatan_tidak_mengubah_digest():
    """Teks alasan gagal ikut digest; beda di angka ke-16 tidak boleh membuat --verify TIDAK COCOK."""
    def satu(geser):
        r = -0.10277035376020208 * (1 + geser)
        ringkas = {"trades": 200, "profit_factor": 0.8123456789012345 * (1 + geser),
                   "max_drawdown_pct": 20.123456789012345 * (1 + geser), "expectancy_r": r}
        return pn.nilai(frame([r, r * 2] * 50, [r, r * 3] * 50), ringkas, "penemuan")
    a, b = satu(0), satu(4e-16)
    assert a != b and j.digest(a) == j.digest(b) and len(a["alasan"]) == 6
    assert pn._bulatkan("expectancy 2015-2019 -1.5e-12R") == "expectancy 2015-2019 -0.0R"


def test_t_dihitung_dengan_pembagi_n_minus_1():
    assert pn.t_stat(pd.Series([1.0, 2.0, 3.0])) == pytest.approx(2 / (1 / 3**0.5))
    assert pn.t_stat(pd.Series([1.0])) == 0 and pn.t_stat(pd.Series([1.0, 1.0])) == inf


def test_kriteria_dan_batasnya():
    baik = frame([1.0, 0.5] * 50, [1.0, 0.5] * 50)
    assert pn.nilai(baik, RINGKASAN, "penemuan")["lolos"]
    for k, v in (("trades", 199), ("profit_factor", 1.2999), ("max_drawdown_pct", 15.0001), ("expectancy_r", 0.15)):
        assert not pn.nilai(baik, RINGKASAN | {k: v}, "penemuan")["lolos"], k
    for buruk, pesan in ((frame([1.0, -1.0] * 50, [2.0, 1.0] * 50), "2010-2014"),
                         (frame([2.0, 1.0] * 50, [1.0, -1.0] * 50), "2015-2019"),
                         (frame([2.0, 1.0] * 50, []), "2015-2019"),
                         (frame([3.0, -2.8] * 5, [3.0, -2.8] * 5), "t ")):
        n = pn.nilai(buruk, RINGKASAN, "penemuan")
        assert not n["lolos"] and any(pesan in a for a in n["alasan"])
        assert pn.nilai(buruk, RINGKASAN, "validasi")["lolos"]  # di sana t dan paruh hanya dilaporkan
    assert not pn.nilai(pd.DataFrame(), {"trades": 0}, "penemuan")["lolos"]


def test_kedua_skenario_wajib_lolos_dan_lolos_lemah():
    ok, no = {"lolos": True}, {"lolos": False}
    for tahap in TAHAP:
        assert pn.putusan(tahap, {"base": no, "biaya_stress": ok}, 1.0, 0.0) == "GAGAL"
        assert pn.putusan(tahap, {"base": ok, "biaya_stress": no}, 1.0, 0.0) == "GAGAL"
    dua = {"base": ok, "biaya_stress": ok}
    assert pn.putusan("penemuan", dua, 0.2, 0.2) == "LOLOS"  # pembanding hanya keterangan di penemuan
    for tahap in ("validasi", "holdout"):
        assert pn.putusan(tahap, dua, 0.25, 0.2) == "LOLOS"  # tepat 0,05R
        assert pn.putusan(tahap, dua, 0.2499999, 0.2) == "LOLOS LEMAH"
        assert pn.putusan(tahap, dua, 0.25, None) == "LOLOS LEMAH"


def hasil(e=0.2, dd=10.0, putusan="LOLOS"):
    return {"putusan": putusan, "angka_mentah": {"expectancy_r": repr(e), "max_drawdown_pct": repr(dd)}}


@pytest.mark.parametrize(("b", "calon"), [
    (hasil(0.25, 10.0), "h3-b"), (hasil(0.2499, 5.0), "h3-a"), (hasil(0.4, 10.01), "h3-a"),
    (hasil(0.4, 5.0, "GAGAL"), "h3-a")])
def test_pemilihan_calon(b, calon):
    assert pn.terpilih(hasil(), b) == calon


def test_urutan_run():
    a, b = ("h3-a", "penemuan"), ("h3-b", "penemuan")
    v = ("h3-a", "validasi")
    pn.periksa_urutan("h3-a", "penemuan", {})
    pn.periksa_urutan("h3-b", "penemuan", {a: hasil()})
    pn.periksa_urutan("h3-a", "validasi", {a: hasil(), b: hasil(putusan="GAGAL")})
    pn.periksa_urutan("h3-b", "validasi", {a: hasil(), b: hasil(0.3)})
    pn.periksa_urutan("h3-a", "holdout", {a: hasil(), b: hasil(), v: hasil()})
    for strategi, tahap, ada in [
        ("h3-b", "penemuan", {}), ("h3-b", "penemuan", {a: hasil(putusan="GAGAL")}),
        ("h3-a", "validasi", {a: hasil()}), ("h3-a", "validasi", {a: hasil(putusan="GAGAL"), b: hasil()}),
        ("h3-a", "validasi", {a: hasil(), b: hasil(0.3)}), ("h3-b", "validasi", {a: hasil(), b: hasil()}),
        ("h3-a", "holdout", {a: hasil(), b: hasil()}),
        ("h3-a", "holdout", {a: hasil(), b: hasil(), v: hasil(putusan="LOLOS LEMAH")}),
        ("h3-a", "holdout", {a: hasil(), b: hasil(), v: hasil(putusan="GAGAL")}),
    ]:
        with pytest.raises(Ditolak):
            pn.periksa_urutan(strategi, tahap, ada)


# --------------------------------------------------------------- pelaksana run
IZIN = "https://github.com/2013tib-droid/Xauusd/pull/1#issuecomment-1"
SHA = "a" * 40
TAHAP_TES = Tahap("penemuan", AWAL, utc("2010-09-03"))


@pytest.fixture(scope="module")
def berkas(tmp_path_factory):
    folder = tmp_path_factory.mktemp("h3")
    harga = mt5_palsu.tulis(folder / "XAUUSD_M15.csv", mt5_palsu.bangkitkan("2010-01-04", "2010-09-01", seed=3))
    federal = kal.baca_federal(isi_federal())
    hari = [h.date() for h in pd.bdate_range("2010-01-04", "2010-09-02") if h.date() not in federal.tanggal]
    rng, nilai = np.random.default_rng(1), 100
    dfii = folder / "dfii10.csv"
    with dfii.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["observation_date", *(f"DFII10_{v:%Y%m%d}" for v in hari)])
        for d in hari:
            nilai += int(rng.integers(-6, 7))
            w.writerow([d, *(f"{nilai / 100:.2f}" if v >= federal.hari_terbit(d) else "" for v in hari)])
    return harga, dfii


@pytest.fixture
def siap(berkas, tmp_path, monkeypatch):
    """Identitas kode, tahap pendek dan kalender buatan; kode = dict yang bisa diubah tes."""
    monkeypatch.setattr(j, "HASIL", tmp_path / "hasil")
    monkeypatch.setattr(j, "TAHAP", {**TAHAP, "penemuan": TAHAP_TES})
    monkeypatch.setattr(j, "SHA_HARGA_PENEMUAN", j.sha256_file(berkas[0]))
    kode = {"git_commit": SHA, "xauusd_dirty": False}
    monkeypatch.setattr(j1, "code_identity", lambda: dict(kode))
    federal = tmp_path / "federal.json"
    federal.write_text(json.dumps(isi_federal()))
    monkeypatch.setattr(kal, "LIBUR_FEDERAL", federal)
    return kode


def argumen(berkas, **ganti):
    a = {"data": berkas[0], "dfii10": berkas[1], "source-tz": "NY+7", "strategi": "h3-a", "tahap": "penemuan",
         "izin": IZIN, "sha-kode": SHA, "sha-data": j.sha256_file(berkas[0]), "sha-dfii10": j.sha256_file(berkas[1])}
    return [x for k, v in (a | ganti).items() if v is not None for x in (f"--{k}", str(v))]


def test_run_lengkap_dan_verify(berkas, siap, tmp_path, capsys):
    assert j.main(argumen(berkas)) == 0
    teks = capsys.readouterr().out
    folder = tmp_path / "hasil" / "h3-a_penemuan"
    m = json.loads((folder / "manifest.json").read_text())
    assert (m["status"], m["izin"], m["percobaan_ke_di_data_ini"]) == ("SELESAI", IZIN, 2)
    assert m["rencana"]["dikunci_di"].startswith("ace315d")
    for nama in ("base", "biaya_stress"):
        x = m["results"]["skenario"][nama]
        for y in (x, x["pembanding_selalu_buy"]):
            assert y["hari"]["sinyal"] == y["summary"]["trades"] + sum(y["setup_dilewati"].values())
            # Satu minggu di skenario base kena empat SL (−4R), jadi sinyal Jumatnya ditahan batas mingguan.
            assert y["setup_dilewati"]["batas_rugi_posisi_terbuka_atau_data_habis"] == (nama == "base" and y is x)
        assert x["summary"]["trades"] > 0 and set(x["per_arah"]) == {"BUY", "SELL"}
        assert set(x["pembanding_selalu_buy"]["per_arah"]) == {"BUY"}
        assert x["hari"] == x["pembanding_selalu_buy"]["hari"]
    assert m["results"]["putusan"] == "GAGAL" and "Putusan: GAGAL" in teks
    assert {p.name for p in folder.iterdir()} >= {"hari.csv", "trade_base.csv", "pembanding_biaya_stress.csv"}

    ulang = ["--data", str(berkas[0]), "--dfii10", str(berkas[1]), "--verify", str(folder / "manifest.json")]
    assert j.main(ulang) == 0
    assert capsys.readouterr().out.strip() == "REPRODUKSI: COCOK"  # tanpa angka hasil

    assert j.main(argumen(berkas)) == 1 and "Satu run" in capsys.readouterr().err
    assert j.main(argumen(berkas, strategi="h3-b", sebelumnya=folder / "manifest.json")) == 1
    assert "h3-a GAGAL di penemuan" in capsys.readouterr().err
    m["results"]["putusan"] = "LOLOS"
    (tmp_path / "ubah.json").write_text(json.dumps(m))
    with pytest.raises(Ditolak, match="digest"):
        j.baca_manifest(tmp_path / "ubah.json")
    siap["git_commit"] = "b" * 40
    assert j.main(ulang) == 1 and "SHA kode" in capsys.readouterr().err


@pytest.mark.parametrize(("ganti", "pesan"), [
    ({"sha-kode": "b" * 40}, "SHA kode"), ({"sha-data": "0" * 64}, "berkas harga yang sama dengan H1"),
    ({"sha-dfii10": "0" * 64}, "SHA-256 DFII10"), ({"izin": "sudah boleh"}, "--izin"),
    ({"tahap": "validasi"}, "butuh manifest h3-a di penemuan"), ({"strategi": "h3-b"}, "butuh manifest h3-a")])
def test_run_ditolak(berkas, siap, tmp_path, capsys, ganti, pesan):
    assert j.main(argumen(berkas, **ganti)) == 1
    keluar = capsys.readouterr()
    assert pesan in keluar.err and not keluar.out
    assert not (tmp_path / "hasil").exists()


def test_harga_tidak_dibuka_bila_dfii10_tidak_memenuhi_syarat(berkas, siap, tmp_path, capsys, monkeypatch):
    dibuka = lambda *a: pytest.fail("berkas harga tidak boleh sempat dibuka")
    monkeypatch.setattr(j1, "_periksa_data", dibuka)
    monkeypatch.setattr(j1, "load_csv", dibuka)
    baris = [x.split(",") for x in berkas[1].read_text().splitlines()]
    f = tmp_path / "bolong.csv"  # 30 versi pertama dibuang: angka lamanya menumpuk di versi tertua
    f.write_text("\n".join(",".join([x[0], *x[1:2], *x[31:]]) for x in baris))
    assert j.main(argumen(berkas, dfii10=f, **{"sha-dfii10": j.sha256_file(f)})) == 1
    assert "ketersediaan DFII10 tidak terpenuhi" in capsys.readouterr().err
    monkeypatch.setattr(kal, "LIBUR_FEDERAL", tmp_path / "belum.json")
    assert j.main(argumen(berkas)) == 1 and "LIBUR FEDERAL BELUM ADA" in capsys.readouterr().err
    siap["xauusd_dirty"] = True
    assert j.main(argumen(berkas)) == 1 and "perubahan lokal" in capsys.readouterr().err


def test_laporan_ketersediaan_tidak_memuat_angka(berkas, siap, capsys, monkeypatch):
    monkeypatch.setattr(df10, "TAHAP", {**TAHAP, "penemuan": TAHAP_TES})
    assert df10.main(["--tahap", "penemuan", "--dfii10", str(berkas[1]), "--sha-dfii10", j.sha256_file(berkas[1])]) == 0
    teks = capsys.readouterr().out
    assert "TERPENUHI" in teks and "pengamatan" in teks
    # Satu-satunya angka berdesimal adalah persentase ketersediaan.
    desimal = [x for x in teks.replace(",", " ").split() if "." in x and x[0].isdigit()]
    assert len(desimal) == 1 and desimal[0].rstrip(":").endswith("%")


def test_run_yang_berhenti_boleh_diulang_sekali_dengan_sha_yang_sama(berkas, siap, tmp_path, capsys, monkeypatch):
    def putus(*a):
        raise RuntimeError("mati listrik")

    monkeypatch.setattr(j, "uji", putus)
    with pytest.raises(RuntimeError):
        j.main(argumen(berkas))
    lain = tmp_path / "lain.csv"
    lain.write_text(berkas[1].read_text() + "\n")
    assert j.main(argumen(berkas, dfii10=lain, **{"sha-dfii10": j.sha256_file(lain)})) == 1
    assert "DFII10 yang sama" in capsys.readouterr().err
    with pytest.raises(RuntimeError):
        j.main(argumen(berkas))
    assert j.main(argumen(berkas)) == 1  # berhenti dua kali: butuh izin baru


def test_run_yang_berhenti_saat_memuat_harga_tercatat_dan_memakai_jatah(berkas, siap, tmp_path, capsys, monkeypatch):
    folder = tmp_path / "hasil" / "h3-a_penemuan"
    asli, dibuka = j1._muat, []

    def muat(*a):
        dibuka.append(sorted(p.name for p in folder.iterdir()))  # jejak sudah ada sebelum harga dibaca
        return asli(*a)

    monkeypatch.setattr(j1, "_muat", muat)
    salah = argumen(berkas, **{"source-tz": "UTC"})
    for _ in range(2):
        assert j.main(salah) == 1 and "cekdata JANGAN LANJUT" in capsys.readouterr().err
    assert dibuka == [["mulai.json"], ["mulai.json", "mulai_ulang.json"]]
    for nama in dibuka[1]:
        m = json.loads((folder / nama).read_text())
        assert (m["status"], m["izin"], m["code"]["git_commit"]) == ("MULAI", IZIN, SHA)
        assert m["input"]["source_tz"] == "UTC" and "results" not in m
    assert j.main(argumen(berkas)) == 1  # berhenti dua kali: harga tidak dibuka lagi tanpa izin baru
    assert "sudah berisi" in capsys.readouterr().err and len(dibuka) == 2


def test_ulangan_sesudah_berhenti_saat_memuat_harga_bisa_selesai(berkas, siap, tmp_path):
    assert j.main(argumen(berkas, **{"source-tz": "UTC"})) == 1
    assert j.main(argumen(berkas)) == 0
    folder = tmp_path / "hasil" / "h3-a_penemuan"
    ulang, m = (json.loads((folder / f).read_text()) for f in ("mulai_ulang.json", "manifest.json"))
    for x in (ulang, m):  # jejak dilengkapi sesudah harga termuat
        assert x["window"]["bars"] > 0 and x["cekdata"]["now_utc"] and x["input"]["load_stats"]
    assert m["status"] == "SELESAI" and j.baca_manifest(folder / "manifest.json")


def test_sha_harga_salah_tidak_memakai_jatah(berkas, siap, tmp_path, capsys):
    lain = tmp_path / "harga.csv"
    lain.write_bytes(berkas[0].read_bytes() + b"\n")
    assert j.main(argumen(berkas, data=lain)) == 1 and "SHA-256 data" in capsys.readouterr().err
    assert not (tmp_path / "hasil").exists()


@pytest.mark.parametrize("apa", [None, "SHA kode", "data harga", "data DFII10"])
def test_kedua_run_penemuan_harus_setara(monkeypatch, apa):
    def manifest(path):
        x = {"SHA kode": "k", "data harga": "d", "data DFII10": "f"}
        if path.name == "h3-b" and apa:
            x[apa] = "lain"
        return {"request": {"strategi": path.name, "tahap": "penemuan"}, "code": {"git_commit": x["SHA kode"]},
                "input": {"sha256": x["data harga"]}, "dfii10": {"berkas": [{"sha256": x["data DFII10"]}]},
                "results": {"putusan": "LOLOS"}, "results_sha256": "x", "angka_mentah": {}}

    monkeypatch.setattr(j, "baca_manifest", manifest)
    if apa is None:
        assert len(j._sebelumnya(["h3-a", "h3-b"], "validasi", {})[0]) == 2
    else:
        with pytest.raises(Ditolak, match=apa):
            j._sebelumnya(["h3-a", "h3-b"], "validasi", {})


def test_konstanta_yang_dikunci():
    assert j.HASIL == REPO / "data" / "diagnostics" / "riset_h3"
    assert j.SHA_HARGA_PENEMUAN == "81d3ece636afeff2a0a1a1b7184636b68dca0d21facedda90eb185f6062775ef"
    assert (metrics.PASS_PROFIT_FACTOR, metrics.PASS_MAX_DD_PCT, metrics.PASS_EXPECTANCY_R, metrics.IDEAL_SAMPLE) == \
        (1.3, 15.0, 0.15, 200)


# --------------------------------------------------------------- pagar
def test_h3_tidak_dipakai_alat_lain():
    assert not {"h3-a", "h3-b"} & set(REGISTRY)
    kode = ("import sys, xauusd.now, xauusd.run, xauusd.forward, xauusd.brief, xauusd.diagnostik;"
            "print([m for m in sys.modules if 'riset_h3' in m])")
    assert subprocess.run([sys.executable, "-c", kode], cwd=REPO, capture_output=True, text=True,
                          check=True).stdout.strip() == "[]"
    # Impor yang baru terjadi saat fungsi dipanggil tidak terlihat di atas.
    pemakai = [p for akar, pola in (("xauusd", "*.py"), ("web", "*.js"), ("web", "*.mjs"), ("web", "*.py"))
               for p in (REPO / akar).rglob(pola)
               if "riset_h3" not in p.parts and "riset_h3" in p.read_text(encoding="utf-8")]
    assert pemakai == []
