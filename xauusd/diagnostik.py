"""Backtest DIAGNOSTIK yang reproducible atas export M15 MT5 — bukan Phase 04, bukan bukti edge.

    python -m xauusd.diagnostik --data data/XAUUSD_M15.csv --source-tz Europe/Athens
    python -m xauusd.diagnostik --data data/XAUUSD_M15.csv --source-tz NY+7 --equity 100
    python -m xauusd.diagnostik --verify data/diagnostics/<run>/manifest.json --data data/XAUUSD_M15.csv

Satu perintah menjalankan urutan yang sama setiap kali dan menulis manifest provenance:

1. SHA-256 berkas export, jumlah baris dibaca/dibuang per alasan (termasuk jam DST yang ambigu).
2. `cekdata` atas seluruh berkas. Verdict JANGAN LANJUT (STOP) -> berhenti, exit 1. Tidak ada bypass.
3. Jendela dipotong ke development Phase 04 (`--until` <= 2023-01-01). Nilai lebih akhir DITOLAK:
   jendela validasi 2023–2025 dan holdout 2025-01-01 – 2026-12-01 tidak boleh dilihat di sini.
4. Satu run per strategi dengan parameter bawaan (tidak ada pencarian parameter), pada skenario
   biaya `base` (= default `xauusd.run`) dan `biaya_stress` (spread x1,5, komisi x1,5, slippage 0,10).
5. Ringkasan per tahun kalender (stabilitas deskriptif, BUKAN walk-forward optimasi).
6. Digest hasil, supaya run ulang (`--verify`) bisa membuktikan angka yang sama dari data yang sama.

Blackout berita (TRADING_PLAN §7) TIDAK diterapkan karena kalender historis belum qualified (B3);
manifest mencatatnya. Keluaran default ke data/diagnostics/ (diabaikan Git).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd

from . import cekdata, metrics
from .data import load_csv
from .engine import Backtest, Config
from .konsol import amankan
from .run import DEVELOPMENT_END, HOLDOUT_START
from .strategies import REGISTRY

LABEL = ("DIAGNOSTIK — data belum qualified, bukan Phase 04, bukan bukti edge, tidak untuk memilih "
         "strategi atau mengubah parameter")
SCHEMA = "xauusd-diagnostik/1"
COST_SCENARIOS = {
    "base": {"spread_x": 1.0, "commission_x": 1.0, "slippage": None},
    "biaya_stress": {"spread_x": 1.5, "commission_x": 1.5, "slippage": 0.10},
}
DIGEST_DECIMALS = 9


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git(*args) -> str | None:
    try:
        r = subprocess.run(["git", *args], cwd=Path(__file__).resolve().parents[1], capture_output=True,
                           text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def code_identity() -> dict:
    status = _git("status", "--porcelain", "--", "xauusd")
    return {"git_commit": _git("rev-parse", "HEAD") or "UNKNOWN",
            "xauusd_dirty": None if status is None else bool(status),
            "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__}


def _clean(x):
    """JSON-kan dan bulatkan float supaya digest stabil lintas platform."""
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        x = float(x)
        if not np.isfinite(x):
            return str(x)
        return round(x, DIGEST_DECIMALS)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def digest(obj) -> str:
    raw = json.dumps(_clean(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def check_window(until: str, since: str | None) -> tuple[pd.Timestamp, pd.Timestamp | None]:
    try:
        batas = pd.Timestamp(until, tz="UTC")
        awal = pd.Timestamp(since, tz="UTC") if since else None
    except ValueError as exc:
        raise SystemExit(f"tanggal tidak sah: {exc}")
    if batas > pd.Timestamp(DEVELOPMENT_END, tz="UTC"):
        raise SystemExit(
            f"DITOLAK: --until {until} melewati akhir jendela development {DEVELOPMENT_END}. Jendela validasi "
            f"({DEVELOPMENT_END} → {HOLDOUT_START}) dan holdout terkunci tidak boleh dibuka oleh backtest diagnostik.")
    if awal is not None and awal >= batas:
        raise SystemExit("--since harus sebelum --until")
    return batas, awal


def per_year(trades: pd.DataFrame) -> dict:
    if trades.empty:
        return {}
    t = trades.assign(tahun=pd.to_datetime(trades["entry_time"], utc=True).dt.year)
    out = {}
    for tahun, g in t.groupby("tahun"):
        r = g["r"]
        loss = -g["pnl"].clip(upper=0).sum()
        out[str(int(tahun))] = {
            "trades": int(len(g)), "win_rate_pct": float((r > 0).mean() * 100),
            "expectancy_r": float(r.mean()), "total_r": float(r.sum()),
            "profit_factor": float(g["pnl"].clip(lower=0).sum() / loss) if loss else "inf",
        }
    return out


def scenario_config(base: Config, scenario: dict) -> Config:
    return replace(base, spread=base.spread * scenario["spread_x"],
                   commission_per_lot=base.commission_per_lot * scenario["commission_x"],
                   slippage=base.slippage if scenario["slippage"] is None else scenario["slippage"])


def run_strategies(df: pd.DataFrame, cfg: Config, names: list[str]) -> dict:
    hasil = {}
    for skenario, s in COST_SCENARIOS.items():
        c = scenario_config(cfg, s)
        c.validate()
        per = {}
        for name in names:
            bt = Backtest(df, REGISTRY[name](), c).run()
            trades = bt.trades_frame()
            summary = metrics.summarise(trades, bt.equity_curve, c.initial_equity, c.timeframe_minutes)
            lolos, alasan = metrics.passes(summary)
            per[name] = {"summary": summary, "trading_plan_s8": {"lolos": lolos, "alasan": alasan},
                         "skipped_entry_gap": int(bt.skipped_gap),
                         "skipped_rr": int(bt.skipped_rr),
                         "skipped_undersized_min_lot": int(bt.skipped_undersized),
                         "partial_blocked_at_min_lot": int(bt.partial_blocked),
                         "per_tahun": per_year(trades)}
        hasil[skenario] = {"config": {k: v for k, v in asdict(c).items() if k != "news_blackout"}, "strategi": per}
    return hasil


def diagnose(data: Path, source_tz: str, *, until: str = DEVELOPMENT_END, since: str | None = None,
             equity: float = 1000.0, risk: float = 1.0, timeframe: int = 15, strategies: str = "all",
             now: str | None = None) -> dict:
    batas, awal = check_window(until, since)
    names = list(REGISTRY) if strategies == "all" else strategies.split(",")
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        raise SystemExit(f"strategi tidak dikenal: {unknown}")
    sekarang = pd.Timestamp(now, tz="UTC") if now else pd.Timestamp.now(tz="UTC").floor("D")

    temuan, tf = cekdata.periksa(data, source_tz, sekarang)
    terburuk = max((t.level for t in temuan), key=cekdata._urutan)
    cek = {"verdict": {cekdata.STOP: "JANGAN LANJUT", cekdata.CATATAN: "BOLEH LANJUT"}.get(terburuk, "LAYAK"),
           "now_utc": str(sekarang.date()),
           "temuan": [{"level": t.level, "judul": t.judul, "detail": t.detail} for t in temuan]}
    manifest = {"schema": SCHEMA, "label": LABEL, "code": code_identity(),
                "input": {"path_name": data.name, "sha256": sha256_file(data), "bytes": data.stat().st_size,
                          "source_tz": source_tz},
                "cekdata": cek}
    if terburuk == cekdata.STOP:
        manifest["status"] = "DITOLAK_CEKDATA"
        return manifest

    stats: dict = {}
    df = load_csv(data, source_tz=source_tz, stats=stats)
    manifest["input"]["load_stats"] = stats
    if tf != pd.Timedelta(minutes=timeframe):
        raise SystemExit(f"timeframe data {tf} tidak sama dengan --timeframe {timeframe}")
    df = df[df.index < batas]
    if awal is not None:
        df = df[df.index >= awal]
    if df.empty:
        manifest["status"] = "TIDAK ADA DATA DI JENDELA DEVELOPMENT"
        manifest["window"] = {"since": since, "until": str(batas.date())}
        return manifest
    manifest["window"] = {"since": since, "until": str(batas.date()), "first_bar_utc": str(df.index[0]),
                          "last_bar_utc": str(df.index[-1]), "bars": int(len(df)),
                          "bars_per_year": {str(k): int(v) for k, v in df.groupby(df.index.year).size().items()},
                          "development_end": DEVELOPMENT_END, "holdout_start": HOLDOUT_START}
    cfg = Config(initial_equity=equity, risk_pct=risk, timeframe_minutes=timeframe)
    cfg.validate()
    manifest["assumptions"] = {
        "news_blackout": "TIDAK DITERAPKAN — kalender historis belum qualified (B3); hasil lebih optimistis "
                         "daripada TRADING_PLAN §7",
        "spread": "konstan (Config.spread), bukan spread historis per bar",
        "cost_scenarios": COST_SCENARIOS,
        "entry_gap": f"breakout dan trend dilewati bila |open bar entry - close bar sinyal| > "
                     f"{cfg.max_entry_gap_atr} x ATR(14) bar sinyal, dua arah; smc tidak dikenai",
        "per_tahun": "stabilitas deskriptif dari satu run kontinu; bukan walk-forward, tidak ada fitting",
        "parameter_search": "tidak ada — satu run per strategi dengan parameter bawaan",
    }
    manifest["results"] = run_strategies(df, cfg, names)
    manifest["results_sha256"] = digest(manifest["results"])
    manifest["status"] = "SELESAI_DIAGNOSTIK"
    manifest["request"] = {"until": until, "since": since, "equity": equity, "risk": risk,
                           "timeframe": timeframe, "strategies": strategies, "now": cek["now_utc"]}
    return manifest


def to_text(m: dict) -> str:
    L = [f"{m['label']}", f"Status: {m['status']}",
         f"Data: {m['input']['path_name']} sha256 {m['input']['sha256'][:16]}…  --source-tz {m['input']['source_tz']}",
         f"Kode: {m['code']['git_commit'][:12]} (xauusd berubah lokal: {m['code']['xauusd_dirty']})",
         f"cekdata: {m['cekdata']['verdict']}"]
    if "load_stats" in m["input"]:
        L.append("Baris: " + ", ".join(f"{k}={v}" for k, v in m["input"]["load_stats"].items()))
    if "window" in m:
        w = m["window"]
        L.append(f"Jendela: {w.get('first_bar_utc', '-')} → {w.get('last_bar_utc', '-')} (until {w['until']})")
    for skenario, r in m.get("results", {}).items():
        L.append(f"\n== Skenario biaya: {skenario} ==")
        for name, x in r["strategi"].items():
            s = x["summary"]
            skip = (f"skip gap {x['skipped_entry_gap']}, RR {x['skipped_rr']}, "
                    f"lot-min {x['skipped_undersized_min_lot']}")
            if s.get("trades", 0) == 0:
                L.append(f"  {name}: tidak ada trade ({skip})")
                continue
            L.append(f"  {name}: {s['trades']} trade, WR {s['win_rate_pct']:.1f}%, E {s['expectancy_r']:.3f}R, "
                     f"PF {s['profit_factor']:.2f}, MaxDD {s['max_drawdown_pct']:.1f}%, "
                     f"{skip} → §8 "
                     f"{'LOLOS' if x['trading_plan_s8']['lolos'] else 'BELUM LOLOS'}")
            for th, y in x["per_tahun"].items():
                L.append(f"      {th}: {y['trades']} trade, WR {y['win_rate_pct']:.1f}%, E {y['expectancy_r']:.3f}R")
    if "results_sha256" in m:
        L.append(f"\nDigest hasil: {m['results_sha256']}")
    L.append("Blackout berita tidak diterapkan. Angka ini tidak boleh dipakai memilih strategi atau parameter.")
    return "\n".join(L)


def verify(manifest_path: Path, data: Path) -> tuple[bool, list[str]]:
    lama = json.loads(manifest_path.read_text(encoding="utf-8"))
    if lama.get("schema") != SCHEMA or "request" not in lama:
        return False, ["manifest bukan hasil diagnostik yang selesai"]
    q = lama["request"]
    baru = diagnose(data, lama["input"]["source_tz"], until=q["until"], since=q["since"], equity=q["equity"],
                    risk=q["risk"], timeframe=q["timeframe"], strategies=q["strategies"], now=q["now"])
    beda = []
    if baru["input"]["sha256"] != lama["input"]["sha256"]:
        beda.append("sha256 data berbeda")
    if baru.get("results_sha256") != lama.get("results_sha256"):
        beda.append(f"digest hasil berbeda: {lama.get('results_sha256')} vs {baru.get('results_sha256')}")
    if baru["code"]["git_commit"] != lama["code"]["git_commit"]:
        beda.append(f"INFO commit kode berbeda: {lama['code']['git_commit'][:12]} vs {baru['code']['git_commit'][:12]}")
    return not [b for b in beda if not b.startswith("INFO")], beda


def main(argv=None) -> int:
    amankan()
    ap = argparse.ArgumentParser(prog="python -m xauusd.diagnostik", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--source-tz", help="wajib kecuali --verify (zona dibaca dari manifest)")
    ap.add_argument("--until", default=DEVELOPMENT_END, help=f"<= {DEVELOPMENT_END} (eksklusif, UTC)")
    ap.add_argument("--since")
    ap.add_argument("--equity", type=float, default=1000.0)
    ap.add_argument("--risk", type=float, default=1.0)
    ap.add_argument("--timeframe", type=int, choices=[5, 15], default=15)
    ap.add_argument("--strategy", default="all")
    ap.add_argument("--now", help="tanggal acuan cekdata (UTC); dicatat agar run ulang sama")
    ap.add_argument("--out", help="folder keluaran (default data/diagnostics/<sha12>_<tz>)")
    ap.add_argument("--verify", help="manifest lama: jalankan ulang dan bandingkan digest")
    a = ap.parse_args(argv)
    data = Path(a.data)
    if not data.exists():
        print(f"Berkas tidak ditemukan: {data}", file=sys.stderr)
        return 1
    if a.verify:
        ok, beda = verify(Path(a.verify), data)
        print("REPRODUKSI: COCOK" if ok else "REPRODUKSI: TIDAK COCOK")
        for b in beda:
            print(f"  {b}")
        return 0 if ok else 1
    if not a.source_tz:
        ap.error("--source-tz wajib (jalankan python -m xauusd.cekdata dulu untuk memilih zona)")
    m = diagnose(data, a.source_tz, until=a.until, since=a.since, equity=a.equity, risk=a.risk,
                 timeframe=a.timeframe, strategies=a.strategy, now=a.now)
    tz_tag = "".join(c if c.isalnum() else "_" for c in a.source_tz)
    out = Path(a.out) if a.out else Path("data/diagnostics") / f"{m['input']['sha256'][:12]}_{tz_tag}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(json.dumps(_clean(m), indent=1, ensure_ascii=False), encoding="utf-8")
    teks = to_text(m)
    (out / "ringkasan.txt").write_text(teks + "\n", encoding="utf-8")
    print(teks)
    print(f"\nManifest: {out / 'manifest.json'}")
    return 0 if m["status"] == "SELESAI_DIAGNOSTIK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
