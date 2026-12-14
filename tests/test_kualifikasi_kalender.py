"""Paket 2 — kalender berita B3: normalisasi dan blackout tri-state (sintetis).

Event di bawah adalah record fixture; jam 08:30/14:00 ET meniru pola rilis resmi,
tetapi tanggalnya tidak diklaim sebagai jadwal historis yang terverifikasi.
"""
from datetime import datetime, timedelta, timezone

import pytest

from xauusd.kualifikasi.kalender import (KELUARGA, bulan_rentang, cakupan, kualifikasi,
                                         lokal_ke_utc, normalisasi, status_blackout)

UTC = timezone.utc
SHA = "f" * 64


def rec(eid, kel, lokal, known="2022-11-01T00:00:00Z", status="RILIS", aktual=None, **kw):
    r = dict(event_id=eid, keluarga=kel, terjadwal_lokal=lokal, zona_lokal="America/New_York",
             known_at_utc=known, sumber_url="https://example.invalid/fixture",
             sumber_sha256=SHA, diambil_utc="2026-12-14T00:00:00Z", status=status)
    if aktual is None and status == "RILIS":
        aktual = lokal_ke_utc(lokal, "America/New_York").strftime("%Y-%m-%dT%H:%M:%SZ")
    if aktual:
        r["rilis_aktual_utc"] = aktual
    r.update(kw)
    return r


def sensus_penuh(bulan, jumlah=None):
    jumlah = jumlah or {}
    return [dict(keluarga=k, bulan=b, jumlah_diharapkan=jumlah.get((k, b), 0),
                 sumber_sensus="fixture") for k in KELUARGA for b in bulan]


BULAN = ["2022-11", "2022-12", "2023-01"]
EVENTS = [rec("CPI-2022-12", "CPI", "2022-12-13T08:30"),
          rec("FOMC-2022-12", "FOMC", "2022-12-14T14:00"),
          rec("CLM-2022-12-15", "JOBLESS_CLAIMS", "2022-12-15T08:30")]
JUMLAH = {("CPI", "2022-12"): 1, ("FOMC", "2022-12"): 1, ("JOBLESS_CLAIMS", "2022-12"): 1}


def siap(events=EVENTS, jumlah=JUMLAH, bulan=BULAN):
    n = normalisasi(events)
    assert not n.karantina, n.karantina
    return n.event, cakupan(n.event, sensus_penuh(bulan, jumlah), bulan=bulan)


def t(s):
    return datetime.fromisoformat(s).replace(tzinfo=UTC)


def test_konversi_dst_new_york():
    assert lokal_ke_utc("2022-12-13T08:30", "America/New_York") == t("2022-12-13T13:30")
    assert lokal_ke_utc("2022-06-10T08:30", "America/New_York") == t("2022-06-10T12:30")
    with pytest.raises(ValueError, match="DST"):
        lokal_ke_utc("2022-03-13T02:30", "America/New_York")
    with pytest.raises(ValueError, match="zona"):
        lokal_ke_utc("2022-12-13T08:30", "")
    with pytest.raises(ValueError, match="kanonik"):
        lokal_ke_utc("2022-12-13T08:30-05:00", "America/New_York")


def test_blackout_15_15_batas_inklusif():
    ev, mx = siap()
    assert status_blackout(t("2022-12-13T13:15"), ev, mx)[0] == "BLACKOUT"
    assert status_blackout(t("2022-12-13T13:45"), ev, mx)[0] == "BLACKOUT"
    assert status_blackout(t("2022-12-13T13:14"), ev, mx)[0] == "CLEAR"
    assert status_blackout(t("2022-12-13T13:46"), ev, mx)[0] == "CLEAR"


def test_fomc_30_60():
    ev, mx = siap()
    assert status_blackout(t("2022-12-14T18:30"), ev, mx)[0] == "BLACKOUT"
    assert status_blackout(t("2022-12-14T20:00"), ev, mx)[0] == "BLACKOUT"
    assert status_blackout(t("2022-12-14T18:29"), ev, mx)[0] == "CLEAR"
    assert status_blackout(t("2022-12-14T20:01"), ev, mx)[0] == "CLEAR"


def test_claims_ketatkan_sl_bukan_blackout():
    ev, mx = siap()
    assert status_blackout(t("2022-12-15T13:30"), ev, mx) == ("KETATKAN_SL", "CLM-2022-12-15")


def test_cakupan_tidak_ada_menjadi_unknown_bukan_clear():
    n = normalisasi(EVENTS)
    mx = cakupan(n.event, [], bulan=BULAN)
    assert set(mx.values()) == {"UNKNOWN"}
    assert status_blackout(t("2022-12-20T10:00"), n.event, mx)[0] == "UNKNOWN"
    # satu keluarga hilang sensusnya -> tetap UNKNOWN
    s = [x for x in sensus_penuh(BULAN, JUMLAH) if not (x["keluarga"] == "PCE" and x["bulan"] == "2022-12")]
    assert status_blackout(t("2022-12-20T10:00"), n.event, cakupan(n.event, s, bulan=BULAN))[0] == "UNKNOWN"
    assert kualifikasi(mx, []) == "NOT_QUALIFIED"


