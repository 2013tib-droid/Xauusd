"""Q9 — review independen C6 (perbaikan cekdata Q1-F1/F2/F3, log v1.34).

Semua data di sini tiruan (tests/mt5_palsu.py). Tes ini menguji alat cek, bukan pasar.
Laporan: reports/XAUUSD_Q9_C6_INDEPENDENT_REVIEW.md.

Isi:
- Kontrol independen atas klaim C6, di jendela development (2021–2022), dengan data yang dibangkitkan
  sendiri oleh peninjau: pasangan zona yang salah STOP di mode eksplisit dan di xauusd.diagnostik,
  zona yang benar dipilih di mode otomatis, dan mode otomatis tidak pernah bertentangan dengan mode
  eksplisit.
- Temuan Q9-F1 dan Q9-F2. Review Q9 menguncinya sebagai xfail ketat; C7 (log v1.38) memperbaikinya di
  xauusd/cekdata.py, menghapus tandanya, dan menambah tes C7 di bawah. C7 menunggu review independen Q10.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mt5_palsu  # noqa: E402

from xauusd import cekdata, diagnostik  # noqa: E402

NY = "America/New_York"
SEKARANG = pd.Timestamp("2023-01-10", tz="UTC")
PASANGAN = {"NY+7": "Europe/Athens", "Europe/Athens": "NY+7"}


def _jam_server(kebenaran: str):
    if kebenaran == "NY+7":
        return lambda idx: idx.tz_convert(NY).tz_localize(None) + pd.Timedelta(hours=7)
    return lambda idx: idx.tz_convert("Europe/Athens").tz_localize(None)


def _tulis(path: Path, df: pd.DataFrame, kebenaran: str) -> Path:
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(mt5_palsu, "jam_server", _jam_server(kebenaran))
        return mt5_palsu.tulis(path, df, utf16=False)


def _zona(path: Path, tz: str) -> cekdata.Temuan:
    temuan, _ = cekdata.periksa(path, tz, SEKARANG)
    return next(t for t in temuan if t.judul == "Zona waktu")


def _puncak_di_jam(df: pd.DataFrame, jam_luar: int, jam_dalam: int, kelebihan: float) -> pd.DataFrame:
    """Lebarkan range bar di dua jam New York: `jam_luar` (di luar jendela puncak) sedikit lebih
    ramai daripada `jam_dalam`. Meniru data asli yang puncaknya jatuh tepat di tepi jendela."""
    jam = np.asarray(df.index.tz_convert(NY).hour)
    besar = 6 * float((df.high - df.low).mean())
    tambah = np.where(jam == jam_dalam, besar, np.where(jam == jam_luar, besar * (1 + kelebihan), 0.0))
    out = df.copy()
    out["high"] = out.high + tambah / 2
    out["low"] = out.low - tambah / 2
    return out


@pytest.fixture(scope="module")
def dev():
    # Jendela development Phase 04 (sebelum 2023-01-01), dua kali pergantian DST AS/Eropa.
    return mt5_palsu.bangkitkan("2021-01-04", "2022-12-23", harga_awal=1900.0)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("q9")


@pytest.fixture(scope="module")
def berkas(dev, folder):
    return {k: _tulis(folder / f"{k.replace('/', '_')}.csv", dev, k) for k in PASANGAN}


# ------------------------------------------------ kontrol independen atas klaim C6


@pytest.mark.parametrize("kebenaran", list(PASANGAN))
def test_c6_pasangan_salah_stop_dan_benar_dipilih(berkas, kebenaran):
    path = berkas[kebenaran]
    tz, semua = cekdata.pilih_zona(path)
    assert tz == kebenaran
    assert cekdata.zona_seri(semua) == []

    benar = _zona(path, kebenaran)
    assert benar.level == cekdata.OK, benar.detail
    salah = _zona(path, PASANGAN[kebenaran])
    assert salah.level == cekdata.STOP
    assert any(d.startswith(f"Zona lain lebih cocok dengan data ini: {kebenaran}") for d in salah.detail)


@pytest.mark.parametrize("kebenaran", list(PASANGAN))
def test_c6_diagnostik_menolak_pasangan_salah_di_jendela_development(berkas, kebenaran):
    m = diagnostik.diagnose(berkas[kebenaran], PASANGAN[kebenaran], now=str(SEKARANG.date()),
                            strategies="breakout")
    assert m["status"] == "DITOLAK_CEKDATA"
    assert m["cekdata"]["verdict"] == "JANGAN LANJUT"


@pytest.mark.parametrize("kebenaran", list(PASANGAN))
def test_mode_otomatis_tidak_bertentangan_dengan_eksplisit(berkas, kebenaran):
    """Zona yang dipilih mode otomatis tidak boleh dihentikan sebagai 'kalah cocok' di mode eksplisit."""
    tz, _ = cekdata.pilih_zona(berkas[kebenaran])
    z = _zona(berkas[kebenaran], tz)
    assert not any(d.startswith("Zona lain lebih cocok") for d in z.detail)
    assert not any(d.startswith("Ambigu:") for d in z.detail)


# ------------------------------------------------------------------- temuan Q9


@pytest.fixture(scope="module")
def puncak_tepi(dev, folder):
    """Kebenaran Athens; jam tersibuk sebenarnya 11:00 NY (di luar jendela 08–10), 10:00 hampir sama."""
    return _tulis(folder / "athens_puncak_11.csv", _puncak_di_jam(dev, 11, 10, 0.10), "Europe/Athens")


def test_q9_f1_karakterisasi_pembacaan_pasangan_menggeser_puncak(puncak_tepi):
    """Bukan temuan sendiri: menjelaskan mekanismenya. Di minggu beda-DST, NY+7 membaca bar 1 jam
    bergeser, cukup untuk memindahkan jam puncak ke dalam jendela; Athens (benar) tetap 11:00."""
    semua = {c.tz: c for c in cekdata.bandingkan_zona(puncak_tepi)}
    athens, ny7 = semua["Europe/Athens"], semua["NY+7"]
    assert len(athens.minggu_meleset) == 0 and not athens.puncak_sesuai and athens.jam_puncak_ny == 11
    assert len(ny7.minggu_meleset) > 0 and ny7.puncak_sesuai


def test_q9_f1_mode_otomatis_tidak_memilih_pasangan_salah(puncak_tepi):
    tz, _ = cekdata.pilih_zona(puncak_tepi)
    assert tz != "NY+7"


def test_q9_f1_eksplisit_pasangan_salah_stop(puncak_tepi):
    assert _zona(puncak_tepi, "NY+7").level == cekdata.STOP


def test_q9_f1_diagnostik_menolak_pasangan_salah(puncak_tepi):
    m = diagnostik.diagnose(puncak_tepi, "NY+7", now=str(SEKARANG.date()), strategies="breakout")
    assert m["status"] == "DITOLAK_CEKDATA"


def test_q9_f1_pesan_stop_tidak_menyebut_pasangan_salah_lebih_cocok(puncak_tepi):
    z = _zona(puncak_tepi, "Europe/Athens")
    assert z.level == cekdata.STOP  # benar: puncaknya memang gagal
    assert not any(d.startswith("Zona lain lebih cocok dengan data ini: NY+7") for d in z.detail)


@pytest.fixture(scope="module")
def musim_panas(folder):
    # Mei–September: semua celah ada, tetapi tidak ada minggu beda-DST yang bisa membedakan Athens/NY+7.
    return _tulis(folder / "athens_mei_sep.csv", mt5_palsu.bangkitkan("2022-05-02", "2022-09-30"),
                  "Europe/Athens")


def test_q9_musim_panas_seri_dan_ditolak_otomatis(musim_panas):
    """Perilaku yang benar (fail-closed): seri dilaporkan, mode otomatis exit 1."""
    tz, semua = cekdata.pilih_zona(musim_panas)
    assert tz is None
    assert {"NY+7", "Europe/Athens"} <= {c.tz for c in cekdata.zona_seri(semua)}
    assert cekdata.main(["--data", str(musim_panas), "--now", str(SEKARANG.date())]) == 1


def test_q9_f2_pesan_ambigu_tidak_salah_menyebut_tanpa_celah(musim_panas, capsys):
    cekdata.main(["--data", str(musim_panas), "--now", str(SEKARANG.date())])
    keluaran = capsys.readouterr().out
    assert "✗ Ambigu:" in keluaran
    assert "tidak ada celah pasar" not in keluaran


# ------------------------------------------------------------- tes tambahan C7


def test_c7_tidak_ada_zona_lolos_kedua_cek_disebut(puncak_tepi):
    z = _zona(puncak_tepi, "NY+7")
    teks = " ".join(z.detail)
    assert "celah pasarnya lebih konsisten" in teks
    assert "Cek jam puncak Europe/Athens juga gagal" in teks


def test_c7_mode_otomatis_berhenti_saat_zona_terbaik_gagal_puncak(puncak_tepi, capsys):
    tz, semua = cekdata.pilih_zona(puncak_tepi)
    assert tz is None
    assert semua[0].tz == "Europe/Athens"  # bukti celah terbaik, tetapi puncaknya gagal
    assert cekdata.main(["--data", str(puncak_tepi), "--now", str(SEKARANG.date())]) == 1
    assert "Tidak ada zona kandidat yang cocok" in capsys.readouterr().out


@pytest.mark.parametrize("kebenaran", list(PASANGAN))
def test_c7_pesan_stop_menyebut_alasan(berkas, kebenaran):
    salah = _zona(berkas[kebenaran], PASANGAN[kebenaran])
    assert any("celah pasarnya lebih konsisten" in d for d in salah.detail)
    assert not any("juga gagal" in d for d in salah.detail)


def test_c7_urutan_kunci_mendahulukan_bukti_celah():
    def zona(tz, minggu, puncak):
        return cekdata.CekZona(tz, 0.0, 0.0, [f"2022-W{i:02d}" for i in range(minggu)], "uji", puncak)

    benar_puncak_tepi = zona("A", 0, 11)
    pasangan = zona("B", 6, 10)
    assert cekdata._kunci(benar_puncak_tepi) < cekdata._kunci(pasangan)
    assert not cekdata._cocok(benar_puncak_tepi) and cekdata._cocok(pasangan)
    salah_offset = cekdata.CekZona("C", 1.0, 1.0, [], "uji", 9)
    assert cekdata._kunci(pasangan) < cekdata._kunci(salah_offset)


def test_c7_sebab_seri_tanpa_celah():
    tanpa = [cekdata.CekZona(t, None, None, [], "tidak ada celah untuk dicek", 9) for t in ("A", "B")]
    assert cekdata.sebab_seri(tanpa) == "tidak ada celah pasar untuk membedakannya"
    ada = [cekdata.CekZona(t, 0.0, None, [], "uji", 9) for t in ("A", "B")]
    assert "tidak mencakup minggu di antara pergantian DST" in cekdata.sebab_seri(ada)
