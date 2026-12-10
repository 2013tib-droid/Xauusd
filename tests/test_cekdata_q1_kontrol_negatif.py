"""Q1 — review independen pasca-merge PR #52 (cekdata, heuristik puncak sesi NY).

Kontrol negatif sintetis dan perilaku DST. Semua data di sini tiruan (tests/mt5_palsu.py);
tes ini menguji alat cek, bukan pasar. Laporan: reports/XAUUSD_Q1_Q4_INDEPENDENT_REVIEW.md.

Dua kebenaran dasar dibangkitkan:
- "NY+7"   : jam server = jam New York + 7 (DST tanggal AS), seperti mt5_palsu.
- "Athens" : jam server = jam dinding Europe/Athens (DST tanggal Eropa), sedangkan jadwal
             pasar tetap mengikuti New York (jeda 17:00 NY). Ini pola yang dilaporkan owner
             untuk XM (log v1.28: 2020–2022 Athens 1 minggu meleset, NY+7 11).

Review Q1 (v1.33) mengunci temuan Q1-F1/F2/F3 sebagai xfail ketat. C6 (v1.34) memperbaiki
ketiganya di xauusd/cekdata.py; tandanya sudah dihapus dan tes di sini kini mengunci perbaikannya.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mt5_palsu  # noqa: E402

from xauusd import cekdata  # noqa: E402

NY = "America/New_York"
SEKARANG = pd.Timestamp("2026-12-07", tz="UTC")


def _server_ny7(idx: pd.DatetimeIndex, geser_jam: float = 0) -> pd.DatetimeIndex:
    return idx.tz_convert(NY).tz_localize(None) + pd.Timedelta(hours=7 + geser_jam)


def _server_athens(idx: pd.DatetimeIndex, geser_jam: float = 0) -> pd.DatetimeIndex:
    return idx.tz_convert("Europe/Athens").tz_localize(None) + pd.Timedelta(hours=geser_jam)


KEBENARAN = {"NY+7": _server_ny7, "Europe/Athens": _server_athens}


def _tulis(path: Path, df: pd.DataFrame, kebenaran: str, geser_jam: float = 0) -> Path:
    """Tulis export MT5 tiruan dengan konvensi jam server `kebenaran`, digeser `geser_jam`."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(mt5_palsu, "jam_server", lambda idx: KEBENARAN[kebenaran](idx, geser_jam))
        return mt5_palsu.tulis(path, df, utf16=False)


def _zona(temuan):
    return next(t for t in temuan if t.judul == "Zona waktu")


@pytest.fixture(scope="module")
def palsu():
    # Satu tahun penuh: kedua pergantian DST AS dan Eropa 2026.
    return mt5_palsu.bangkitkan("2026-01-05", "2026-12-04")


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("q1")


# ------------------------------------------------- kontrol negatif: data digeser


@pytest.mark.parametrize("kebenaran", ["NY+7", "Europe/Athens"])
@pytest.mark.parametrize("geser", [+1, -1, +7])
def test_data_digeser_ditolak_di_kedua_zona_dan_mode_otomatis(palsu, folder, kebenaran, geser):
    path = _tulis(folder / f"{kebenaran.replace('/', '_')}_{geser:+d}.csv", palsu, kebenaran, geser)

    # Mode otomatis: tidak ada kandidat yang cocok.
    tz, semua = cekdata.pilih_zona(path)
    assert tz is None, f"data tergeser {geser:+d} j diterima sebagai {tz}"

    # Mode eksplisit (jalur yang dipakai xauusd.diagnostik): STOP untuk kedua zona pasangan.
    for zona in ("NY+7", "Europe/Athens"):
        temuan, _ = cekdata.periksa(path, zona, SEKARANG)
        z = _zona(temuan)
        assert z.level == cekdata.STOP, (zona, z.detail)
        assert any(f"bergeser {geser:+d} jam" in d for d in z.detail), z.detail

    # CLI: exit 1 dengan dan tanpa --source-tz.
    assert cekdata.main(["--data", str(path), "--now", "2026-12-07"]) == 1
    assert cekdata.main(["--data", str(path), "--source-tz", kebenaran, "--now", "2026-12-07"]) == 1


