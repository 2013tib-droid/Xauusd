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


def test_tanpa_source_tz_memilih_europe_athens(berkas):
    tz, semua = cekdata.pilih_zona(berkas)
    assert tz == "Europe/Athens"
    per_tz = {c.tz: c for c in semua}
    # Offset tetap salah di salah satu musim; UTC salah di keduanya.
    assert per_tz["Etc/GMT-3"].offset_dingin == -1 and per_tz["Etc/GMT-3"].offset_panas == 0
    assert per_tz["Etc/GMT-2"].offset_panas == 1 and per_tz["Etc/GMT-2"].offset_dingin == 0
    assert per_tz["UTC"].offset_panas == 3 and per_tz["UTC"].offset_dingin == 2


def test_athens_lolos_dengan_catatan_minggu_dst(berkas):
    temuan, tf = cekdata.periksa(berkas, "Europe/Athens", pd.Timestamp(SEKARANG, tz="UTC"))
    assert tf == pd.Timedelta(minutes=15)
    assert _level(temuan, "Zona waktu") == cekdata.CATATAN
    zona = next(t for t in temuan if t.judul == "Zona waktu")
    # 2026: AS 8 Mar vs Eropa 29 Mar (3 minggu), Eropa 25 Okt vs AS 1 Nov (1 minggu).
    assert "4 minggu" in zona.detail[1]
    assert all(t.level != cekdata.STOP for t in temuan)


@pytest.mark.parametrize("tz", ["Etc/GMT-3", "Etc/GMT-2", "UTC"])
def test_zona_salah_dihentikan(berkas, tz):
    temuan, _ = cekdata.periksa(berkas, tz, pd.Timestamp(SEKARANG, tz="UTC"))
    assert _level(temuan, "Zona waktu") == cekdata.STOP


def test_cli_exit_code(berkas, capsys):
    assert cekdata.main(["--data", str(berkas), "--now", SEKARANG]) == 0
    out = capsys.readouterr().out
    assert "Paling cocok: Europe/Athens" in out
    assert "--source-tz Europe/Athens --strategy all" in out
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
    # Tugas 4: verifikasi sesi dengan perintah yang ada di tugas.html.
    from xauusd.data import add_session

    df = add_session(load_csv(berkas, source_tz="Europe/Athens"))
    rng = (df.high - df.low).groupby(df.session).mean()
    assert rng["asia"] < rng["london"] and rng["asia"] < rng["ny"]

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


def test_asia_ramai_tidak_menolak_zona_yang_benar(palsu, tmp_path):
    # Pola 2025–2026: range per bar di jam Asia setara atau lebih besar dari London.
    df = palsu.copy()
    jam = df.index.tz_convert("Asia/Jakarta")
    jam = jam.hour + jam.minute / 60
    asia = (jam >= 7) & (jam < 12)
    tengah = (df.high + df.low) / 2
    df.loc[asia, "high"] = (tengah[asia] + (df.high - tengah)[asia] * 6).round(2)
    df.loc[asia, "low"] = (tengah[asia] - (tengah - df.low)[asia] * 6).round(2)
    df["high"] = df[["open", "high", "close"]].max(axis=1)
    df["low"] = df[["open", "low", "close"]].min(axis=1)
    path = mt5_palsu.tulis(tmp_path / "asia_ramai.csv", df)

    tz, semua = cekdata.pilih_zona(path)
    assert tz == "Europe/Athens"
    assert not next(c for c in semua if c.tz == tz).asia_paling_sepi

    temuan, _ = cekdata.periksa(path, "Europe/Athens", pd.Timestamp(SEKARANG, tz="UTC"))
    zona = next(t for t in temuan if t.judul == "Zona waktu")
    assert zona.level == cekdata.CATATAN
    assert any("BUKAN sesi paling sepi" in d for d in zona.detail)
    assert any(d.strip().startswith("2026") for d in zona.detail)

    # Zona yang salah tetap ditolak: celah pasar yang menentukan, bukan pola sesi.
    for salah in ("Etc/GMT-3", "UTC"):
        temuan, _ = cekdata.periksa(path, salah, pd.Timestamp(SEKARANG, tz="UTC"))
        assert _level(temuan, "Zona waktu") == cekdata.STOP
