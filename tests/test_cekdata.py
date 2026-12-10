"""Uji coba alur malam ini (tugas 2–5 di web/tugas.html) di atas export MT5 tiruan.

Data tiruan meniru server broker konvensi NY close (jam New York + 7), UTF-16,
dengan jeda harian, akhir pekan, dan libur. Lihat tests/mt5_palsu.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mt5_palsu  # noqa: E402

from xauusd import cekdata, run  # noqa: E402
from xauusd.data import load_csv  # noqa: E402

SEKARANG = "2026-12-07"


@pytest.fixture(scope="module")
def palsu():
    # Mencakup kedua pergantian DST AS dan Eropa di 2026.
    return mt5_palsu.bangkitkan("2026-01-05", "2026-12-04")


@pytest.fixture(scope="module")
def berkas(palsu, tmp_path_factory):
    return mt5_palsu.tulis(tmp_path_factory.mktemp("mt5") / "XAUUSD_M15.csv", palsu)


def _level(temuan, judul):
    return next(t.level for t in temuan if t.judul == judul)


def test_berkas_tiruan_berbentuk_export_mt5(berkas):
    assert berkas.read_bytes()[:2] == b"\xff\xfe"  # UTF-16 LE ber-BOM
    teks = berkas.read_bytes().decode("utf-16")
    assert teks.startswith("<DATE>\t<TIME>\t<OPEN>")
    assert "\r\n" in teks


def test_tanpa_source_tz_memilih_ny_close_lalu_athens(berkas):
    # Data tiruan = konvensi NY close (jam New York + 7). Sejak v1.26 zona semu "NY+7" ikut
    # dibandingkan dan menang karena tidak ada minggu yang bergeser; Athens tetap urutan kedua.
    tz, semua = cekdata.pilih_zona(berkas)
    assert tz == "NY+7"
    per_tz = {c.tz: c for c in semua}
    assert per_tz["NY+7"].offset_panas == 0 and per_tz["NY+7"].offset_dingin == 0
    assert per_tz["NY+7"].minggu_meleset == []
    assert len(per_tz["Europe/Athens"].minggu_meleset) == 4
    # Offset tetap salah di salah satu musim; UTC salah di keduanya.
    assert per_tz["Etc/GMT-3"].offset_dingin == -1 and per_tz["Etc/GMT-3"].offset_panas == 0
    assert per_tz["Etc/GMT-2"].offset_panas == 1 and per_tz["Etc/GMT-2"].offset_dingin == 0
    assert per_tz["UTC"].offset_panas == 3 and per_tz["UTC"].offset_dingin == 2


def test_athens_di_data_ny_close_dihentikan_karena_ny7_lebih_cocok(berkas):
    # Sebelum C6 (temuan Q1-F2) ini hanya CATATAN: --source-tz eksplisit tidak dibandingkan
    # dengan kandidat lain, padahal NY+7 cocok tanpa minggu meleset.
    temuan, tf = cekdata.periksa(berkas, "Europe/Athens", pd.Timestamp(SEKARANG, tz="UTC"))
    assert tf == pd.Timedelta(minutes=15)
    assert _level(temuan, "Zona waktu") == cekdata.STOP
    zona = next(t for t in temuan if t.judul == "Zona waktu")
    # 2026: AS 8 Mar vs Eropa 29 Mar (3 minggu), Eropa 25 Okt vs AS 1 Nov (1 minggu).
    assert "4 minggu" in zona.detail[1]
    assert any(d.startswith("Zona lain lebih cocok dengan data ini: NY+7 (0 minggu meleset)")
               for d in zona.detail)
    # Selain zona, tidak ada STOP lain.
    assert all(t.level != cekdata.STOP for t in temuan if t.judul != "Zona waktu")


@pytest.mark.parametrize("tz", ["Etc/GMT-3", "Etc/GMT-2", "UTC"])
def test_zona_salah_dihentikan(berkas, tz):
    temuan, _ = cekdata.periksa(berkas, tz, pd.Timestamp(SEKARANG, tz="UTC"))
    assert _level(temuan, "Zona waktu") == cekdata.STOP


def test_asia_lebih_ramai_dari_london_tetap_lolos(palsu, tmp_path):
    # Data riil 2025–2026: sesi Asia sudah lebih ramai dari London. Dulu cek
    # "Asia paling sepi" menolak semua zona karena ini; jam puncak NY tidak terpengaruh.
    df = palsu.copy()
    wib = df.index.tz_convert("Asia/Jakarta")
    jam = wib.hour + wib.minute / 60
    for awal, akhir, kali in ((7, 12, 3.0), (19.5, 23, 2.0)):  # Asia ×3, NY ×2
        m = (jam >= awal) & (jam < akhir)
        lebar = (df.high - df.low)[m] * (kali - 1) / 2
        df.loc[m, "high"] += lebar
        df.loc[m, "low"] -= lebar
    path = mt5_palsu.tulis(tmp_path / "asia_ramai.csv", df)

    from xauusd.data import add_session

    sesi = add_session(load_csv(path, source_tz="Europe/Athens"))
    rng = (sesi.high - sesi.low).groupby(sesi.session).mean()
    assert rng["asia"] > rng["london"]  # prasyarat skenario

    # Data tiruan = jam New York + 7, jadi NY+7 yang terpilih (sejak v1.26).
    tz, _ = cekdata.pilih_zona(path)
    assert tz == "NY+7"
    sekarang = pd.Timestamp(SEKARANG, tz="UTC")
    temuan, _ = cekdata.periksa(path, "NY+7", sekarang)
    assert _level(temuan, "Zona waktu") == cekdata.OK
    # Athens dihentikan karena NY+7 lebih cocok (C6), bukan karena Asia ramai: cek jam puncak lolos.
    temuan, _ = cekdata.periksa(path, "Europe/Athens", sekarang)
    zona = next(t for t in temuan if t.judul == "Zona waktu")
    assert zona.level == cekdata.STOP
    assert any("Cek jam puncak:" in d and "sesuai" in d for d in zona.detail)
    assert not any("Cek jam puncak gagal" in d for d in zona.detail)


@pytest.mark.parametrize("jam, lolos", [(7, False), (8, True), (10, True), (11, False), (3, False)])
def test_jam_puncak_di_luar_jam_data_as_dihentikan(jam, lolos):
    c = cekdata.CekZona("Europe/Athens", 0, 0, [], "uji", jam)
    assert c.puncak_sesuai is lolos
    level = cekdata.temuan_zona(c, 1.0).level
    assert (level != cekdata.STOP) is lolos


def test_cli_exit_code(berkas, capsys):
    assert cekdata.main(["--data", str(berkas), "--now", SEKARANG]) == 0
    out = capsys.readouterr().out
    assert "Paling cocok: NY+7" in out
    assert "--source-tz NY+7 --strategy all" in out
    assert cekdata.main(["--data", str(berkas), "--source-tz", "UTC", "--now", SEKARANG]) == 1
    assert "JANGAN LANJUT" in capsys.readouterr().out


def test_data_rusak_terdeteksi(palsu, tmp_path):
    df = palsu.copy()
    df = df.drop(df.index[5000:5020])  # lubang 5 jam di tengah minggu
    i = df.index[8000]
    df.loc[i, "high"] = df.loc[i, "close"] + 200  # lonjakan
    j = df.index[9000]
    df.loc[j, "low"] = df.loc[j, "high"] + 1  # OHLC tidak konsisten
    path = mt5_palsu.tulis(tmp_path / "rusak.csv", df)
    # Satu baris ganda.
    teks = path.read_bytes().decode("utf-16").split("\r\n")
    path.write_bytes(("\r\n".join(teks[:100] + [teks[99]] + teks[100:])).encode("utf-16"))

    temuan, _ = cekdata.periksa(path, "Europe/Athens", pd.Timestamp(SEKARANG, tz="UTC"))
    by = {t.judul: t for t in temuan}
    assert by["Struktur berkas"].level == cekdata.CATATAN
    assert "1 stempel waktu ganda" in " ".join(by["Struktur berkas"].detail)
    assert by["Lonjakan harga"].level == cekdata.CATATAN
    assert by["Konsistensi OHLC"].level == cekdata.CATATAN
    assert any("5.0 jam" in d for d in by["Celah data"].detail)


def test_data_pendek_dan_basi(palsu, tmp_path):
    path = mt5_palsu.tulis(tmp_path / "pendek.csv", palsu.loc["2026-09-01":"2026-10-15"])
    temuan, _ = cekdata.periksa(path, "Europe/Athens", pd.Timestamp(SEKARANG, tz="UTC"))
    rentang = next(t for t in temuan if t.judul == "Rentang data")
    assert rentang.level == cekdata.STOP
    assert any("hari yang lalu" in d for d in rentang.detail)


def test_alur_malam_ini_end_to_end(berkas, tmp_path, capsys):
    # Tugas 4: zona terpilih dan pasar memuncak di jam rilis data AS.
    df = load_csv(berkas, source_tz="Europe/Athens")
    assert cekdata.cek_zona(df, "Europe/Athens", pd.Timedelta(minutes=15)).puncak_sesuai

    # Tugas 5: backtest semua strategi, dengan --export.
    export = tmp_path / "hasil_trade.csv"
    kode = run.main(
        ["--data", str(berkas), "--source-tz", "Europe/Athens", "--strategy", "all",
         "--export", str(export)]
    )
    out = capsys.readouterr().out
    assert kode == 0
    assert out.count("VERDIKT:") == 3
    for nama in ("breakout", "trend", "smc"):
        assert f"Strategi: {nama}" in out


def test_konsol_cp1252_tidak_crash(berkas, tmp_path):
    # PowerShell tanpa PYTHONUTF8: stdout cp1252. Dulu print("→") crash.
    import subprocess

    hasil = subprocess.run(
        [sys.executable, "-m", "xauusd.cekdata", "--data", str(berkas), "--now", SEKARANG],
        capture_output=True,
        env={**__import__("os").environ, "PYTHONIOENCODING": "cp1252"},
        cwd=Path(__file__).parent.parent,
    )
    assert hasil.returncode == 0, hasil.stderr.decode("cp1252", "replace")
    assert b"VERDIKT DATA" in hasil.stdout


def test_until_membuang_bar_dan_peringatan_holdout(berkas, capsys):
    # Data tiruan 2026 seluruhnya di holdout terkunci Phase 04: CLI harus memperingatkan.
    assert run.main(["--data", str(berkas), "--source-tz", "Europe/Athens", "--strategy", "smc"]) == 0
    out = capsys.readouterr().out
    assert "HOLDOUT TERKUNCI" in out and "--until 2023-01-01" in out
    # --until memotong data (eksklusif, UTC); di 2026-03-01 tetap holdout.
    assert run.main(["--data", str(berkas), "--source-tz", "Europe/Athens", "--strategy", "smc",
                     "--until", "2026-03-01"]) == 0
    out = capsys.readouterr().out
    akhir = out.split("→", 1)[1].split("(UTC)", 1)[0].strip()
    assert pd.Timestamp(akhir) < pd.Timestamp("2026-03-01", tz="UTC")
    assert "HOLDOUT TERKUNCI" in out
    # Tidak ada bar sebelum 2023: ditolak, bukan backtest kosong.
    with pytest.raises(SystemExit):
        run.main(["--data", str(berkas), "--source-tz", "Europe/Athens", "--until", "2023-01-01"])


def test_cekdata_menyarankan_jendela_development(berkas, capsys):
    cekdata.main(["--data", str(berkas), "--source-tz", "NY+7", "--now", SEKARANG])
    out = capsys.readouterr().out
    assert "--strategy all --until 2023-01-01" in out
    assert "tidak punya bar sebelum 2023-01-01" in out


def test_ny_close_tanpa_catatan_dst_dan_utc_tepat(berkas, palsu):
    temuan, _ = cekdata.periksa(berkas, "NY+7", pd.Timestamp(SEKARANG, tz="UTC"))
    assert _level(temuan, "Zona waktu") == cekdata.OK
    stats = {}
    ny = load_csv(berkas, source_tz="NY+7", stats=stats)
    athens = load_csv(berkas, source_tz="Europe/Athens")
    assert stats["rows_kept"] == len(ny) and stats["dropped_dst_ambiguous_or_missing"] == 0
    # Di minggu ketidakcocokan DST (9–27 Mar 2026), Athens menggeser bar 1 jam; NY+7 tidak.
    minggu = ny.index[(ny.index >= pd.Timestamp("2026-03-10", tz="UTC"))
                      & (ny.index < pd.Timestamp("2026-03-27", tz="UTC"))]
    assert len(minggu) and not minggu.isin(athens.index).all()
    # 00:00 server = 17:00 New York sepanjang tahun.
    ny_time = ny.index.tz_convert("America/New_York")
    assert not ((ny_time.hour == 17) & (ny_time.minute < 60)).any()  # jeda harian 17:00–18:00 NY kosong
