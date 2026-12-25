"""Backtest diagnostik reproducible: gerbang holdout, gerbang cekdata, provenance, reproduksi."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mt5_palsu  # noqa: E402

from xauusd import diagnostik  # noqa: E402

NOW = "2023-03-20"


@pytest.fixture(scope="module")
def berkas(tmp_path_factory):
    d = mt5_palsu.bangkitkan("2022-01-03", "2023-03-17")
    return mt5_palsu.tulis(tmp_path_factory.mktemp("diag") / "XAUUSD_M15.csv", d)


@pytest.fixture(scope="module")
def hasil(berkas, tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    rc = diagnostik.main(["--data", str(berkas), "--source-tz", "NY+7", "--now", NOW, "--strategy", "trend",
                          "--out", str(out)])
    return rc, out, json.loads((out / "manifest.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("until", ["2023-01-02", "2024-06-01", "2025-01-01", "2026-12-01"])
def test_jendela_validasi_dan_holdout_ditolak(berkas, until):
    with pytest.raises(SystemExit, match="DITOLAK"):
        diagnostik.main(["--data", str(berkas), "--source-tz", "NY+7", "--until", until, "--now", NOW])


def test_manifest_provenance_dan_jendela(hasil, berkas):
    rc, out, m = hasil
    assert rc == 0 and m["status"] == "SELESAI_DIAGNOSTIK"
    assert m["label"].startswith("DIAGNOSTIK")
    assert m["input"]["sha256"] == diagnostik.sha256_file(berkas)
    assert m["input"]["load_stats"]["rows_kept"] == m["input"]["load_stats"]["rows_read"]
    # Data berkas sampai Maret 2023, tetapi tidak ada bar >= 2023-01-01 yang dipakai.
    assert pd.Timestamp(m["window"]["last_bar_utc"]) < pd.Timestamp("2023-01-01", tz="UTC")
    assert set(m["window"]["bars_per_year"]) == {"2022"}
    assert "TIDAK DITERAPKAN" in m["assumptions"]["news_blackout"]
    assert set(m["results"]) == {"base", "biaya_stress"}
    assert m["results"]["base"]["config"]["spread"] == 0.25
    assert m["results"]["biaya_stress"]["config"]["spread"] == pytest.approx(0.375)
    assert m["results"]["biaya_stress"]["config"]["slippage"] == 0.10
    assert (out / "ringkasan.txt").read_text(encoding="utf-8").startswith("DIAGNOSTIK")


def test_tidak_ada_trade_masuk_sesudah_batas(hasil):
    _, _, m = hasil
    for skenario in m["results"].values():
        for x in skenario["strategi"].values():
            assert set(x["per_tahun"]) <= {"2022"}


def test_setup_yang_dilewati_tercatat_menurut_penyebabnya(hasil):
    """T4 di #208: dulu setup yang ditolak karena RR tidak tercatat di laporan mana pun."""
    _, out, m = hasil
    assert "0.3 x ATR(14)" in m["assumptions"]["entry_gap"]
    assert "skip gap" in (out / "ringkasan.txt").read_text(encoding="utf-8")
    for skenario in m["results"].values():
        assert skenario["config"]["max_entry_gap_atr"] == 0.3
        for x in skenario["strategi"].values():
            assert {"skipped_entry_gap", "skipped_rr", "skipped_undersized_min_lot"} <= set(x)


def test_verify_mereproduksi_digest(hasil, berkas, capsys):
    _, out, m = hasil
    assert diagnostik.main(["--data", str(berkas), "--verify", str(out / "manifest.json")]) == 0
    assert "REPRODUKSI: COCOK" in capsys.readouterr().out
    assert m["results_sha256"] == diagnostik.digest(m["results"])


def test_verify_menolak_data_yang_diubah(hasil, berkas, tmp_path, capsys):
    _, out, _ = hasil
    teks = berkas.read_bytes().decode("utf-16").splitlines()
    kolom = teks[2000].split("\t")
    kolom[5] = f"{float(kolom[5]) + 0.37:.2f}"           # ubah satu harga close di 2022
    kolom[3] = f"{max(float(kolom[3]), float(kolom[5])):.2f}"
    kolom[4] = f"{min(float(kolom[4]), float(kolom[5])):.2f}"
    teks[2000] = "\t".join(kolom)
    ubah = tmp_path / "ubah.csv"
    ubah.write_bytes(("\r\n".join(teks) + "\r\n").encode("utf-16"))
    assert diagnostik.main(["--data", str(ubah), "--verify", str(out / "manifest.json")]) == 1
    assert "sha256 data berbeda" in capsys.readouterr().out


def test_cekdata_stop_menghentikan_backtest(berkas, tmp_path):
    # UTC salah 2–3 jam -> cekdata STOP -> tidak ada hasil, exit 1.
    rc = diagnostik.main(["--data", str(berkas), "--source-tz", "UTC", "--now", NOW, "--strategy", "trend",
                          "--out", str(tmp_path)])
    m = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert rc == 1 and m["status"] == "DITOLAK_CEKDATA" and "results" not in m


def test_data_tanpa_bar_development_tidak_dijalankan(tmp_path):
    d = mt5_palsu.bangkitkan("2023-01-02", "2023-06-30")
    f = mt5_palsu.tulis(tmp_path / "baru.csv", d)
    rc = diagnostik.main(["--data", str(f), "--source-tz", "NY+7", "--now", "2023-07-03", "--strategy", "trend",
                          "--out", str(tmp_path / "o")])
    m = json.loads((tmp_path / "o" / "manifest.json").read_text(encoding="utf-8"))
    assert rc == 1 and m["status"] == "TIDAK ADA DATA DI JENDELA DEVELOPMENT" and "results" not in m


def test_digest_stabil_terhadap_derau_float():
    a = {"x": 0.1 + 0.2, "y": [1, 2.0]}
    b = {"x": 0.3, "y": [1, 2.0]}
    assert diagnostik.digest(a) == diagnostik.digest(b)
    assert diagnostik.digest({"x": 0.3001}) != diagnostik.digest(b)
