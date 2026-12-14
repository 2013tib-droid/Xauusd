"""Normalisasi dan kualifikasi kalender berita historis (B3), fail-closed.

Keluarga event dan jendela blackout dibekukan dari docs/TRADING_PLAN.md §7.
Status blackout hanya tiga: BLACKOUT, CLEAR, UNKNOWN. CLEAR hanya keluar bila
SEMUA keluarga wajib punya sensus lengkap untuk bulan itu (dan bulan tetangga
yang jendelanya bisa menjangkau). Tidak ada jalur yang mengubah UNKNOWN jadi CLEAR.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import re
from zoneinfo import ZoneInfo

UTC = timezone.utc
# keluarga -> (menit sebelum, menit sesudah, tindakan)
KELUARGA = {
    "FOMC": (30, 60, "BLACKOUT"),          # keputusan + SEP
    "CPI": (15, 15, "BLACKOUT"),
    "NFP": (15, 15, "BLACKOUT"),           # Employment Situation
    "FED_CHAIR": (15, 15, "BLACKOUT"),     # pidato/testimoni Ketua Fed
    "PPI": (15, 15, "BLACKOUT"),
    "RETAIL_SALES": (15, 15, "BLACKOUT"),
    "PCE": (15, 15, "BLACKOUT"),
    "JOBLESS_CLAIMS": (15, 15, "KETATKAN_SL"),  # §7: boleh trading, ketatkan SL
}
STATUS_EVENT = {"TERJADWAL", "RILIS", "DIBATALKAN", "DIJADWALKAN_ULANG"}
FIELD_WAJIB = ("event_id", "keluarga", "terjadwal_lokal", "zona_lokal", "known_at_utc",
               "sumber_url", "sumber_sha256", "diambil_utc", "status")
_LOKAL = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")


def _utc(s):
    if not isinstance(s, str) or not s.endswith("Z"):
        raise ValueError(f"stempel UTC wajib berakhiran Z: {s!r}")
    return datetime.fromisoformat(s[:-1] + "+00:00")


def lokal_ke_utc(teks, zona):
    """'2022-12-13T08:30' + 'America/New_York' -> UTC. Jam DST ambigu/tak ada ditolak."""
    if not _LOKAL.fullmatch(teks or ""):
        raise ValueError(f"jam lokal tidak kanonik (tanpa offset): {teks!r}")
    if not zona:
        raise ValueError("zona lokal wajib — timestamp tanpa label tidak ditebak")
    tz = ZoneInfo(zona)
    naive = datetime.fromisoformat(teks)
    a, b = naive.replace(tzinfo=tz, fold=0), naive.replace(tzinfo=tz, fold=1)
    if a.utcoffset() != b.utcoffset():
        raise ValueError(f"jam lokal ambigu/tidak ada karena DST: {teks} {zona}")
    return a.astimezone(UTC)


@dataclass(frozen=True)
class Event:
    event_id: str
    keluarga: str
    terjadwal_utc: datetime
    known_at_utc: datetime
    status: str
    rilis_aktual_utc: datetime | None
    versi: int
    sumber_url: str


@dataclass
class HasilNormalisasi:
    event: list = field(default_factory=list)
    karantina: list = field(default_factory=list)   # (record, alasan)


def normalisasi(records):
    h = HasilNormalisasi()
    lihat = {}
    for r in records:
        try:
            hilang = [k for k in FIELD_WAJIB if r.get(k) in (None, "")]
            if hilang:
                raise ValueError("field hilang: " + ", ".join(hilang))
            if r["keluarga"] not in KELUARGA:
                raise ValueError(f"keluarga tidak dibekukan §7: {r['keluarga']}")
            if r["status"] not in STATUS_EVENT:
                raise ValueError(f"status tidak dikenal: {r['status']}")
            utc = lokal_ke_utc(r["terjadwal_lokal"], r["zona_lokal"])
            if r.get("terjadwal_utc") and _utc(r["terjadwal_utc"]) != utc:
                raise ValueError("terjadwal_utc bertentangan dengan jam lokal + zona")
            aktual = _utc(r["rilis_aktual_utc"]) if r.get("rilis_aktual_utc") else None
            if r["status"] == "RILIS" and aktual is None:
                raise ValueError("status RILIS tanpa rilis_aktual_utc")
            known = _utc(r["known_at_utc"])
            _utc(r["diambil_utc"])
            if not re.fullmatch("[0-9a-fA-F]{64}", r["sumber_sha256"]):
                raise ValueError("sumber_sha256 bukan SHA-256")
            versi = int(r.get("versi", 1))
            kunci = (r["event_id"], versi)
            if kunci in lihat:
                raise ValueError("event_id+versi ganda")
            lihat[kunci] = True
            h.event.append(Event(r["event_id"], r["keluarga"], utc, known, r["status"],
                                 aktual, versi, r["sumber_url"]))
        except (ValueError, KeyError, TypeError) as exc:
            h.karantina.append((r, str(exc)))
    return h


def _bulan(ts):
    return f"{ts.year:04d}-{ts.month:02d}"


def bulan_rentang(mulai, akhir_eksklusif):
    y, m = mulai.year, mulai.month
    keluar = []
    while (y, m) < (akhir_eksklusif.year, akhir_eksklusif.month) or (
            (y, m) == (akhir_eksklusif.year, akhir_eksklusif.month) and akhir_eksklusif.day > 1):
        keluar.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return keluar


def cakupan(events, sensus, keluarga=tuple(KELUARGA), bulan=()):
    """Matriks keluarga x bulan: LENGKAP hanya bila sensus otoritas ada DAN jumlah cocok.

    sensus: list dict {keluarga, bulan, jumlah_diharapkan, sumber_sensus}.
    """
    events = list(events)
    harap = {}
    for s in sensus:
        key = s["keluarga"], s["bulan"]
        n = s.get("jumlah_diharapkan")
        ref = s.get("sumber_sensus")
        if (key in harap or not isinstance(ref, str) or not ref.strip()
                or type(n) is not int or n < 0):
            harap[key] = None
        else:
            harap[key] = n
    nyata = {}
    terbaru = {}
    for e in events:
        if e.event_id not in terbaru or e.versi > terbaru[e.event_id].versi:
            terbaru[e.event_id] = e
    # Bukti rilis akhir tidak membuktikan jadwal sebelum awal jendela.
    tepat = {(e.event_id, e.keluarga, e.terjadwal_utc) for e in events
             if e.status != "DIBATALKAN" and e.known_at_utc <=
             e.terjadwal_utc - timedelta(minutes=KELUARGA[e.keluarga][0])}
    belum = set()
    for e in terbaru.values():
        if e.status == "DIBATALKAN":
            continue
        k = (e.keluarga, _bulan(e.terjadwal_utc))
        if (e.status != "RILIS" or e.rilis_aktual_utc is None
                or (e.event_id, e.keluarga, e.terjadwal_utc) not in tepat):
            belum.add(k)
        nyata[k] = nyata.get(k, 0) + 1
    matriks = {}
    for kel in keluarga:
        for b in bulan:
            if not events or harap.get((kel, b)) is None:
                matriks[(kel, b)] = "UNKNOWN"
            elif (kel, b) in belum:
                matriks[(kel, b)] = "BELUM_TERVERIFIKASI"
            elif harap[(kel, b)] == nyata.get((kel, b), 0):
                matriks[(kel, b)] = "LENGKAP"
            else:
                matriks[(kel, b)] = "TIDAK_COCOK"
    return matriks


def status_blackout(t, events, matriks):
    """Status pada waktu keputusan t (UTC), hanya memakai versi jadwal yang known_at <= t.

    Jendela = [terjadwal - pra, max(terjadwal, rilis_aktual) + pasca]. Rilis yang
    terlambat memperpanjang blackout: pada t di antara jadwal dan rilis aktual, rilis
    masih tertunda dan posisi tetap flat — ini tidak memberi keuntungan lookahead.
    """
    events = list(events)
    if not events or t.utcoffset() is None:
        return "UNKNOWN", "event kosong atau waktu tanpa zona"
    t = t.astimezone(UTC)
    bulan_cek = {_bulan(t), _bulan(t - timedelta(hours=2)), _bulan(t + timedelta(hours=2))}
    for kel in KELUARGA:
        for b in sorted(bulan_cek):
            if matriks.get((kel, b)) != "LENGKAP":
                return "UNKNOWN", f"cakupan {kel} {b} = {matriks.get((kel, b), 'UNKNOWN')}"
    diketahui = {}
    for e in events:
        if e.known_at_utc <= t and (e.event_id not in diketahui or e.versi > diketahui[e.event_id].versi):
            diketahui[e.event_id] = e
    for e in events:
        awal = e.terjadwal_utc - timedelta(minutes=KELUARGA[e.keluarga][0])
        if e.event_id not in diketahui and awal <= t < e.known_at_utc:
            return "UNKNOWN", "jadwal belum terbukti pada waktu keputusan"
    hasil, alasan = "CLEAR", ""
    for e in diketahui.values():
        if e.status == "DIBATALKAN":
            continue
        pra, pasca, aksi = KELUARGA[e.keluarga]
        if e.rilis_aktual_utc is None and e.terjadwal_utc <= t:
            return "UNKNOWN", f"{e.event_id}: rilis tidak terverifikasi"
        akhir = max(e.terjadwal_utc, e.rilis_aktual_utc or e.terjadwal_utc)
        if e.terjadwal_utc - timedelta(minutes=pra) <= t <= akhir + timedelta(minutes=pasca):
            if aksi == "BLACKOUT":
                return "BLACKOUT", e.event_id
            hasil, alasan = "KETATKAN_SL", e.event_id
    return hasil, alasan


def kualifikasi(matriks, karantina):
    bulan = bulan_rentang(datetime(2020, 1, 1, tzinfo=UTC), datetime(2026, 12, 1, tzinfo=UTC))
    wajib = {(k, b) for k in KELUARGA for b in bulan}
    if (karantina == [] and set(matriks) == wajib
            and all(v == "LENGKAP" for v in matriks.values())):
        return "QUALIFIED_PENDING_IQA"
    return "NOT_QUALIFIED"