def _puncak(path: Path) -> cekdata.CekZona:
    df = cekdata.load_csv(path, source_tz="NY+7")
    return cekdata.cek_zona(df, "NY+7", pd.Timedelta(minutes=15))


@pytest.mark.parametrize("geser", [+1, -1, +7])
def test_jam_puncak_ikut_bergeser_dan_cek_celah_yang_menolak(palsu, folder, geser):
    asli = _puncak(_tulis(folder / "puncak_0.csv", palsu, "NY+7"))
    c = _puncak(_tulis(folder / f"puncak_{geser:+d}.csv", palsu, "NY+7", geser))
    assert c.jam_puncak_ny == (asli.jam_puncak_ny + geser) % 24
    # Cek celah (tidak diubah PR #52) menangkap setiap pergeseran, apa pun jam puncaknya.
    assert c.offset_panas == geser and c.offset_dingin == geser
    if geser == 7:
        assert not c.puncak_sesuai


@pytest.mark.parametrize("puncak_asli", [8, 9, 10])
def test_cek_jam_puncak_sendiri_tidak_membedakan_geser_satu_jam(puncak_asli):
    """Jendela 08:00–10:59 NY lebar 3 jam. Di mana pun puncak asli di dalam jendela, minimal satu
    arah salah zona ±1 jam tetap 'puncak sesuai' (puncak 09:00 seperti data owner: dua arah).
    Penolakan ±1 jam sepenuhnya bertumpu pada cek celah (jeda harian 17:00 NY)."""
    lolos = [
        g for g in (-1, +1)
        if cekdata.CekZona("NY+7", g, g, [], "uji", puncak_asli + g).puncak_sesuai
    ]
    assert lolos, "cek puncak sendirian menangkap kedua arah — karakterisasi perlu ditinjau ulang"
    if puncak_asli == 9:
        assert lolos == [-1, +1]
    # Tanpa cek celah (offset 0/None), temuan_zona tidak punya alat lain untuk menolak ±1 jam.
    for g in lolos:
        c = cekdata.CekZona("NY+7", None, None, [], "uji", puncak_asli + g)
        assert cekdata.temuan_zona(c, 1.0).level != cekdata.STOP


# ------------------------------------------------------------ perilaku DST


def _minggu_ketidakcocokan(tahun: range) -> list[str]:
    """Minggu ISO (Senin–Jumat) ketika selisih jam Athens−New York ≠ 7.

    Dihitung langsung dari tzdata, tidak dari cekdata: dasar independen untuk tes DST.
    """
    hari = pd.date_range(f"{tahun.start}-01-01", f"{tahun.stop}-01-01", freq="D", tz="UTC")
    hari = hari + pd.Timedelta(hours=12)
    selisih = (
        np.asarray(hari.tz_convert("Europe/Athens").map(lambda t: t.utcoffset().total_seconds()))
        - np.asarray(hari.tz_convert(NY).map(lambda t: t.utcoffset().total_seconds()))
    ) / 3600
    kerja = np.asarray(hari.day_of_week < 5)
    pilih = hari[(selisih != 7) & kerja]
    return sorted({f"{t.isocalendar().year}-W{t.isocalendar().week:02d}" for t in pilih})