def test_sensus_tidak_cocok_dan_tepi_bulan():
    ev, mx = siap(jumlah={**JUMLAH, ("NFP", "2022-12"): 1})
    assert mx[("NFP", "2022-12")] == "TIDAK_COCOK"
    assert status_blackout(t("2022-12-20T10:00"), ev, mx)[0] == "UNKNOWN"
    ev, mx = siap(bulan=["2022-12"])
    # 31 Des 23:00 menyentuh Januari yang tidak disensus
    assert status_blackout(t("2022-12-31T23:00"), ev, mx)[0] == "UNKNOWN"


def test_point_in_time_known_at_dan_reschedule():
    asli = rec("PPI-X", "PPI", "2022-12-09T08:30", known="2022-11-01T00:00:00Z",
               status="DIJADWALKAN_ULANG", aktual="", versi=1)
    baru = rec("PPI-X", "PPI", "2022-12-12T08:30", known="2022-12-08T15:00:00Z", versi=2)
    ev, mx = siap(EVENTS + [asli, baru], jumlah={**JUMLAH, ("PPI", "2022-12"): 1})
    # Pada 7 Des hanya versi 1 (jadwal 9 Des) yang diketahui; di luar jendela -> CLEAR
    assert status_blackout(t("2022-12-07T12:00"), ev, mx)[0] == "CLEAR"
    # Sesudah reschedule diketahui, 9 Des bebas dan 12 Des blackout
    assert status_blackout(t("2022-12-09T13:30"), ev, mx)[0] == "CLEAR"
    assert status_blackout(t("2022-12-12T13:30"), ev, mx)[0] == "BLACKOUT"


def test_rilis_terlambat_memperpanjang_blackout():
    tunda = rec("NFP-T", "NFP", "2022-12-02T08:30", aktual="2022-12-02T14:10:00Z")
    ev, mx = siap(EVENTS + [tunda], jumlah={**JUMLAH, ("NFP", "2022-12"): 1})
    assert status_blackout(t("2022-12-02T14:00"), ev, mx)[0] == "BLACKOUT"
    assert status_blackout(t("2022-12-02T14:25"), ev, mx)[0] == "BLACKOUT"
    assert status_blackout(t("2022-12-02T14:26"), ev, mx)[0] == "CLEAR"


def test_rilis_tidak_terverifikasi_menjadi_unknown():
    belum = rec("CPI-B", "CPI", "2022-11-10T08:30", status="TERJADWAL", aktual="")
    n = normalisasi(EVENTS + [belum])
    mx = cakupan(n.event, sensus_penuh(BULAN, {**JUMLAH, ("CPI", "2022-11"): 1}), bulan=BULAN)
    assert mx[("CPI", "2022-11")] == "BELUM_TERVERIFIKASI"
    assert status_blackout(t("2022-11-20T10:00"), n.event, mx)[0] == "UNKNOWN"


def test_rilis_dibatalkan_tidak_dihitung_dan_tidak_blackout():
    batal = rec("CPI-BATAL", "CPI", "2022-11-10T08:30", status="DIBATALKAN", aktual="")
    ev, mx = siap(EVENTS + [batal])
    assert mx[("CPI", "2022-11")] == "LENGKAP"
    assert status_blackout(t("2022-11-10T13:30"), ev, mx)[0] == "CLEAR"


@pytest.mark.parametrize("ubah,pesan", [
    ({"zona_lokal": ""}, "field hilang"),
    ({"keluarga": "ISM"}, "§7"),
    ({"terjadwal_utc": "2022-12-13T12:30:00Z"}, "bertentangan"),
    ({"status": "RILIS", "rilis_aktual_utc": None}, "RILIS"),
    ({"sumber_sha256": "abc"}, "SHA"),
    ({"known_at_utc": "2022-11-01T00:00:00"}, "Z"),
])
def test_record_rusak_dikarantina(ubah, pesan):
    r = rec("CPI-R", "CPI", "2022-12-13T08:30")
    r.update(ubah)
    if r.get("rilis_aktual_utc") is None:
        r.pop("rilis_aktual_utc", None)
    n = normalisasi([r])
    assert not n.event and pesan in n.karantina[0][1]


def test_rentang_penelitian_83_bulan():
    b = bulan_rentang(t("2020-01-01T00:00"), t("2026-12-01T00:00"))
    assert len(b) == 83 and b[0] == "2020-01" and b[-1] == "2026-11"


def test_kualifikasi_hanya_bila_semua_lengkap():
    ev, mx = siap()
    assert kualifikasi(mx, []) == "NOT_QUALIFIED"
    bulan = bulan_rentang(t("2020-01-01T00:00"), t("2026-12-01T00:00"))
    ev, mx = siap(bulan=bulan)
    assert len(mx) == 664
    assert kualifikasi(mx, []) == "QUALIFIED_PENDING_IQA"
    assert kualifikasi(mx, [({}, "x")]) == "NOT_QUALIFIED"
