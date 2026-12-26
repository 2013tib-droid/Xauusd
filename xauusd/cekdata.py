"""Cek kualitas export M15 dari MT5 sebelum dipakai backtest.

Contoh:
    python -m xauusd.cekdata --data data/XAUUSD_M15.csv
    python -m xauusd.cekdata --data data/XAUUSD_M15.csv --source-tz Europe/Athens
    python -m xauusd.cekdata --data data/XAUUSD_M15.csv --source-tz NY+7

"NY+7" adalah zona semu untuk server konvensi NY close (jam New York + 7, DST tanggal AS).

Tanpa --source-tz, beberapa zona yang umum dibandingkan dan yang paling cocok
dipilih. Cara memeriksa zona waktu: pasar emas (CME, dan broker yang mengikuti
likuiditasnya) berhenti setiap hari 17:00–18:00 jam New York, tutup Jumat 17:00,
dan buka Minggu 18:00 jam New York — sepanjang tahun, ikut DST Amerika. Kalau
--source-tz benar, celah-celah itu jatuh di jam New York yang sama di musim
panas maupun musim dingin. Kalau salah, celahnya bergeser. Cek kedua: jam
paling ramai harus jatuh di 08:00–10:59 New York (rilis data AS 08:30, pembukaan
saham 09:30, rilis 10:00).

Jadwal lama: sebelum Senin 21 Sep 2015 jeda COMEX diduga mulai 17:15 New York, bukan
17:00. Dasarnya ringkasan mesin pencari atas pengumuman CME 24 Agu, 7 Sep dan 14 Sep
2015, dan bukan kutipan resmi: halaman CME menolak akses otomatis (503), teks aslinya
belum dibaca siapa pun di proyek ini, dan jam New York di sini hasil konversi dari jam
Chicago (16:15 menjadi 16:00). Owner memutuskan memakainya pada 26 Des 2026. Jadwal
Dukascopy sendiri belum diketahui. Karena itu, untuk jeda sebelum tanggal tersebut
17:00 dan 17:15 tepat sama-sama diterima; sejak tanggal itu hanya 17:00. Jam lain tetap
dihitung bergeser. Keluaran menyebut berapa jeda yang mulai 17:00 dan berapa yang 17:15.
Akibatnya, di data yang seluruhnya sebelum tanggal itu, salah zona sebesar 15 menit
tepat tidak terlihat dari celah. Semua zona kandidat berjarak jam penuh.

Alamat: https://www.cmegroup.com/tools-information/lookups/advisories/electronic-trading/20150914.html
(juga 20150907.html dan 20150824.html).

Dengan --source-tz pun zona itu tetap dibandingkan dengan kandidat lain (C6,
temuan review Q1): kalau ada kandidat yang lebih cocok, hasilnya STOP, dan
kandidat yang tidak bisa dibedakan dilaporkan sebagai ambigu.

Urutan bukti (C7, temuan Q9-F1): offset celah, lalu jumlah minggu meleset, baru
cek jam puncak. Cek jam puncak tetap gerbang: zona yang puncaknya gagal tidak
pernah dipilih otomatis dan selalu STOP.

Exit code 0 berarti data boleh dipakai (baca catatannya). Exit code 1 berarti
berhenti dulu: hasil backtest di atas data ini tidak akan berarti apa-apa.

Skrip ini hanya membaca berkas; tidak ada yang diubah atau dikirim.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .data import _sniff_encoding, load_csv, utc_to_server
from .konsol import amankan

NY = "America/New_York"
KANDIDAT = ("NY+7", "Europe/Athens", "Etc/GMT-2", "Etc/GMT-3", "UTC")
JEDA_NY = 17 * 60  # menit sejak tengah malam New York
# Jadwal lama, hanya untuk jeda sebelum tanggal ini (tanggal New York). Sumbernya belum
# dibaca langsung; lihat docstring modul sebelum mengubahnya.
JEDA_NY_LAMA = 17 * 60 + 15
JEDA_BERUBAH = pd.Timestamp("2015-09-21", tz=NY)
BUKA_MINGGU_NY = 18 * 60
JEDA_MAKS = pd.Timedelta(hours=2)
# Jam New York (awal, akhir) tempat range rata-rata per jam harus memuncak: rilis
# data AS 08:30, pembukaan saham 09:30, rilis 10:00. Pola ini bertahan lintas tahun,
# beda dengan "Asia paling sepi" yang tidak berlaku lagi sejak 2025.
PUNCAK_NY = (8, 11)

OK, INFO, CATATAN, STOP = "OK", "INFO", "CATATAN", "STOP"


@dataclass
class Temuan:
    level: str
    judul: str
    detail: list[str] = field(default_factory=list)


@dataclass
class CekZona:
    tz: str
    offset_panas: float | None  # jam, terhadap jadwal New York yang diharapkan
    offset_dingin: float | None
    minggu_meleset: list[str]
    sumber: str
    jam_puncak_ny: int | None  # jam New York dengan range rata-rata terbesar

    @property
    def puncak_sesuai(self) -> bool:
        return self.jam_puncak_ny is not None and PUNCAK_NY[0] <= self.jam_puncak_ny < PUNCAK_NY[1]


# ---------------------------------------------------------------- celah waktu


def _menit_ny(ts: pd.DatetimeIndex) -> np.ndarray:
    ny = ts.tz_convert(NY)
    return (ny.hour * 60 + ny.minute).to_numpy()


def _musim_panas_ny(ts: pd.DatetimeIndex) -> np.ndarray:
    offsets = ts.tz_convert(NY).map(lambda t: t.utcoffset().total_seconds() / 3600)
    return np.asarray(offsets) == -4


def _sebelum_jeda_berubah(ts: pd.DatetimeIndex) -> np.ndarray:
    return np.asarray(ts < JEDA_BERUBAH)


def _harapan_jeda(mulai: pd.DatetimeIndex) -> np.ndarray:
    """Jam mulai yang diharapkan untuk tiap jeda, dalam menit New York.

    17:15 hanya diharapkan dari jeda yang tepat mulai 17:15 sebelum JEDA_BERUBAH. Semua
    jeda lain diukur terhadap 17:00, tanpa toleransi atau pembulatan.
    """
    lama = _sebelum_jeda_berubah(mulai) & (_menit_ny(mulai) == JEDA_NY_LAMA)
    return np.where(lama, JEDA_NY_LAMA, JEDA_NY)


def _selisih_jam(menit: np.ndarray, harapan: int | np.ndarray) -> np.ndarray:
    d = (menit - harapan + 720) % 1440 - 720  # bungkus ke −12..+12 jam
    return d / 60


def celah(df: pd.DataFrame, tf: pd.Timedelta) -> pd.DataFrame:
    """Semua celah antar-bar, dengan jenisnya.

    jenis: "akhir_pekan" (Jumat → Minggu/Senin), "jeda" (celah ≤ 2 jam terpanjang
    dalam satu hari dagang), "lubang" (celah ≤ 2 jam lainnya), "panjang"
    (> 2 jam di luar akhir pekan: libur atau data hilang).
    """
    idx = df.index
    diff = idx[1:] - idx[:-1]
    pos = np.flatnonzero(diff > tf)
    mulai = idx[pos] + tf
    akhir = idx[pos + 1]
    g = pd.DataFrame({"mulai": mulai, "akhir": akhir, "durasi": akhir - mulai})
    if g.empty:
        g["jenis"] = pd.Series(dtype=object)
        return g

    mulai_ny = pd.DatetimeIndex(g.mulai).tz_convert(NY)
    akhir_ny = pd.DatetimeIndex(g.akhir).tz_convert(NY)
    akhir_pekan = (
        (g.durasi >= pd.Timedelta(hours=24))
        & np.isin(mulai_ny.day_of_week, [4, 5])
        & np.isin(akhir_ny.day_of_week, [6, 0])
        & (g.durasi <= pd.Timedelta(days=4))
    )
    pendek = g.durasi <= JEDA_MAKS
    jenis = np.where(akhir_pekan, "akhir_pekan", np.where(pendek, "lubang", "panjang"))
    g["jenis"] = jenis

    # Satu jeda per hari dagang: celah pendek terpanjang (hari dagang dimulai
    # ±18:00 New York, jadi geser 6 jam supaya jedanya masuk hari yang sama).
    hari = (mulai_ny + pd.Timedelta(hours=6)).strftime("%Y-%m-%d")
    g["hari"] = np.asarray(hari)
    kandidat = g[g.jenis == "lubang"]
    if not kandidat.empty:
        terpanjang = kandidat.sort_values("durasi", ascending=False).groupby("hari").head(1)
        g.loc[terpanjang.index, "jenis"] = "jeda"
    return g


def cek_zona(df: pd.DataFrame, tz: str, tf: pd.Timedelta) -> CekZona:
    g = celah(df, tf)
    jeda = g[g.jenis == "jeda"]
    buka = g[g.jenis == "akhir_pekan"]

    # Jeda harian hanya bisa dipercaya kalau muncul di sebagian besar hari.
    n_hari = max(1, len(np.unique((df.index.tz_convert(NY) + pd.Timedelta(hours=6)).date)))
    if len(jeda) >= 0.5 * n_hari:
        waktu = pd.DatetimeIndex(jeda.mulai)
        harapan, sumber = _harapan_jeda(waktu), "jeda harian 17:00 New York"
        if _sebelum_jeda_berubah(waktu).any():
            sumber += f" (sebelum {JEDA_BERUBAH:%Y-%m-%d} juga 17:15)"
    elif len(buka):
        waktu = pd.DatetimeIndex(buka.akhir)
        harapan, sumber = BUKA_MINGGU_NY, "pembukaan Minggu 18:00 New York"
    else:
        return CekZona(tz, None, None, [], "tidak ada celah untuk dicek", _jam_puncak_ny(df))

    selisih = _selisih_jam(_menit_ny(waktu), harapan)
    panas = _musim_panas_ny(waktu)

    def modus(x):
        return float(pd.Series(x).mode().iloc[0]) if len(x) else None

    off_panas, off_dingin = modus(selisih[panas]), modus(selisih[~panas])
    acuan = off_panas if off_panas is not None else off_dingin
    meleset = waktu[selisih != acuan]
    minggu = sorted({f"{t.isocalendar().year}-W{t.isocalendar().week:02d}" for t in meleset})

    return CekZona(tz, off_panas, off_dingin, minggu, sumber, _jam_puncak_ny(df))


def _jam_puncak_ny(df: pd.DataFrame) -> int | None:
    """Jam New York (Senin–Jumat) dengan range bar rata-rata terbesar."""
    ny = df.index.tz_convert(NY)
    kerja = np.asarray(ny.day_of_week < 5)
    if not kerja.any():
        return None
    rng = (df.high - df.low)[kerja].groupby(np.asarray(ny.hour)[kerja]).mean()
    return int(rng.idxmax())


def _offset_benar(c: CekZona) -> bool:
    return c.offset_panas in (0, None) and c.offset_dingin in (0, None)


def _kunci(c: CekZona) -> tuple:
    """Urutan kecocokan zona untuk satu berkas: makin kecil makin cocok.

    Dipakai untuk memilih zona dan untuk membandingkan zona yang diberikan dengan
    --source-tz. Jumlah minggu (bukan per tahun) supaya dua zona di berkas yang sama
    bisa dibandingkan persis: rentang tahun sedikit berbeda antarzona.

    C7 (temuan Q9-F1): bukti celah diurutkan SEBELUM cek jam puncak. Minggu meleset
    adalah satu-satunya pembeda zona yang aturan DST-nya berbeda (Athens vs NY+7);
    cek jam puncak kasar (jendela 3 jam, tidak membedakan ±1 j, Q1-F4), jadi ia
    tidak boleh mengalahkan bukti celah. Cek jam puncak tetap gerbang: zona yang
    puncaknya gagal tidak pernah dipilih dan tetap STOP (lihat ``_cocok``).
    """
    return (not _offset_benar(c), len(c.minggu_meleset), not c.puncak_sesuai)


def _cocok(c: CekZona) -> bool:
    """Syarat eksplisit agar zona boleh dipilih otomatis.

    Diperiksa per syarat, bukan lewat potongan ``_kunci`` (Q9-F1 usulan 2:
    ``(False, 0) == (False, False)`` bernilai benar di Python). Tanpa celah
    (``_dapat_dicek`` salah) zona tidak dipilih otomatis: ±1 jam tidak terperiksa.
    """
    return _dapat_dicek(c) and _offset_benar(c) and c.puncak_sesuai


def _alasan_lebih_cocok(p: CekZona, c: CekZona) -> str:
    """Sebab ``p`` berperingkat di atas ``c`` menurut ``_kunci`` (pesan STOP, Q9-F1 usulan 3)."""
    if _offset_benar(p) and not _offset_benar(c):
        return f"{p.tz}: pergeseran celah terhadap New York 0 jam, {c.tz} tidak"
    if len(p.minggu_meleset) < len(c.minggu_meleset):
        return (f"{p.tz}: lebih sedikit minggu meleset ({len(p.minggu_meleset)} vs "
                f"{len(c.minggu_meleset)}) — bukti celah di minggu beda-DST")
    return (f"{p.tz}: minggu meleset sama, tetapi hanya {p.tz} yang lolos cek jam puncak"
            + ("" if p.puncak_sesuai else " (namun puncaknya sendiri juga gagal)"))


def _dapat_dicek(c: CekZona) -> bool:
    return c.offset_panas is not None or c.offset_dingin is not None


def _ringkas_offset(c: CekZona) -> str:
    def f(x):
        return "-" if x is None else f"{x:+g} j"

    return f"panas {f(c.offset_panas)}, dingin {f(c.offset_dingin)}"


# ------------------------------------------------------------- pemeriksaan


def _baca_mentah(path: Path) -> pd.DataFrame:
    # Sama persis dengan load_csv, supaya hitungan baris bisa dibandingkan.
    return pd.read_csv(
        path, sep=None, engine="python", skipinitialspace=True, encoding=_sniff_encoding(path)
    )


def _kolom(raw: pd.DataFrame, *nama: str):
    lower = {str(c).strip().lower(): c for c in raw.columns}
    return next((lower[n] for n in nama if n in lower), None)


def cek_struktur(raw: pd.DataFrame, df: pd.DataFrame) -> Temuan:
    detail = [f"{len(raw):,} baris di berkas, {len(df):,} bar terbaca setelah parsing."]
    level = OK
    d, t = _kolom(raw, "<date>", "date"), _kolom(raw, "<time>", "time")
    dup = 0
    if d is not None and t is not None:
        dup = int((raw[d].astype(str) + " " + raw[t].astype(str)).duplicated().sum())
        if dup:
            level = CATATAN
            detail.append(f"{dup} stempel waktu ganda — loader memakai yang pertama.")
    hilang = len(raw) - len(df) - dup
    if hilang > 0:
        level = CATATAN
        detail.append(
            f"{hilang} baris dibuang: stempel tak terbaca, jam yang tidak ada/ganda saat "
            "pergantian DST, atau OHLC kosong."
        )
    if hilang > 0.01 * len(raw):
        level = STOP
        detail.append("Lebih dari 1% baris hilang — format berkas kemungkinan tidak sesuai.")
    return Temuan(level, "Struktur berkas", detail)


def deteksi_tf(df: pd.DataFrame) -> pd.Timedelta:
    diff = pd.Series(df.index[1:] - df.index[:-1])
    return diff.mode().iloc[0] if len(diff) else pd.Timedelta(minutes=15)


def cek_timeframe(tf: pd.Timedelta) -> Temuan:
    menit = tf.total_seconds() / 60
    if menit == 15:
        return Temuan(OK, "Timeframe", ["M15."])
    if menit == 5:
        return Temuan(CATATAN, "Timeframe", ["M5 — tambahkan --timeframe 5 saat backtest."])
    return Temuan(
        STOP, "Timeframe", [f"Jarak antar-bar paling umum {menit:g} menit, bukan M15/M5."]
    )


def cek_rentang(df: pd.DataFrame, sekarang: pd.Timestamp, tz: str) -> Temuan:
    awal, akhir = df.index[0], df.index[-1]
    hari = (akhir - awal).days
    detail = [
        f"{utc_to_server(awal, tz):%Y-%m-%d %H:%M} → {utc_to_server(akhir, tz):%Y-%m-%d %H:%M} "
        f"jam server ({hari / 30.44:.1f} bulan)."
    ]
    level = OK
    if hari < 90:
        level = STOP
        detail.append("Kurang dari 3 bulan — terlalu pendek untuk kesimpulan apa pun.")
    elif hari < 365:
        level = CATATAN
        detail.append(
            "Kurang dari 12 bulan. Breakout dan SMC hanya ±1 setup per 1–2 minggu, "
            "jadi jumlah trade-nya akan terlalu sedikit (docs/DATA.md)."
        )
    if awal > pd.Timestamp("2023-02-01", tz="UTC"):
        level = max(level, CATATAN, key=_urutan)
        detail.append(
            "Data mulai setelah Januari 2023. Kalau kamu meminta sejak 2023.01.01, broker "
            "hanya menyimpan riwayat sependek ini — catat dan laporkan."
        )
    umur = (sekarang - akhir).days
    if umur > 7:
        level = max(level, CATATAN, key=_urutan)
        detail.append(f"Bar terakhir {umur} hari yang lalu — export tidak sampai hari ini?")
    return Temuan(level, "Rentang data", detail)


def cek_ohlc(df: pd.DataFrame, tz: str) -> Temuan:
    salah = (
        (df.high < df.low)
        | (df.high < df[["open", "close"]].max(axis=1))
        | (df.low > df[["open", "close"]].min(axis=1))
        | (df[["open", "high", "low", "close"]] <= 0).any(axis=1)
    )
    n = int(salah.sum())
    if n == 0:
        return Temuan(OK, "Konsistensi OHLC", ["Semua bar: low ≤ open/close ≤ high, harga > 0."])
    contoh = [f"  {utc_to_server(t, tz):%Y-%m-%d %H:%M}" for t in df.index[salah][:5]]
    level = STOP if n > 0.001 * len(df) else CATATAN
    return Temuan(level, "Konsistensi OHLC", [f"{n} bar tidak konsisten, mis.:", *contoh])


def cek_lonjakan(df: pd.DataFrame, tf: pd.Timedelta, tz: str) -> Temuan:
    rng = df.high - df.low
    acuan = rng.rolling(96 * 5, min_periods=96).median()
    rasio = rng / acuan
    sambung = pd.Series(df.index, index=df.index).diff() == tf
    loncat = (df.open - df.close.shift()).abs() / acuan
    tanda = ((rasio > 15) | (sambung & (loncat > 10))).fillna(False)
    n = int(tanda.sum())
    if n == 0:
        return Temuan(OK, "Lonjakan harga", ["Tidak ada bar dengan range > 15× median."])
    top = rasio[tanda].sort_values(ascending=False).head(5)
    contoh = [
        f"  {utc_to_server(t, tz):%Y-%m-%d %H:%M}  range {rng[t]:.2f} (≈{r:.0f}× median)"
        for t, r in top.items()
    ]
    return Temuan(
        CATATAN,
        "Lonjakan harga",
        [
            f"{n} bar dengan range atau loncatan jauh di atas normal. Bisa rilis berita "
            "(asli), bisa data rusak. Cocokkan beberapa dengan chart MT5:",
            *contoh,
        ],
    )


def cek_celah(df: pd.DataFrame, tf: pd.Timedelta, tz: str) -> Temuan:
    g = celah(df, tf)
    lubang = g[g.jenis == "lubang"]
    panjang = g[g.jenis == "panjang"].sort_values("durasi", ascending=False)
    detail = [
        f"{(g.jenis == 'akhir_pekan').sum()} akhir pekan, {(g.jenis == 'jeda').sum()} jeda harian, "
        f"{len(panjang)} penutupan panjang di luar akhir pekan, {len(lubang)} lubang kecil."
    ]
    level = OK
    if len(panjang):
        detail.append("Penutupan panjang terbesar (libur wajar; selain itu, data hilang):")
        for _, r in panjang.head(8).iterrows():
            detail.append(
                f"  {utc_to_server(r.mulai, tz):%Y-%m-%d %a %H:%M} selama "
                f"{r.durasi.total_seconds() / 3600:.1f} jam"
            )
    hilang_bar = int((lubang.durasi / tf).sum())
    if hilang_bar > 0.005 * len(df):
        level = CATATAN
        detail.append(
            f"Lubang kecil menghilangkan ±{hilang_bar} bar ({hilang_bar / len(df):.1%}). "
            "Indikator di sekitar lubang bisa sedikit melenceng."
        )
    if (panjang.durasi > pd.Timedelta(days=4)).any():
        level = CATATAN
        detail.append("Ada celah > 4 hari — riwayat broker bolong di situ.")
    return Temuan(level, "Celah data", detail)


def temuan_zona(
    c: CekZona, rentang_tahun: float, pembanding: list[CekZona] | None = None
) -> Temuan:
    """Verdict zona waktu. `pembanding`: hasil cek_zona kandidat lain di berkas yang sama."""
    detail = [f"Acuan: {c.sumber}. Pergeseran terhadap acuan: {_ringkas_offset(c)}."]
    off = [x for x in (c.offset_panas, c.offset_dingin) if x is not None]
    level = OK
    if not off:
        # Q1-F1: tanpa celah, pergeseran ±1 jam tidak bisa diperiksa. Cek jam puncak
        # di bawah tetap berjalan, jadi pergeseran besar masih dihentikan.
        level = CATATAN
        detail = [
            "Tidak ada celah yang bisa dipakai sebagai acuan: pergeseran zona ±1 jam "
            "TIDAK bisa diperiksa. Hanya cek jam puncak yang berlaku."
        ]
    elif len(set(off)) > 1:
        return Temuan(
            STOP,
            "Zona waktu",
            [
                *detail,
                "Pergeseran musim panas dan musim dingin BERBEDA: server ikut DST tapi zona "
                "yang dipilih tidak (atau sebaliknya). Data separuh tahun bergeser 1 jam.",
            ],
        )
    elif off[0] != 0:
        arah = "terlalu besar" if off[0] < 0 else "terlalu kecil"
        return Temuan(
            STOP,
            "Zona waktu",
            [
                *detail,
                f"Seluruh data bergeser {off[0]:+g} jam — offset --source-tz {arah} "
                f"{abs(off[0]):g} jam. Filter sesi akan salah.",
            ],
        )
    per_tahun = len(c.minggu_meleset) / max(rentang_tahun, 0.1)
    if c.minggu_meleset:
        level = CATATAN
        detail.append(
            f"{len(c.minggu_meleset)} minggu (±{per_tahun:.0f}/tahun) bergeser 1 jam: "
            f"{', '.join(c.minggu_meleset[:6])}{' …' if len(c.minggu_meleset) > 6 else ''}."
        )
        detail.append(
            "Minggu-minggu ini umumnya jatuh di antara pergantian DST Amerika dan Eropa "
            f"(Maret dan Oktober–November): zona {c.tz} dan jam server berganti DST di "
            "tanggal berbeda, jadi bar di minggu itu tergeser 1 jam dalam UTC."
        )
    if per_tahun > 8:
        level = STOP
        detail.append("Terlalu banyak minggu yang bergeser — zona ini tidak cocok.")
    awal, akhir = PUNCAK_NY
    if c.jam_puncak_ny is None:
        level = STOP
        detail.append("Cek jam puncak gagal: tidak ada bar hari kerja.")
    elif not c.puncak_sesuai:
        level = STOP
        detail.append(
            f"Cek jam puncak gagal: pasar paling ramai di {c.jam_puncak_ny:02d}:00 New York, "
            f"bukan {awal:02d}:00–{akhir - 1:02d}:59 (rilis data AS dan pembukaan saham)."
        )
    else:
        detail.append(
            f"Cek jam puncak: pasar paling ramai di {c.jam_puncak_ny:02d}:00 New York, "
            "jam rilis data AS — sesuai."
        )

    # Q1-F2/F3: zona yang diberikan tidak boleh kalah dari kandidat lain di berkas yang sama.
    lain = [p for p in (pembanding or []) if p.tz != c.tz]
    lebih_baik = [p for p in lain if _kunci(p) < _kunci(c)]
    seri = [p for p in lain if _kunci(p) == _kunci(c)]
    if lebih_baik:
        level = STOP
        detail.append(
            "Zona lain lebih cocok dengan data ini: "
            + ", ".join(f"{p.tz} ({len(p.minggu_meleset)} minggu meleset)" for p in lebih_baik)
            + f" dibanding {c.tz} ({len(c.minggu_meleset)}). Periksa lagi keputusan zona "
            "(D-TZ) sebelum memakai data ini."
        )
        detail.append("Alasan peringkat: " + "; ".join(_alasan_lebih_cocok(p, c) for p in lebih_baik) + ".")
        if not any(_cocok(p) for p in lebih_baik):
            detail.append(
                "Zona yang berperingkat lebih baik itu sendiri juga TIDAK lolos semua cek — "
                "ini bukan rekomendasi untuk memakainya."
            )
    elif seri and level != STOP:
        level = CATATAN
        detail.append(
            f"Ambigu: {c.tz} tidak bisa dibedakan dari "
            + ", ".join(p.tz for p in seri)
            + " di data ini. Zona harus dipastikan dengan cara lain (keputusan D-TZ)."
        )
    return Temuan(level, "Zona waktu", detail)


def cek_jadwal_jeda(df: pd.DataFrame, tz: str, tf: pd.Timedelta) -> Temuan | None:
    """Hitungan jam mulai jeda harian. Hanya laporan; verdiktnya ada di ``temuan_zona``."""
    g = celah(df, tf)
    mulai = pd.DatetimeIndex(g[g.jenis == "jeda"].mulai)
    if not len(mulai):
        return None
    menit, sebelum = _menit_ny(mulai), _sebelum_jeda_berubah(mulai)
    tanggal = f"{JEDA_BERUBAH:%Y-%m-%d}"
    detail = []
    for nama, bagian in ((f"Sebelum {tanggal}", sebelum), (f"Sejak {tanggal}", ~sebelum)):
        if bagian.any():
            m = menit[bagian]
            baru, lama = int((m == JEDA_NY).sum()), int((m == JEDA_NY_LAMA).sum())
            detail.append(
                f"{nama}: {baru} jeda mulai 17:00, {lama} mulai 17:15, {len(m) - baru - lama} jam lain."
            )
    if sebelum.any():
        detail.append(
            f"Sebelum {tanggal}, 17:00 dan 17:15 sama-sama diterima; sejak tanggal itu hanya 17:00. "
            "Tanggalnya belum dicocokkan dengan teks asli CME (lihat docs/DATA.md)."
        )
    if ((menit == JEDA_NY_LAMA) & ~sebelum).any():
        detail.append(
            f"Jeda 17:15 sejak {tanggal} dihitung bergeser di cek zona. Besarnya 15 menit, bukan 1 jam."
        )
    return Temuan(INFO, f"Jam mulai jeda harian (New York, dibaca sebagai {tz})", detail)


def cek_spread(raw: pd.DataFrame, df: pd.DataFrame) -> Temuan | None:
    col = _kolom(raw, "<spread>", "spread")
    if col is None:
        return None
    sp = pd.to_numeric(raw[col], errors="coerce").dropna()
    if sp.empty:
        return None
    med, p95 = sp.median(), sp.quantile(0.95)
    return Temuan(
        INFO,
        "Spread (kolom <SPREAD>, satuan point)",
        [
            f"Median {med:g} point, persentil 95 {p95:g} point.",
            f"Kalau 1 point = 0.01 (GOLD 2 desimal): median ≈ ${med / 100:.2f}, "
            f"p95 ≈ ${p95 / 100:.2f}. Pastikan dengan field `point` di spec (tugas 6).",
            "Default backtest --spread 0.25. Spread export ini adalah spread di awal bar, "
            "bukan saat berita — jangan memakai median sebagai angka yang lebih optimis.",
        ],
    )


# ----------------------------------------------------------------------- CLI


_URUTAN = {OK: 0, INFO: 0, CATATAN: 1, STOP: 2}


def _urutan(level: str) -> int:
    return _URUTAN[level]


def bandingkan_zona(path: Path, kandidat=KANDIDAT) -> list[CekZona]:
    """cek_zona untuk setiap kandidat, urut dari yang paling cocok (stabil terhadap urutan)."""
    hasil = []
    for tz in kandidat:
        df = load_csv(path, source_tz=tz)
        hasil.append(cek_zona(df, tz, deteksi_tf(df)))
    return sorted(hasil, key=_kunci)


def zona_seri(semua: list[CekZona]) -> list[CekZona]:
    """Kandidat yang seri di urutan teratas dengan offset benar dan puncak sesuai.

    Data tanpa celah ikut dihitung (offset tak terukur dianggap tidak bertentangan):
    di sana zona-zona yang lolos cek puncak memang tidak terbedakan.
    """
    if not semua or not (_offset_benar(semua[0]) and semua[0].puncak_sesuai):
        return []
    seri = [c for c in semua if _kunci(c) == _kunci(semua[0])]
    return seri if len(seri) > 1 else []


def pilih_zona(path: Path) -> tuple[str | None, list[CekZona]]:
    """Zona paling cocok, atau None bila peringkat teratas tidak cocok, tanpa celah, atau seri.

    Fail-closed: kalau peringkat teratas (bukti celah terbaik) gagal cek jam puncak,
    hasilnya None — kandidat di bawahnya tidak dipilih sebagai gantinya (Q9-F1).
    """
    semua = bandingkan_zona(path)
    terbaik = semua[0]
    cocok = _cocok(terbaik) and not zona_seri(semua)
    return (terbaik.tz if cocok else None), semua


def sebab_ambigu(seri: list[CekZona]) -> str:
    """Kenapa kandidat seri tidak bisa dibedakan (Q9-F2: jangan selalu menyebut 'tanpa celah')."""
    if not any(_dapat_dicek(c) for c in seri):
        return ("tidak ada celah pasar di data ini, jadi pergeseran ±1 jam tidak bisa "
                "diperiksa; hanya cek jam puncak yang berlaku")
    return ("celah pasar ada, tetapi tidak ada minggu yang membedakan aturan DST zona-zona "
            "ini di rentang data (minggu di antara pergantian DST AS dan Eropa: Maret dan "
            "Oktober–November). Export ulang dengan rentang yang mencakup minggu itu; zona "
            "yang aturan DST-nya identik tetap tidak bisa dibedakan")


def periksa(path: Path, tz: str, sekarang: pd.Timestamp) -> tuple[list[Temuan], pd.Timedelta]:
    raw = _baca_mentah(path)
    df = load_csv(path, source_tz=tz)
    tf = deteksi_tf(df)
    tahun = (df.index[-1] - df.index[0]).days / 365.25
    kandidat = KANDIDAT if tz in KANDIDAT else (*KANDIDAT, tz)
    pembanding = [c for c in bandingkan_zona(path, kandidat) if c.tz != tz]
    temuan = [
        cek_struktur(raw, df),
        cek_timeframe(tf),
        cek_rentang(df, sekarang, tz),
        temuan_zona(cek_zona(df, tz, tf), tahun, pembanding),
        cek_celah(df, tf, tz),
        cek_ohlc(df, tz),
        cek_lonjakan(df, tf, tz),
    ]
    temuan += [t for t in (cek_jadwal_jeda(df, tz, tf), cek_spread(raw, df)) if t]
    return temuan, tf


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m xauusd.cekdata",
        description="Cek kualitas export MT5 sebelum backtest.",
    )
    p.add_argument("--data", required=True, help="CSV hasil Export Bars dari MT5")
    p.add_argument(
        "--source-tz",
        help="zona waktu stempel di berkas; kosongkan untuk membandingkan "
        f"{', '.join(KANDIDAT)} dan memilih yang cocok",
    )
    p.add_argument("--now", help="waktu acuan (UTC) untuk cek umur data; default: sekarang")
    return p


def main(argv=None) -> int:
    amankan()
    args = build_parser().parse_args(argv)
    path = Path(args.data)
    if not path.exists():
        print(f"Berkas tidak ditemukan: {path}", file=sys.stderr)
        return 1
    sekarang = pd.Timestamp(args.now, tz="UTC") if args.now else pd.Timestamp.now(tz="UTC")

    tz = args.source_tz
    if tz is None:
        tz, semua = pilih_zona(path)
        print("\nPerbandingan zona waktu (pergeseran celah pasar terhadap jadwal New York):")
        for c in semua:
            jam = "-" if c.jam_puncak_ny is None else f"{c.jam_puncak_ny:02d}:00"
            sesi = f"puncak {jam} NY" + ("" if c.puncak_sesuai else " TIDAK sesuai")
            print(
                f"  {c.tz:<14} {_ringkas_offset(c):<26} "
                f"{len(c.minggu_meleset):>3} minggu meleset  {sesi}"
            )
        if tz is None:
            seri = zona_seri(semua)
            if seri:
                print(
                    f"\n✗ Ambigu: {', '.join(c.tz for c in seri)} sama cocoknya di data ini "
                    f"({sebab_ambigu(seri)}). Jangan lanjut: zona harus "
                    "dipastikan dengan cara lain dan diputuskan tertulis (D-TZ)."
                )
                return 1
            terbaik = semua[0]
            if not _dapat_dicek(terbaik) and _offset_benar(terbaik) and terbaik.puncak_sesuai:
                print(
                    f"\n✗ {terbaik.tz} berperingkat teratas, tetapi data ini tidak punya celah pasar: "
                    "pergeseran ±1 jam tidak bisa diperiksa, jadi zona tidak dipilih otomatis. "
                    "Pakai --source-tz sesuai keputusan tertulis D-TZ."
                )
                return 1
            if _offset_benar(terbaik) and not terbaik.puncak_sesuai:
                print(
                    f"\n✗ {terbaik.tz} paling cocok menurut bukti celah, tetapi gagal cek jam puncak. "
                    "Kandidat lain tidak dipilih sebagai gantinya. Jangan lanjut: kirim hasil ini "
                    "dan selisih jam MT5 vs WIB ke Claude."
                )
                return 1
            print(
                "\n✗ Tidak ada zona kandidat yang cocok. Jangan lanjut: kirim hasil ini dan "
                "selisih jam MT5 vs WIB ke Claude."
            )
            return 1
        print(f"\nPaling cocok: {tz}. Pemeriksaan lengkap memakai zona ini.")

    temuan, tf = periksa(path, tz, sekarang)
    print(f"\nBerkas: {path}  |  --source-tz {tz}\n")
    simbol = {OK: "✓", INFO: "·", CATATAN: "!", STOP: "✗"}
    for t in temuan:
        print(f"[{simbol[t.level]}] {t.judul}")
        for baris in t.detail:
            print(f"    {baris}")
        print()

    terburuk = max((t.level for t in temuan), key=_urutan)
    if terburuk == STOP:
        print("VERDIKT DATA: JANGAN LANJUT — perbaiki yang bertanda ✗ dulu.")
        return 1
    if terburuk == CATATAN:
        print("VERDIKT DATA: BOLEH LANJUT — baca dan laporkan yang bertanda !.")
    else:
        print("VERDIKT DATA: LAYAK.")
    from .run import DEVELOPMENT_END

    opsi_tf = " --timeframe 5" if tf == pd.Timedelta(minutes=5) else ""
    print(
        "\nLangkah berikut (backtest diagnostik, hanya jendela development Phase 04):\n"
        f"  python -m xauusd.run --data {args.data} --source-tz {tz}{opsi_tf} --strategy all "
        f"--until {DEVELOPMENT_END} --export data/hasil_trade.csv"
    )
    if load_csv(path, source_tz=tz).index[0] >= pd.Timestamp(DEVELOPMENT_END, tz="UTC"):
        print(
            f"  ! Data tidak punya bar sebelum {DEVELOPMENT_END}: perintah di atas tidak akan punya data.\n"
            "    Backtest di periode sesudahnya membuka jendela validasi/holdout Phase 04 —\n"
            "    tunggu keputusan owner, jangan jalankan tanpa --until."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