def test_minggu_transisi_maret_november_terhitung_tepat_2020_2022(tmp_path):
    """Server Athens 2020–2022 (rentang data development owner).

    AS pindah 8 Mar 2020 / 14 Mar 2021 / 13 Mar 2022, Eropa 29/28/27 Mar; Eropa kembali
    25/31/30 Okt, AS 1/7/6 Nov. Di minggu-minggu itu selisihnya 6 jam, bukan 7.
    """
    harapan = _minggu_ketidakcocokan(range(2020, 2023))
    assert harapan == [
        "2020-W11", "2020-W12", "2020-W13", "2020-W44",
        "2021-W11", "2021-W12", "2021-W44",
        "2022-W11", "2022-W12", "2022-W44",
    ]
    df = mt5_palsu.bangkitkan("2020-01-02", "2022-12-31")
    path = _tulis(tmp_path / "athens_2020_2022.csv", df, "Europe/Athens")

    tz, semua = cekdata.pilih_zona(path)
    per_tz = {c.tz: c for c in semua}
    assert tz == "Europe/Athens"
    assert per_tz["Europe/Athens"].minggu_meleset == []
    # NY+7 meleset tepat di minggu ketidakcocokan, tidak lebih, tidak kurang.
    assert per_tz["NY+7"].minggu_meleset == harapan
    # Owner melaporkan Athens 1 / NY+7 11 pada data asli: selisih 10 = persis jumlah minggu ini.
    assert len(per_tz["NY+7"].minggu_meleset) - len(per_tz["Europe/Athens"].minggu_meleset) == 10


def test_minggu_transisi_simetris_untuk_server_ny7(palsu, folder):
    path = _tulis(folder / "ny7_dst.csv", palsu, "NY+7")
    tz, semua = cekdata.pilih_zona(path)
    per_tz = {c.tz: c for c in semua}
    assert tz == "NY+7"
    assert per_tz["Europe/Athens"].minggu_meleset == _minggu_ketidakcocokan(range(2026, 2027))


@pytest.mark.parametrize("kebenaran, salah", [("NY+7", "Europe/Athens"), ("Europe/Athens", "NY+7")])
def test_pasangan_athens_ny7_tidak_sama_sama_ok(palsu, folder, kebenaran, salah):
    """Zona pasangan yang salah tidak boleh lolos. Sejak C6: STOP karena pasangannya lebih
    cocok (dulu hanya CATATAN, Q1-F2); zona yang benar OK."""
    path = _tulis(folder / f"pasangan_{kebenaran.replace('/', '_')}.csv", palsu, kebenaran)
    benar_z = _zona(cekdata.periksa(path, kebenaran, SEKARANG)[0])
    salah_z = _zona(cekdata.periksa(path, salah, SEKARANG)[0])
    assert benar_z.level == cekdata.OK
    assert salah_z.level == cekdata.STOP
    assert any("minggu" in d and "bergeser 1 jam" in d for d in salah_z.detail)
    assert any(d.startswith(f"Zona lain lebih cocok dengan data ini: {kebenaran}") for d in salah_z.detail)
    tz, _ = cekdata.pilih_zona(path)
    assert tz == kebenaran


def test_catatan_dst_menyebut_zona_yang_dipakai(palsu, folder):
    # Q1-F2: dulu teksnya selalu "Wajar untuk Europe/Athens", juga saat zona yang dipakai NY+7.
    path = _tulis(folder / "pasangan_label.csv", palsu, "Europe/Athens")
    salah_z = _zona(cekdata.periksa(path, "NY+7", SEKARANG)[0])
    teks = " ".join(salah_z.detail)
    assert "Wajar untuk Europe/Athens" not in teks
    assert "zona NY+7 dan jam server berganti DST di tanggal berbeda" in teks


def test_zona_eksplisit_yang_kalah_dari_kandidat_lain_dihentikan(palsu, folder):
    path = _tulis(folder / "pasangan_eksplisit.csv", palsu, "Europe/Athens")
    temuan, _ = cekdata.periksa(path, "NY+7", SEKARANG)
    assert _zona(temuan).level == cekdata.STOP


# --------------------------------------------- jalur tanpa celah (fail-open)


@pytest.fixture(scope="module")
def tanpa_celah(palsu):
    """Data 24/7 tanpa celah (mis. vendor yang mengisi bar akhir pekan): cek celah buta."""
    idx = pd.date_range("2026-01-05", "2026-12-04", freq="15min", tz="UTC", inclusive="left")
    return palsu.reindex(idx).ffill()


