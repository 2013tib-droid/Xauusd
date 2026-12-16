"""Paket A pre-VPS: pipeline ekspor development-only M5/M15. Sintetis saja.

Tidak ada data pasar, jaringan, SDK, backtest, atau akses holdout. Harga deterministik.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import csv
import hashlib
import json

import pytest

from tests.kualifikasi_fixture import m1_bars, server_naif
from xauusd.kualifikasi import ekspor_dev as ed
from xauusd.kualifikasi.bar import MT5_HEADER
from xauusd.kualifikasi.cli import main as cli

UTC = timezone.utc
MAR, APR, MEI = (datetime(2021, m, 1, tzinfo=UTC) for m in (3, 4, 5))
PROV = dict(mandat_id="FIXTURE-DEV-01", hak_simpan_ref="fixture-retensi", bukti_zona="fixture-dtz")


def tab(path, bars, zona="UTC", ekstra=()):
    """Tulis ekspor MT5 TAB UTF-16LE (seperti terminal). `ekstra`: (server_naive, o,h,l,c)."""
    rows = [(server_naif(b.ts, zona) if zona != "UTC" else b.ts.replace(tzinfo=None),
             b.open, b.high, b.low, b.close) for b in bars]
    rows = sorted([*rows, *ekstra], key=lambda r: r[0])
    teks = "\r\n".join([MT5_HEADER, *(f"{s:%Y.%m.%d}\t{s:%H:%M:%S}\t{o}\t{h}\t{l}\t{c}\t10\t0\t25"
                                       for s, o, h, l, c in rows)]) + "\r\n"
    path.write_bytes(b"\xff\xfe" + teks.encode("utf-16-le"))
    return path


def jalankan(tmp_path, bars, *, nama="dev_m1.csv", zona="UTC", ekstra=(), mulai=MAR, akhir=APR, **kw):
    src = tab(tmp_path / nama, bars, zona, ekstra)
    return ed.ekspor_dev(ed.SumberTab(src, zona), tmp_path / "out", mulai=mulai, akhir=akhir,
                         **{**PROV, **kw})


def baca_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_bulan_lengkap_manifest_sha_dan_verifikasi(tmp_path):
    bars = m1_bars(MAR, APR)
    man = jalankan(tmp_path, bars)
    out = tmp_path / "out"
    assert man["status"] == "SELESAI_TANPA_TEMUAN" and man["qualified"] is False
    assert man["identitas"]["partisi"] == "development" and man["identitas"]["sisi_harga"] == "BID"
    assert man["identitas"]["masukan"]["zona_sumber"] == "UTC"
    assert man["cakupan"]["bar_m1"] == len(bars) and man["cakupan"]["menit_hilang"] == 0
    assert set(man["cakupan"]["M15"]) == {"LENGKAP"} and set(man["cakupan"]["M5"]) == {"LENGKAP"}
    bulan, = man["bulan"]
    for tf, lebar in (("M5", 5), ("M15", 15)):
        info = bulan["berkas"][tf]
        data = (out / info["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == info["sha256"] and len(data) == info["byte"]
        rows = baca_csv(out / info["path"])
        assert len(rows) == info["baris"] == len(bars) // lebar
    m15 = baca_csv(out / "M15/2021-03.csv")[0]
    first = bars[:15]
    assert m15["timestamp_utc"] == first[0].ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert Decimal(m15["open"]) == first[0].open and Decimal(m15["close"]) == first[-1].close
    assert Decimal(m15["high"]) == max(b.high for b in first) and m15["status"] == "LENGKAP"
    assert ed.verifikasi(out) == 4  # M5, M15, identitas.json, MANIFEST.json
    sums = (out / "SHA256SUMS").read_text().splitlines()
    assert any(line.endswith("  MANIFEST.json") for line in sums)
    assert not list(out.rglob("*.part"))


@pytest.mark.parametrize("stempel", [datetime(2023, 1, 2, 1), datetime(2025, 6, 2, 10),
                                     datetime(2026, 11, 30, 14), datetime(2019, 12, 31, 10)])
def test_satu_baris_di_luar_development_ditolak_tanpa_artefak(tmp_path, stempel):
    bars = m1_bars(MAR, MAR + timedelta(days=3))
    with pytest.raises(ed.EksporDitolak) as e:
        jalankan(tmp_path, bars, ekstra=[(stempel, "1", "2", "0.5", "1.5")])
    assert e.value.kategori == "HOLDOUT"
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("nama", ["XAUUSD_M15.csv", "gold_holdout_2025.csv", "m1_sealed.csv",
                                  "mixed_2023_2026.csv", "validation_2023.csv"])
def test_nama_tersegel_ditolak_sebelum_dibuka(tmp_path, nama):
    with pytest.raises(ed.EksporDitolak) as e:
        ed.ekspor_dev(ed.SumberTab(tmp_path / nama, "UTC"), tmp_path / "out", mulai=MAR, akhir=APR, **PROV)
    assert e.value.kategori == "HOLDOUT" and not (tmp_path / nama).exists()


@pytest.mark.parametrize("mulai,akhir,kategori", [
    (MAR, datetime(2023, 2, 1, tzinfo=UTC), "HOLDOUT"),
    (datetime(2019, 12, 1, tzinfo=UTC), MAR, "HOLDOUT"),
    (MAR + timedelta(days=1), APR, "ARGUMEN"),
    ("2021-03-01T00:00:00+02:00", APR, "ARGUMEN"),
])
def test_jendela_dikunci_ke_development(tmp_path, mulai, akhir, kategori):
    src = tab(tmp_path / "m1.csv", m1_bars(MAR, MAR + timedelta(days=1)))
    with pytest.raises(ed.EksporDitolak) as e:
        ed.ekspor_dev(ed.SumberTab(src, "UTC"), tmp_path / "out", mulai=mulai, akhir=akhir, **PROV)
    assert e.value.kategori == kategori


@pytest.mark.parametrize("field", ["mandat_id", "hak_simpan_ref", "bukti_zona"])
@pytest.mark.parametrize("nilai", ["", "UNKNOWN", "pending", "<isi>"])
def test_provenance_placeholder_ditolak(tmp_path, field, nilai):
    with pytest.raises(ed.EksporDitolak) as e:
        jalankan(tmp_path, m1_bars(MAR, MAR + timedelta(days=1)), **{field: nilai})
    assert e.value.kategori == "PROVENANCE"


def test_deduplikasi_identik_dan_konflik(tmp_path):
    bars = m1_bars(MAR, MAR + timedelta(days=3))
    t = bars[10]
    dup = (t.ts.replace(tzinfo=None), t.open, t.high, t.low, t.close)
    man = jalankan(tmp_path, bars, ekstra=[dup])
    assert man["cakupan"]["duplikat_identik_dibuang"] == 1 and man["cakupan"]["bar_m1"] == len(bars)
    konflik = (t.ts.replace(tzinfo=None), t.open, t.high + 1, t.low, t.close)
    (tmp_path / "x").mkdir()
    with pytest.raises(ed.EksporDitolak) as e:
        jalankan(tmp_path / "x", bars, ekstra=[konflik])
    assert e.value.kategori == "DUPLIKAT"


def test_urutan_mundur_ditolak(tmp_path):
    bars = m1_bars(MAR, MAR + timedelta(days=3))
    src = tab(tmp_path / "m1.csv", bars)
    baris = src.read_bytes()[2:].decode("utf-16-le").split("\r\n")
    baris[5], baris[6] = baris[6], baris[5]
    src.write_bytes(b"\xff\xfe" + "\r\n".join(baris).encode("utf-16-le"))
    with pytest.raises(ed.EksporDitolak) as e:
        ed.ekspor_dev(ed.SumberTab(src, "UTC"), tmp_path / "out", mulai=MAR, akhir=APR, **PROV)
    assert e.value.kategori == "URUTAN"


def test_ohlc_rusak_ditolak(tmp_path):
    bars = m1_bars(MAR, MAR + timedelta(days=3))
    t = bars[3]
    rusak = [b for b in bars if b is not t]
    with pytest.raises(ed.EksporDitolak) as e:
        jalankan(tmp_path, rusak, ekstra=[(t.ts.replace(tzinfo=None), t.open, t.low - 1, t.low, t.close)])
    assert e.value.kategori == "INTEGRITAS"


def test_gap_dilaporkan_tidak_diisi_dan_exit_3(tmp_path, capsys):
    bars = m1_bars(MAR, APR)
    hilang = {bars[100].ts + timedelta(minutes=k) for k in range(7)}
    src = tab(tmp_path / "m1.csv", [b for b in bars if b.ts not in hilang])
    rc = cli(["ekspor-dev", "--sumber", "mt5-tab", "--data", str(src), "--zona", "UTC",
              "--keluar", str(tmp_path / "out"), "--mulai", "2021-03-01T00:00:00Z",
              "--akhir", "2021-04-01T00:00:00Z", "--mandat-id", "FIXTURE", "--hak-simpan-ref", "ref",
              "--bukti-zona", "ref", "--cadangan-mib", "0"])
    assert rc == 3
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "SELESAI_DENGAN_TEMUAN" and out["cakupan"]["menit_hilang"] == 7
    man = json.loads((tmp_path / "out/MANIFEST.json").read_text())
    assert man["bulan"][0]["gap"] == [[min(hilang).strftime("%Y-%m-%dT%H:%M:%SZ"), 7]]
    assert man["cakupan"]["M15"]["PARSIAL"] >= 1
    stamps = {r["timestamp_utc"] for r in baca_csv(tmp_path / "out/M5/2021-03.csv")}
    assert len(stamps) == len(bars) // 5 - 1  # bucket kosong penuh tidak diterbitkan
    assert cli(["verifikasi-dev", "--keluar", str(tmp_path / "out")]) == 0


def test_zona_athens_dan_dst_ambigu_dihitung(tmp_path):
    a, b = datetime(2021, 10, 1, tzinfo=UTC), datetime(2021, 11, 1, tzinfo=UTC)
    bars = m1_bars(a, a + timedelta(days=2))
    fold = (datetime(2021, 10, 31, 3, 30), "1", "2", "0.5", "1.5")  # jam Athens yang muncul dua kali
    man = jalankan(tmp_path, bars, zona="Europe/Athens", ekstra=[fold], mulai=a, akhir=b)
    assert man["cakupan"]["dibuang_dst"] == {"DST_AMBIGU": 1}
    assert man["identitas"]["masukan"]["zona_sumber"] == "Europe/Athens"
    assert man["status"] == "SELESAI_DENGAN_TEMUAN"
    first = baca_csv(tmp_path / "out/M5/2021-10.csv")[0]
    assert first["timestamp_utc"] == bars[0].ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_tanpa_zona_cli_ditolak(tmp_path):
    src = tab(tmp_path / "m1.csv", m1_bars(MAR, MAR + timedelta(days=1)))
    assert cli(["ekspor-dev", "--sumber", "mt5-tab", "--data", str(src), "--keluar", str(tmp_path / "o"),
                "--mandat-id", "F", "--hak-simpan-ref", "r", "--bukti-zona", "r"]) == 2
    assert not (tmp_path / "o").exists()


def test_storage_tidak_cukup_ditolak_sebelum_menulis(tmp_path):
    with pytest.raises(ed.EksporDitolak) as e:
        jalankan(tmp_path, m1_bars(MAR, MAR + timedelta(days=1)), _ruang_bebas=0)
    assert e.value.kategori == "STORAGE" and not (tmp_path / "out").exists()


def test_resume_setelah_crash_hasil_identik(tmp_path, monkeypatch):
    bars = m1_bars(MAR, MEI)
    src = tab(tmp_path / "m1.csv", bars)
    bersih = ed.ekspor_dev(ed.SumberTab(src, "UTC"), tmp_path / "bersih", mulai=MAR, akhir=MEI, **PROV)
    asli, panggil = ed._proses_bulan, []

    def crash(keluar, bulan, *args):
        panggil.append(bulan)
        if len(panggil) == 2:
            raise OSError("listrik padam (simulasi)")
        return asli(keluar, bulan, *args)

    monkeypatch.setattr(ed, "_proses_bulan", crash)
    out = tmp_path / "out"
    with pytest.raises(OSError):
        ed.ekspor_dev(ed.SumberTab(src, "UTC"), out, mulai=MAR, akhir=MEI, **PROV)
    assert (out / "checkpoint/2021-03.json").exists() and not (out / "MANIFEST.json").exists()
    monkeypatch.setattr(ed, "_proses_bulan", asli)
    with pytest.raises(ed.EksporDitolak, match="KELUARAN"):
        ed.ekspor_dev(ed.SumberTab(src, "UTC"), out, mulai=MAR, akhir=MEI, **PROV)
    with pytest.raises(ed.EksporDitolak, match="RESUME"):
        ed.ekspor_dev(ed.SumberTab(src, "UTC"), out, mulai=MAR, akhir=MEI, lanjut=True,
                      **{**PROV, "mandat_id": "MANDAT-LAIN"})
    man = ed.ekspor_dev(ed.SumberTab(src, "UTC"), out, mulai=MAR, akhir=MEI, lanjut=True, **PROV)
    assert man["bulan_dilanjutkan"] == 1 and man["bulan"] == bersih["bulan"]
    assert man["identitas_sha256"] == bersih["identitas_sha256"]
    # Berkas bulan selesai yang diubah sesudah checkpoint tidak diterima diam-diam.
    (out / "M15/2021-03.csv").write_bytes(b"rusak")
    with pytest.raises(ed.EksporDitolak, match="RESUME"):
        ed.ekspor_dev(ed.SumberTab(src, "UTC"), out, mulai=MAR, akhir=MEI, lanjut=True, **PROV)
    with pytest.raises(ed.EksporDitolak, match="VERIFIKASI"):
        ed.verifikasi(out)


def test_masukan_berubah_selama_ekspor_tidak_menerbitkan_manifest(tmp_path, monkeypatch):
    src = tab(tmp_path / "m1.csv", m1_bars(MAR, MAR + timedelta(days=2)))
    sumber = ed.SumberTab(src, "UTC")
    asli = sumber.bar

    def bar_lalu_ubah(*a):
        yield from asli(*a)
        with open(src, "ab") as f:
            f.write(b"\x00\x00")

    monkeypatch.setattr(sumber, "bar", bar_lalu_ubah)
    with pytest.raises(ed.EksporDitolak) as e:
        ed.ekspor_dev(sumber, tmp_path / "out", mulai=MAR, akhir=APR, **PROV)
    assert e.value.kategori == "MASUKAN_BERUBAH" and not (tmp_path / "out/MANIFEST.json").exists()


def test_banding_m15_referensi(tmp_path):
    bars = m1_bars(MAR, MAR + timedelta(days=2))
    jalankan(tmp_path, bars)
    m15 = baca_csv(tmp_path / "out/M15/2021-03.csv")
    ekstra = [(datetime.strptime(r["timestamp_utc"], "%Y-%m-%dT%H:%M:%SZ"), r["open"], r["high"], r["low"],
               r["close"]) for r in m15]
    k = ekstra[4]
    ekstra[4] = (k[0], k[1], str(Decimal(k[2]) + 1), k[3], k[4])
    ref = tab(tmp_path / "dev_m15.csv", [], ekstra=ekstra)
    src = tmp_path / "dev_m1.csv"
    man = ed.ekspor_dev(ed.SumberTab(src, "UTC"), tmp_path / "out2", mulai=MAR, akhir=APR,
                        referensi=ed.SumberTab(ref, "UTC", label="M15 referensi"), **PROV)
    assert man["banding_m15"] == {"dibandingkan": len(m15), "selisih": 1, "tanpa_referensi": 0,
                                  "referensi_tanpa_m1_lengkap": 0}
    assert man["status"] == "SELESAI_DENGAN_TEMUAN"
    assert man["identitas"]["referensi_m15"]["sha256"] == hashlib.sha256(ref.read_bytes()).hexdigest()
    # Referensi yang memuat satu bar holdout ditolak sebelum keluaran dibuat.
    bocor = tab(tmp_path / "dev_m15b.csv", [], ekstra=[*ekstra, (datetime(2025, 2, 3, 10), "1", "2", "0.5", "1")])
    with pytest.raises(ed.EksporDitolak, match="HOLDOUT"):
        ed.ekspor_dev(ed.SumberTab(src, "UTC"), tmp_path / "out3", mulai=MAR, akhir=APR,
                      referensi=ed.SumberTab(bocor, "UTC"), **PROV)
    assert not (tmp_path / "out3").exists()


# ------------------------------------------------------------- adaptor mt5-sdk (#117)
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
OFFSET = 120  # menit, dari bukti jam sintetis


def ms(t):
    return int((t - EPOCH).total_seconds() * 1000)


def akuisisi(root, bars, *, outcome="COMPLETE", mulai=MAR, akhir=APR, chunk=timedelta(days=1),
             evidence=True, statuses=None):
    (root / "raw").mkdir(parents=True)
    prov = {"mandate_id": "FIXTURE", "retention_ref": "fixture", "source_zone": "UTC+2",
            "operator": "owner", "provider": "XM MT5", "partition": "development",
            "tool_sha256": "0" * 64, "qualified": False}
    plan = {"stage": "Dev", "action": "acquire", "start": mulai.isoformat(), "end": akhir.isoformat(),
            "kinds": ["m1"], "chunk_minutes": 1440, "provenance": prov,
            "evidence": {"clock": [{"start": mulai.isoformat(), "end": akhir.isoformat(),
                                    "source_offset_minutes": OFFSET, "request_offset_minutes": OFFSET,
                                    "evidence": "fixture"}]} if evidence else {}}
    files, s = [], bars[0].ts.replace(hour=0, minute=0)
    while s < bars[-1].ts:
        t = s + chunk
        isi = [b for b in bars if s <= b.ts <= t]  # termasuk baris batas atas inklusif SDK
        lines = ["time,open,high,low,close,tick_volume,spread,real_volume,source_epoch_ms"]
        for b in isi:
            src = ms(b.ts) + OFFSET * 60_000
            lines.append(f"{src // 1000},{b.open},{b.high},{b.low},{b.close},10,25,0,{src}")
        data = ("\n".join(lines) + "\n").encode()
        sha = hashlib.sha256(data).hexdigest()
        name = f"{s:%Y%m%dT%H%MZ}_{t:%Y%m%dT%H%MZ}_m1.{sha}.csv"
        (root / "raw" / name).write_bytes(data)
        files.append({"file": name, "sha256": sha, "bytes": len(data), "row_count": len(isi), "kind": "m1"})
        s = t
    statuses = statuses or {"COMPLETE": {"OBSERVED": len(files)},
                            "EVIDENCE_REQUIRED": {"STABLE_COVERAGE_UNKNOWN": len(files)},
                            "CAPTURE_FAILED": {"OBSERVED": 1, "HISTORY_UNSTABLE": len(files) - 1}}[outcome]
    summary = {"schema": 2, "outcome": outcome, "statuses": statuses, "provenance": prov, "plan_sha256": ed._plan_digest(plan),
               "files": files, "window_utc": [plan["start"], plan["end"]], "kinds": ["m1"],
               "qualified": False, "evidence_revision": None}
    (root / "plan.json").write_text(json.dumps(plan))
    (root / "acquisition_summary.json").write_text(json.dumps(summary))
    return root


def test_sdk_dev_ke_m5_m15_dengan_offset_bukti(tmp_path):
    bars = m1_bars(MAR + timedelta(days=1), MAR + timedelta(days=3))
    root = akuisisi(tmp_path / "acq", bars)
    man = ed.ekspor_dev(ed.SumberSdk(root), tmp_path / "out", mulai=MAR, akhir=APR, **PROV)
    assert man["cakupan"]["bar_m1"] == len(bars) and man["cakupan"]["duplikat_identik_dibuang"] == 0
    assert man["identitas"]["masukan"]["pemetaan_jam"] == "EVIDENCE_MAPPED"
    assert man["identitas"]["masukan"]["zona_sumber"] == "UTC+2"
    first = baca_csv(tmp_path / "out/M15/2021-03.csv")[0]
    assert first["timestamp_utc"] == bars[0].ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert Decimal(first["open"]) == bars[0].open
    assert ed.verifikasi(tmp_path / "out") == 4
    assert man["identitas"]["masukan"]["cakupan_akuisisi_terverifikasi"] is True


def test_sdk_cakupan_belum_terverifikasi_selalu_temuan(tmp_path):
    bars = m1_bars(MAR, APR)
    man = ed.ekspor_dev(ed.SumberSdk(akuisisi(tmp_path / "acq", bars, outcome="EVIDENCE_REQUIRED")),
                        tmp_path / "out", mulai=MAR, akhir=APR, **PROV)
    assert man["cakupan"]["menit_hilang"] == 0 and man["status"] == "SELESAI_DENGAN_TEMUAN"
    assert man["identitas"]["masukan"]["status_chunk"] == {"STABLE_COVERAGE_UNKNOWN": 31}  # satu chunk per hari Maret


@pytest.mark.parametrize("rusak,kategori", [
    ("sha", "MASUKAN"), ("outcome", "AKUISISI"), ("jam", "AKUISISI"), ("bukti", "ZONA"),
    ("jendela", "HOLDOUT"), ("stage", "IZIN"), ("plan", "PROVENANCE"),
])
def test_sdk_fail_closed(tmp_path, rusak, kategori):
    bars = m1_bars(MAR + timedelta(days=1), MAR + timedelta(days=2))
    kw = {"outcome": {"outcome": "CAPTURE_FAILED"}, "jam": {
        "outcome": "EVIDENCE_REQUIRED", "statuses": {"STABLE_COVERAGE_UNKNOWN": 1, "CLOCK_UNVERIFIED": 1}},
    }.get(rusak, {})
    if rusak == "bukti":
        kw["evidence"] = False
    if rusak == "jendela":
        kw.update(mulai=datetime(2022, 12, 1, tzinfo=UTC), akhir=datetime(2023, 2, 1, tzinfo=UTC))
        bars = m1_bars(datetime(2022, 12, 5, tzinfo=UTC), datetime(2022, 12, 6, tzinfo=UTC))
    root = akuisisi(tmp_path / "acq", bars, **kw)
    if rusak == "sha":
        raw = next((root / "raw").iterdir())
        raw.write_bytes(raw.read_bytes().replace(b",10,25,", b",11,25,", 1))
    if rusak in ("stage", "plan"):
        plan = json.loads((root / "plan.json").read_text())
        plan["stage" if rusak == "stage" else "chunk_minutes"] = "Full" if rusak == "stage" else 60
        (root / "plan.json").write_text(json.dumps(plan))
    with pytest.raises(ed.EksporDitolak) as e:
        ed.ekspor_dev(ed.SumberSdk(root), tmp_path / "out", mulai=MAR, akhir=APR, **PROV)
    assert e.value.kategori == kategori and not (tmp_path / "out").exists()


def test_sdk_baris_di_luar_chunk_ditolak(tmp_path):
    bars = m1_bars(MAR + timedelta(days=1), MAR + timedelta(days=2))
    root = akuisisi(tmp_path / "acq", bars)
    summary = json.loads((root / "acquisition_summary.json").read_text())
    e = summary["files"][0]
    path = root / "raw" / e["file"]
    src = ms(datetime(2023, 1, 3, 12, tzinfo=UTC)) + OFFSET * 60_000
    data = path.read_bytes() + f"{src // 1000},1,2,0.5,1.5,10,25,0,{src}\n".encode()
    sha = hashlib.sha256(data).hexdigest()
    path.unlink()
    e.update(file=e["file"].rsplit(".", 2)[0] + f".{sha}.csv", sha256=sha, bytes=len(data))
    (root / "raw" / e["file"]).write_bytes(data)
    (root / "acquisition_summary.json").write_text(json.dumps(summary))
    with pytest.raises(ed.EksporDitolak, match="HOLDOUT"):
        ed.ekspor_dev(ed.SumberSdk(root), tmp_path / "out", mulai=MAR, akhir=APR, **PROV)
    assert not (tmp_path / "out").exists()


def test_encoding_ascii_dan_utf16_menghasilkan_keluaran_identik(tmp_path):
    bars = m1_bars(MAR, MAR + timedelta(days=2))
    u16 = tab(tmp_path / "a_m1.csv", bars)
    asc = tmp_path / "b_m1.csv"
    asc.write_bytes(u16.read_bytes()[2:].decode("utf-16-le").encode("ascii"))
    m1 = ed.ekspor_dev(ed.SumberTab(u16, "UTC"), tmp_path / "o1", mulai=MAR, akhir=APR, **PROV)
    m2 = ed.ekspor_dev(ed.SumberTab(asc, "UTC"), tmp_path / "o2", mulai=MAR, akhir=APR, **PROV)
    assert m1["bulan"] == m2["bulan"] and m1["identitas"]["masukan"]["sha256"] != m2["identitas"]["masukan"]["sha256"]


def test_sha_keputusan_dtz_diikat(tmp_path, capsys):
    src = tab(tmp_path / "m1.csv", m1_bars(MAR, MAR + timedelta(days=1)))
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    with pytest.raises(ed.EksporDitolak, match="MASUKAN"):
        ed.ekspor_dev(ed.SumberTab(src, "UTC", sha256_harap="a" * 64), tmp_path / "o", mulai=MAR,
                      akhir=APR, **PROV)
    assert not (tmp_path / "o").exists()
    man = ed.ekspor_dev(ed.SumberTab(src, "UTC", sha256_harap=sha), tmp_path / "o", mulai=MAR, akhir=APR, **PROV)
    assert man["identitas"]["masukan"]["sha256_terikat"] is True
    assert cli(["ekspor-dev", "--sumber", "mt5-sdk", "--data", str(tmp_path), "--sha256-masukan", sha,
                "--keluar", str(tmp_path / "x"), "--mandat-id", "F", "--hak-simpan-ref", "r",
                "--bukti-zona", "r"]) == 2


def test_integrasi_acquire_dev_117_ke_m5_m15(tmp_path, monkeypatch):
    """Keluaran acquire() tahap Dev yang asli (#117) diturunkan tanpa adaptasi. Aktif setelah #117 merge."""
    mt = pytest.importorskip("scripts.mt5_history_export")
    if not hasattr(mt, "dev_provenance"):
        pytest.skip("tahap Dev #117 belum ada di basis ini")
    np = pytest.importorskip("numpy")
    a = datetime(2021, 3, 2, tzinfo=UTC)
    b = a + timedelta(hours=6)
    monkeypatch.setattr(mt, "DEV_START", a)
    monkeypatch.setattr(mt, "DEV_END", b)
    root = tmp_path / "acq"
    root.mkdir()
    clock = dict(start=a.isoformat(), end=b.isoformat(), source_offset_minutes=OFFSET,
                 request_offset_minutes=OFFSET, evidence="fixture")
    plan = dict(stage="Dev", start=a.isoformat(), end=b.isoformat(), terminal="fixture", destination=str(root),
                action="acquire", chunk_minutes=60, kinds=["m1"], evidence={"clock": [clock]}, identity={},
                provenance=mt.dev_provenance("M1", "R1", "UTC+2"))
    dtype = [("time", "<i8"), ("open", "<f8"), ("high", "<f8"), ("low", "<f8"), ("close", "<f8"),
             ("tick_volume", "<u8"), ("spread", "<i4"), ("real_volume", "<u8")]

    def runner(call, timeout):
        s, e = (datetime.fromisoformat(call[k]) for k in ("start", "end"))
        rows, t = [], s
        while t < e:
            o = 1800 + t.minute / 100
            rows.append((ms(t) // 1000 + OFFSET * 60, o, o + .5, o - .1, o + .01, 10, 25, 0))
            t += timedelta(minutes=1)
        return mt.save_rows(np.array(rows, dtype=dtype), "m1", s, e, root / call["stage"], clock, dev=True)

    summary = mt.acquire(root, plan, dict(terminal="fixture", approval=mt.APPROVALS["Dev"]), 5, 1, False, {},
                         runner=runner)
    assert summary["outcome"] == "EVIDENCE_REQUIRED" and len(summary["files"]) == 6
    man = ed.ekspor_dev(ed.SumberSdk(root), tmp_path / "out", mulai=MAR, akhir=APR, **PROV)
    assert man["cakupan"]["bar_m1"] == 360 and man["cakupan"]["M15"] == {"LENGKAP": 24}
    assert man["status"] == "SELESAI_DENGAN_TEMUAN"  # cakupan akuisisi belum terverifikasi
    assert baca_csv(tmp_path / "out/M15/2021-03.csv")[0]["timestamp_utc"] == "2021-03-02T00:00:00Z"
