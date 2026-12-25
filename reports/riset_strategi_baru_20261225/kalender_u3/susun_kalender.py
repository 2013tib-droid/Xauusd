"""Unduh sumber resmi U3 dan susun `xauusd/riset_h1/kalender_2010_2026.json`. Tidak membaca data harga.

    python susun_kalender.py ambil <folder>    # unduh semua URL di SUMBER.json, catat waktu dan SHA-256
    python susun_kalender.py periksa <folder>  # cocokkan berkas di folder dengan SUMBER.json
    python susun_kalender.py susun <folder>    # tulis berkas kalender dari berkas yang sudah cocok

Butuh `pdftotext` (poppler-utils) untuk PDF Fed dan NYSE Liffe. Berkas mentah tidak di-commit:
isinya milik sumbernya masing-masing, dan URL serta SHA-256-nya cukup untuk memeriksa ulang.
Entri `manual` (BLS dan ICE) tidak diambil skrip ini, karena kedua situs itu menolak pengunduh otomatis:
simpan halamannya lewat browser ke folder yang sama, lalu perbarui `diunduh_utc`-nya.
Halaman web bisa berubah sesudah diunduh, jadi SHA-256 unduhan ulang tidak selalu sama.
"""

from __future__ import annotations

import collections
import hashlib
import html
import json
import re
import subprocess
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SINI = Path(__file__).resolve().parent
SUMBER = SINI / "SUMBER.json"
KELUARAN = SINI.parents[2] / "xauusd" / "riset_h1" / "kalender_2010_2026.json"
DARI, SAMPAI = date(2010, 1, 1), date(2026, 12, 1)
NY, CHI = "America/New_York", "America/Chicago"
BULAN = {n: i for i, n in enumerate(
    "January February March April May June July August September October November December".split(), 1)}
BLN3 = {n[:3]: i for n, i in BULAN.items()}


# --- unduh -------------------------------------------------------------------------------------

