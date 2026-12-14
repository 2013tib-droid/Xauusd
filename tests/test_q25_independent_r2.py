"""Q25 putaran 2 (PAKET-9-20261214). Orakel sintetis independen tambahan.

Ditulis oleh reviewer, bukan penulis Paket 2. Hanya fixture sintetis: tidak ada data owner,
holdout, berkas campuran, atau backtest. Kegagalan yang sudah direproduksi ditandai
xfail strict dengan AssertionError, supaya perbaikan di masa depan memaksa xfail dicabut.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json

import pytest

from tests.kualifikasi_fixture import m1_bars, mt5_bytes
from tests.test_kualifikasi_kalender import rec, sensus_penuh
from tests.test_kualifikasi_pisah import DEV, jalan, siapkan
from xauusd.kualifikasi import bar, cli, kalender, kesiapan, pisah, waktu

UTC = timezone.utc
M = timedelta(minutes=1)


# ------------------------------------------------------------------ waktu dan sesi
def test_jam_sesi_minggu_dst_as_dihitung_independen():
    # Minggu 14 Mar 2021 DST AS mulai. Sesi Minggu 18:00 EDT (22:00 UTC) s.d. Jumat 17:00 EDT
    # (21:00 UTC) = 119 jam, dikurangi jeda harian Senin-Kamis 4 jam = 115 jam = 6.900 menit.
    mulai, akhir = datetime(2021, 3, 14, tzinfo=UTC), datetime(2021, 3, 20, tzinfo=UTC)
    rows = m1_bars(mulai, akhir)
    h = bar.periksa_m1(rows, mulai, akhir)
    assert h.lulus and h.menit_diharapkan == 6900 and h.menit_hilang == 0
    assert rows[0].ts == datetime(2021, 3, 14, 22, 0, tzinfo=UTC)
    assert rows[-1].ts == datetime(2021, 3, 19, 20, 59, tzinfo=UTC)
    # Jeda Selasa 17:00-18:00 EDT = 21:00-22:00 UTC: bucket M15 di dalam jeda tidak diterbitkan.
    jeda = datetime(2021, 3, 16, 21, 0, tzinfo=UTC)
    m15 = {b.ts: b for b in bar.agregasi(rows, 15, mulai, akhir)}
    assert all(jeda + k * 15 * M not in m15 for k in range(4))
    assert m15[jeda - 15 * M].status == "LENGKAP" and m15[jeda + 60 * M].status == "LENGKAP"


def test_athens_dan_ny7_berbeda_saat_dst_as_dan_eropa_tidak_sinkron():
    # 15 Mar 2021: AS sudah EDT, Eropa masih EET. Athens UTC+2, NY+7 = UTC+3.
    s = datetime(2021, 3, 15, 1, 0)
    assert waktu.server_ke_utc(s, "Europe/Athens")[0] == datetime(2021, 3, 14, 23, 0, tzinfo=UTC)
    assert waktu.server_ke_utc(s, "NY+7")[0] == datetime(2021, 3, 14, 22, 0, tzinfo=UTC)
    with pytest.raises(waktu.ZonaTidakSah):
        waktu.server_ke_utc(s, "")


# ------------------------------------------------------------------ pemisahan, mandat
def test_mandat_asli_tanpa_flag_ditolak_sebelum_hash(tmp_path, monkeypatch):
    src, mp, _ = siapkan(tmp_path, sintetis=False, tanda_tangan_ref="ref", reviewer="lain")
    monkeypatch.setattr(pisah, "sha256_berkas", lambda _: pytest.fail("hash tanpa izin"))
    with pytest.raises(pisah.PemisahanDitolak, match="mandat-asli"):
        jalan(tmp_path, src, mp)
    assert not (tmp_path / "keluar").exists()


@pytest.mark.parametrize("ubah", [
    dict(tujuan="holdout", tindakan=["hash_sumber", "pisah_holdout"]),
    dict(tujuan="validation", tindakan=["hash_sumber", "pisah_validation"], persetujuan_validasi_ref="x",
         jendela_utc={"mulai": "2023-01-01T00:00:00Z", "akhir": "2025-01-01T00:01:00Z"}),
    dict(jendela_utc={"mulai": "2020-01-01T00:00:00Z", "akhir": "2023-01-01T00:15:00Z"}),
])
def test_jendela_holdout_atau_lewat_plafon_ditolak(tmp_path, monkeypatch, ubah):
    src, mp, _ = siapkan(tmp_path, **ubah)
    monkeypatch.setattr(pisah, "sha256_berkas", lambda _: pytest.fail("hash sebelum izin"))
    with pytest.raises(pisah.PemisahanDitolak):
        jalan(tmp_path, src, mp)
    assert not (tmp_path / "keluar").exists()


def test_reproduksi_byte_dan_manifest_lintas_direktori(tmp_path):
    hasil = []
    for nama in ("a", "b"):
        d = tmp_path / nama
        d.mkdir()
        src, mp, _ = siapkan(d)
        man = jalan(d, src, mp)
        out = (d / "keluar" / man["keluaran"]["berkas"]).read_bytes()
        hasil.append((hashlib.sha256(out).hexdigest(), man))
    (h1, m1), (h2, m2) = hasil
    assert h1 == h2 == m1["keluaran"]["sha256"]
    assert m1 == m2  # manifest tidak memuat path absolut atau waktu eksekusi


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Q25-F6 mandat_id membentuk path keluaran tanpa sanitasi")
@pytest.mark.parametrize("jenis", ["relatif", "absolut"])
def test_mandat_id_tidak_boleh_keluar_dari_direktori_keluaran(tmp_path, jenis):
    korban = tmp_path / "korban.development.csv"
    korban.write_bytes(b"ASLI")
    mid = "../korban" if jenis == "relatif" else str(tmp_path / "korban")
    src, mp, _ = siapkan(tmp_path, mandat_id=mid)
    try:
        jalan(tmp_path, src, mp)
    except pisah.PemisahanDitolak:
        pass
    assert korban.read_bytes() == b"ASLI"  # tidak ditimpa diam-diam
    assert all(p.parent == tmp_path / "keluar" for p in tmp_path.rglob("*.csv")
               if p.name != src.name)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Q25-F8 timeframe mandat tidak dicocokkan dengan jarak bar")
def test_timeframe_mandat_lebih_kecil_dari_data(tmp_path):
    # Berkas M15 tetapi mandat menyatakan M5 dan batas akhir 23:50 UTC. Bar 23:45 UTC
    # sebenarnya selesai 00:00, sesudah jendela.akhir, tetapi tetap ditulis.
    src, mp, _ = siapkan(tmp_path, timeframe_menit=5,
                         jendela_utc={"mulai": "2020-01-01T00:00:00Z", "akhir": "2022-12-31T23:50:00Z"})
    try:
        man = jalan(tmp_path, src, mp)
    except pisah.PemisahanDitolak:
        return
    assert man["keluaran"]["jumlah_bar"] == 2


# ------------------------------------------------------------------ agregasi
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Q25-F5 status bucket dari hitungan, bar di luar sesi diberi LENGKAP")
def test_bucket_di_jeda_harian_tidak_lengkap():
    t = datetime(2022, 12, 13, 22, 0, tzinfo=UTC)  # Selasa 17:00 EST, jeda harian
    rows = [bar.Bar(t + i * M, *map(Decimal, ("1", "2", "0.5", "1"))) for i in range(15)]
    assert bar.periksa_m1(rows, t, t + 15 * M).kode() == {"BAR_DI_LUAR_SESI": 15}
    b, = bar.agregasi(rows, 15, t, t + 15 * M)
    assert b.n_diharapkan == 0
    assert b.status != "LENGKAP"


# ------------------------------------------------------------------ kalender §7
def _matriks(events, jumlah, bulan=("2022-12",)):
    return kalender.cakupan(events, sensus_penuh(list(bulan), jumlah), bulan=list(bulan))


def test_batas_fomc_30_60_dan_rilis_terlambat_inklusif():
    ev = kalender.normalisasi([
        rec("F", "FOMC", "2022-12-14T14:00"),
        rec("C", "CPI", "2022-12-13T08:30", aktual="2022-12-13T13:40:00Z")]).event
    mx = _matriks(ev, {("FOMC", "2022-12"): 1, ("CPI", "2022-12"): 1})
    f = datetime(2022, 12, 14, 19, 0, tzinfo=UTC)
    assert [kalender.status_blackout(f + d * M, ev, mx)[0] for d in (-31, -30, 60, 61)] == [
        "CLEAR", "BLACKOUT", "BLACKOUT", "CLEAR"]
    c = datetime(2022, 12, 13, 13, 40, tzinfo=UTC)  # aktual 10 menit sesudah jadwal
    assert [kalender.status_blackout(c + d * M, ev, mx)[0] for d in (15, 16)] == ["BLACKOUT", "CLEAR"]


def test_satu_keluarga_tanpa_sensus_tidak_pernah_clear():
    ev = kalender.normalisasi([rec("C", "CPI", "2022-12-13T08:30")]).event
    sensus = [s for s in sensus_penuh(["2022-12"], {("CPI", "2022-12"): 1})
              if s["keluarga"] != "FED_CHAIR"]
    mx = kalender.cakupan(ev, sensus, bulan=["2022-12"])
    t0 = datetime(2022, 12, 1, tzinfo=UTC)
    hasil = {kalender.status_blackout(t0 + k * 7 * M, ev, mx)[0] for k in range(0, 31 * 24 * 60 // 7)}
    assert hasil == {"UNKNOWN"}


def test_cpi_jadwal_tanpa_bukti_rilis_unknown():
    ev = kalender.normalisasi([
        rec("C", "CPI", "2022-12-13T08:30", status="TERJADWAL"),
        rec("C", "CPI", "2022-12-13T08:30", known="2022-12-13T13:31:00Z", versi=2)]).event
    mx = _matriks(ev, {("CPI", "2022-12"): 1})
    assert mx[("CPI", "2022-12")] == "LENGKAP"
    t = datetime(2022, 12, 13, 13, 30, tzinfo=UTC)
    assert kalender.status_blackout(t - M, ev, mx)[0] == "BLACKOUT"
    assert kalender.status_blackout(t, ev, mx)[0] == "UNKNOWN"   # rilis belum terbukti
    assert kalender.status_blackout(t + 15 * M, ev, mx)[0] == "BLACKOUT"
    assert kalender.status_blackout(t + 16 * M, ev, mx)[0] == "CLEAR"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Q25-F7 Jobless Claims tanpa bukti rilis jatuh ke CLEAR")
def test_claims_tanpa_bukti_rilis_tidak_clear():
    # Versi 1 jadwal tanpa jam rilis; versi RILIS baru diketahui 13:31 UTC. Sensus akhir lengkap.
    ev = kalender.normalisasi([
        rec("J", "JOBLESS_CLAIMS", "2022-12-15T08:30", status="TERJADWAL"),
        rec("J", "JOBLESS_CLAIMS", "2022-12-15T08:30", known="2022-12-15T13:31:00Z", versi=2)]).event
    mx = _matriks(ev, {("JOBLESS_CLAIMS", "2022-12"): 1})
    t = datetime(2022, 12, 15, 13, 30, tzinfo=UTC)
    assert kalender.status_blackout(t - M, ev, mx)[0] == "KETATKAN_SL"
    assert kalender.status_blackout(t + 5 * M, ev, mx)[0] == "KETATKAN_SL"
    assert kalender.status_blackout(t, ev, mx)[0] != "CLEAR"


# ------------------------------------------------------------------ checklist dan governance
def test_checklist_repo_konsisten_dengan_rekonsiliasi(capsys):
    doc = kesiapan.muat()
    item = {i["id"]: i for i in doc["item"]}
    assert kesiapan.validasi(doc) == []
    status, penghalang = kesiapan.evaluasi(doc)
    assert status == "BLOCKED" and len(penghalang) == 15 and "L5" not in penghalang
    assert item["L5"]["gate_phase04"] is False and item["L5"]["status"] == "BLOCKED"
    assert (item["B19-2021"]["status"], item["B19-2026"]["status"]) == ("PENDING", "BLOCKED")
    assert not any(i["status"] == "VERIFIED" for i in doc["item"])
    ds = {d["sha256"][:8]: d for d in doc["dataset"]}
    assert ds["a5d935ee"]["zona"] == "Europe/Athens" and ds["335d2db9"]["zona"] is None
    assert ds["335d2db9"]["partisi"] == ds["a5d935ee"]["partisi"] == "development"
    assert "TERSEGEL" in ds["df7bcb69"]["partisi"]
    assert cli.main(["kesiapan", "--json"]) == 3
    out = json.loads(capsys.readouterr().out)
    assert out == {"phase04_historis": "BLOCKED", "penghalang": penghalang}


def test_fixture_dev_tidak_memuat_bar_sesudah_plafon():
    # Penjaga fixture: bar terakhir yang ditulis berakhir tepat di 2023-01-01 00:00 UTC.
    utc = [waktu.server_ke_utc(s, "Europe/Athens")[0] for s in DEV]
    assert utc[2] + 15 * M == pisah.PLAFON_DEVELOPMENT and utc[3] == pisah.PLAFON_DEVELOPMENT
    assert mt5_bytes(DEV[:1]).startswith(b"\xff\xfe")
