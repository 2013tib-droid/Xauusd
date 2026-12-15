"""Pembanding B19-2021: bar XM 2021-08-08 22:45 UTC vs feed bid/ask independen.

PAKET-13B-20261214. Alat ini TIDAK mengambil data. Kustodian menyiapkan berkas mentah
secara privat (di luar repo), lalu menjalankan:

    python3 scripts/b19_2021/banding.py \
        --protokol configs/b19_2021_comparison_protocol.json \
        --xm-m1 <ekspor MT5 M1 jendela, privat> \
        --pembanding-bid <CSV M1 bid, privat> --pembanding-ask <CSV M1 ask, privat> \
        --provenance <provenance pembanding .json, privat> \
        --keluar <ringkasan publik .json> [--keluar-privat <OHLC agregat .json>]

Gerbang (fail-closed, urut):
1. Protokol harus berstatus APPROVED, punya keputusan_owner_ref dan disetujui_utc, dan
   ter-commit bersih di git. Bila tidak, skrip hanya mencatat SHA-256 dan ukuran berkas,
   TIDAK membaca harga, dan keluar 4. Ini yang membuat aturan beku sebelum feed dianalisis.
2. Semua baris pembanding harus berada di jendela akuisisi [22:00, 00:00) UTC.
3. Provenance pembanding lengkap (xauusd.kualifikasi.manifest) dan sisi harga cocok.
4. Bar target harus LENGKAP di kedua sumber.

Ringkasan publik berisi SHA, parameter, kelengkapan, selisih dan usulan disposisi, tanpa
harga absolut dari feed pembanding. Candle XM tidak pernah diubah.
"""
import argparse
import csv
import io
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from xauusd.kualifikasi.bar import Bar, FormatTidakSah, agregasi, baca_mt5, harga  # noqa: E402
from xauusd.kualifikasi.manifest import (baca_json_ketat, digest, periksa_provenance,  # noqa: E402
                                         sha256_berkas)
from xauusd.kualifikasi.waktu import tzdata_version  # noqa: E402

UTC = timezone.utc
MENIT = timedelta(minutes=1)
KELUAR_DITOLAK = 4
KELUAR_TIDAK_DAPAT = 3
HEADER_CSV = ["timestamp", "open", "high", "low", "close"]


class Ditolak(Exception):
    """Gerbang gagal: tidak ada pembandingan."""


