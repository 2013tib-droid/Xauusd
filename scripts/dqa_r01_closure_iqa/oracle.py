"""Model referensi DQA-R-01 yang ditulis ulang dari spesifikasi, bukan dari kode kandidat.

Aturan (handoff CR-IQA-01 + kebijakan DATA_GAP yang sudah ada):
- Bar dievaluasi untuk stop hanya jika valid, tepat waktu, tidak tumpang-tindih kalender, dan
  bersambung dengan bukti stop sebelumnya (stopcov == opens_at), dan opens_at < deadline.
- Bar seperti itu yang menyentuh stop -> STOP di stop model atau open sisi-buruk yang lewat stop,
  diamati saat bar tersedia. Stop menang atas target.
- Bar seperti itu yang tidak menyentuh stop memajukan bukti stop.
- Target/cakupan biasa hanya bila quote pembuka tepat waktu, harga sama, dan covered == opens_at.
- Quote tepat waktu: covered != t -> DATA_GAP di harga quote; stop -> STOP_GAP; target -> TARGET_GAP
  (03B) / TARGET (M1); selain itu M1 memajukan covered dan stopcov ke t.
"""
from datetime import timedelta

KINDS_Q = ("timely", "missing", "late", "mismatch")
KINDS_B = ("ok", "absent", "incomplete", "delayed")
SHAPES = ("quiet", "stop", "target", "both", "through")


def prices(shape, side, plan):
    """OHLC bid untuk sebuah bentuk bar; ask = bid + spread."""
    sl, tp, sp = plan.sl, plan.tp, 0.2
    o, h, l = 2000.0, 2000.5, 1999.5
    if side == 1:
        if shape in ("stop", "both"):
            l = sl - 1
        if shape in ("target", "both"):
            h = tp + 1
        if shape == "through":
            o, l = sl - 2, sl - 3
    else:
        if shape in ("stop", "both"):
            h = sl + 1 - sp
        if shape in ("target", "both"):
            l = tp - 1 - sp
        if shape == "through":
            o, h = sl + 2 - sp, sl + 3 - sp
    return o, h, l, 2000.0


def expected(side, plan, steps, step, t0, recovery_bid, slip, deadline, m1):
    covered = stopcov = t0 + step  # bar entry tenang dan tepat waktu
    for k, (qk, bk, shape, o) in enumerate(steps, 1):
        t = t0 + k * step
        if qk in ("timely", "mismatch"):
            bid = o if qk == "timely" else 2000.1
            r = quote_check(side, plan, covered, t, bid, slip, deadline, m1)
            if r:
                return r
            if m1:
                covered = stopcov = t
        if bk != "ok" or stopcov != t or t >= deadline:
            continue
        _, h, l, _ = prices(shape, side, plan)
        adverse = l if side == 1 else h + 0.2
        favorable = h if side == 1 else l + 0.2
        if side * (adverse - plan.sl) <= 0:
            side_open = o if side == 1 else o + 0.2
            base = side_open if side * (side_open - plan.sl) < 0 else plan.sl
            return ("STOP", base - side * slip, t + step)
        stopcov = t + step
        if qk == "timely" and covered == t:
            if side * (favorable - plan.tp) >= 0:
                return ("TARGET", plan.tp, t + step)
            covered = t + step
    t = t0 + (len(steps) + 1) * step
    return quote_check(side, plan, covered, t, recovery_bid, slip, deadline, m1) or ("OPEN", None, None)


def quote_check(side, plan, covered, t, bid, slip, deadline, m1):
    price = bid if side == 1 else bid + 0.2
    if covered != t:
        return ("DATA_GAP", price - side * slip, t)
    if side * (price - plan.sl) <= 0:
        return ("STOP_GAP", price - side * slip, t)
    if side * (price - plan.tp) >= 0:
        return ("TARGET" if m1 else "TARGET_GAP", plan.tp, t)
    if t >= deadline:
        return ("TIME_STOP", price - side * slip, t)
    return None
