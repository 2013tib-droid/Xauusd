"""Probe jeda penjadwalan CPU (VPS-L8-01). Read-only: tidak menyentuh repo, jam, layanan atau registry.

Mengukur celah pada busy-loop satu thread. Celah yang tetap muncul saat proses berprioritas High dan
tanpa lonjakan % DPC/interrupt menunjukkan CPU diambil di luar guest (steal/kuota hypervisor), bukan
kontensi proses lain. Ini **karakterisasi**, bukan uji L8, bukan gate, dan tidak pernah mengeluarkan PASS.
Deadline pembanding 150 ms adalah kontrak recovery DC-IQA-01 yang tidak berubah.

Pakai (owner, sesudah semua agen/IDE/peramban ditutup, sama seperti PF-02):

    python tools\\owner\\probe_jeda_cpu.py --detik 300 --prioritas-tinggi --json probe.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

DEADLINE_MS = 150.0
AMBANG_CATAT_MS = 20.0


def ukur_celah(detik: float, ambang_ms: float = AMBANG_CATAT_MS, jam=time.perf_counter) -> list[list[float]]:
    """Busy-loop selama `detik`; kembalikan [[t_detik, celah_ms], ...] untuk celah > ambang_ms."""
    celah: list[list[float]] = []
    t0 = jam()
    akhir = t0 + detik
    lalu = t0
    while True:
        kini = jam()
        d = (kini - lalu) * 1e3
        if d > ambang_ms:
            celah.append([round(kini - t0, 3), round(d, 1)])
        lalu = kini
        if kini > akhir:
            return celah


def ringkas(celah: list[list[float]], detik: float) -> dict:
    nilai = [c[1] for c in celah]
    menit = detik / 60.0 if detik > 0 else 1.0
    lewat = sum(v > DEADLINE_MS for v in nilai)
    return {
        "detik": detik,
        "celah_gt20ms": len(nilai),
        "celah_gt50ms": sum(v > 50 for v in nilai),
        "celah_gt100ms": sum(v > 100 for v in nilai),
        "celah_gt_deadline": lewat,
        "deadline_ms": DEADLINE_MS,
        "per_menit_gt_deadline": round(lewat / menit, 2),
        "maks_ms": max(nilai) if nilai else 0.0,
        "total_jeda_ms": round(sum(nilai), 1),
        "putusan": "KARAKTERISASI_SAJA_BUKAN_L8",
    }


def set_prioritas_tinggi() -> bool:
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes

    HIGH_PRIORITY_CLASS = 0x00000080
    # Tipe eksplisit wajib: tanpa restype HANDLE, pseudo-handle -1 dari GetCurrentProcess terpotong ke int
    # 32-bit di Python 64-bit dan SetPriorityClass gagal diam-diam (terjadi pada probe 19 Des 2026).
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.SetPriorityClass.restype = wintypes.BOOL
    k32.GetPriorityClass.argtypes = [wintypes.HANDLE]
    k32.GetPriorityClass.restype = wintypes.DWORD
    proses = k32.GetCurrentProcess()
    if not k32.SetPriorityClass(proses, HIGH_PRIORITY_CLASS):
        return False
    return k32.GetPriorityClass(proses) == HIGH_PRIORITY_CLASS


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--detik", type=float, default=180.0)
    ap.add_argument("--prioritas-tinggi", action="store_true", help="SetPriorityClass High (Windows saja)")
    ap.add_argument("--json", help="tulis hasil ke berkas JSON ini")
    a = ap.parse_args(argv)
    if not (0 < a.detik <= 3600):
        ap.error("--detik harus 0 < detik <= 3600")
    tinggi = set_prioritas_tinggi() if a.prioritas_tinggi else False
    mulai = datetime.now(timezone.utc).isoformat()
    celah = ukur_celah(a.detik)
    hasil = ringkas(celah, a.detik)
    hasil.update({
        "mulai_utc": mulai,
        "prioritas_tinggi": tinggi,
        "cpu_logis": os.cpu_count(),
        "python": sys.version.split()[0],
        "kejadian": celah,
    })
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(hasil, f, indent=1)
    print(json.dumps({k: v for k, v in hasil.items() if k != "kejadian"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
