"""Analisis log DEBUG paket L8 (DC-IQA-01) — read-only, stdlib saja.

Memecah setiap permintaan recovery menjadi admission (dispatch -> anak mulai) dan eksekusi, dan
menilai siapa yang menghabiskan slack pada setiap ``SDK_TIMEOUT``. Label ``phase=execution`` dari
``timeout_phase`` hanya berarti anak sudah mulai sebelum deadline; dengan baca sintetis 130 ms dan
deadline 150 ms, admission 20..150 ms juga berakhir sebagai ``execution``. Skrip ini memakai angka
``worker_started_ns`` yang sudah ada di log sejak EDR-L8-03, jadi bisa dijalankan atas bukti lama
(mis. ``%USERPROFILE%\\xauusd_evidence\\l8_20261215-215548-883ebb``) tanpa run L8 baru.

    python tools/owner/analisis_l8_log.py <folder bukti l8_*> [--json keluaran.json]

Tidak menulis apa pun selain stdout dan (opsional) berkas JSON yang diminta.
"""

import argparse
import io
import json
import math
import re
import statistics
import sys
from pathlib import Path

# Hanya baris log_cli (format paket: "%(relativeCreated).0f %(name)s %(message)s"). Bagian
# "Captured log" pytest memakai format lain, jadi kegagalan tidak terhitung dua kali.
LIVE = re.compile(r"^\d+ xauusd\.realtime\.market_data\.sdk_worker (sdk_\w+) (.*)$")
FIELD = re.compile(r"(\w+)=(\S+)")


def _value(text):
    if text == "None":
        return None
    if text in ("True", "False"):
        return text == "True"
    try:
        return int(text)
    except ValueError:
        return text


def parse_run(lines):
    """Kembalikan daftar kejadian berurutan dengan generasi dan indeks recovery per generasi."""
    events = []
    generation = 0
    recovery_index = 0
    for line in lines:
        match = LIVE.match(line.rstrip("\r\n"))
        if not match:
            continue
        kind, rest = match.groups()
        fields = {key: _value(value) for key, value in FIELD.findall(rest)}
        if kind == "sdk_startup":
            if fields.get("outcome") == "READY":
                generation += 1
                recovery_index = 0
            continue
        if kind not in ("sdk_latency", "sdk_deadline"):
            continue
        recovery = fields.get("recovery") is True
        if recovery:
            recovery_index += 1
        events.append({"kind": kind, "generation": fields.get("generation", generation),
                       "recovery": recovery, "recovery_index": recovery_index if recovery else None,
                       **fields})
    return events


def _ms(ns):
    return None if ns is None else ns / 1e6


def _quantiles(values):
    if not values:
        return None
    ordered = sorted(values)

    def pick(p):
        return round(ordered[max(0, math.ceil(p * len(ordered) / 100) - 1)], 3)
    return {"n": len(ordered), "p50": pick(50), "p95": pick(95), "p99": pick(99), "max": round(ordered[-1], 3)}


def classify_timeout(event, execution_ok_ms):
    """Siapa yang menghabiskan slack: admission, eksekusi, atau gabungan."""
    deadline = _ms(event.get("deadline_ns"))
    started = _ms(event.get("worker_started_ns"))
    finished = _ms(event.get("worker_finished_ns"))
    elapsed = _ms(event.get("elapsed_ns"))
    if started is None:
        return "ADMISSION (anak belum mulai sebelum deadline)", None, None
    duration = (finished if finished is not None else elapsed) - started
    if deadline is None or execution_ok_ms is None:
        return "TIDAK DAPAT DINILAI", started, duration
    slack = deadline - execution_ok_ms
    if started > slack:
        verdict = "ADMISSION menghabiskan slack"
    elif duration > execution_ok_ms + slack:
        verdict = "EKSEKUSI molor"
    else:
        dominant = "admission" if started >= duration - execution_ok_ms else "eksekusi"
        verdict = f"GABUNGAN admission + eksekusi, dominan {dominant}"
    return f"{verdict} (slack {slack:.1f} ms)", started, duration


