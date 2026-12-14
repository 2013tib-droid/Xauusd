"""Q25. Orakel sintetis independen untuk kontrak Paket 2."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path

import pytest

from tests.kualifikasi_fixture import mt5_bytes
from tests.test_kualifikasi_pisah import jalan, siapkan, DEV
from tests.test_kualifikasi_kalender import rec, sensus_penuh
from xauusd.kualifikasi import bar, kalender, kesiapan, manifest, pisah, waktu

T = datetime(2022, 12, 13, 13, 30, tzinfo=UTC)
M = timedelta(minutes=1)


def seri(n):
    return [bar.Bar(T + i*M, *map(Decimal, (100+i, 110+i, 98-i, 101+i)))
            for i in range(n)]


@pytest.mark.parametrize("n", [5, 15])
def test_bucket(n):
    rows = seri(n)
    end = T + 2*n*M
    b, = bar.agregasi(rows[::-1], n, T, end)
    assert (b.open, b.high, b.low, b.close, b.status) == (
        100, 109+n, 99-n, 100+n, "LENGKAP")
    del rows[1]
    assert bar.periksa_m1(rows, T, end).menit_hilang == n+1
    assert bar.agregasi(rows, n, T, end)[0].status == "PARSIAL"
    assert bar.agregasi(rows, n, T+M, end)[0].status == "TERPOTONG"


def test_zona():
    for z in ("Europe/Athens", "NY+7"):
        assert waktu.server_ke_utc(datetime(2021, 8, 9, 1, 45), z) == (
            datetime(2021, 8, 8, 22, 45, tzinfo=UTC), None)
    for month, day, reason in [(3, 28, "DST_TIDAK_ADA"), (10, 31, "DST_AMBIGU")]:
        assert waktu.server_ke_utc(datetime(2021, month, day, 3, 15),
                                   "Europe/Athens") == (None, reason)


def test_tolak_sebelum_hash(tmp_path, monkeypatch):
    src, mp, _ = siapkan(tmp_path, tujuan="validation", tindakan=["hash_sumber", "pisah_validation"])
    monkeypatch.setattr(pisah, "sha256_berkas", lambda _: pytest.fail("hash tanpa izin"))
    with pytest.raises(pisah.PemisahanDitolak, match="persetujuan_validasi_ref"):
        jalan(tmp_path, src, mp)
    assert not (tmp_path / "keluar").exists()


def test_identitas(tmp_path):
    src, mp, raw = siapkan(tmp_path)
    doc = jalan(tmp_path, src, mp)
    out = tmp_path / "keluar" / doc["keluaran"]["berkas"]
    assert out.read_bytes() == mt5_bytes(DEV[:3])
    assert src.read_bytes() == raw
    assert doc.pop("manifest_digest") == manifest.digest(doc)
    assert not doc["identik_dengan_sumber"]


def test_revisi():
    events = kalender.normalisasi([
        rec("s", "CPI", "2022-12-13T08:30", status="TERJADWAL"),
        rec("s", "CPI", "2022-12-13T08:30", status="DIBATALKAN",
            known="2022-12-13T13:25:00Z", versi=2)]).event
    matrix = kalender.cakupan(events, sensus_penuh(["2022-12"]), bulan=["2022-12"])
    assert kalender.status_blackout(T-10*M, events, matrix)[0] == "BLACKOUT"
    assert kalender.status_blackout(T, events, matrix)[0] == "CLEAR"
    assert kalender.status_blackout(T, events, {})[0] == "UNKNOWN"


def test_sources():
    cfg = json.loads((Path(kesiapan.BAWAAN).parent / "historical_calendar_sources.json").read_text())
    assert set(cfg["keluarga"]) == set(kalender.KELUARGA)
    assert cfg["bulan"] == 83 and cfg["status"] == "NOT_QUALIFIED"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="Q25-F1 sensus final tanpa bukti PIT")
def test_bukti_pit():
    events = kalender.normalisasi([rec("s", "CPI", "2022-12-13T08:30",
                                     known="2022-12-13T13:30:00Z")]).event
    census = sensus_penuh(["2022-12"], {("CPI", "2022-12"): 1})
    matrix = kalender.cakupan(events, census, bulan=["2022-12"])
    assert kalender.status_blackout(T-5*M, events, matrix)[0] == "UNKNOWN"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="Q25-F2 matriks tidak lengkap")
def test_satu_sel():
    assert kalender.kualifikasi({("CPI", "2022-12"): "LENGKAP"}, []) == "NOT_QUALIFIED"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="Q25-F3 inventaris gate hilang")
def test_inventaris():
    doc = kesiapan.muat()
    doc["item"] = [i for i in doc["item"] if i["id"] == "L5"]
    doc["phase04_historis"] = "READY_FOR_OWNER_AUTHORIZATION"
    assert kesiapan.validasi(doc) or kesiapan.evaluasi(doc)[0] == "BLOCKED"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="Q25-F4 hak simpan ditolak")
def test_hak():
    meta = dict.fromkeys(manifest.PROVENANCE_WAJIB, "fixture")
    meta.update(sha256="a"*64, sisi_harga="BID", hak_simpan=False)
    assert manifest.periksa_provenance(meta)[0] == "NOT_QUALIFIED"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="Q25-F5 hitungan menutupi menit hilang")
def test_menit_salah():
    rows = seri(5)
    rows[1] = bar.Bar(T+timedelta(seconds=30), 101, 102, 99, 100)
    assert not bar.periksa_m1(rows, T, T+5*M).lulus
    assert bar.agregasi(rows, 5, T, T+5*M)[0].status != "LENGKAP"
