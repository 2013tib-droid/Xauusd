"""C7 — perbaikan Q9-F1/Q9-F2 (pemilihan zona waktu cekdata), tes penulis.

Ini tes PENULIS perbaikan, bukan bukti independen. Tes Q9 (tests/test_cekdata_q9_review.py)
tetap menjadi bukti regresi peninjau; verifikasi independen dijadwalkan sebagai Q10.

Semua data tiruan (tests/mt5_palsu.py), jendela development 2021–2022 dan rentang sintetis
lain. Tidak ada data pasar, tidak ada backtest atas data nyata, tidak ada holdout. Ambang
(jendela puncak 08–10 NY, > 8 minggu meleset/tahun) TIDAK diubah.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mt5_palsu  # noqa: E402
from test_cekdata_q9_review import SEKARANG, _puncak_di_jam, _tulis, _zona  # noqa: E402

from xauusd import cekdata  # noqa: E402

PASANGAN = {"NY+7": "Europe/Athens", "Europe/Athens": "NY+7"}


@pytest.fixture(scope="module")
def dev():
    return mt5_palsu.bangkitkan("2021-01-04", "2022-12-23", harga_awal=1900.0)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("c7")


# ------------------------------------------------------ kontrol negatif: sapuan tepi puncak


@pytest.mark.parametrize("kebenaran", list(PASANGAN))
@pytest.mark.parametrize("jam_luar,jam_dalam", [(11, 10), (7, 8)])
@pytest.mark.parametrize("kelebihan", [0.0, 0.08, 0.15])
def test_pasangan_salah_tidak_pernah_lolos_di_tepi_puncak(dev, folder, kebenaran, jam_luar, jam_dalam, kelebihan):
    """Di kedua tepi jendela dan untuk kedua kebenaran: zona pasangan yang salah tidak pernah dipilih
    otomatis dan selalu STOP di mode eksplisit. Zona benar tidak pernah disebut kalah dari pasangannya."""
    nama = f"{kebenaran.replace('/', '_')}_{jam_luar}_{kelebihan}.csv"
    path = _tulis(folder / nama, _puncak_di_jam(dev, jam_luar, jam_dalam, kelebihan), kebenaran)
    salah = PASANGAN[kebenaran]

    tz, semua = cekdata.pilih_zona(path)
    assert tz in (kebenaran, None)  # benar, atau fail-closed
    assert semua[0].tz == kebenaran  # bukti celah menempatkan zona benar di atas pasangannya

    z_salah = _zona(path, salah)
    assert z_salah.level == cekdata.STOP
    assert any(d.startswith(f"Zona lain lebih cocok dengan data ini: {kebenaran}") for d in z_salah.detail)
    assert any(d.startswith("Alasan peringkat:") and "lebih sedikit minggu meleset" in d for d in z_salah.detail)

    z_benar = _zona(path, kebenaran)
    assert not any(d.startswith(f"Zona lain lebih cocok dengan data ini: {salah}") for d in z_benar.detail)
    if tz is None:
        # Satu-satunya alasan menolak zona benar: cek jam puncaknya sendiri.
        assert z_benar.level == cekdata.STOP
        assert any("Cek jam puncak gagal" in d for d in z_benar.detail)


def test_otomatis_puncak_gagal_tidak_diganti_kandidat_lain(dev, folder, capsys):
    path = _tulis(folder / "athens_11_tepi.csv", _puncak_di_jam(dev, 11, 10, 0.10), "Europe/Athens")
    assert cekdata.main(["--data", str(path), "--now", str(SEKARANG.date())]) == 1
    keluaran = capsys.readouterr().out
    assert "Europe/Athens paling cocok menurut bukti celah, tetapi gagal cek jam puncak" in keluaran
    assert "Paling cocok:" not in keluaran
    assert "VERDIKT DATA" not in keluaran


# ------------------------------------------------------------ unit: syarat eksplisit


def _cz(tz, panas=0.0, dingin=0.0, meleset=(), puncak=9):
    return cekdata.CekZona(tz, panas, dingin, list(meleset), "uji", puncak)


def test_cocok_tidak_tertipu_potongan_tuple():
    """Q9-F1 usulan 2: dengan urutan baru, _kunci(...)[:2] == (False, 0) == (False, False)."""
    gagal_puncak = _cz("A", puncak=11)
    assert cekdata._kunci(gagal_puncak)[:2] == (False, False)  # jebakan yang dimaksud ada
    assert not cekdata._cocok(gagal_puncak)
    assert cekdata._cocok(_cz("B"))


def test_tanpa_celah_tidak_dipilih_otomatis_walau_tunggal(monkeypatch, tmp_path, capsys):
    tunggal = _cz("Europe/Athens", panas=None, dingin=None)
    monkeypatch.setattr(cekdata, "bandingkan_zona", lambda *a, **k: [tunggal, _cz("UTC", 3.0, 2.0)])
    tz, _ = cekdata.pilih_zona(tmp_path / "x.csv")
    assert tz is None
    berkas = tmp_path / "x.csv"
    berkas.write_text("")
    assert cekdata.main(["--data", str(berkas), "--now", "2023-01-10"]) == 1
    assert "tidak punya celah pasar" in capsys.readouterr().out


def test_urutan_bukti_celah_di_atas_puncak():
    benar_puncak_gagal = _cz("Europe/Athens", puncak=11)
    salah_puncak_lolos = _cz("NY+7", meleset=[f"2021-W{w:02d}" for w in (10, 11, 12, 44)])
    assert sorted([salah_puncak_lolos, benar_puncak_gagal], key=cekdata._kunci)[0] is benar_puncak_gagal
    # offset salah tetap yang paling berat
    assert cekdata._kunci(_cz("UTC", 3.0, 2.0)) > cekdata._kunci(salah_puncak_lolos)


def test_pesan_stop_menyebut_bahwa_zona_unggul_juga_gagal():
    c = _cz("NY+7", meleset=["2021-W10"])
    lebih = _cz("Europe/Athens", puncak=11)
    z = cekdata.temuan_zona(c, 2.0, [lebih])
    assert z.level == cekdata.STOP
    assert any("bukan rekomendasi untuk memakainya" in d for d in z.detail)


# --------------------------------------------------------------- Q9-F2: sebab ambigu


def test_sebab_ambigu_membedakan_tanpa_celah_dan_tanpa_minggu_dst():
    tanpa_celah = cekdata.sebab_ambigu([_cz("A", None, None), _cz("B", None, None)])
    assert "tidak ada celah pasar" in tanpa_celah
    ada_celah = cekdata.sebab_ambigu([_cz("A"), _cz("B")])
    assert "celah pasar ada" in ada_celah and "tidak ada celah pasar" not in ada_celah
    assert "Maret" in ada_celah


def test_musim_panas_ambigu_menyebut_minggu_dst(folder, capsys):
    path = _tulis(folder / "athens_mei_sep.csv", mt5_palsu.bangkitkan("2022-05-02", "2022-09-30"),
                  "Europe/Athens")
    assert cekdata.main(["--data", str(path), "--now", str(SEKARANG.date())]) == 1
    keluaran = capsys.readouterr().out
    assert "✗ Ambigu:" in keluaran and "celah pasar ada" in keluaran


def test_data_normal_tetap_ok_dan_pasangan_stop(dev, folder):
    """Kontrol: perubahan urutan tidak mengubah hasil di data normal (C6 tetap berlaku)."""
    for kebenaran, salah in PASANGAN.items():
        path = _tulis(folder / f"normal_{kebenaran.replace('/', '_')}.csv", dev, kebenaran)
        tz, _ = cekdata.pilih_zona(path)
        assert tz == kebenaran
        assert _zona(path, kebenaran).level == cekdata.OK
        assert _zona(path, salah).level == cekdata.STOP


def test_pembacaan_satu_jam_bergeser_tetap_stop(dev, folder):
    """DST/offset: zona yang tetap (Etc/GMT-2, Etc/GMT-3) di data ber-DST gagal di salah satu musim."""
    path = _tulis(folder / "athens_offset.csv", dev, "Europe/Athens")
    for tz in ("Etc/GMT-2", "Etc/GMT-3", "UTC"):
        assert _zona(path, tz).level == cekdata.STOP
    assert pd.Timestamp(SEKARANG).year == 2023