def iter_log_lines(path):
    """Baca log paket. ``*> $log`` di Windows PowerShell 5.1 menulis UTF-16 LE ber-BOM, bukan UTF-8.

    Tanpa deteksi BOM, log native 15 Des terbaca sebagai teks kosong-bermakna dan analisis
    melaporkan 0 recovery (L8-ANL-01)."""
    with Path(path).open("rb") as raw:
        bom = raw.read(2)
        raw.seek(0)
        encoding = "utf-16" if bom in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
        with io.TextIOWrapper(raw, encoding=encoding, errors="replace", newline="") as stream:
            for line in stream:
                # Pertahankan pemisah Unicode yang dikenali str.splitlines().
                yield from line.splitlines()


def analyse(folder):
    runs = sorted(Path(folder).glob("*.log"))
    groups = {}
    timeouts = []
    for path in runs:
        tag = path.stem
        group = tag.split("-")[0]
        events = parse_run(iter_log_lines(path))
        ok = [e for e in events if e["kind"] == "sdk_latency" and e["recovery"]]
        g = groups.setdefault(group, {"admission_ms": [], "execution_ms": [], "total_ms": [],
                                      "first_admission_ms": [], "later_admission_ms": [], "runs": 0})
        g["runs"] += 1
        for e in ok:
            admission = _ms(e.get("dispatch_ns"))
            g["admission_ms"].append(admission)
            g["execution_ms"].append(_ms(e.get("execution_ns")))
            g["total_ms"].append(_ms(e.get("total_ns")))
            (g["first_admission_ms"] if e["recovery_index"] == 1 else g["later_admission_ms"]).append(admission)
        execution_ok = statistics.median([_ms(e["execution_ns"]) for e in ok]) if ok else None
        for e in events:
            if e["kind"] == "sdk_deadline" and e["recovery"]:
                verdict, admission, duration = classify_timeout(e, execution_ok)
                timeouts.append({"run": tag, "generation": e["generation"], "recovery_index": e["recovery_index"],
                                 "phase": e.get("phase"), "elapsed_ms": _ms(e.get("elapsed_ns")),
                                 "admission_ms": admission, "child_duration_ms": duration, "verdict": verdict})
    summary = {name: {"runs": g["runs"], **{key: _quantiles(values) for key, values in g.items() if key != "runs"}}
               for name, g in groups.items()}
    return {"folder": str(folder), "logs": len(runs), "groups": summary, "timeouts": timeouts}


def render(result):
    out = [f"Folder: {result['folder']}  log: {result['logs']}"]
    for name, g in sorted(result["groups"].items()):
        out.append(f"\n[{name}] run={g['runs']}")
        for key in ("admission_ms", "first_admission_ms", "later_admission_ms", "execution_ms", "total_ms"):
            q = g[key]
            out.append(f"  {key:20s} " + ("-" if q is None else
                       f"n={q['n']} p50={q['p50']} p95={q['p95']} p99={q['p99']} max={q['max']}"))
    out.append("\nSDK_TIMEOUT recovery:")
    if not result["timeouts"]:
        out.append("  (tidak ada)")
    for t in result["timeouts"]:
        fmt = lambda v: "-" if v is None else f"{v:.1f}"
        out.append(f"  {t['run']}: generasi={t['generation']} recovery_ke={t['recovery_index']} phase={t['phase']} "
                   f"elapsed={fmt(t['elapsed_ms'])} admission={fmt(t['admission_ms'])} "
                   f"anak={fmt(t['child_duration_ms'])} ms -> {t['verdict']}")
    first = sum(1 for t in result["timeouts"] if t["recovery_index"] == 1)
    out.append(f"\nTimeout pada recovery PERTAMA generasi: {first}/{len(result['timeouts'])}")
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder")
    parser.add_argument("--json")
    args = parser.parse_args(argv)
    if not Path(args.folder).is_dir():
        parser.error(f"folder tidak ada: {args.folder}")
    result = analyse(args.folder)
    print(render(result))
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
