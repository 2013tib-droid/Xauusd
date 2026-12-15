"""Tes sintetis pembanding B19-2021 (PAKET-13B-20261214). Tidak ada data pasar asli."""
import importlib.util
import json
from argparse import Namespace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from xauusd.kualifikasi.bar import MT5_HEADER
from xauusd.kualifikasi.manifest import sha256_berkas

ROOT = Path(__file__).resolve().parents[1]
PROTOKOL = ROOT / "configs" / "b19_2021_comparison_protocol.json"
_spec = importlib.util.spec_from_file_location("b19_banding", ROOT / "scripts/b19_2021/banding.py")
banding = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banding)

UTC = timezone.utc
MULAI = datetime(2021, 8, 8, 22, 0, tzinfo=UTC)
SERVER = timedelta(hours=3)  # Athens, Agustus


def _seri(geser_low=Decimal(0), hilang=()):
    """120 menit sintetis: datar 1760, jatuh mulai 22:50, low 1678 di 22:54, pulih 23:20."""
    out = []
    for i in range(120):
        t = MULAI + timedelta(minutes=i)
        if t in hilang:
            continue
        m = t.hour * 60 + t.minute - (22 * 60)
        if m < 50:
            p = Decimal("1760")
        elif m < 55:
            p = Decimal("1760") - Decimal(16) * (m - 49)
        elif m < 80:
            p = Decimal("1682") + Decimal(m - 55) / 2
        else:
            p = Decimal("1705")
        lo = p - 2 - (geser_low if m == 54 else 0)
        out.append((t, p, p + 1, lo, p))
    return out


def _tulis_mt5(path, seri):
    baris = [MT5_HEADER]
    for t, o, h, lo, c in seri:
        s = t + SERVER
        baris.append(f"{s:%Y.%m.%d}\t{s:%H:%M}\t{o}\t{h}\t{lo}\t{c}\t10\t0\t20")
    path.write_text("\n".join(baris) + "\n", encoding="utf-8")


def _tulis_csv(path, seri, spread=Decimal(0)):
    baris = ["timestamp,open,high,low,close"]
    for t, o, h, lo, c in seri:
        baris.append(f"{int(t.timestamp() * 1000)},{o + spread},{h + spread},{lo + spread},{c + spread}")
    path.write_text("\n".join(baris) + "\n", encoding="utf-8")


def _protokol(tmp_path, **ubah):
    prot = json.loads(PROTOKOL.read_text(encoding="utf-8"))
    prot.update({"status": "APPROVED", "disetujui_oleh": "owner-sintetis",
                 "keputusan_owner_ref": "TES-SINTETIS", "disetujui_utc": "2026-12-14T00:00:00Z"})
    prot.update(ubah)
    p = tmp_path / "protokol.json"
    p.write_text(json.dumps(prot), encoding="utf-8")
    return p


def _siapkan(tmp_path, xm=None, bid=None, prov_ubah=None):
    _tulis_mt5(tmp_path / "xm.csv", xm or _seri())
    _tulis_csv(tmp_path / "bid.csv", bid or _seri())
    _tulis_csv(tmp_path / "ask.csv", bid or _seri(), spread=Decimal("0.3"))
    prov = {"provider": "SINTETIS", "entitas_akun": "tanpa-akun", "simbol": "XAUUSD",
            "sisi_harga": "BID_ASK", "resolusi": "M1", "zona_sumber": "UTC", "bukti_zona": "epoch",
            "versi_tzdata": "n/a", "metode_ekspor": "fixture", "versi_alat": "0",
            "waktu_ekspor_utc": "2026-12-14T00:00:00Z", "sha256": sha256_berkas(tmp_path / "bid.csv"),
            "lisensi_ref": "sintetis", "hak_simpan": "sintetis", "reviewer": "qa", "penulis": "claude"}
    prov.update(prov_ubah or {})
    (tmp_path / "prov.json").write_text(json.dumps(prov), encoding="utf-8")


def _args(tmp_path, protokol):
    return Namespace(protokol=str(protokol), xm_m1=str(tmp_path / "xm.csv"),
                     pembanding_bid=str(tmp_path / "bid.csv"), pembanding_ask=str(tmp_path / "ask.csv"),
                     provenance=str(tmp_path / "prov.json"), keluar=str(tmp_path / "out.json"),
                     keluar_privat=None)


@pytest.fixture
def beku(monkeypatch):
    monkeypatch.setattr(banding, "bukti_beku", lambda path: "0" * 40)


def test_protokol_repo_masih_usulan_dan_ditolak():
    prot = json.loads(PROTOKOL.read_text(encoding="utf-8"))
    assert prot["status"] == "PROPOSED"
    assert prot["keputusan_owner_ref"] is None
    assert banding.periksa_protokol(prot, "0" * 40)


