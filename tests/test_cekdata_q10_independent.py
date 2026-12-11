"""Q10: jadwal sintetis dari jam lokal NY, tanpa generator atau CSV pasar."""
import json
from datetime import date, timedelta

import pandas as pd
import pytest

from xauusd import cekdata, diagnostik
from xauusd.data import server_to_utc

ZONES = ("Europe/Athens", "NY+7")


def fixture_csv(path, zone, start, end, peaks, *, shift=0, continuous=False, transition_peak=None):
    dates = pd.date_range(start, end, freq="15min", inclusive="left", tz="America/New_York")
    if not continuous:
        day = dates.day_of_week
        hour = dates.hour
        dates = dates[((day < 4) & (hour != 17)) | ((day == 4) & (hour < 17))
                      | ((day == 6) & (hour >= 18))]
    if zone == "NY+7":
        stamps = dates.tz_localize(None) + pd.Timedelta(hours=7 + shift)
    else:
        stamps = dates.tz_convert(zone).tz_localize(None) + pd.Timedelta(hours=shift)
    width = [peaks.get(hour, 0.5) for hour in dates.hour]
    if transition_peak is not None:
        width = [12 if stamp.month == 3 and 14 <= stamp.day <= 24
                 and stamp.hour == transition_peak else value
                 for stamp, value in zip(dates, width)]
    pd.DataFrame({"datetime": stamps, "open": 1900, "high": 1900 + pd.Series(width),
                  "low": 1899.5, "close": 1900}).to_csv(path, index=False)
    return path


def run_cek(path, now, zone=None):
    args = ["--data", str(path), "--now", now]
    if zone is not None:
        args += ["--source-tz", zone]
    return cekdata.main(args)