def ambil(folder: Path) -> None:
    daftar = json.loads(SUMBER.read_text(encoding="utf-8"))

    def satu(x: dict) -> dict:
        p = folder / x["berkas"]
        if x.get("manual"):
            if not p.exists():
                raise SystemExit(f"UNDUH LEWAT BROWSER: {x['url']} -> {p}")
            return x | {"byte": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        if x.get("sha256") and p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == x["sha256"]:
            return x  # sudah ada dan cocok
        p.parent.mkdir(parents=True, exist_ok=True)
        for coba in range(4):
            r = subprocess.run(["curl", "-sSL", "--fail", "-m", "60", "-o", str(p), x["url"]],
                               capture_output=True, text=True)
            if r.returncode == 0:
                break
            time.sleep(2 ** coba)
        else:
            raise SystemExit(f"GAGAL {x['url']}: {r.stderr.strip()}")
        isi = p.read_bytes()
        if p.suffix == ".pdf" and not isi.startswith(b"%PDF"):
            raise SystemExit(f"BUKAN PDF: {x['url']}")
        return {"url": x["url"], "berkas": x["berkas"],
                "diunduh_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "byte": len(isi), "sha256": hashlib.sha256(isi).hexdigest()}

    with ThreadPoolExecutor(8) as ex:
        daftar["berkas"] = list(ex.map(satu, daftar["berkas"]))
    tulis(SUMBER, daftar)
    print(f"{len(daftar['berkas'])} berkas diunduh")


def periksa(folder: Path) -> None:
    beda = [x["berkas"] for x in json.loads(SUMBER.read_text(encoding="utf-8"))["berkas"]
            if hashlib.sha256((folder / x["berkas"]).read_bytes()).hexdigest() != x["sha256"]]
    if beda:
        raise SystemExit(f"SHA-256 berbeda: {beda}")


def tulis(path: Path, isi: dict) -> None:
    """Satu entri per baris supaya diff-nya bisa dibaca."""
    baris = []
    for k, v in isi.items():
        if isinstance(v, list) and v and isinstance(v[0], dict):
            dalam = ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in v)
            baris.append(f' {json.dumps(k)}: [\n{dalam}\n ]')
        else:
            baris.append(f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}")
    path.write_text("{\n" + ",\n".join(baris) + "\n}\n", encoding="utf-8", newline="\n")


# --- alat baca ---------------------------------------------------------------------------------

class Bahan:
    def __init__(self, folder: Path):
        self.folder = folder
        self.url = {x["berkas"]: x["url"] for x in json.loads(SUMBER.read_text(encoding="utf-8"))["berkas"]}

    def cocok(self, awalan: str) -> list[str]:
        return sorted(b for b in self.url if b.startswith(awalan))

    def mentah(self, berkas: str) -> str:
        return (self.folder / berkas).read_text(encoding="utf-8", errors="replace")

    def teks(self, berkas: str, pemisah: str = " ") -> str:
        """Isi halaman tanpa tag. PDF lewat pdftotext."""
        if berkas.endswith(".pdf"):
            t = subprocess.run(["pdftotext", str(self.folder / berkas), "-"],
                               capture_output=True, text=True, check=True).stdout
            return re.sub(r"\s+", " ", t)
        t = re.sub(r"(?s)<(script|style).*?</\1>", "", self.mentah(berkas))
        t = html.unescape(re.sub(r"<[^>]+>", "|", t)).replace("\xa0", " ")
        return re.sub(r"[\s|]*\|[\s|]*", pemisah, re.sub(r"\s+", " ", t))


def jam24(teks: str) -> str:
    m = re.fullmatch(r"0?(\d{1,2})(?::(\d\d))?\s*([ap])\.?\s?m\.?", teks.strip(), re.I)
    if not m:
        raise SystemExit(f"jam tidak dikenal: {teks!r}")
    return f"{int(m[1]) % 12 + 12 * (m[3].lower() == 'p'):02d}:{m[2] or '00'}"


class Kumpulan:
    """Acara dan libur, digabung bila satu acara tercatat di dua halaman."""

    def __init__(self):
        self.acara, self.libur = {}, {}

    def tambah(self, jenis, tgl, jam, sumber, zona=NY, **lain):
        if DARI <= tgl < SAMPAI:
            self.acara.setdefault((tgl, jenis, jam), {
                "jenis": jenis, "tanggal": tgl.isoformat(), "jam": jam, "zona": zona, "sumber": sumber, **lain})

    def hari_libur(self, jenis, tgl, sumber):
        if DARI <= tgl < SAMPAI:
            self.libur.setdefault((tgl, jenis), {"tanggal": tgl.isoformat(), "jenis": jenis, "sumber": sumber})


# --- BLS, Census, BEA --------------------------------------------------------------------------

def bls(b: Bahan, k: Kumpulan) -> None:
    jenis = {"Consumer Price Index": "CPI", "Employment Situation": "NFP", "Producer Price Index": "PPI"}
    ada = collections.defaultdict(set)
    for berkas in b.cocok("bls/jadwal_"):
        # Nama rilis harus persis: "Employment Situation of Veterans" (tahunan) bukan NFP.
        for hari, tgl, jam, nama in re.findall(
                r"(\w+day), (\w+ \d+, \d{4}) \| ([\d:]+ [AP]M) \| "
                r"(Consumer Price Index|Employment Situation|Producer Price Index) ?\| for ", b.teks(berkas, " | ")):
            d = datetime.strptime(tgl, "%B %d, %Y").date()
            assert d.strftime("%A") == hari, (berkas, hari, tgl)
            ada[jenis[nama]].add(d)
            k.tambah(jenis[nama], d, jam24(jam), b.url[berkas])
    # Jadwal dicocokkan dengan daftar rilis yang benar-benar terbit.
    for j, kode in (("CPI", "cpi"), ("NFP", "empsit"), ("PPI", "ppi")):
        arsip = {datetime.strptime(x, "%m%d%Y").date()
                 for x in re.findall(kode + r"_(\d{8})\.(?:htm|pdf)", b.mentah(f"bls/arsip_{kode}.htm"))}
        beda = {d for d in arsip ^ ada[j] if DARI <= d < SAMPAI}
        assert not beda, (j, sorted(beda))


def census(b: Bahan, k: Kumpulan) -> None:
    assert "Release Date at 8:30 am" in b.teks("census/release_schedule.htm")
    z = zipfile.ZipFile(b.folder / "census/MARTSreleasedates.xlsx")
    kata = [html.unescape(re.sub("<[^>]+>", "", x))
            for x in re.findall(r"(?s)<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode())]
    tahun_ada = set()
    for baris in re.findall(r"(?s)<row .*?</row>", z.read("xl/worksheets/sheet1.xml").decode()):
        sel = {}
        for atr, isi in re.findall(r"(?s)<c ([^>]*?)(?:/>|>(.*?)</c>)", baris):
            v = re.search(r"<v>(.*?)</v>", isi or "")
            if v:
                sel[re.search(r'r="([A-Z]+)', atr)[1]] = kata[int(v[1])] if 't="s"' in atr else v[1]
        if re.fullmatch(r"20[12]\d", sel.get("A", "")):
            tahun = int(sel["A"])
            tahun_ada.add(tahun)
            for bulan, kolom in enumerate("BCDEFGHIJKLM", 1):
                for hari in re.findall(r"\d+", sel[kolom]):  # "N/A" = tidak ada rilis; "**" = jadwal bergeser
                    k.tambah("RETAIL_SALES", date(tahun, bulan, int(hari)), "08:30",
                             b.url["census/MARTSreleasedates.xlsx"])
    assert tahun_ada >= set(range(2010, 2027))


def bea(b: Bahan, k: Kumpulan) -> None:
    for berkas in b.cocok("bea/"):
        if "data-update" in berkas:
            continue  # pembaruan data 23 Des 2025, bukan rilis Personal Income and Outlays
        m = re.search(r"(?i)embargoed (?:until|for) release(?: at)?:? ?([\d:]+ ?[ap]\.?m)\.?,? ?(?:E[SD]T)?,? ?"
                      r"(\w+day),? ?(\w+)\.? (\d+),? ?(\d{4})", b.teks(berkas))
        d = date(int(m[5]), BLN3[m[3][:3].title()], int(m[4]))
        # Halaman Maret 2018 menulis "Thursday, April 30, 2018"; tanggal itu hari Senin.
        assert d.strftime("%A") == m[2].title() or d == date(2018, 4, 30), (berkas, m[0])
        k.tambah("PCE", d, jam24(m[1]), b.url[berkas])


# --- Federal Reserve ---------------------------------------------------------------------------

def fomc(b: Bahan, k: Kumpulan) -> None:
    for berkas in b.cocok("fomc/fomcminutes"):  # 2010–2015: siaran persnya tidak memuat jam
        tgl = datetime.strptime(berkas[-12:-4], "%Y%m%d").date()
        k.tambah("FOMC", tgl, jam24(re.search(r"released? at ([\d:]+ ?[ap]\.?m)", b.teks(berkas))[1]), b.url[berkas])
    for berkas in b.cocok("fomc/monetary"):
        tgl = datetime.strptime(berkas[-13:-5], "%Y%m%d").date()
        assert "FOMC statement" in re.search(r"(?s)<title>(.*?)</title>", b.mentah(berkas))[1], berkas
        jam = jam24(re.search(r"[Ff]or release at ([\d:]+ ?[ap]\.?m)", b.teks(berkas))[1])
        # Rapat di luar jadwal: tidak ada bukti kapan diumumkan, jadi mengikuti aturan "tidak jelas".
        lain = {} if jam == "14:00" else {"diumumkan": "TIDAK_JELAS"}
        k.tambah("FOMC", tgl, jam, b.url[berkas], **lain)
    # Setiap pernyataan di halaman arsip Fed harus sudah masuk, selain dua yang dikecualikan.
    arsip = {d for berkas in b.cocok("fomc/fomchistorical") + ["fomc/fomccalendars.htm"]
             for d in re.findall(r"(?:monetary|press/monetary/)(\d{8})a?\.htm", b.mentah(berkas))}
    masuk = {t.strftime("%Y%m%d") for t, j, _ in k.acara if j == "FOMC"}
    print("  pernyataan di arsip Fed yang tidak dimasukkan:", sorted(d for d in arsip - masuk if d < "20261201"))


# Dokumen yang bukan acara Ketua Fed.
BUKAN_ACARA = {
    "bernanke20110420a": "pernyataan tertulis untuk berkas sidang, tanpa acara",
    "yellen20131114a": "sidang konfirmasi; saat itu Yellen masih Wakil Ketua",
}


# Sesudah 3 Mar 2017, naskah yang acaranya tidak dicantumkan atas nama Ketua di kalender Fed.
NASKAH_SAJA = ("powell20180213a", "powell20181203a", "powell20210817a", "powell20230928a", "powell20260111a")


# Ada di arsip tahunan Fed (speech/2016-speeches.htm), tetapi tidak ada di daftar JSON-nya. Arsip pidato dan
# kesaksian 2010–2026 sudah dicocokkan dengan JSON; hanya ini yang hilang.
DI_LUAR_DAFTAR = ({"s": "Chair Janet L. Yellen", "d": "12/19/2016", "l": "/newsevents/speech/yellen20161219a.htm"},)


def naskah_ketua(x: dict) -> bool:
    """Naskah milik Ketua Fed. "Chiarman" adalah salah ketik di daftar Fed (kesaksian 21 Jul 2011).

    Jabatan lain yang tidak dikenal pada naskah bernama Ketua menghentikan penyusunan, supaya salah ketik
    berikutnya tidak terlewat diam-diam.
    """
    s = x.get("s", "")
    if re.match(r"(Chair|Chairman|Chiarman)\s+(Pro Tempore\s+)?(Ben|Janet|Jerome|Kevin)\b", s):
        return True
    if re.search(r"Bernanke|Yellen|Powell|Warsh", s) and not re.match(r"(Governor|Vice Chair)\s", s):
        raise SystemExit(f"jabatan tidak dikenal: {s!r} di {x.get('l')}")
    return False


def ketua_dari_naskah(b: Bahan, k: Kumpulan) -> None:
    """Sampai 3 Mar 2017, ditambah NASKAH_SAJA: jam dari sampul naskah PDF.

    Hanya "For release on delivery" (= saat acara dimulai) yang dipakai. "For release at" adalah jam
    naskah terbit, jadi jam mulainya dianggap tidak tercatat. Jam di daftar JSON Fed juga tidak dipakai,
    karena untuk 2010–2012 sering berbeda dari sampulnya.
    """
    for daftar in ("fed/ne-speeches.json", "fed/ne-testimony.json"):
        isi = json.loads((b.folder / daftar).read_text(encoding="utf-8-sig"))
        kode_ada = {x.get("l") for x in isi}
        for x in [*isi, *(x for x in DI_LUAR_DAFTAR if "speeches" in daftar and x["l"] not in kode_ada)]:
            if not naskah_ketua(x):
                continue
            jenis = "PIDATO_KETUA_FED" if "/speech/" in x["l"] else "KESAKSIAN_KETUA_FED"
            kode = x["l"].rsplit("/", 1)[1][:-4]
            tgl = datetime.strptime(x["d"].split()[0], "%m/%d/%Y").date()
            if not (DARI <= tgl <= date(2017, 3, 3) or kode in NASKAH_SAJA) or kode in BUKAN_ACARA:
                continue
            awal = f"fed/{'speech' if '/speech/' in x['l'] else 'testimony'}_{kode}"
            jam, zona, sumber = None, NY, "https://www.federalreserve.gov" + x["l"]
            if awal + ".pdf" in b.url:
                sampul, sumber = b.teks(awal + ".pdf")[:330], b.url[awal + ".pdf"]
                m = re.search(r"Delivery scheduled ([\d:]+ [ap]\.m)\. E[SD]T", sampul)
                if not m and re.match(r"For release o[nf] delivery", sampul):
                    m = re.search(r"([\d:]+ ?[ap]\.m|Noon)\.? (E[SD]T|C[SD]T)", sampul)
                    assert m, (kode, sampul[:120])
                    zona = CHI if m[2].startswith("C") else NY
                if m:
                    jam = "12:00" if m[1] == "Noon" else jam24(m[1])
                bln, hari = re.search(rf"({'|'.join(BULAN)}) (\d+), {tgl.year}", sampul.split("scheduled")[-1]).groups()
                assert (BULAN[bln], int(hari)) == (tgl.month, tgl.day), (kode, tgl, sampul[:120])
            k.tambah(jenis, tgl, jam, sumber, zona, diumumkan="TIDAK_JELAS")


POLA_KETUA = re.compile(r"(?<!Vice )\bChair(?:man)?\s+(?:Pro Tempore\s+)?(?:Janet|Jerome|Kevin)")


def ketua_2017_2026(b: Bahan, k: Kumpulan) -> None:
    def masukkan(tgl, jam, judul, sumber):
        m = re.search(r"Watch Live: (\d+ [ap]\.m)\.", judul)  # 27 Feb 2018: naskah 08.30, sidang 10.00
        jenis = "KESAKSIAN_KETUA_FED" if judul.startswith("Testimony") else "PIDATO_KETUA_FED"
        k.tambah(jenis, tgl, jam24(m[1] if m else jam), sumber, diumumkan="TIDAK_JELAS")

    for x in json.loads((b.folder / "fed/calendar.json").read_text(encoding="utf-8-sig"))["events"]:
        if x.get("month") and x.get("title"):  # `month` kosong = 2023–2024, dibaca dari halaman bulanan
            judul = html.unescape(re.sub("<[^>]+>", " ", f"{x['title']} {x.get('description', '')}")).strip()
            if POLA_KETUA.search(judul):
                for hari in re.findall(r"\d+", x["days"]):
                    masukkan(date(*map(int, x["month"].split("-")), int(hari)), x["time"], judul,
                             b.url["fed/calendar.json"])
    for berkas in b.cocok("fed/kalender_"):
        tahun, bulan = map(int, berkas[13:20].split("-"))
        for jam, judul, hari in re.findall(
                r'(?s)<div class="row">\s*<div class="col-xs-2">\s*<p>(.*?)</p>.*?<div class="col-xs-7">(.*?)</div>'
                r'\s*<div class="col-xs-3">\s*<p>(.*?)</p>', b.mentah(berkas)):
            judul = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", judul))).strip()
            if POLA_KETUA.search(judul):
                masukkan(date(tahun, bulan, int(hari)), jam, judul, b.url[berkas])


def ketua_lengkap(b: Bahan, k: Kumpulan) -> None:
    """Sidang hari kedua ("identical remarks ... on <tanggal>") dan naskah yang tidak ada di kalender Fed."""
    def tanggal_ada():
        return {t for t, j, _ in k.acara if j.endswith("KETUA_FED")}

    for berkas in b.cocok("fed/testimony_"):
        if berkas.endswith(".htm"):
            m = re.search(rf"identical remarks (.{{0,330}}?(?:{'|'.join(BULAN)}) \d+, \d{{4}}"
                          rf"(?:, and to .{{0,200}}?(?:{'|'.join(BULAN)}) \d+, \d{{4}})?)", b.teks(berkas))
            for bln, hari, th in re.findall(rf"({'|'.join(BULAN)}) (\d+), (\d{{4}})", m[1] if m else ""):
                tgl = date(int(th), BULAN[bln], int(hari))
                if tgl not in tanggal_ada():
                    k.tambah("KESAKSIAN_KETUA_FED", tgl, None, b.url[berkas], diumumkan="TIDAK_JELAS")
    for daftar in ("fed/ne-speeches.json", "fed/ne-testimony.json"):
        for x in json.loads((b.folder / daftar).read_text(encoding="utf-8-sig")):
            if naskah_ketua(x):
                tgl = datetime.strptime(x["d"].split()[0], "%m/%d/%Y").date()
                if DARI <= tgl < SAMPAI and tgl not in tanggal_ada():
                    print("  naskah Ketua Fed tanpa acara di tanggal itu:", tgl, x["l"])


# --- libur bank Inggris ------------------------------------------------------------------------

# Tanggal yang ditetapkan lewat proklamasi: nomor pengumuman The Gazette -> tanggal.
PROKLAMASI = {
    "L-59088-838377": ["2010-01-01", "2010-05-03"],
    "L-59248-979134": ["2010-12-28"],
    "L-59496-1170066": ["2011-01-03", "2011-05-02"],
    "L-59637-1268656": ["2011-04-29"],
    "L-59806-1377705": ["2012-01-02", "2012-05-07", "2012-06-04", "2012-06-05"],
    "L-60159-1602198": ["2013-01-01", "2013-05-06"],
    "L-60541-1844773": ["2014-01-01", "2014-05-05"],
    "2169682": ["2015-01-01", "2015-05-04"],
    "2370676": ["2015-12-28", "2016-01-01", "2016-05-02"],
    "2575249": ["2017-01-02", "2017-05-01"],
    "2816392": ["2018-01-01", "2018-05-07"],
    "3067489": ["2019-01-01", "2019-05-06"],
    "3326938": ["2020-01-01", "2020-05-08"],
    "3597361": ["2020-12-28"],
}


def paskah(th: int) -> date:
    """Minggu Paskah Gregorian (algoritma Meeus/Jones/Butcher)."""
    a, b, c = th % 19, th // 100, th % 100
    d, e, g = b // 4, b % 4, (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    bulan, hari = divmod(h + m - 7 * n + 114, 31)
    return date(th, bulan, hari + 1)


def senin_terakhir(th: int, bulan: int) -> date:
    d = date(th, bulan, 31)
    return d - timedelta(days=d.weekday())


def inggris(b: Bahan, k: Kumpulan) -> None:
    acara = json.loads((b.folder / "uk/bank-holidays.json").read_text(encoding="utf-8"))["england-and-wales"]["events"]
    resmi = {date.fromisoformat(x["date"]) for x in acara}
    for d in resmi:
        k.hari_libur("BANK_INGGRIS", d, b.url["uk/bank-holidays.json"])
    awal = min(resmi)
    assert awal == date(2021, 1, 1)
    act, isi = b.url["uk/act_schedule1.htm"], b.teks("uk/act_schedule1.htm")
    for frasa in ("Easter Monday", "The last Monday in May", "The last Monday in August",
                  "26th December, if it be not a Sunday", "27th December in a year in which 25th or 26th December is a Sunday"):
        assert frasa in isi, frasa

    def menurut_act(th):
        hari = [paskah(th) + timedelta(days=1), senin_terakhir(th, 8)]
        if th != 2012:  # 2012: digeser ke 4 Juni oleh proklamasi
            hari.append(senin_terakhir(th, 5))
        natal = date(th, 12, 25).weekday()
        if natal != 5:
            hari.append(date(th, 12, 26))
        if natal in (5, 6):
            hari.append(date(th, 12, 27))
        return hari

    # Rumus Act diuji dulu ke tahun yang daftar resminya ada (2022 digeser proklamasi Jubilee).
    for th in (2021, 2023, 2024, 2025, 2026):
        kurang = {d for d in menurut_act(th) if d.weekday() < 5} - resmi
        assert not kurang, (th, kurang)
    for th in range(DARI.year, awal.year):
        for d in menurut_act(th):
            if d.weekday() < 5:
                k.hari_libur("BANK_INGGRIS", d, act)
    for nomor, daftar in PROKLAMASI.items():
        berkas = f"uk/gazette_{nomor}.htm"
        isi = b.teks(berkas).upper()
        for d in map(date.fromisoformat, daftar):
            nama = f"{d:%A} {d.day}(?:ST|ND|RD|TH) (?:{d:%B})".upper()
            assert re.search(nama, isi.replace(",", "")), (nomor, nama)
            k.hari_libur("BANK_INGGRIS", d, b.url[berkas])


# --- bursa AS ----------------------------------------------------------------------------------

L, T = "BURSA_AS_LIBUR", "BURSA_AS_TUTUP_AWAL"
# berkas -> {tahun: (libur, tutup lebih awal)}. Tiap teks harus ada di berkasnya dan cocok dengan harinya.
BURSA = {
    "us/liffe_31-2009.pdf": {2010: (
        "Fri. January 1|Mon. January 18|Mon. February 15|Fri. April 2|Mon. May 31|Mon. July 5|Mon. September 6|"
        "Thur. Nov 25", "")},
    "us/liffe_07-2010.pdf": {2010: ("Fri. Dec 24", "Fri. Nov 26|Thur. Dec 23")},
    "us/liffe_33-2010.pdf": {2011: (
        "Mon. Jan 17|Mon. Feb 21|Fri. Apr 22|Mon. May 30|Mon. July 4|Mon. Sep 5|Thurs. Nov 24|Mon Dec 26",
        "Fri. Nov 25")},
    "us/liffe_39-2011.pdf": {2012: (
        "Mon Jan 2|Mon Jan 16|Mon Feb 20|Fri Apr 6|Mon. May 28|Weds. July 4|Mon. Sep 3|Thurs Nov 22|Tues Dec 25",
        "Fri Nov 23"), 2013: ("Tues Jan 1", "")},
    # Notice 2013: di hari libur umum bursa berjangkanya buka, lalu indeks saham AS tutup 11.30 New York.
    "us/liffe_01-2013.pdf": {2013: (
        "Fri Mar 29|Wed Dec 25",
        "Mon Jan 21|Mon Feb 18|Mon May 27|Wed July 3|Thurs July 4|Mon Sep 2|Thurs Nov 28|Fri Nov 29|Tues Dec24"),
        2014: ("Wed Jan 1", "")},
    "us/nyse_2014_2015.htm": {2014: (
        "January 20|February 17|April 18|May 26|July 4|September 1|November 27|December 25",
        "Thursday, July 3|Friday, November 28|Wednesday, December 24")},
    "us/nyse_2015_2016.htm": {2015: (
        "January 1|January 19|February 16|April 3|May 25|Observed July 3|September 7|November 26|December 25",
        "Friday, November 27|Thursday, December 24"), 2016: ("January 1|January 18", "")},
    "us/nyse_2016_2017.htm": {2016: (
        "February 15|Friday, March 25|Monday, May 30|Monday, July 4|Monday, September 5|Thursday, November 24|"
        "Monday, December 26", "Friday, November 25")},
    "us/nyse_2017_2019.htm": {
        2017: ("Monday, January 2|Monday, January 16|Monday, February 20|Friday, April 14|Monday, May 29|"
               "Tuesday, July 4|Monday, September 4|Thursday, November 23|Monday, December 25",
               "Monday, July 3|Friday, November 24"),
        2018: ("Monday, January 1|Monday, January 15|Monday, February 19|Friday, March 30|Monday, May 28|"
               "Wednesday, July 4|Monday, September 3|Thursday, November 22|Tuesday, December 25",
               "Tuesday, July 3|Friday, November 23|Monday, December 24")},
    "us/nyse_2019_2021.htm": {
        2019: ("Tuesday, January 1|Monday, January 21|Monday, February 18|Friday, April 19|Monday, May 27|"
               "Thursday, July 4|Monday, September 2|Thursday, November 28|Wednesday, December 25",
               "Wednesday, July 3|Friday, November 29|Tuesday, December 24"),
        2020: ("Wednesday, January 1|Monday, January 20|Monday, February 17|Friday, April 10|Monday, May 25|"
               "Friday, July 3|Monday, September 7|Thursday, November 26|Friday, December 25",
               "Friday, November 27|Thursday, December 24"),
        2021: ("Friday, January 1|Monday, January 18|Monday, February 15|Friday, April 2|Monday, May 31|"
               "Monday, July 5|Monday, September 6|Thursday, November 25|Friday, December 24", "Friday, November 26")},
    "us/nyse_2022_2024.htm": {
        2022: ("Monday, January 17|Monday, February 21|Friday, April 15|Monday, May 30|Monday, June 20|"
               "Monday, July 4|Monday, September 5|Thursday, November 24|Monday, December 26", "Friday, November 25"),
        2023: ("Monday, January 2|Monday, January 16|Monday, February 20|Friday, April 7|Monday, May 29|"
               "Monday, June 19|Tuesday, July 4|Monday, September 4|Thursday, November 23|Monday, December 25",
               "Monday, July 3|Friday, November 24")},
    "us/nyse_2024_2026.htm": {
        2024: ("Monday, January 1|Monday, January 15|Monday, February 19|Friday, March 29|Monday, May 27|"
               "Wednesday, June 19|Thursday, July 4|Monday, September 2|Thursday, November 28|Wednesday, December 25",
               "Wednesday, July 3|Friday, November 29|Tuesday, December 24"),
        2025: ("Wednesday, January 1|Monday, January 20|Monday, February 17|Friday, April 18|Monday, May 26|"
               "Thursday, June 19|Friday, July 4|Monday, September 1|Thursday, November 27|Thursday, December 25",
               "Thursday, July 3|Friday, November 28|Wednesday, December 24")},
    # Hari berkabung, diumumkan 30 Des 2024. Tanggalnya ada di judul rilis.
    "us/daftar_rilis_ice_2024.json": {2025: ("Will Close Markets on January 9", "")},
    "us/nyse_2026_2028.htm": {2026: (
        "Thursday, January 1|Monday, January 19|Monday, February 16|Friday, April 3|Monday, May 25|"
        "Friday, June 19|Friday, July 3|Monday, September 7|Thursday, November 26", "Friday, November 27")},
}


# Benar-benar terjadi, tetapi tidak ada di berkas U3: tanggalnya dari pengetahuan umum penyusun.
# Dimasukkan atas keputusan owner 26 Des 2026, sebelum data harga dibuka.
BUKAN_BERKAS_RESMI = {
    "2012-07-03": (T, "tutup lebih awal sebelum 4 Juli"),
    "2012-10-29": (L, "badai Sandy"),
    "2012-10-30": (L, "badai Sandy"),
    "2018-12-05": (L, "hari berkabung"),
}


def bursa_as_bukan_berkas_resmi(b: Bahan | None, k: Kumpulan) -> None:
    for tgl, (jenis, sebab) in BUKAN_BERKAS_RESMI.items():
        k.hari_libur(jenis, date.fromisoformat(tgl), f"bukan dari berkas resmi: {sebab}; keputusan owner 26 Des 2026")


def bursa_as(b: Bahan, k: Kumpulan) -> None:
    for berkas, per_tahun in BURSA.items():
        # Rilis ICE lama menaruh isinya di atribut <meta>, jadi atributnya ikut dibaca.
        isi = b.mentah(berkas) if berkas.endswith(".json") else b.teks(berkas)
        if berkas.endswith(".htm"):
            isi += re.sub(r"\s+", " ", html.unescape(b.mentah(berkas))).replace("\xa0", " ")
        for th, dua in per_tahun.items():
            for jenis, daftar in zip((L, T), dua):
                for frasa in filter(None, daftar.split("|")):
                    assert re.search(re.escape(frasa) + r"(?!\d)", isi), (berkas, frasa)
                    bln, hari = re.search(r"([A-Z][a-z]+) ?(\d+)$", frasa).groups()
                    d = date(th, BLN3[bln[:3]], int(hari))
                    m = re.match(r"(Mon|Tue|Wed|Thu|Fri)\w*[., ]", frasa)
                    assert d.weekday() < 5 and (not m or f"{d:%a}" == m[1]), (berkas, frasa, d)
                    k.hari_libur(jenis, d, b.url[berkas])


def susun(folder: Path) -> None:
    periksa(folder)
    b, k = Bahan(folder), Kumpulan()
    for f in (bls, census, bea, fomc, ketua_dari_naskah, ketua_2017_2026, ketua_lengkap, inggris, bursa_as,
              bursa_as_bukan_berkas_resmi):
        print(f.__name__)
        f(b, k)
    urut = lambda x: (x["tanggal"], x["jenis"], x.get("jam") or "")
    tulis(KELUARAN, {
        "schema": "xauusd-kalender-h1/1",
        "cakupan": {"dari": DARI.isoformat(), "sampai": SAMPAI.isoformat()},
        "libur": sorted(k.libur.values(), key=urut), "acara": sorted(k.acara.values(), key=urut)})
    n = collections.Counter((x["jenis"], x["tanggal"][:4]) for x in [*k.libur.values(), *k.acara.values()])
    tahun = [str(t) for t in range(2010, 2027)]
    print("jenis".ljust(22), *(t[2:].rjust(3) for t in tahun))
    for j in sorted({j for j, _ in n}):
        print(j.ljust(22), *(str(n[j, t]).rjust(3) for t in tahun))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("ambil", "periksa", "susun"):
        raise SystemExit(__doc__)
    {"ambil": ambil, "periksa": periksa, "susun": susun}[sys.argv[1]](Path(sys.argv[2]))
