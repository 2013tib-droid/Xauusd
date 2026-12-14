"""Paket 2 — pemisahan fisik partisi (D-01), hanya fixture sintetis."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os

import pytest

from tests.kualifikasi_fixture import mt5_bytes
from xauusd.kualifikasi.pisah import PemisahanDitolak, pisah

UTC = timezone.utc
SEKARANG = datetime(2026, 12, 14, tzinfo=UTC)
# Server Europe/Athens: 2022-12-30 23:45 = 21:45 UTC (dev); 2023-01-02 01:00 = 2023-01-01 23:00 UTC.
DEV = [datetime(2022, 12, 30, 23, 30), datetime(2022, 12, 30, 23, 45),
       datetime(2023, 1, 1, 1, 45), datetime(2023, 1, 1, 2, 0)]
#   2023-01-01 01:45 Athens = 23:45 UTC 31 Des (bar selesai tepat 00:00 -> masih dev);
#   2023-01-01 02:00 Athens = 00:00 UTC (validasi) -> berhenti.


def siapkan(tmp_path, stamps=DEV, ekor="", **ubah):
    raw = mt5_bytes(stamps, ekor=ekor)
    src = tmp_path / "XAUUSD_M15_SINTETIS.csv"
    src.write_bytes(raw)
    mandat = dict(mandat_id="SINT-001", tujuan="development",
                  sumber_sha256=hashlib.sha256(raw).hexdigest(), zona="Europe/Athens",
                  encoding="UTF-16LE-BOM", timeframe_menit=15,
                  jendela_utc={"mulai": "2020-01-01T00:00:00Z", "akhir": "2023-01-01T00:00:00Z"},
                  kedaluwarsa_utc="2026-12-31T00:00:00Z",
                  tindakan=["hash_sumber", "pisah_development"], sintetis=True,
                  diberikan_oleh="fixture", reviewer="fixture")
    mandat.update(ubah)
    mp = tmp_path / "mandat.json"
    mp.write_text(json.dumps(mandat), encoding="utf-8")
    return src, mp, raw


def jalan(tmp_path, src, mp, **kw):
    kw.setdefault("zona", "Europe/Athens")
    return pisah(src, mp, tmp_path / "keluar", sekarang=SEKARANG, **kw)


def test_development_berhenti_di_batas_dan_tanpa_holdout(tmp_path):
    src, mp, raw = siapkan(tmp_path)
    m = jalan(tmp_path, src, mp)
    k = m["keluaran"]
    assert k["jumlah_bar"] == 3 and k["berhenti"] == "BATAS_AKHIR"
    assert k["bar_terakhir_utc"] == "2022-12-31T23:45:00+00:00"
    out = (tmp_path / "keluar" / "SINT-001.development.csv").read_bytes()
    assert out.startswith(b"\xff\xfe") and "2023.01.01\t02:00".encode("utf-16-le") not in out
    assert "\r\n".encode("utf-16-le") in out  # CRLF dipertahankan
    assert hashlib.sha256(out).hexdigest() == k["sha256"]
    assert src.read_bytes() == raw  # sumber tidak berubah
    assert not os.access(tmp_path / "keluar" / "SINT-001.development.csv", os.W_OK) or os.geteuid() == 0


def test_baris_sesudah_batas_tidak_pernah_di_parse(tmp_path):
    # Baris rusak sesudah batas: bila parser membacanya, proses akan gagal.
    src, mp, _ = siapkan(tmp_path, ekor="2023.01.05\t10:00:00\tRUSAK\tx\r\nsampah tanpa tab\r\n")
    assert jalan(tmp_path, src, mp)["keluaran"]["jumlah_bar"] == 3


def test_berkas_development_penuh_identik_dengan_sumber(tmp_path):
    src, mp, _ = siapkan(tmp_path, stamps=DEV[:2])
    m = jalan(tmp_path, src, mp)
    assert m["keluaran"]["berhenti"] == "EOF" and m["identik_dengan_sumber"]


def test_hash_manifest_reproducible(tmp_path):
    src, mp, _ = siapkan(tmp_path)
    a = jalan(tmp_path, src, mp)
    os.chmod(tmp_path / "keluar" / "SINT-001.development.csv", 0o644)
    import shutil
    shutil.rmtree(tmp_path / "keluar")
    b = jalan(tmp_path, src, mp)
    assert a["keluaran"]["sha256"] == b["keluaran"]["sha256"]
    assert a["manifest_digest"] == b["manifest_digest"]


def test_tidak_menimpa_keluaran(tmp_path):
    src, mp, _ = siapkan(tmp_path)
    (tmp_path / "keluar").mkdir()
    (tmp_path / "keluar" / "lama.txt").write_text("jangan dihapus")
    with pytest.raises(PemisahanDitolak, match="OVERWRITE"):
        jalan(tmp_path, src, mp)
    assert (tmp_path / "keluar" / "lama.txt").read_text() == "jangan dihapus"


@pytest.mark.parametrize("ubah,kategori", [
    ({"sumber_sha256": "0" * 64}, "DIGEST"),
    ({"kedaluwarsa_utc": "2026-12-01T00:00:00Z"}, "IZIN"),
    ({"tujuan": "holdout"}, "IZIN"),
    ({"tindakan": ["pisah_development"]}, "IZIN"),
    ({"jendela_utc": {"mulai": "2020-01-01T00:00:00Z", "akhir": "2023-01-02T00:00:00Z"}}, "PARTISI"),
    ({"jendela_utc": {"mulai": "2020-01-01T00:00:00Z", "akhir": "2023-01-01T00:00:00+00:00"}}, "METADATA"),
    ({"zona": "NY+7"}, "METADATA"),
    ({"encoding": "UTF-8"}, "SKEMA"),
    ({"zona": None}, "METADATA"),
    ({"sintetis": "ya"}, "METADATA"),
])
def test_gagal_aman_tanpa_keluaran(tmp_path, ubah, kategori):
    src, mp, raw = siapkan(tmp_path, **ubah)
    with pytest.raises(PemisahanDitolak) as e:
        jalan(tmp_path, src, mp)
    assert e.value.kategori == kategori
    assert not (tmp_path / "keluar").exists()
    assert src.read_bytes() == raw


def test_kunci_json_ganda_ditolak(tmp_path):
    src, mp, _ = siapkan(tmp_path)
    teks = mp.read_text()
    mp.write_text(teks[:-1] + ', "zona": "NY+7"}')
    with pytest.raises(PemisahanDitolak, match="ganda"):
        jalan(tmp_path, src, mp)


def test_data_asli_butuh_mandat_owner(tmp_path):
    src, mp, raw = siapkan(tmp_path, sintetis=False)
    with pytest.raises(PemisahanDitolak, match="--mandat-asli"):
        jalan(tmp_path, src, mp)
    with pytest.raises(PemisahanDitolak, match="tanda_tangan_ref"):
        jalan(tmp_path, src, mp, mandat_asli=True)
    src, mp, raw = siapkan(tmp_path, sintetis=False, tanda_tangan_ref="PR#x", reviewer="fixture")
    with pytest.raises(PemisahanDitolak, match="reviewer"):
        jalan(tmp_path, src, mp, mandat_asli=True)


def test_mandat_sintetis_tidak_berlaku_untuk_berkas_asli(tmp_path):
    src, mp, raw = siapkan(tmp_path)
    asli = tmp_path / "XAUUSD_M15.csv"
    asli.write_bytes(raw)
    with pytest.raises(PemisahanDitolak, match="SINTETIS"):
        pisah(asli, mp, tmp_path / "keluar", zona="Europe/Athens", sekarang=SEKARANG)


def test_dst_ambigu_dalam_jendela_gagal(tmp_path):
    # 2021-10-31 03:30 Athens ada dua kali.
    src, mp, _ = siapkan(tmp_path, stamps=[datetime(2021, 10, 29, 10, 0), datetime(2021, 10, 31, 3, 30)])
    with pytest.raises(PemisahanDitolak, match="DST_AMBIGU"):
        jalan(tmp_path, src, mp)
    assert not (tmp_path / "keluar").exists()


def test_urutan_mundur_gagal(tmp_path):
    src, mp, _ = siapkan(tmp_path, stamps=[DEV[1], DEV[0]])
    with pytest.raises(PemisahanDitolak, match="urutan"):
        jalan(tmp_path, src, mp)


def test_keluaran_di_dalam_repo_ditolak(tmp_path):
    from xauusd.kualifikasi.pisah import REPO
    src, mp, _ = siapkan(tmp_path)
    with pytest.raises(PemisahanDitolak, match="checkout"):
        pisah(src, mp, REPO / "data" / "keluar_uji_tidak_boleh", zona="Europe/Athens", sekarang=SEKARANG)
    assert not (REPO / "data" / "keluar_uji_tidak_boleh").exists()


def test_validasi_butuh_persetujuan_terpisah_dan_tak_pernah_sentuh_holdout(tmp_path):
    stamps = [datetime(2024, 12, 31, 23, 30), datetime(2025, 1, 1, 1, 45), datetime(2025, 1, 1, 2, 0)]
    kw = dict(tujuan="validation", tindakan=["hash_sumber", "pisah_validation"],
              jendela_utc={"mulai": "2023-01-01T00:00:00Z", "akhir": "2025-01-01T00:00:00Z"})
    src, mp, _ = siapkan(tmp_path, stamps=stamps, **kw)
    with pytest.raises(PemisahanDitolak, match="persetujuan_validasi_ref"):
        jalan(tmp_path, src, mp)
    src, mp, _ = siapkan(tmp_path, stamps=stamps, persetujuan_validasi_ref="owner#1", **kw)
    m = jalan(tmp_path, src, mp)
    assert m["keluaran"]["jumlah_bar"] == 2
    assert m["keluaran"]["bar_terakhir_utc"] == "2024-12-31T23:45:00+00:00"
    src, mp, _ = siapkan(tmp_path, stamps=stamps, persetujuan_validasi_ref="owner#1",
                         **dict(kw, jendela_utc={"mulai": "2023-01-01T00:00:00Z",
                                                 "akhir": "2025-02-01T00:00:00Z"}))
    with pytest.raises(PemisahanDitolak, match="PARTISI"):
        pisah(src, mp, tmp_path / "keluar2", zona="Europe/Athens", sekarang=SEKARANG)
