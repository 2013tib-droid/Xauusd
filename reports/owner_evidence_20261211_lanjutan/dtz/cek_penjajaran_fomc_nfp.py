"""D-TZ: di bar M1 jam server mana lonjakan FOMC/NFP muncul (jendela development 2020-2022 saja).

Hanya membaca baris tanggal peristiwa. Tidak menghitung sinyal, PnL, atau strategi apa pun.
Pemakaian: python -I cek_penjajaran_fomc_nfp.py XAUUSD_M1_2020_2022.csv
"""
import sys, csv
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
NY, ATH = ZoneInfo("America/New_York"), ZoneInfo("Europe/Athens")
events = [("FOMC", "2021-03-17 14:00", True), ("FOMC", "2022-03-16 14:00", True), ("FOMC", "2021-11-03 14:00", True),
          ("NFP", "2021-11-05 08:30", True), ("FOMC kontrol", "2021-12-15 14:00", False), ("NFP kontrol", "2021-12-03 08:30", False)]
plan = []
for name, ny, mismatch in events:
    t = datetime.strptime(ny, "%Y-%m-%d %H:%M").replace(tzinfo=NY)
    plan.append((name, ny, mismatch, t.astimezone(ATH).replace(tzinfo=None), t.replace(tzinfo=None) + timedelta(hours=7)))
want = {p[3].strftime("%Y.%m.%d") for p in plan} | {p[4].strftime("%Y.%m.%d") for p in plan}
rows = {}
with open(sys.argv[1], newline="") as fh:
    r = csv.reader(fh, delimiter="\t"); next(r)
    for d, tm, o, h, l, c, *_ in r:
        if d in want:
            rows[datetime.strptime(d + " " + tm, "%Y.%m.%d %H:%M:%S")] = (float(o), float(h), float(l), float(c))
print("peristiwa | jam NY | minggu beda-DST | bar Athens | range | bar NY+7 | range | median range jendela | 3 bar range terbesar")
for name, ny, mismatch, ath, ny7 in plan:
    lo, hi = min(ath, ny7) - timedelta(minutes=10), max(ath, ny7) + timedelta(minutes=10)
    win = sorted((k, v) for k, v in rows.items() if lo <= k <= hi)
    med = sorted(v[1] - v[2] for _, v in win)[len(win) // 2]
    top = sorted(win, key=lambda kv: kv[1][1] - kv[1][2], reverse=True)[:3]
    rng = lambda k: round(rows[k][1] - rows[k][2], 2) if k in rows else None
    print(f"{name} | {ny} | {'ya' if mismatch else 'tidak'} | {ath:%H:%M} | {rng(ath)} | {ny7:%H:%M} | {rng(ny7)} | {med:.2f} | "
          + ", ".join(f"{k:%H:%M}={v[1]-v[2]:.2f}" for k, v in top))
