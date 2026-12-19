"""Rebuild the offline Dev evidence tables. No runtime calendar installation."""
import csv
import io
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from xauusd.kualifikasi.kalender import KELUARGA, cakupan, lokal_ke_utc, normalisasi

ROOT = Path(__file__).resolve().parents[1] / "reports/b3_dev"
ZONE = "America/New_York"
MONTHS = [f"{y}-{m:02}" for y in range(2020, 2023) for m in range(1, 13)]
HOST = dict.fromkeys(("CPI", "NFP", "PPI"), "www.bls.gov")
HOST.update(PCE="www.bea.gov", RETAIL_SALES="www2.census.gov",
            FOMC="www.federalreserve.gov", FED_CHAIR="www.federalreserve.gov")


def read(name):
    with (ROOT / name).open(encoding="utf8", newline="") as source:
        return list(csv.DictReader(source))


def table(header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return buf.getvalue()


def stamp(local, quote):
    utc = lokal_ke_utc(local, ZONE)
    if utc.strftime("%Y-%m") not in MONTHS:
        raise ValueError("outside Dev")
    offset = re.search(r"\bE[DS]T\b", quote.upper())
    if offset and offset[0] != utc.astimezone(ZoneInfo(ZONE)).tzname():
        raise ValueError(f"zone conflict {local} {quote}")
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def printed(quote):
    date = re.search(r"([A-Za-z]+ \d{1,2},? 202[012])", quote)
    time = re.search(r"(\d{1,2})(?:[:.](\d\d))?\s*([ap])\.?m", quote, re.I)
    if not date or not time:
        raise ValueError(quote)
    day = datetime.strptime(date[1].replace(",", ""), "%B %d %Y")
    hour = int(time[1]) % 12 + 12 * (time[3].lower() == "p")
    return day.replace(hour=hour, minute=int(time[2] or 0)).isoformat(timespec="minutes")


def announced(quote):
    date = re.search(r"(\w+ \d+,? *202[012]),? at (\d+:\d+)", quote, re.I)
    if not date or not re.search(r"a\.?m\.?", quote, re.I):
        raise ValueError(quote)
    value = datetime.strptime(date[1].replace(",", " ") + " " + date[2], "%B %d %Y %H:%M")
    return value.isoformat(timespec="minutes")


def evidence(row):
    if not row["sumber_url"].startswith("https://" + HOST[row["keluarga"]] + "/"):
        raise ValueError("wrong authority")
    if not re.fullmatch("[0-9a-f]{64}", row["sumber_sha256"]):
        raise ValueError("invalid hash")
    datetime.strptime(row["diambil_utc"], "%Y-%m-%dT%H:%M:%SZ")
    return {k: row[k] for k in ("sumber_url", "sumber_sha256", "diambil_utc")}


def build(rows, census):
    seen, urls, prior, schedule = set(), set(), {}, {}
    records, matrix, index = [], [], []
    counts, paired = Counter(), Counter()
    for r in census:
        key = r["keluarga"], r["bulan"]
        evidence(r)
        if key in schedule or key[0] not in ("CPI", "NFP", "PPI") or key[1] != r["lokal"][:7]:
            raise ValueError("invalid census")
        schedule[key] = r["lokal"]
    for r in sorted(rows, key=lambda x: (x["lokal"], x["keluarga"])):
        f, local = r["keluarga"], r["lokal"]
        key = f, local[:7]
        uid = f + "-" + local
        if uid in seen or r["sumber_url"] in urls:
            raise ValueError("duplicate event")
        seen.add(uid)
        urls.add(r["sumber_url"])
        counts[key] += 1
        if printed(r["bukti"]) != local:
            raise ValueError("release header mismatch")
        release = stamp(local, r["bukti"])
        source = evidence(r)
        if key in schedule and schedule[key] != local:
            raise ValueError("census mismatch")
        known = ref = planned = ""
        state = "UNKNOWN"
        if f in prior:
            prev = prior.pop(f)
            announced_local = announced(prev["berikut"])
            planned = stamp(announced_local, prev["berikut"])
            ref = f + "-" + prev["lokal"]
            if announced_local == local:
                state = "MATCH"
                known = stamp(prev["lokal"], prev["bukti"])
                paired[key] += 1
                common = dict(event_id=uid, keluarga=f, terjadwal_lokal=local,
                              zona_lokal=ZONE, terjadwal_utc=planned)
                records.extend([
                    dict(**common, **evidence(prev), status="TERJADWAL", versi=1, known_at_utc=known),
                    dict(**common, **source, status="RILIS", versi=2,
                         known_at_utc=release, rilis_aktual_utc=release)])
            else:
                state = "CHANGE_REVIEW"
        if r["berikut"]:
            prior[f] = r
        if r["catatan"].startswith("unscheduled"):
            state, known = "UNSCHEDULED", release
        elif "notation vote" in r["catatan"]:
            state = "NOTATION_REVIEW"
        index.append([uid, release, planned, known, ref, state])

    result = normalisasi(records)
    if result.karantina:
        raise ValueError(result.karantina)
    refs = [dict(keluarga=r["keluarga"], bulan=r["bulan"], jumlah_diharapkan=1,
                 sumber_sensus=r["sumber_url"]) for r in census
            if counts[r["keluarga"], r["bulan"]] == 1 and paired[r["keluarga"], r["bulan"]] == 1]
    for (f, m), status in cakupan(result.event, refs, bulan=MONTHS).items():
        matrix.append([f, m, counts[f, m], paired[f, m], status])
    return {
        "index.csv": table("event_id rilis_utc terjadwal_utc known_at_utc referensi_jadwal status", index),
        "matrix.csv": table("keluarga bulan referensi pasangan status", matrix),
    }, records


def pending(matrix, census):
    """Group existing UNKNOWN cells by missing evidence without altering coverage."""
    surveyed = {(r["keluarga"], r["bulan"]) for r in census}
    groups = {}
    for row in csv.DictReader(io.StringIO(matrix)):
        if row["status"] != "UNKNOWN":
            continue
        family, month = row["keluarga"], row["bulan"]
        n, pairs = int(row["referensi"]), int(row["pasangan"])
        missing = []
        if (family, month) not in surveyed:
            missing.append("sensus")
        if not n:
            missing.append("referensi")
        elif pairs != n:
            missing.append("jadwal")
        key = (family, "+".join(missing) or "review")
        groups.setdefault(key, []).append(month)
    return groups


if __name__ == "__main__":
    census = read("census.csv")
    files, _ = build(read("releases.csv"), census)
    for (family, reason), months in sorted(pending(files["matrix.csv"], census).items()):
        print(f"UNKNOWN {family} {reason} ({len(months)}): {', '.join(months)}")
    for filename, content in files.items():
        (ROOT / filename).write_text(content, encoding="utf8", newline="")