def test_protokol_belum_disetujui_tidak_membaca_harga(tmp_path):
    (tmp_path / "xm.csv").write_bytes(b"bukan mt5")
    (tmp_path / "bid.csv").write_bytes(b"rusak,,,")
    (tmp_path / "ask.csv").write_bytes(b"rusak")
    (tmp_path / "prov.json").write_text("{}", encoding="utf-8")
    out, kode = banding.jalankan(_args(tmp_path, PROTOKOL))
    assert kode == banding.KELUAR_DITOLAK
    assert out["hasil"] == "DITOLAK_PROTOKOL_BELUM_BEKU"
    assert set(out["berkas"]) == {"xm_m1", "pembanding_bid", "pembanding_ask", "provenance"}
    assert all(len(v["sha256"]) == 64 for v in out["berkas"].values())


def test_protokol_approved_tapi_tidak_ter_commit_ditolak(tmp_path):
    _siapkan(tmp_path)
    out, kode = banding.jalankan(_args(tmp_path, _protokol(tmp_path)))
    assert kode == banding.KELUAR_DITOLAK
    assert any("commit" in x for x in out["alasan"])


def test_konsisten(tmp_path, beku):
    _siapkan(tmp_path)
    out, kode = banding.jalankan(_args(tmp_path, _protokol(tmp_path)))
    assert kode == 0, out
    assert out["hasil"] == "KONSISTEN"
    assert out["kriteria"]["menit_tembus"]["xm_utc"] == "2021-08-08T22:53:00Z"
    assert out["kelengkapan"]["xm"]["2021-08-08T22:45:00Z"]["status"] == "LENGKAP"
    assert out["ask_dibawah_bid_menit"] == 0
    # Ringkasan publik tidak memuat harga absolut pembanding.
    teks = json.dumps(out)
    assert "1678" not in teks.replace(out["protokol"]["digest_kanonik"], "")


def test_berbeda_bila_low_di_luar_toleransi(tmp_path, beku):
    _siapkan(tmp_path, bid=_seri(geser_low=Decimal(8)))
    out, kode = banding.jalankan(_args(tmp_path, _protokol(tmp_path)))
    assert out["hasil"] == "BERBEDA"
    assert out["kriteria"]["low_target"]["lolos"] is False
    assert out["kriteria"]["low_target"]["selisih_usd"] == "8"


def test_baris_di_luar_jendela_akuisisi_ditolak(tmp_path, beku):
    seri = _seri() + [(MULAI + timedelta(hours=2), Decimal(1), Decimal(1), Decimal(1), Decimal(1))]
    _siapkan(tmp_path, bid=seri)
    out, kode = banding.jalankan(_args(tmp_path, _protokol(tmp_path)))
    assert kode == banding.KELUAR_TIDAK_DAPAT
    assert any("di luar jendela akuisisi" in x for x in out["alasan"])


def test_bar_target_parsial_tidak_dapat_dibandingkan(tmp_path, beku):
    _siapkan(tmp_path, bid=_seri(hilang={datetime(2021, 8, 8, 22, 52, tzinfo=UTC)}))
    out, kode = banding.jalankan(_args(tmp_path, _protokol(tmp_path)))
    assert out["hasil"] == "TIDAK_DAPAT_DIBANDINGKAN"
    assert any("PARSIAL" in x for x in out["alasan"])


def test_provenance_kurang_atau_sha_beda(tmp_path, beku):
    _siapkan(tmp_path, prov_ubah={"lisensi_ref": "", "sha256": "a" * 64})
    out, _ = banding.jalankan(_args(tmp_path, _protokol(tmp_path)))
    assert out["hasil"] == "TIDAK_DAPAT_DIBANDINGKAN"
    assert "lisensi_ref" in out["provenance"]["kekurangan"]
    assert any("SHA-256" in x for x in out["alasan"])


def test_bukti_beku_none_untuk_berkas_tak_ter_track(tmp_path):
    p = tmp_path / "x.json"
    p.write_text("{}", encoding="utf-8")
    assert banding.bukti_beku(p) is None


@pytest.mark.parametrize("sumber", ["xm", "bid"])
@pytest.mark.parametrize("menit", [[44], range(30, 45), range(75, 90)])
def test_tetangga_wajib_lengkap(tmp_path, beku, sumber, menit):
    seri = _seri(hilang=[MULAI + timedelta(minutes=i) for i in menit])
    _siapkan(tmp_path, **{sumber: seri})
    out, kode = banding.jalankan(_args(tmp_path, _protokol(tmp_path)))
    assert kode == 3 and out["hasil"] == "TIDAK_DAPAT_DIBANDINGKAN"


@pytest.mark.parametrize("ubah", [{"simbol": "EURUSD"}, {"resolusi": "H1"}])
def test_provenance_wajib_xauusd_m1(tmp_path, beku, ubah):
    _siapkan(tmp_path, prov_ubah=ubah)
    out, kode = banding.jalankan(_args(tmp_path, _protokol(tmp_path)))
    assert kode == 3 and "provenance wajib XAUUSD M1" in out["alasan"]