@pytest.fixture
def intercept_engine(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Engine tidak boleh dipanggil oleh kontrol negatif Q10")
    monkeypatch.setattr(diagnostik, "run_strategies", forbidden)


def rejected(path, zone, now, out):
    assert diagnostik.main(["--data", str(path), "--source-tz", zone,
                            "--now", now, "--out", str(out)]) == 1
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["status"] == "DITOLAK_CEKDATA"
    assert "results" not in manifest
    return next(t for t in manifest["cekdata"]["temuan"] if t["judul"] == "Zona waktu")


@pytest.mark.parametrize("zone", ZONES)
@pytest.mark.parametrize("peak,neighbor,delta", [(7, 8, 0.04), (11, 10, 0.23)])
@pytest.mark.parametrize("start,end", [("2021-01-10", "2022-12-23"), ("2018-01-07", "2018-12-21")])
def test_gap_evidence_wins_even_when_peak_fails(
    tmp_path, capsys, intercept_engine, zone, peak, neighbor, delta, start, end,
):
    wrong = next(z for z in ZONES if z != zone)
    path = fixture_csv(tmp_path / "synthetic.csv", zone, start, end, {peak: 2 + delta, neighbor: 2})
    chosen, candidates = cekdata.pilih_zona(path)
    assert chosen is None
    first = candidates[0]
    alternate = next(c for c in candidates if c.tz == wrong)
    assert first.tz == zone and first.jam_puncak_ny == peak
    assert first.offset_panas == first.offset_dingin == 0
    assert len(first.minggu_meleset) == 0 < len(alternate.minggu_meleset)
    now = str(date.fromisoformat(end) + timedelta(days=2))
    assert run_cek(path, now) == 1
    assert "Kandidat lain tidak dipilih" in capsys.readouterr().out
    finding = rejected(path, wrong, now, tmp_path / "wrong")
    assert finding["level"] == cekdata.STOP
    assert any("lebih sedikit minggu meleset" in line for line in finding["detail"])
    rejected(path, zone, now, tmp_path / "right")


@pytest.mark.parametrize("zone", ZONES)
@pytest.mark.parametrize("shift", [-1, 0, 1, 7])
def test_shift_and_matching_cli(tmp_path, capsys, intercept_engine, zone, shift):
    path = fixture_csv(tmp_path / "synthetic.csv", zone, "2022-01-09", "2022-12-23",
                       {9: 2}, shift=shift)
    now = "2022-12-24"
    if shift:
        assert run_cek(path, now) == run_cek(path, now, zone) == 1
        rejected(path, zone, now, tmp_path / "shift")
    else:
        assert run_cek(path, now) == run_cek(path, now, zone) == 0
        assert f"Paling cocok: {zone}" in capsys.readouterr().out
        for offset in ("UTC", "Etc/GMT-2", "Etc/GMT-3"):
            rejected(path, offset, now, tmp_path / offset.replace("/", "_"))
        if zone == "Europe/Athens":
            assert run_cek(path, now, "Europe/Helsinki") == 0
            assert "Ambigu: Europe/Helsinki" in capsys.readouterr().out


@pytest.mark.parametrize("continuous", [False, True])
def test_ambiguous_auto_and_explicit(tmp_path, capsys, monkeypatch, continuous):
    path = fixture_csv(tmp_path / "synthetic.csv", "Europe/Athens", "2022-05-01", "2022-09-01",
                       {9: 2}, continuous=continuous)
    now = "2022-09-02"
    assert run_cek(path, now) == 1
    output = capsys.readouterr().out
    assert "Ambigu:" in output
    assert ("tidak ada celah pasar" if continuous else "celah pasar ada") in output
    assert run_cek(path, now, "Europe/Athens") == 0
    assert "Ambigu:" in capsys.readouterr().out

    # Catat perilaku saat ini tanpa menghitung hasil strategi.
    monkeypatch.setattr(diagnostik, "run_strategies", lambda *args: {})
    manifest = diagnostik.diagnose(path, "Europe/Athens", now=now)
    assert manifest["status"] == "SELESAI_DIAGNOSTIK"
    assert manifest["cekdata"]["verdict"] == "BOLEH LANJUT"


def test_gapless_large_shift_is_rejected(tmp_path, intercept_engine):
    path = fixture_csv(tmp_path / "synthetic.csv", "Europe/Athens", "2022-05-01", "2022-09-01",
                       {9: 2}, shift=7, continuous=True)
    assert run_cek(path, "2022-09-02") == 1
    rejected(path, "Europe/Athens", "2022-09-02", tmp_path / "shift")


@pytest.mark.parametrize("zone,peak,misread", [("NY+7", 7, 8), ("Europe/Athens", 11, 10)])
def test_wrong_candidate_really_passes_peak(tmp_path, intercept_engine, zone, peak, misread):
    wrong = next(z for z in ZONES if z != zone)
    path = fixture_csv(tmp_path / "synthetic.csv", zone, "2022-01-09", "2022-12-23",
                       {9: 0.55}, transition_peak=peak)
    chosen, candidates = cekdata.pilih_zona(path)
    assert chosen is None
    assert candidates[0].tz == zone and candidates[0].jam_puncak_ny == peak
    alternate = next(c for c in candidates if c.tz == wrong)
    assert alternate.jam_puncak_ny == misread and alternate.puncak_sesuai
    assert alternate.offset_panas == alternate.offset_dingin == 0
    assert alternate.minggu_meleset
    rejected(path, wrong, "2022-12-24", tmp_path / "wrong")


@pytest.mark.parametrize("zone,stamps", [
    ("NY+7", ["2022-03-13 09:15", "2022-11-06 08:15"]),
    ("Europe/Athens", ["2022-03-27 03:15", "2022-10-30 03:15"]),
])
def test_dst_gap_and_fold_are_not_guessed(zone, stamps):
    assert server_to_utc(pd.DatetimeIndex(stamps), zone).isna().all()


def test_rows_outside_development_can_change_diagnostic_gate(tmp_path, monkeypatch):
    dev = fixture_csv(tmp_path / "dev.csv", "Europe/Athens", "2022-01-09", "2022-12-31", {9: 2})
    later = fixture_csv(tmp_path / "later.csv", "Europe/Athens", "2023-01-01", "2023-06-30", {11: 12})
    mixed = tmp_path / "mixed.csv"
    pd.concat([pd.read_csv(dev), pd.read_csv(later)], ignore_index=True).to_csv(mixed, index=False)
    calls = []

    def record_window(frame, *args):
        calls.append(frame.index.max())
        return {}

    monkeypatch.setattr(diagnostik, "run_strategies", record_window)
    options = {"now": "2023-07-01", "until": "2023-01-01"}
    assert diagnostik.diagnose(dev, "Europe/Athens", **options)["status"] == "SELESAI_DIAGNOSTIK"
    result = diagnostik.diagnose(mixed, "Europe/Athens", **options)
    assert result["status"] == "DITOLAK_CEKDATA"
    assert len(calls) == 1 and calls[0] < pd.Timestamp("2023-01-01", tz="UTC")
    zone = next(t for t in result["cekdata"]["temuan"] if t["judul"] == "Zona waktu")
    assert any("Cek jam puncak gagal" in line for line in zone["detail"])
