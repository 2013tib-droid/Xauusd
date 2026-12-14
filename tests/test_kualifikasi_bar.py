"""Paket 2 — integritas & agregasi M1 (sintetis)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import dataclasses

import pytest

from tests.kualifikasi_fixture import m1_bars, mt5_bytes, server_naif
from xauusd.kualifikasi.bar import FormatTidakSah, agregasi, baca_mt5, dalam_sesi, periksa_m1
from xauusd.kualifikasi.manifest import digest, periksa_provenance
from xauusd.kualifikasi.waktu import ZonaTidakSah, server_ke_utc

UTC = timezone.utc
# Selasa 2021-03-09: jam 12:00–14:00 UTC (pasar buka, tanpa jeda)
A, B = datetime(2021, 3, 9, 12, 0, tzinfo=UTC), datetime(2021, 3, 9, 14, 0, tzinfo=UTC)


def test_agregasi_ohlc_m5_m15():
    bars = m1_bars(A, B)
    m15 = agregasi(bars, 15, A, B)
    assert len(m15) == 8 and all(b.status == "LENGKAP" and b.n_m1 == 15 for b in m15)
    first = bars[:15]
    assert m15[0].open == first[0].open and m15[0].close == first[-1].close
    assert m15[0].high == max(b.high for b in first) and m15[0].low == min(b.low for b in first)
    assert len(agregasi(bars, 5, A, B)) == 24


def test_agregasi_menolak_timeframe_lain_dan_duplikat():
    with pytest.raises(ValueError):
        agregasi(m1_bars(A, B), 30, A, B)
    with pytest.raises(ValueError, match="duplikat"):
        agregasi(m1_bars(A, B, duplikat={A}), 15, A, B)


def test_missing_interval_dan_candle_parsial():
    hilang = {A + timedelta(minutes=k) for k in (3, 4, 5)}
    bars = m1_bars(A, B, lewati=hilang)
    h = periksa_m1(bars, A, B)
    assert h.menit_hilang == 3 and h.kode() == {"GAP_TIDAK_TERKLASIFIKASI": 1}
    m15 = agregasi(bars, 15, A, B)
    assert m15[0].status == "PARSIAL" and m15[0].n_m1 == 12 and m15[1].status == "LENGKAP"


def test_bucket_tanpa_m1_tidak_dibuat_rekaan():
    hilang = {A + timedelta(minutes=k) for k in range(15)}
    m15 = agregasi(m1_bars(A, B, lewati=hilang), 15, A, B)
    assert m15[0].ts == A + timedelta(minutes=15)


def test_candle_terpotong_di_batas_jendela():
    mulai = A + timedelta(minutes=7)
    m15 = agregasi(m1_bars(A, B), 15, mulai, B)
    assert m15[0].status == "TERPOTONG"


def test_duplikat_dan_urutan_mundur():
    bars = m1_bars(A, B, duplikat={A + timedelta(minutes=10)})
    assert periksa_m1(bars, A, B).kode()["DUPLIKAT"] == 1
    mundur = bars[:5] + [bars[2]] + bars[5:]
    assert "URUTAN_MUNDUR" in periksa_m1(mundur, A, B).kode()


def test_ohlc_tidak_konsisten():
    bars = m1_bars(A, B)
    bars[0] = dataclasses.replace(bars[0], high=bars[0].low - Decimal("1"))
    assert periksa_m1(bars, A, B).kode() == {"OHLC_TIDAK_KONSISTEN": 1}


def test_bid_ask_konsisten_dan_ask_di_bawah_bid():
    bars = m1_bars(A, B, ask=True)
    assert periksa_m1(bars, A, B).lulus
    bars[1] = dataclasses.replace(bars[1], ask_open=bars[1].open - Decimal("0.05"))
    bars[2] = dataclasses.replace(bars[2], ask_close=None)
    kode = periksa_m1(bars, A, B).kode()
    assert kode["ASK_DI_BAWAH_BID"] == 1 and kode["ASK_TIDAK_LENGKAP"] == 1


def test_jeda_harian_ikut_new_york_lintas_dst_as():
    # Jeda 17:00–18:00 NY = 22:00 UTC (EST) sebelum 14 Mar 2021, 21:00 UTC (EDT) sesudahnya.
    assert not dalam_sesi(datetime(2021, 3, 11, 22, 30, tzinfo=UTC))
    assert dalam_sesi(datetime(2021, 3, 11, 21, 30, tzinfo=UTC))
    assert not dalam_sesi(datetime(2021, 3, 16, 21, 30, tzinfo=UTC))
    assert dalam_sesi(datetime(2021, 3, 16, 22, 30, tzinfo=UTC))


def test_bar_di_jeda_harian_dan_akhir_pekan_ditandai():
    mulai, akhir = datetime(2021, 3, 11, 21, 0, tzinfo=UTC), datetime(2021, 3, 11, 23, 0, tzinfo=UTC)
    bars = m1_bars(mulai, akhir)
    assert periksa_m1(bars, mulai, akhir).lulus and len(bars) == 60
    from xauusd.kualifikasi.bar import Bar
    o = Decimal("1800")
    salah = Bar(datetime(2021, 3, 11, 22, 10, tzinfo=UTC), o, o, o, o)
    kode = periksa_m1(sorted(bars + [salah], key=lambda b: b.ts), mulai, akhir).kode()
    assert kode == {"BAR_DI_LUAR_SESI": 1}
    sabtu = Bar(datetime(2021, 3, 13, 12, 0, tzinfo=UTC), o, o, o, o)
    assert "BAR_DI_LUAR_SESI" in periksa_m1([sabtu], sabtu.ts, sabtu.ts + timedelta(minutes=1)).kode()


def test_m15_menyeberang_jeda_harian_diharapkan_sebagian():
    mulai, akhir = datetime(2021, 3, 11, 21, 0, tzinfo=UTC), datetime(2021, 3, 11, 23, 0, tzinfo=UTC)
    m15 = agregasi(m1_bars(mulai, akhir), 15, mulai, akhir)
    # EST: jeda 22:00–23:00 UTC; tidak ada bucket yang dibuat di dalam jeda
    assert [b.ts.hour for b in m15] == [21] * 4
    assert all(b.status == "LENGKAP" for b in m15) and len(m15) == 4


def test_dst_server_tidak_ada_dan_ambigu_ditolak():
    assert server_ke_utc(datetime(2021, 3, 28, 3, 30), "Europe/Athens") == (None, "DST_TIDAK_ADA")
    assert server_ke_utc(datetime(2021, 10, 31, 3, 30), "Europe/Athens") == (None, "DST_AMBIGU")
    # NY+7: Minggu 14 Mar 2021 09:30 server = 02:30 NY (tidak ada)
    assert server_ke_utc(datetime(2021, 3, 14, 9, 30), "NY+7")[1] == "DST_TIDAK_ADA"
    # 00:00 server = 17:00 NY (EDT sejak 14 Mar) = 21:00 UTC
    utc, _ = server_ke_utc(datetime(2021, 3, 15, 0, 0), "NY+7")
    assert utc == datetime(2021, 3, 14, 21, 0, tzinfo=UTC)


def test_zona_wajib_eksplisit():
    with pytest.raises(ZonaTidakSah):
        server_ke_utc(datetime(2021, 1, 4), "")
    with pytest.raises(ZonaTidakSah):
        server_ke_utc(datetime(2021, 1, 4), "Mars/Olympus")


def test_baca_mt5_buang_dst_dan_tolak_header():
    stamps = [datetime(2021, 3, 28, 2, 59), datetime(2021, 3, 28, 3, 30), datetime(2021, 3, 28, 4, 0)]
    bars, dibuang = baca_mt5(mt5_bytes(stamps), "Europe/Athens")
    assert len(bars) == 2 and dibuang == {"DST_TIDAK_ADA": 1}
    with pytest.raises(FormatTidakSah):
        baca_mt5(b"<DATE>,<TIME>\r\n", "UTC")
    with pytest.raises(FormatTidakSah, match="tanpa BOM"):
        baca_mt5(mt5_bytes(stamps)[2:], "UTC")


def test_zona_berbeda_menggeser_utc_satu_jam_di_minggu_dst_berbeda():
    # 21 Mar 2021: AS sudah EDT, Eropa belum EEST -> Athens dan NY+7 berbeda 1 jam.
    s = datetime(2021, 3, 22, 12, 0)
    ath, _ = server_ke_utc(s, "Europe/Athens")
    ny7, _ = server_ke_utc(s, "NY+7")
    assert ny7 - ath == timedelta(hours=-1)


def test_provenance_lengkap_dan_kurang():
    lengkap = dict(provider="XM", entitas_akun="demo", simbol="GOLD", sisi_harga="BID",
                   resolusi="M1", zona_sumber="Europe/Athens", bukti_zona="D-TZ#77",
                   versi_tzdata="2026a", metode_ekspor="MT5 Export Bars", versi_alat="5.0.x",
                   waktu_ekspor_utc="2026-12-11T00:00:00Z", sha256="a" * 64,
                   lisensi_ref="ref", hak_simpan="ref", reviewer="IQA", penulis="owner")
    assert periksa_provenance(lengkap) == ("QUALIFIABLE", [])
    kurang = dict(lengkap, lisensi_ref=None, zona_sumber="unknown", sisi_harga="LAST", reviewer="owner")
    status, k = periksa_provenance(kurang)
    assert status == "NOT_QUALIFIED"
    assert {"lisensi_ref", "zona_sumber", "sisi_harga:tidak_dikenal", "reviewer:tidak_independen"} <= set(k)


def test_hash_reproducible_dan_peka_perubahan():
    a = {"b": 1, "a": [1, "é"], "c": {"y": 2, "x": 1}}
    b = {"c": {"x": 1, "y": 2}, "a": [1, "é"], "b": 1}
    assert digest(a) == digest(b)
    assert digest(a) != digest(dict(a, b=2))
    bars = m1_bars(A, B)
    d1 = digest([[str(x.ts), str(x.open), str(x.close)] for x in agregasi(bars, 15, A, B)])
    d2 = digest([[str(x.ts), str(x.open), str(x.close)] for x in agregasi(list(reversed(bars)), 15, A, B)])
    assert d1 == d2


def test_cli_periksa_m1_exit_code(tmp_path, capsys):
    from xauusd.kualifikasi.cli import main
    import json
    p = tmp_path / "m1.csv"
    # 22 Mar 2021: AS sudah EDT, Eropa belum -> NY+7 = UTC+3, Athens = UTC+2
    a, b = datetime(2021, 3, 22, 12, 0, tzinfo=UTC), datetime(2021, 3, 22, 14, 0, tzinfo=UTC)
    stamps = [server_naif(x.ts, "NY+7") for x in m1_bars(a, b)]
    p.write_bytes(mt5_bytes(stamps))
    assert main(["periksa-m1", "--data", str(p), "--zona", "NY+7",
                 "--mulai", "2021-03-22T12:00Z", "--akhir", "2021-03-22T14:00Z"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["M15"] == {"LENGKAP": 8} and out["menit_hilang"] == 0
    # Zona salah 1 jam -> celah dan bar di luar jendela terdeteksi, exit 3
    assert main(["periksa-m1", "--data", str(p), "--zona", "Europe/Athens",
                 "--mulai", "2021-03-22T12:00Z", "--akhir", "2021-03-22T14:00Z"]) == 3