def test_tanpa_celah_geser_tujuh_jam_dihentikan(tanpa_celah, folder):
    # Q1-F1: dulu temuan_zona kembali CATATAN sebelum cek jam puncak.
    path = _tulis(folder / "tanpa_celah_+7.csv", tanpa_celah, "NY+7", 7)
    temuan, _ = cekdata.periksa(path, "NY+7", SEKARANG)
    z = _zona(temuan)
    assert z.level == cekdata.STOP
    assert any("Cek jam puncak gagal" in d for d in z.detail)
    assert cekdata.main(["--data", str(path), "--source-tz", "NY+7", "--now", "2026-12-07"]) == 1


def test_tanpa_celah_zona_benar_catatan_ambigu_bukan_ok(tanpa_celah, folder):
    """Tanpa celah, ±1 jam tidak bisa diperiksa: zona yang benar pun hanya CATATAN, dan
    kandidat yang tidak terbedakan disebut."""
    path = _tulis(folder / "tanpa_celah_eksplisit.csv", tanpa_celah, "Europe/Athens")
    z = _zona(cekdata.periksa(path, "Europe/Athens", SEKARANG)[0])
    assert z.level == cekdata.CATATAN
    teks = " ".join(z.detail)
    assert "TIDAK bisa diperiksa" in teks
    assert "Ambigu: Europe/Athens tidak bisa dibedakan dari" in teks and "NY+7" in teks


def test_tanpa_celah_mode_otomatis_menolak_geser_tujuh_jam(tanpa_celah, folder):
    # Di mode otomatis cek puncak ikut menentukan urutan (_kunci), jadi +7 j ditolak.
    path = _tulis(folder / "tanpa_celah_auto_+7.csv", tanpa_celah, "NY+7", 7)
    tz, _ = cekdata.pilih_zona(path)
    assert tz is None


def test_tanpa_celah_kandidat_seri_dilaporkan_ambigu(tanpa_celah, folder, capsys):
    # Q1-F3: dulu zona dipilih menurut urutan KANDIDAT (NY+7 dulu) tanpa peringatan.
    path = _tulis(folder / "tanpa_celah_benar.csv", tanpa_celah, "Europe/Athens")
    tz, semua = cekdata.pilih_zona(path)
    seri = [c.tz for c in semua if c.puncak_sesuai and not c.minggu_meleset]
    assert len(seri) >= 2  # prasyarat: NY+7, Athens, Etc/GMT-2, Etc/GMT-3 tidak terbedakan
    assert tz is None
    assert {c.tz for c in cekdata.zona_seri(semua)} == set(seri)
    assert cekdata.main(["--data", str(path), "--now", "2026-12-07"]) == 1
    assert "✗ Ambigu:" in capsys.readouterr().out


def test_zona_di_luar_kandidat_ikut_dibandingkan(palsu, folder):
    """Europe/Helsinki = jam Athens sepanjang tahun: harus seri dengan Athens (ambigu), dan
    tetap STOP di data server NY+7 karena NY+7 lebih cocok."""
    athens = _tulis(folder / "luar_athens.csv", palsu, "Europe/Athens")
    z = _zona(cekdata.periksa(athens, "Europe/Helsinki", SEKARANG)[0])
    assert z.level == cekdata.CATATAN
    assert any(d.startswith("Ambigu: Europe/Helsinki tidak bisa dibedakan dari Europe/Athens") for d in z.detail)
    ny7 = _tulis(folder / "luar_ny7.csv", palsu, "NY+7")
    assert _zona(cekdata.periksa(ny7, "Europe/Helsinki", SEKARANG)[0]).level == cekdata.STOP


def test_diagnostik_menolak_zona_pasangan_yang_salah(palsu, folder, tmp_path):
    """Jalur xauusd.diagnostik: zona pasangan yang salah kini DITOLAK_CEKDATA, bukan BOLEH LANJUT."""
    from xauusd import diagnostik

    path = _tulis(folder / "diag_athens.csv", palsu, "Europe/Athens")
    m = diagnostik.diagnose(path, "NY+7", now="2026-12-07")
    assert m["status"] == "DITOLAK_CEKDATA"
    assert m["cekdata"]["verdict"] == "JANGAN LANJUT"