def _utc(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError(f"stempel tanpa zona: {s}")
    return t.astimezone(UTC)


def _iso(t):
    return None if t is None else t.strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------------ protokol
def bukti_beku(path):
    """SHA commit terakhir yang memuat berkas, bila berkas ter-track dan bersih; selain itu None."""
    p = str(Path(path).resolve())
    try:
        top = subprocess.run(["git", "-C", str(Path(p).parent), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, check=True).stdout.strip()
        rel = os.path.relpath(p, top)
        subprocess.run(["git", "-C", top, "ls-files", "--error-unmatch", rel],
                       capture_output=True, check=True)
        if subprocess.run(["git", "-C", top, "diff", "--quiet", "HEAD", "--", rel]).returncode:
            return None
        sha = subprocess.run(["git", "-C", top, "log", "-1", "--format=%H", "--", rel],
                             capture_output=True, text=True, check=True).stdout.strip()
        return sha or None
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def periksa_protokol(prot, commit):
    kurang = []
    if prot.get("status") != "APPROVED":
        kurang.append(f"status={prot.get('status')!r}, bukan APPROVED")
    for k in ("disetujui_oleh", "keputusan_owner_ref", "disetujui_utc"):
        if not prot.get(k):
            kurang.append(f"{k} kosong")
    if commit is None:
        kurang.append("protokol belum ter-commit bersih di git")
    return kurang


# ------------------------------------------------------------------ pembaca
def baca_csv_m1(raw, mulai, akhir):
    """CSV `timestamp,open,high,low,close`, timestamp epoch ms UTC atau ISO-8601 berzona.

    Menolak baris di luar [mulai, akhir), duplikat, dan OHLC tidak konsisten.
    """
    teks = raw.decode("utf-8-sig", errors="strict")
    r = csv.reader(io.StringIO(teks))
    header = next(r, None)
    if header is None or [h.strip().lower() for h in header] != HEADER_CSV:
        raise FormatTidakSah(f"header CSV harus {','.join(HEADER_CSV)}")
    bars, lihat = [], set()
    for i, row in enumerate(r, start=2):
        if not row:
            continue
        if len(row) != 5:
            raise FormatTidakSah(f"baris {i}: {len(row)} kolom")
        s = row[0].strip()
        ts = (datetime.fromtimestamp(int(s) / 1000, tz=UTC) if s.isdigit() else _utc(s))
        if ts.second or ts.microsecond:
            raise FormatTidakSah(f"baris {i}: stempel bukan awal menit")
        if not (mulai <= ts < akhir):
            raise Ditolak(f"baris {i}: {_iso(ts)} di luar jendela akuisisi {_iso(mulai)}–{_iso(akhir)}")
        if ts in lihat:
            raise FormatTidakSah(f"baris {i}: duplikat {_iso(ts)}")
        lihat.add(ts)
        o, h, lo, c = (harga(x.strip()) for x in row[1:])
        if not (lo <= min(o, c) and h >= max(o, c) and lo <= h):
            raise FormatTidakSah(f"baris {i}: OHLC tidak konsisten")
        bars.append(Bar(ts, o, h, lo, c))
    return sorted(bars, key=lambda b: b.ts)


# ------------------------------------------------------------------ metrik
def metrik(bars, prot):
    k = prot["kriteria"]
    ambang = Decimal(k["ambang_usd"])
    b0, b1 = (_utc(x) for x in prot["jendela_banding_utc"])
    t0, t1 = (_utc(x) for x in prot["bar_target_utc"])
    a1 = _utc(prot["jendela_akuisisi_utc"][1])
    banding = [b for b in bars if b0 <= b.ts < b1]
    target = [b for b in bars if t0 <= b.ts < t1]
    tembus = next((b.ts for b in banding if b.low < ambang), None)
    pulih = None
    if tembus is not None:
        pulih = next((b.ts for b in bars if tembus < b.ts < a1 and b.close >= ambang), None)
    return {
        "menit_tembus": tembus,
        "menit_pulih": pulih,
        "low_target": min((b.low for b in target), default=None),
        "high_target": max((b.high for b in target), default=None),
        "low_per_menit": {b.ts: b.low for b in target},
    }


def _beda_menit(a, b):
    if a is None and b is None:
        return 0
    if a is None or b is None:
        return None
    return int(abs((a - b).total_seconds()) // 60)


def bandingkan(xm, bid, prot):
    """Bandingkan metrik XM vs pembanding BID. Kembalikan dict kriteria (tanpa harga absolut)."""
    k = prot["kriteria"]
    tol_t = int(k["toleransi_waktu_menit"])
    tol_low = Decimal(k["toleransi_low_usd"])
    tol_rng = Decimal(k["toleransi_range_relatif"])
    mx, mb = metrik(xm, prot), metrik(bid, prot)
    hasil = {}

    for nama in ("menit_tembus", "menit_pulih"):
        d = _beda_menit(mx[nama], mb[nama])
        hasil[nama] = {"xm_utc": _iso(mx[nama]), "pembanding_utc": _iso(mb[nama]),
                       "selisih_menit": d, "toleransi_menit": tol_t,
                       "lolos": d is not None and d <= tol_t}

    d_low = abs(mx["low_target"] - mb["low_target"])
    hasil["low_target"] = {"selisih_usd": str(d_low), "toleransi_usd": str(tol_low),
                           "lolos": d_low <= tol_low}

    sama = sorted(set(mx["low_per_menit"]) & set(mb["low_per_menit"]))
    d_menit = max((abs(mx["low_per_menit"][t] - mb["low_per_menit"][t]) for t in sama), default=None)
    hasil["low_per_menit"] = {"menit_bersama": len(sama),
                              "selisih_maks_usd": None if d_menit is None else str(d_menit),
                              "toleransi_usd": str(tol_low),
                              "lolos": d_menit is not None and d_menit <= tol_low}

    r_xm = mx["high_target"] - mx["low_target"]
    r_b = mb["high_target"] - mb["low_target"]
    rel = abs(r_b - r_xm) / r_xm if r_xm > 0 else None
    hasil["range_target"] = {"selisih_relatif": None if rel is None else str(rel.quantize(Decimal("0.0001"))),
                             "toleransi_relatif": str(tol_rng),
                             "lolos": rel is not None and rel <= tol_rng}
    return hasil


def kelengkapan(bars, prot):
    b0, b1 = (_utc(x) for x in prot["jendela_banding_utc"])
    t0 = _utc(prot["bar_target_utc"][0])
    agr = agregasi(bars, 15, b0, b1)
    per_bar = {_iso(a.ts): {"status": a.status, "n_m1": a.n_m1, "n_diharapkan": a.n_diharapkan}
               for a in agr}
    for menit in range(0, int((b1 - b0) / MENIT), 15):
        per_bar.setdefault(_iso(b0 + menit * MENIT),
                           {"status": "TIDAK_ADA", "n_m1": 0, "n_diharapkan": 15})
    target = per_bar.get(_iso(t0), {"status": "TIDAK_ADA", "n_m1": 0, "n_diharapkan": 15})
    return agr, per_bar, target


# ------------------------------------------------------------------ utama
def jalankan(a):
    prot = baca_json_ketat(a.protokol)
    commit = bukti_beku(a.protokol)
    berkas = {n: p for n, p in (("xm_m1", a.xm_m1), ("pembanding_bid", a.pembanding_bid),
                                ("pembanding_ask", a.pembanding_ask), ("provenance", a.provenance)) if p}
    out = {
        "penanda": "PAKET-13B-20261214",
        "alat": "scripts/b19_2021/banding.py",
        "dijalankan_utc": _iso(datetime.now(UTC)),
        "versi_tzdata": tzdata_version(),
        "protokol": {"path": a.protokol, "digest_kanonik": digest(prot), "commit": commit,
                     "status": prot.get("status")},
        "berkas": {n: {"sha256": sha256_berkas(p), "bytes": os.path.getsize(p)}
                   for n, p in berkas.items()},
    }

    kurang = periksa_protokol(prot, commit)
    if kurang:
        out["hasil"] = "DITOLAK_PROTOKOL_BELUM_BEKU"
        out["alasan"] = kurang
        out["catatan"] = "Harga tidak dibaca. Hanya SHA-256 dan ukuran yang dicatat."
        return out, KELUAR_DITOLAK

    a0, a1 = (_utc(x) for x in prot["jendela_akuisisi_utc"])
    alasan = []
    prov = baca_json_ketat(a.provenance) if a.provenance else {}
    st_prov, kurang_prov = periksa_provenance(prov)
    out["provenance"] = {"status": st_prov, "kekurangan": kurang_prov,
                         "provider": prov.get("provider"), "sisi_harga": prov.get("sisi_harga"),
                         "sha256_sumber_asli": prov.get("sha256_sumber_asli")}
    if st_prov != "QUALIFIABLE":
        alasan.append("provenance pembanding tidak lengkap")
    if prov.get("simbol") != "XAUUSD" or prov.get("resolusi") != "M1":
        alasan.append("provenance wajib XAUUSD M1")
    if prov.get("sisi_harga") not in ("BID_ASK", prot["pembanding"]["sisi_utama"]):
        alasan.append("sisi harga pembanding tidak memuat BID")
    # sha256 provenance = berkas jendela yang dibandingkan; SHA berkas asli (mis. bulanan)
    # dicatat terpisah di `sha256_sumber_asli` oleh kustodian.
    if prov.get("sha256") != out["berkas"]["pembanding_bid"]["sha256"]:
        alasan.append("SHA-256 di provenance tidak cocok dengan berkas bid")

    try:
        xm, ditolak = baca_mt5(Path(a.xm_m1).read_bytes(), prot["xm"]["zona_server"])
        n_xm = len(xm)
        xm = [b for b in xm if a0 <= b.ts < a1]
        bid = baca_csv_m1(Path(a.pembanding_bid).read_bytes(), a0, a1)
        ask = baca_csv_m1(Path(a.pembanding_ask).read_bytes(), a0, a1) if a.pembanding_ask else []
    except Ditolak as exc:
        out["hasil"] = "TIDAK_DAPAT_DIBANDINGKAN"
        out["alasan"] = alasan + [str(exc)]
        return out, KELUAR_TIDAK_DAPAT
    out["xm_dst_ditolak"] = ditolak
    out["xm_m1_di_luar_jendela_diabaikan"] = n_xm - len(xm)

    agr_xm, kl_xm, tgt_xm = kelengkapan(xm, prot)
    agr_b, kl_b, tgt_b = kelengkapan(bid, prot)
    out["kelengkapan"] = {"xm": kl_xm, "pembanding_bid": kl_b}
    if ask:
        _, kl_a, _ = kelengkapan(ask, prot)
        out["kelengkapan"]["pembanding_ask"] = kl_a
        idx = {b.ts: b for b in bid}
        terbalik = sum(1 for x in ask if x.ts in idx and x.low < idx[x.ts].low)
        out["ask_dibawah_bid_menit"] = terbalik
    for nama in ("xm", "pembanding_bid"):
        for waktu, bar in out["kelengkapan"][nama].items():
            if bar["status"] != "LENGKAP" or bar["n_m1"] != 15:
                alasan.append(f"bar {nama} {waktu} {bar['status']} ({bar['n_m1']}/15)")

    # D-02: agregasi M1 XM vs M15 XM yang dilaporkan (angka sudah publik di repo).
    t0 = _utc(prot["bar_target_utc"][0])
    x15 = next((g for g in agr_xm if g.ts == t0), None)
    lapor = {k: Decimal(v) for k, v in prot["xm"]["m15_dilaporkan"].items()}
    out["d02_xm_m1_vs_m15_dilaporkan"] = None if x15 is None else {
        k: str(getattr(x15, k) - lapor[k]) for k in ("open", "high", "low", "close")}

    if alasan:
        out["hasil"] = "TIDAK_DAPAT_DIBANDINGKAN"
        out["alasan"] = alasan
        return out, KELUAR_TIDAK_DAPAT

    kriteria = bandingkan(xm, bid, prot)
    out["kriteria"] = kriteria
    out["hasil"] = "KONSISTEN" if all(v["lolos"] for v in kriteria.values()) else "BERBEDA"
    out["catatan"] = "Usulan disposisi. Disposisi final ditulis kustodian; candle XM tidak diubah."
    if a.keluar_privat:
        priv = {"PRIVAT": "Jangan commit. Berisi harga feed pembanding.",
                "xm_m15": [_agr_json(g) for g in agr_xm], "bid_m15": [_agr_json(g) for g in agr_b]}
        Path(a.keluar_privat).write_text(json.dumps(priv, indent=1), encoding="utf-8")
    return out, 0


def _agr_json(g):
    return {"ts": _iso(g.ts), "open": str(g.open), "high": str(g.high), "low": str(g.low),
            "close": str(g.close), "status": g.status}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--protokol", required=True)
    p.add_argument("--xm-m1", required=True)
    p.add_argument("--pembanding-bid", required=True)
    p.add_argument("--pembanding-ask")
    p.add_argument("--provenance")
    p.add_argument("--keluar", required=True)
    p.add_argument("--keluar-privat")
    a = p.parse_args(argv)
    out, kode = jalankan(a)
    Path(a.keluar).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{out['hasil']} -> {a.keluar}")
    return kode


if __name__ == "__main__":
    sys.exit(main())
