"""Paket 14 — regresi sintetis tambahan untuk serah terima IQA."""
from datetime import UTC, datetime, timedelta
import re

import pytest

from tests.test_kualifikasi_kalender import rec, sensus_penuh
from tests.test_kualifikasi_pisah import jalan, siapkan
from xauusd.kualifikasi import bar, kalender, kesiapan, manifest, pisah, waktu


def test_kosong_bahkan_di_luar_sesi():
    t = datetime(2022, 12, 10, tzinfo=UTC)
    assert not bar.periksa_m1([], t, t + timedelta(minutes=15)).lulus
    bulan = kalender.bulan_rentang(datetime(2020, 1, 1), datetime(2026, 12, 1))
    mx = kalender.cakupan([], sensus_penuh(bulan), bulan=bulan)
    assert kalender.kualifikasi(mx, []) == "NOT_QUALIFIED"
    lengkap = dict.fromkeys(mx, "LENGKAP")
    assert kalender.status_blackout(t, [], lengkap)[0] == "UNKNOWN"
    lengkap["CPI", "2026-12"] = lengkap.pop(("CPI", "2020-01"))
    assert kalender.kualifikasi(lengkap, []) == "NOT_QUALIFIED"


def test_pit_terlambat_dan_sensus_ganda():
    ev = kalender.normalisasi([rec("C", "CPI", "2022-12-13T08:30",
                                    known="2022-12-13T13:15:01Z")]).event
    bulan = ["2022-12"]
    s = sensus_penuh(bulan, {("CPI", bulan[0]): 1})
    mx = kalender.cakupan(ev, s + s[:1], bulan=bulan)
    assert mx["CPI", bulan[0]] != "LENGKAP"
    assert mx[s[0]["keluarga"], bulan[0]] == "UNKNOWN"


@pytest.mark.parametrize("nilai", [1, "true", False, None])
def test_gate_tidak_bisa_diturunkan(nilai):
    doc = kesiapan.muat()
    doc["phase04_historis"] = "READY_FOR_OWNER_AUTHORIZATION"
    for item in doc["item"]:
        item.update(status="VERIFIED", diverifikasi_oleh="IQA")
    doc["item"][0]["gate_phase04"] = nilai
    assert kesiapan.validasi(doc)
    assert kesiapan.evaluasi(doc)[0] == "BLOCKED"


@pytest.mark.parametrize("hak,ref", [(True, " "), (True, False), (1, "L"), ("false", "L"),
                                     ("ref", "L"), ([], "L"), (None, "L")])
def test_hak_positif_dan_rujukan(hak, ref):
    m = dict.fromkeys(manifest.PROVENANCE_WAJIB, "contoh")
    m.update(sha256="a"*64, sisi_harga="BID", hak_simpan=hak, lisensi_ref=ref)
    assert manifest.periksa_provenance(m)[0] == "NOT_QUALIFIED"


@pytest.mark.parametrize("mid", [r"..\luar", "A:B", "NUL", ".", "A/B", 1])
def test_nama_sebelum_hash(tmp_path, monkeypatch, mid):
    src, mp, _ = siapkan(tmp_path, mandat_id=mid)
    monkeypatch.setattr(pisah, "sha256_berkas", lambda _: pytest.fail("hash prematur"))
    with pytest.raises(pisah.PemisahanDitolak, match="mandat_id"):
        jalan(tmp_path, src, mp)


def test_m5_dengan_bukti_jarak_dan_versi(tmp_path):
    awal = datetime(2022, 12, 12, 8)
    src, mp, _ = siapkan(tmp_path, stamps=[awal, awal + timedelta(minutes=5)], timeframe_menit=5)
    man = jalan(tmp_path, src, mp)
    assert man["keluaran"]["jumlah_bar"] == 2
    assert re.fullmatch(r"system:\d{4}[a-z]+|tzdata \d{4}\.\d+", man["versi_tzdata"])


def test_versi_sistem_diutamakan_atau_ditolak(tmp_path, monkeypatch):
    (tmp_path / "Europe").mkdir()
    (tmp_path / "Europe/Athens").touch()
    monkeypatch.setattr(waktu.zoneinfo, "TZPATH", (str(tmp_path),))
    with pytest.raises(waktu.ZonaTidakSah):
        waktu.tzdata_version("Europe/Athens")
    (tmp_path / "tzdata.zi").write_text("# version 2026a\n")
    assert waktu.tzdata_version("Europe/Athens") == "system:2026a"


def test_digest_keluaran_diperiksa_sebelum_manifest(tmp_path, monkeypatch):
    src, mp, raw = siapkan(tmp_path)
    salin = pisah._salin_jendela

    def salin_rusak(sumber, tmp, *args):
        hasil = salin(sumber, tmp, *args)
        tmp.write_bytes(b"rusak")
        return hasil

    monkeypatch.setattr(pisah, "_salin_jendela", salin_rusak)
    with pytest.raises(pisah.PemisahanDitolak, match="DIGEST"):
        jalan(tmp_path, src, mp)
    assert src.read_bytes() == raw
    assert not (tmp_path / "keluar").exists()
