import csv
from collections import Counter

import pytest

from tools.b3_dev import ROOT, build, read, stamp
from xauusd.kualifikasi.kalender import kualifikasi, normalisasi


def test_replay():
    releases = read("releases.csv")
    files, records = build(releases[::-1], read("census.csv"))
    for path, content in files.items():
        assert content == (ROOT / path).read_text(encoding="utf8")
    assert len(releases) == 245
    assert len(normalisasi(records).event) == 334
    cells = {(r["keluarga"], r["bulan"]): r["status"] for r in read("matrix.csv")}
    assert Counter(cells.values()) == {"LENGKAP": 105, "UNKNOWN": 183}
    assert kualifikasi(cells, []) == "NOT_QUALIFIED"
    assert all(v == "UNKNOWN" for (f, m), v in cells.items()
               if f not in ("CPI", "PPI", "NFP") or m == "2020-01")


def test_missing_and_duplicate_evidence():
    rows = read("releases.csv")
    with pytest.raises(ValueError, match="duplicate"):
        build(rows + rows[:1], [])
    files, _ = build(rows, [])
    assert {r["status"] for r in csv.DictReader(files["matrix.csv"].splitlines())} == {"UNKNOWN"}
    rows[0]["berikut"] = ""
    files, _ = build(rows, read("census.csv"))
    assert "CPI,2020-02,1,0,UNKNOWN" in files["matrix.csv"]
    rows[0]["lokal"] = "2020-01-14T08:31"
    with pytest.raises(ValueError, match="header"):
        build(rows, [])


def test_exceptions():
    events = {r["event_id"]: r for r in read("index.csv")}
    change = events["PCE-2021-11-24T08:30"]
    assert change["status"] == "CHANGE_REVIEW" and not change["known_at_utc"]
    assert change["terjadwal_utc"] == "2021-11-24T15:00:00Z"
    assert change["rilis_utc"] == "2021-11-24T13:30:00Z"
    assert events["FOMC-2020-03-15T17:00"]["known_at_utc"] == "2020-03-15T21:00:00Z"
    with pytest.raises(ValueError):
        stamp("2020-07-01T08:30", "EST")
    with pytest.raises(ValueError):
        stamp("2023-01-01T08:30", "EST")


def test_b18_reference_times_only():
    events = {r["event_id"]: r["rilis_utc"] for r in read("index.csv")}
    for day, family, local, utc in [
        ("2021-03-17", "FOMC", "14:00", "18:00"),
        ("2022-03-16", "FOMC", "14:00", "18:00"),
        ("2021-11-03", "FOMC", "14:00", "18:00"),
        ("2021-11-05", "NFP", "08:30", "12:30"),
        ("2021-12-15", "FOMC", "14:00", "19:00"),
        ("2021-12-03", "NFP", "08:30", "13:30"),
    ]:
        assert events[f"{family}-{day}T{local}"] == f"{day}T{utc}:00Z"


def test_pending_partitions_unknown_by_publication_month():
    from tools.b3_dev import pending

    census = read("census.csv")
    files, _ = build(read("releases.csv"), census)
    groups = pending(files["matrix.csv"], census)
    cells = [(family, month) for (family, _), months in groups.items() for month in months]
    assert len(cells) == len(set(cells)) == 183
    assert set(cells) == {(r["keluarga"], r["bulan"]) for r in read("matrix.csv")
                          if r["status"] == "UNKNOWN"}
    assert len(groups["PCE", "sensus"]) == 31
    assert len(groups["RETAIL_SALES", "sensus"]) == 28
    assert {"2020-10", "2021-10", "2022-12"} <= set(groups["PCE", "sensus"])
    assert groups["PCE", "sensus+jadwal"] == ["2020-01", "2021-11"]
    assert groups["CPI", "jadwal"] == ["2020-01"]
    assert len(groups["JOBLESS_CLAIMS", "sensus+referensi"]) == 36
